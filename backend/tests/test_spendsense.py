"""SpendSense financial intelligence tests using the separate test database."""

import asyncio
from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient

from app.database.connection import AsyncSessionLocal, engine
from app.database.base import Base
from app.main import app
from app.models.budget import Budget
from app.models.transaction import Transaction
from app.models.user import User


def _run(coro):
    return asyncio.run(coro)


async def _setup_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def _teardown_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


async def _clean_all(session):
    await session.execute(Transaction.__table__.delete())
    await session.execute(Budget.__table__.delete())
    await session.execute(User.__table__.delete())
    await session.commit()


async def _create_user(session, name, email):
    user = User(name=name, email=email)
    session.add(user)
    await session.flush()
    await session.refresh(user)
    await session.commit()
    return user


async def _create_transaction_direct(
    session, user_id, amount, category, merchant, description, txn_type, created_at
):
    txn = Transaction(
        user_id=user_id,
        amount=amount,
        category=category,
        merchant=merchant,
        description=description,
        transaction_type=txn_type,
    )
    txn.created_at = created_at
    session.add(txn)
    await session.flush()
    await session.refresh(txn)
    await session.commit()
    return txn


async def _create_budget_direct(
    session, user_id, category, daily_limit=None, weekly_limit=None, monthly_limit=None
):
    budget = Budget(
        user_id=user_id,
        category=category,
        daily_limit=daily_limit,
        weekly_limit=weekly_limit,
        monthly_limit=monthly_limit,
    )
    session.add(budget)
    await session.flush()
    await session.refresh(budget)
    await session.commit()
    return budget


BASE_URL = "http://testserver"


@pytest.mark.asyncio
async def test_correct_expense_calculation():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Alice", "alice@example.com")
            now = datetime(2026, 1, 10, tzinfo=timezone.utc)
            await _create_transaction_direct(
                session, user.id, Decimal("100.00"), "Food", None, None, "EXPENSE", now
            )
            await _create_transaction_direct(
                session, user.id, Decimal("200.00"), "Food", None, None, "EXPENSE", now
            )
            await _create_transaction_direct(
                session, user.id, Decimal("50.00"), "Transport", None, None, "EXPENSE", now
            )

        from app.engines.spendsense import calculate_total_expenses

        async with AsyncSessionLocal() as session:
            total = await calculate_total_expenses(
                session, user.id, date(2026, 1, 10), date(2026, 1, 10)
            )
            assert total == Decimal("350.00")
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_income_exclusion():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Bob", "bob@example.com")
            now = datetime(2026, 1, 10, tzinfo=timezone.utc)
            await _create_transaction_direct(
                session, user.id, Decimal("1000.00"), "Salary", None, None, "INCOME", now
            )
            await _create_transaction_direct(
                session, user.id, Decimal("100.00"), "Food", None, None, "EXPENSE", now
            )

        from app.engines.spendsense import calculate_total_expenses

        async with AsyncSessionLocal() as session:
            total = await calculate_total_expenses(
                session, user.id, date(2026, 1, 10), date(2026, 1, 10)
            )
            assert total == Decimal("100.00")
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_category_wise_spending():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Carol", "carol@example.com")
            now = datetime(2026, 1, 10, tzinfo=timezone.utc)
            await _create_transaction_direct(
                session, user.id, Decimal("100.00"), "Food", None, None, "EXPENSE", now
            )
            await _create_transaction_direct(
                session, user.id, Decimal("200.00"), "Transport", None, None, "EXPENSE", now
            )
            await _create_transaction_direct(
                session, user.id, Decimal("50.00"), "Food", None, None, "EXPENSE", now
            )

        from app.engines.spendsense import calculate_category_wise_expenses

        async with AsyncSessionLocal() as session:
            breakdown = await calculate_category_wise_expenses(
                session, user.id, date(2026, 1, 10), date(2026, 1, 10)
            )
            assert breakdown["Food"] == Decimal("150.00")
            assert breakdown["Transport"] == Decimal("200.00")
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_daily_budget_utilization():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Dave", "dave@example.com")
            await _create_budget_direct(
                session, user.id, "Food", daily_limit=Decimal("500.00")
            )
            now = datetime(2026, 1, 10, tzinfo=timezone.utc)
            await _create_transaction_direct(
                session, user.id, Decimal("430.00"), "Food", None, None, "EXPENSE", now
            )

        from app.engines.spendsense import calculate_budget_utilization

        async with AsyncSessionLocal() as session:
            status = await calculate_budget_utilization(
                session, user.id, "Food", Decimal("430.00"), period="daily"
            )
            assert status.status == "APPROACHING_LIMIT"
            assert status.utilization_percent == Decimal("86.00")
            assert status.remaining == Decimal("70.00")
            assert status.limit == Decimal("500.00")
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_weekly_budget_utilization():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Eve", "eve@example.com")
            await _create_budget_direct(
                session, user.id, "Food", weekly_limit=Decimal("2000.00")
            )

        from app.engines.spendsense import calculate_budget_utilization

        async with AsyncSessionLocal() as session:
            status = await calculate_budget_utilization(
                session, user.id, "Food", Decimal("1500.00"), period="weekly"
            )
            assert status.status == "WITHIN_LIMIT"
            assert status.utilization_percent == Decimal("75.00")
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_monthly_budget_utilization():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Frank", "frank@example.com")
            await _create_budget_direct(
                session, user.id, "Food", monthly_limit=Decimal("5000.00")
            )

        from app.engines.spendsense import calculate_budget_utilization

        async with AsyncSessionLocal() as session:
            status = await calculate_budget_utilization(
                session, user.id, "Food", Decimal("5001.00"), period="monthly"
            )
            assert status.status == "EXCEEDED"
            assert status.utilization_percent == Decimal("100.02")
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_remaining_budget_calculation():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Grace", "grace@example.com")
            await _create_budget_direct(
                session, user.id, "Food", daily_limit=Decimal("500.00")
            )

        from app.engines.spendsense import calculate_budget_utilization

        async with AsyncSessionLocal() as session:
            status = await calculate_budget_utilization(
                session, user.id, "Food", Decimal("430.00"), period="daily"
            )
            assert status.remaining == Decimal("70.00")
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_budget_exceeded_detection():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Heidi", "heidi@example.com")
            await _create_budget_direct(
                session, user.id, "Food", daily_limit=Decimal("100.00")
            )

        from app.engines.spendsense import calculate_budget_utilization

        async with AsyncSessionLocal() as session:
            status = await calculate_budget_utilization(
                session, user.id, "Food", Decimal("150.00"), period="daily"
            )
            assert status.status == "EXCEEDED"
            assert status.remaining == Decimal("-50.00")
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_missing_budget_handling():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Ivan", "ivan@example.com")

        from app.engines.spendsense import calculate_budget_utilization

        async with AsyncSessionLocal() as session:
            status = await calculate_budget_utilization(
                session, user.id, "Food", Decimal("100.00"), period="daily"
            )
            assert status.status == "NO_BUDGET_SET"
            assert status.limit is None
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_empty_transaction_history():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Judy", "judy@example.com")

        from app.engines.spendsense import calculate_total_expenses

        async with AsyncSessionLocal() as session:
            total = await calculate_total_expenses(
                session, user.id, date(2026, 1, 1), date(2026, 1, 31)
            )
            assert total == Decimal("0.00")
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_high_spending_detection():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Karl", "karl@example.com")
            now = datetime(2026, 1, 10, tzinfo=timezone.utc)
            # Shopping is much higher than other categories -> high spending insight.
            await _create_transaction_direct(
                session, user.id, Decimal("1000.00"), "Shopping", None, None, "EXPENSE", now
            )
            await _create_transaction_direct(
                session, user.id, Decimal("100.00"), "Food", None, None, "EXPENSE", now
            )
            await _create_transaction_direct(
                session, user.id, Decimal("100.00"), "Transport", None, None, "EXPENSE", now
            )

        from app.engines.spendsense import generate_insights

        async with AsyncSessionLocal() as session:
            insights = await generate_insights(
                session, user.id, date(2026, 1, 10), date(2026, 1, 10),
                {"Shopping": Decimal("1000.00"), "Food": Decimal("100.00"), "Transport": Decimal("100.00")},
                Decimal("1200.00"), 3,
            )
            titles = [i.title for i in insights]
            assert "High discretionary spending" in titles
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_previous_period_comparison():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Larry", "larry@example.com")
            # Current period: Jan 10-11, Previous period: Jan 8-9
            current_day = datetime(2026, 1, 10, tzinfo=timezone.utc)
            prev_day = datetime(2026, 1, 8, tzinfo=timezone.utc)
            await _create_transaction_direct(
                session, user.id, Decimal("200.00"), "Food", None, None, "EXPENSE", current_day
            )
            await _create_transaction_direct(
                session, user.id, Decimal("100.00"), "Food", None, None, "EXPENSE", prev_day
            )

        from app.engines.spendsense import compare_with_previous_period

        async with AsyncSessionLocal() as session:
            result = await compare_with_previous_period(
                session, user.id, date(2026, 1, 10), date(2026, 1, 11)
            )
            assert result["current_total"] == Decimal("200.00")
            assert result["previous_total"] == Decimal("100.00")
            assert result["increased"] is True
            assert result["change_percent"] == Decimal("100.00")
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_cross_user_access_prevention():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            owner = await _create_user(session, "Owner", "owner@example.com")
            other = await _create_user(session, "Other", "other@example.com")

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url=BASE_URL) as client:
            # Other user cannot view owner's insights.
            response = await client.get(
                f"/api/v1/spendsense/insights/{owner.id}",
                headers={"X-User-Id": str(other.id)},
            )
            assert response.status_code == 403, response.text

            # Other user cannot view owner's budget status.
            response = await client.get(
                f"/api/v1/spendsense/budget-status/{owner.id}",
                headers={"X-User-Id": str(other.id)},
            )
            assert response.status_code == 403, response.text

            # Other user cannot view owner's category analysis.
            response = await client.get(
                f"/api/v1/spendsense/category-analysis/{owner.id}",
                headers={"X-User-Id": str(other.id)},
            )
            assert response.status_code == 403, response.text
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_invalid_date_range():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Mallory", "mallory@example.com")

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url=BASE_URL) as client:
            response = await client.post(
                "/api/v1/spendsense/analyze",
                json={
                    "user_id": user.id,
                    "start_date": "2026-01-31",
                    "end_date": "2026-01-01",
                },
                headers={"X-User-Id": str(user.id)},
            )
            assert response.status_code == 422, response.text
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_decimal_precision():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Nancy", "nancy@example.com")
            now = datetime(2026, 1, 10, tzinfo=timezone.utc)
            await _create_transaction_direct(
                session, user.id, Decimal("10.105"), "Food", None, None, "EXPENSE", now
            )
            await _create_transaction_direct(
                session, user.id, Decimal("20.205"), "Food", None, None, "EXPENSE", now
            )

        from app.engines.spendsense import calculate_total_expenses

        async with AsyncSessionLocal() as session:
            total = await calculate_total_expenses(
                session, user.id, date(2026, 1, 10), date(2026, 1, 10)
            )
            assert total == Decimal("30.31")
            assert isinstance(total, Decimal)
    finally:
        await _teardown_db()
