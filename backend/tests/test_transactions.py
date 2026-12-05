"""Transaction API tests using the separate test database."""

import asyncio
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient

from app.database.connection import AsyncSessionLocal, engine
from app.database.base import Base
from app.main import app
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
    # Override server-default timestamp for deterministic date filtering.
    txn.created_at = created_at
    session.add(txn)
    await session.flush()
    await session.refresh(txn)
    await session.commit()
    return txn


async def _clean_all(session):
    await session.execute(Transaction.__table__.delete())
    await session.execute(User.__table__.delete())
    await session.commit()


BASE_URL = "http://testserver"


@pytest.mark.asyncio
async def test_successful_transaction_creation():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Alice", "alice@example.com")

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url=BASE_URL) as client:
            response = await client.post(
                "/api/v1/transactions/",
                json={
                    "user_id": user.id,
                    "amount": "49.99",
                    "category": "Food",
                    "merchant": "Cafe",
                    "description": "Lunch",
                    "transaction_type": "EXPENSE",
                },
                headers={"X-User-Id": str(user.id)},
            )

        assert response.status_code == 201, response.text
        data = response.json()
        assert data["user_id"] == user.id
        assert data["amount"] == "49.99"
        assert data["category"] == "Food"
        assert data["merchant"] == "Cafe"
        assert data["transaction_type"] == "EXPENSE"
        assert data["id"] is not None
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_instant_rejection_of_invalid_amount():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Bob", "bob@example.com")

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url=BASE_URL) as client:
            # Zero amount -> rejected (amount must be > 0).
            response = await client.post(
                "/api/v1/transactions/",
                json={
                    "user_id": user.id,
                    "amount": "0",
                    "category": "Food",
                    "transaction_type": "EXPENSE",
                },
                headers={"X-User-Id": str(user.id)},
            )
            assert response.status_code == 422, response.text

            # Negative amount -> rejected.
            response = await client.post(
                "/api/v1/transactions/",
                json={
                    "user_id": user.id,
                    "amount": "-10.00",
                    "category": "Food",
                    "transaction_type": "EXPENSE",
                },
                headers={"X-User-Id": str(user.id)},
            )
            assert response.status_code == 422, response.text
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_missing_user_rejection():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url=BASE_URL) as client:
            response = await client.post(
                "/api/v1/transactions/",
                json={
                    "user_id": 999999,
                    "amount": "10.00",
                    "category": "Food",
                    "transaction_type": "EXPENSE",
                },
                headers={"X-User-Id": "999999"},
            )
            assert response.status_code == 404, response.text
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_transaction_retrieval():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Carol", "carol@example.com")
            txn = await _create_transaction_direct(
                session, user.id, Decimal("25.50"), "Transport", "Bus", "Fare",
                "EXPENSE", datetime(2026, 1, 5, 10, 0, tzinfo=timezone.utc),
            )

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url=BASE_URL) as client:
            response = await client.get(
                f"/api/v1/transactions/{txn.id}",
                headers={"X-User-Id": str(user.id)},
            )

        assert response.status_code == 200, response.text
        data = response.json()
        assert data["id"] == txn.id
        assert data["amount"] == "25.50"
        assert data["category"] == "Transport"
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_user_transaction_isolation():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            owner = await _create_user(session, "Owner", "owner@example.com")
            other = await _create_user(session, "Other", "other@example.com")
            txn = await _create_transaction_direct(
                session, owner.id, Decimal("10.00"), "Food", None, None,
                "EXPENSE", datetime(2026, 1, 1, tzinfo=timezone.utc),
            )

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url=BASE_URL) as client:
            # Other user cannot read owner's transaction.
            response = await client.get(
                f"/api/v1/transactions/{txn.id}",
                headers={"X-User-Id": str(other.id)},
            )
            assert response.status_code == 403, response.text

            # Other user cannot update owner's transaction.
            response = await client.put(
                f"/api/v1/transactions/{txn.id}",
                json={"amount": "99.00"},
                headers={"X-User-Id": str(other.id)},
            )
            assert response.status_code == 403, response.text

            # Other user cannot delete owner's transaction.
            response = await client.delete(
                f"/api/v1/transactions/{txn.id}",
                headers={"X-User-Id": str(other.id)},
            )
            assert response.status_code == 403, response.text
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_transaction_update():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Dave", "dave@example.com")
            txn = await _create_transaction_direct(
                session, user.id, Decimal("10.00"), "Food", None, None,
                "EXPENSE", datetime(2026, 1, 1, tzinfo=timezone.utc),
            )

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url=BASE_URL) as client:
            response = await client.put(
                f"/api/v1/transactions/{txn.id}",
                json={"amount": "75.00", "category": "Groceries"},
                headers={"X-User-Id": str(user.id)},
            )

        assert response.status_code == 200, response.text
        data = response.json()
        assert data["amount"] == "75.00"
        assert data["category"] == "Groceries"
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_transaction_deletion():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Eve", "eve@example.com")
            txn = await _create_transaction_direct(
                session, user.id, Decimal("5.00"), "Food", None, None,
                "EXPENSE", datetime(2026, 1, 1, tzinfo=timezone.utc),
            )

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url=BASE_URL) as client:
            response = await client.delete(
                f"/api/v1/transactions/{txn.id}",
                headers={"X-User-Id": str(user.id)},
            )
            assert response.status_code == 204, response.text

            # Confirm it is gone.
            response = await client.get(
                f"/api/v1/transactions/{txn.id}",
                headers={"X-User-Id": str(user.id)},
            )
            assert response.status_code == 404, response.text
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_category_filtering():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "FilterUser", "filter@example.com")
            now = datetime(2026, 1, 10, tzinfo=timezone.utc)
            await _create_transaction_direct(
                session, user.id, Decimal("10.00"), "Food", None, None, "EXPENSE", now
            )
            await _create_transaction_direct(
                session, user.id, Decimal("20.00"), "Food", None, None, "EXPENSE", now
            )
            await _create_transaction_direct(
                session, user.id, Decimal("30.00"), "Transport", None, None, "EXPENSE", now
            )
            await session.commit()

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url=BASE_URL) as client:
            response = await client.get(
                "/api/v1/transactions/",
                params={"category": "Food"},
                headers={"X-User-Id": str(user.id)},
            )
            assert response.status_code == 200, response.text
            data = response.json()
            assert data["total"] == 2
            assert all(t["category"] == "Food" for t in data["transactions"])
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_date_filtering():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "DateUser", "date@example.com")
            jan = datetime(2026, 1, 15, tzinfo=timezone.utc)
            feb = datetime(2026, 2, 15, tzinfo=timezone.utc)
            await _create_transaction_direct(
                session, user.id, Decimal("10.00"), "Food", None, None, "EXPENSE", jan
            )
            await _create_transaction_direct(
                session, user.id, Decimal("20.00"), "Food", None, None, "EXPENSE", feb
            )
            await session.commit()

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url=BASE_URL) as client:
            response = await client.get(
                "/api/v1/transactions/",
                params={
                    "start_date": "2026-01-01T00:00:00Z",
                    "end_date": "2026-01-31T23:59:59Z",
                },
                headers={"X-User-Id": str(user.id)},
            )
            assert response.status_code == 200, response.text
            data = response.json()
            assert data["total"] == 1
            assert data["transactions"][0]["amount"] == "10.00"
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_pagination():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "PageUser", "page@example.com")
            now = datetime(2026, 1, 1, tzinfo=timezone.utc)
            for i in range(5):
                await _create_transaction_direct(
                    session, user.id, Decimal("1.00"), "Food", None, None, "EXPENSE", now
                )
            await session.commit()

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url=BASE_URL) as client:
            response = await client.get(
                "/api/v1/transactions/",
                params={"page": 1, "page_size": 2},
                headers={"X-User-Id": str(user.id)},
            )
            assert response.status_code == 200, response.text
            data = response.json()
            assert data["total"] == 5
            assert data["page"] == 1
            assert data["page_size"] == 2
            assert len(data["transactions"]) == 2
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_income_and_expense_summary():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "SummaryUser", "summary@example.com")
            now = datetime(2026, 1, 1, tzinfo=timezone.utc)
            await _create_transaction_direct(
                session, user.id, Decimal("1000.00"), "Salary", None, None, "INCOME", now
            )
            await _create_transaction_direct(
                session, user.id, Decimal("500.00"), "Salary", None, None, "INCOME", now
            )
            await _create_transaction_direct(
                session, user.id, Decimal("200.00"), "Food", None, None, "EXPENSE", now
            )
            await _create_transaction_direct(
                session, user.id, Decimal("100.00"), "Transport", None, None, "EXPENSE", now
            )
            await session.commit()

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url=BASE_URL) as client:
            response = await client.get(
                f"/api/v1/transactions/summary/{user.id}",
                headers={"X-User-Id": str(user.id)},
            )
            assert response.status_code == 200, response.text
            data = response.json()
            assert data["user_id"] == user.id
            assert data["total_income"] == "1500.00"
            assert data["total_expenses"] == "300.00"
            assert data["net_balance"] == "1200.00"
            assert data["transaction_count"] == 4
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_category_wise_expense_calculations():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "CatUser", "cat@example.com")
            now = datetime(2026, 1, 1, tzinfo=timezone.utc)
            await _create_transaction_direct(
                session, user.id, Decimal("2500.00"), "Food", None, None, "EXPENSE", now
            )
            await _create_transaction_direct(
                session, user.id, Decimal("1000.00"), "Transport", None, None, "EXPENSE", now
            )
            await _create_transaction_direct(
                session, user.id, Decimal("5000.00"), "Shopping", None, None, "EXPENSE", now
            )
            # An income transaction must not appear in expense breakdown.
            await _create_transaction_direct(
                session, user.id, Decimal("9999.00"), "Salary", None, None, "INCOME", now
            )
            await session.commit()

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url=BASE_URL) as client:
            response = await client.get(
                f"/api/v1/transactions/summary/{user.id}",
                headers={"X-User-Id": str(user.id)},
            )
            assert response.status_code == 200, response.text
            data = response.json()
            breakdown = data["category_breakdown"]
            assert breakdown["Food"] == "2500.00"
            assert breakdown["Transport"] == "1000.00"
            assert breakdown["Shopping"] == "5000.00"
            assert "Salary" not in breakdown
            assert data["total_expenses"] == "8500.00"
    finally:
        await _teardown_db()
