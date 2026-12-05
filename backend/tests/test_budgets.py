"""Budget API tests using the separate test database."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient

from app.database.base import Base
from app.database.connection import AsyncSessionLocal, engine
from app.main import app
from app.models.budget import Budget
from app.models.transaction import Transaction
from app.models.user import User

BASE_URL = "http://testserver"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
async def _setup_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def _teardown_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


async def _clean_all(session):
    for table in reversed(Base.metadata.sorted_tables):
        await session.execute(table.delete())
    await session.commit()


async def _create_user(session, name, email):
    user = User(name=name, email=email)
    session.add(user)
    await session.flush()
    await session.refresh(user)
    await session.commit()
    return user


async def _create_budget_direct(
    session,
    user_id,
    category,
    daily=None,
    weekly=None,
    monthly=None,
):
    budget = Budget(
        user_id=user_id,
        category=category,
        daily_limit=daily,
        weekly_limit=weekly,
        monthly_limit=monthly,
    )
    session.add(budget)
    await session.flush()
    await session.refresh(budget)
    await session.commit()
    return budget


async def _create_transaction_direct(
    session,
    user_id,
    amount,
    category,
    created_at=None,
    txn_type="EXPENSE",
):
    txn = Transaction(
        user_id=user_id,
        amount=amount,
        category=category,
        transaction_type=txn_type,
    )
    if created_at is not None:
        txn.created_at = created_at
    session.add(txn)
    await session.flush()
    await session.refresh(txn)
    await session.commit()
    return txn


def _client():
    return AsyncClient(transport=ASGITransport(app=app), base_url=BASE_URL)


def _auth(user_id):
    return {"X-User-Id": str(user_id)}


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_create_budget_api():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Budgeter", "budgeter@example.com")

        async with _client() as client:
            response = await client.post(
                "/api/v1/budgets/",
                json={
                    "user_id": user.id,
                    "category": "Food",
                    "daily_limit": "100.00",
                    "weekly_limit": "500.00",
                    "monthly_limit": "2000.00",
                },
                headers=_auth(user.id),
            )

        assert response.status_code == 201, response.text
        data = response.json()
        assert data["user_id"] == user.id
        assert data["category"] == "Food"
        assert data["daily_limit"] == "100.00"
        assert data["weekly_limit"] == "500.00"
        assert data["monthly_limit"] == "2000.00"
        assert data["id"] is not None
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_list_budgets_api():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Lister", "lister@example.com")
            await _create_budget_direct(session, user.id, "Transport", daily=Decimal("50.00"))
            await _create_budget_direct(session, user.id, "Food", monthly=Decimal("900.00"))

        async with _client() as client:
            response = await client.get("/api/v1/budgets/", headers=_auth(user.id))

        assert response.status_code == 200, response.text
        data = response.json()
        assert data["total"] == 2
        assert [item["category"] for item in data["budgets"]] == ["Food", "Transport"]
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_get_budget_by_id_api():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Getter", "getter@example.com")
            budget = await _create_budget_direct(
                session, user.id, "Food", daily=Decimal("75.00")
            )

        async with _client() as client:
            response = await client.get(
                f"/api/v1/budgets/{budget.id}", headers=_auth(user.id)
            )

        assert response.status_code == 200, response.text
        assert response.json()["daily_limit"] == "75.00"
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_update_budget_api():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Updater", "updater@example.com")
            budget = await _create_budget_direct(
                session,
                user.id,
                "Food",
                daily=Decimal("100.00"),
                weekly=Decimal("500.00"),
            )

        async with _client() as client:
            response = await client.put(
                f"/api/v1/budgets/{budget.id}",
                json={
                    "category": "Groceries",
                    "daily_limit": "250.50",
                    "weekly_limit": None,
                },
                headers=_auth(user.id),
            )

        assert response.status_code == 200, response.text
        data = response.json()
        assert data["category"] == "Groceries"
        assert data["daily_limit"] == "250.50"
        assert data["weekly_limit"] is None
        assert data["monthly_limit"] is None
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_delete_budget_api():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Deleter", "deleter@example.com")
            budget = await _create_budget_direct(
                session, user.id, "Food", daily=Decimal("100.00")
            )

        async with _client() as client:
            deleted = await client.delete(
                f"/api/v1/budgets/{budget.id}", headers=_auth(user.id)
            )
            missing = await client.get(
                f"/api/v1/budgets/{budget.id}", headers=_auth(user.id)
            )
            listed = await client.get("/api/v1/budgets/", headers=_auth(user.id))

        assert deleted.status_code == 204, deleted.text
        assert missing.status_code == 404
        assert listed.json()["total"] == 0
    finally:
        await _teardown_db()


# ---------------------------------------------------------------------------
# Validation and duplicate prevention
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_duplicate_category_budgets_are_rejected():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Dup", "dup@example.com")

        async with _client() as client:
            first = await client.post(
                "/api/v1/budgets/",
                json={"user_id": user.id, "category": "Food", "daily_limit": "100.00"},
                headers=_auth(user.id),
            )
            same_case = await client.post(
                "/api/v1/budgets/",
                json={"user_id": user.id, "category": "Food", "weekly_limit": "500.00"},
                headers=_auth(user.id),
            )
            different_case = await client.post(
                "/api/v1/budgets/",
                json={"user_id": user.id, "category": "food", "daily_limit": "10.00"},
                headers=_auth(user.id),
            )

        assert first.status_code == 201, first.text
        assert same_case.status_code == 409, same_case.text
        assert different_case.status_code == 409, different_case.text
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_update_to_duplicate_category_is_rejected():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "DupUpdate", "dupupd@example.com")
            await _create_budget_direct(session, user.id, "Food", daily=Decimal("100.00"))
            transport = await _create_budget_direct(
                session, user.id, "Transport", daily=Decimal("50.00")
            )

        async with _client() as client:
            response = await client.put(
                f"/api/v1/budgets/{transport.id}",
                json={"category": "food"},
                headers=_auth(user.id),
            )

        assert response.status_code == 409, response.text
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_negative_limits_are_rejected():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Negative", "negative@example.com")
            budget = await _create_budget_direct(
                session, user.id, "Transport", daily=Decimal("20.00")
            )

        async with _client() as client:
            create_response = await client.post(
                "/api/v1/budgets/",
                json={
                    "user_id": user.id,
                    "category": "Food",
                    "daily_limit": "-1.00",
                },
                headers=_auth(user.id),
            )
            update_response = await client.put(
                f"/api/v1/budgets/{budget.id}",
                json={"weekly_limit": "-5.00"},
                headers=_auth(user.id),
            )

        assert create_response.status_code == 422, create_response.text
        assert update_response.status_code == 422, update_response.text
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_missing_all_limits_is_rejected():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "NoLimits", "nolimits@example.com")
            budget = await _create_budget_direct(
                session, user.id, "Food", daily=Decimal("100.00")
            )

        async with _client() as client:
            create_response = await client.post(
                "/api/v1/budgets/",
                json={"user_id": user.id, "category": "Transport"},
                headers=_auth(user.id),
            )
            update_response = await client.put(
                f"/api/v1/budgets/{budget.id}",
                json={"daily_limit": None},
                headers=_auth(user.id),
            )

        assert create_response.status_code == 422, create_response.text
        assert update_response.status_code == 422, update_response.text
    finally:
        await _teardown_db()


# ---------------------------------------------------------------------------
# Status: period matching
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_daily_utilization_status():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Daily", "daily@example.com")
            await _create_budget_direct(
                session, user.id, "Food", daily=Decimal("100.00")
            )
            await _create_transaction_direct(
                session,
                user.id,
                Decimal("25.00"),
                "Food",
                created_at=datetime.now(timezone.utc),
            )

        async with _client() as client:
            response = await client.get(
                "/api/v1/budgets/status", headers=_auth(user.id)
            )

        assert response.status_code == 200, response.text
        items = response.json()
        assert len(items) == 1
        item = items[0]
        assert item["category"] == "Food"
        assert item["actual_daily_spending"] == "25.00"
        assert item["actual_weekly_spending"] == "25.00"
        assert item["actual_monthly_spending"] == "25.00"
        assert item["remaining_daily_budget"] == "75.00"
        assert item["daily_utilization_percent"] == "25.00"
        assert item["daily_status"] == "WITHIN_LIMIT"
        assert item["weekly_status"] == "NO_BUDGET_SET"
        assert item["monthly_status"] == "NO_BUDGET_SET"
        assert item["status"] == "WITHIN_LIMIT"
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_weekly_utilization_uses_weekly_window():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Weekly", "weekly@example.com")
            await _create_budget_direct(
                session, user.id, "Food", weekly=Decimal("200.00")
            )
            await _create_transaction_direct(
                session,
                user.id,
                Decimal("100.00"),
                "Food",
                created_at=datetime.now(timezone.utc) - timedelta(days=3),
            )

        async with _client() as client:
            response = await client.get(
                "/api/v1/budgets/status", headers=_auth(user.id)
            )

        assert response.status_code == 200, response.text
        item = response.json()[0]
        assert item["actual_daily_spending"] == "0.00"
        assert item["actual_weekly_spending"] == "100.00"
        assert item["actual_monthly_spending"] == "100.00"
        assert item["weekly_utilization_percent"] == "50.00"
        assert item["weekly_status"] == "WITHIN_LIMIT"
        assert item["daily_status"] == "NO_BUDGET_SET"
        assert item["status"] == "WITHIN_LIMIT"
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_monthly_utilization_uses_monthly_window():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Monthly", "monthly@example.com")
            await _create_budget_direct(
                session, user.id, "Food", monthly=Decimal("1000.00")
            )
            await _create_transaction_direct(
                session,
                user.id,
                Decimal("500.00"),
                "Food",
                created_at=datetime.now(timezone.utc) - timedelta(days=20),
            )

        async with _client() as client:
            response = await client.get(
                "/api/v1/budgets/status", headers=_auth(user.id)
            )

        assert response.status_code == 200, response.text
        item = response.json()[0]
        assert item["actual_daily_spending"] == "0.00"
        assert item["actual_weekly_spending"] == "0.00"
        assert item["actual_monthly_spending"] == "500.00"
        assert item["monthly_utilization_percent"] == "50.00"
        assert item["monthly_status"] == "WITHIN_LIMIT"
        assert item["status"] == "WITHIN_LIMIT"
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_approaching_limit_status():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Approach", "approach@example.com")
            await _create_budget_direct(
                session, user.id, "Food", daily=Decimal("100.00")
            )
            await _create_transaction_direct(
                session,
                user.id,
                Decimal("85.00"),
                "Food",
                created_at=datetime.now(timezone.utc),
            )

        async with _client() as client:
            response = await client.get(
                "/api/v1/budgets/status", headers=_auth(user.id)
            )

        item = response.json()[0]
        assert item["daily_utilization_percent"] == "85.00"
        assert item["remaining_daily_budget"] == "15.00"
        assert item["daily_status"] == "APPROACHING_LIMIT"
        assert item["status"] == "APPROACHING_LIMIT"
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_exceeded_status_and_worst_period_wins():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Exceeded", "exceeded@example.com")
            await _create_budget_direct(
                session,
                user.id,
                "Food",
                daily=Decimal("100.00"),
                monthly=Decimal("200.00"),
            )
            # Today: within the daily limit.
            await _create_transaction_direct(
                session,
                user.id,
                Decimal("10.00"),
                "Food",
                created_at=datetime.now(timezone.utc),
            )
            # 20 days ago: pushes the monthly window over its limit.
            await _create_transaction_direct(
                session,
                user.id,
                Decimal("250.00"),
                "Food",
                created_at=datetime.now(timezone.utc) - timedelta(days=20),
            )

        async with _client() as client:
            response = await client.get(
                "/api/v1/budgets/status", headers=_auth(user.id)
            )

        item = response.json()[0]
        assert item["actual_daily_spending"] == "10.00"
        assert item["actual_monthly_spending"] == "260.00"
        assert item["daily_status"] == "WITHIN_LIMIT"
        assert item["monthly_status"] == "EXCEEDED"
        assert item["remaining_monthly_budget"] == "-60.00"
        assert item["status"] == "EXCEEDED"
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_status_category_filter_and_case_insensitive_spending():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Filter", "filter@example.com")
            await _create_budget_direct(
                session, user.id, "Food", daily=Decimal("100.00")
            )
            await _create_budget_direct(
                session, user.id, "Transport", daily=Decimal("50.00")
            )
            await _create_transaction_direct(
                session,
                user.id,
                Decimal("30.00"),
                "food",
                created_at=datetime.now(timezone.utc),
            )

        async with _client() as client:
            filtered = await client.get(
                "/api/v1/budgets/status?category=FOOD", headers=_auth(user.id)
            )
            all_items = await client.get(
                "/api/v1/budgets/status", headers=_auth(user.id)
            )

        assert filtered.status_code == 200, filtered.text
        assert len(filtered.json()) == 1
        assert filtered.json()[0]["category"] == "Food"
        assert filtered.json()[0]["actual_daily_spending"] == "30.00"
        assert len(all_items.json()) == 2
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_status_with_no_budgets_returns_empty_list():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Empty", "empty@example.com")

        async with _client() as client:
            response = await client.get(
                "/api/v1/budgets/status", headers=_auth(user.id)
            )

        assert response.status_code == 200
        assert response.json() == []
    finally:
        await _teardown_db()


# ---------------------------------------------------------------------------
# Ownership, identity, and missing rows
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_cross_user_access_is_forbidden():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            owner = await _create_user(session, "Owner", "owner@example.com")
            intruder = await _create_user(session, "Intruder", "intruder@example.com")
            budget = await _create_budget_direct(
                session, owner.id, "Food", daily=Decimal("100.00")
            )

        async with _client() as client:
            get_response = await client.get(
                f"/api/v1/budgets/{budget.id}", headers=_auth(intruder.id)
            )
            put_response = await client.put(
                f"/api/v1/budgets/{budget.id}",
                json={"daily_limit": "1.00"},
                headers=_auth(intruder.id),
            )
            delete_response = await client.delete(
                f"/api/v1/budgets/{budget.id}", headers=_auth(intruder.id)
            )
            list_response = await client.get(
                f"/api/v1/budgets/?user_id={owner.id}",
                headers=_auth(intruder.id),
            )
            create_response = await client.post(
                "/api/v1/budgets/",
                json={
                    "user_id": owner.id,
                    "category": "Food",
                    "daily_limit": "5.00",
                },
                headers=_auth(intruder.id),
            )

        assert get_response.status_code == 403
        assert put_response.status_code == 403
        assert delete_response.status_code == 403
        assert list_response.status_code == 403
        assert create_response.status_code == 403
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_missing_user_is_rejected():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)

        missing_id = 999999
        async with _client() as client:
            list_response = await client.get(
                "/api/v1/budgets/", headers=_auth(missing_id)
            )
            status_response = await client.get(
                "/api/v1/budgets/status", headers=_auth(missing_id)
            )
            create_response = await client.post(
                "/api/v1/budgets/",
                json={
                    "user_id": missing_id,
                    "category": "Food",
                    "daily_limit": "100.00",
                },
                headers=_auth(missing_id),
            )

        assert list_response.status_code == 404
        assert status_response.status_code == 404
        assert create_response.status_code == 404
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_missing_budget_returns_404():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "NoBudget", "nobudget@example.com")

        async with _client() as client:
            response = await client.get(
                "/api/v1/budgets/999999", headers=_auth(user.id)
            )

        assert response.status_code == 404
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_identity_header_is_required():
    await _setup_db()
    try:
        async with _client() as client:
            list_response = await client.get("/api/v1/budgets/")
            status_response = await client.get("/api/v1/budgets/status")

        assert list_response.status_code == 401
        assert status_response.status_code == 401
    finally:
        await _teardown_db()


# ---------------------------------------------------------------------------
# Decimal precision
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_decimal_precision_in_status():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Decimal", "decimal@example.com")
            await _create_budget_direct(
                session, user.id, "Food", daily=Decimal("100.00")
            )
            for amount in (Decimal("10.10"), Decimal("20.20")):
                await _create_transaction_direct(
                    session,
                    user.id,
                    amount,
                    "Food",
                    created_at=datetime.now(timezone.utc),
                )

        async with _client() as client:
            response = await client.get(
                "/api/v1/budgets/status", headers=_auth(user.id)
            )

        item = response.json()[0]
        assert item["actual_daily_spending"] == "30.30"
        assert item["remaining_daily_budget"] == "69.70"
        assert item["daily_utilization_percent"] == "30.30"
    finally:
        await _teardown_db()
