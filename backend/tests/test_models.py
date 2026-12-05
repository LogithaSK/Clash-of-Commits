"""Database model tests using a separate test database."""

from datetime import datetime, timezone

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import AsyncSessionLocal, engine
from app.database.base import Base
from app.models.budget import Budget
from app.models.quest import Quest
from app.models.spend_boss import SpendBoss
from app.models.token_ledger import TokenLedger
from app.models.transaction import Transaction
from app.models.user import User, FinancialMode


async def _setup_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def _teardown_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


import pytest  # noqa: E402


@pytest.mark.asyncio
async def test_all_tables_created():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(User))
            assert result is not None
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_user_insertion_and_retrieval():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            user = User(
                name="Alice",
                email="alice@example.com",
                flex_tokens=10,
                xp=100,
                current_mode=FinancialMode.SAVER.value,
            )
            session.add(user)
            await session.commit()
            await session.refresh(user)

            assert user.id is not None
            assert user.name == "Alice"
            assert user.email == "alice@example.com"
            assert user.flex_tokens == 10
            assert user.xp == 100
            assert user.current_mode == "SAVER"
            assert user.created_at is not None
            assert user.updated_at is not None

            result = await session.execute(select(User).where(User.id == user.id))
            found = result.scalars().first()
            assert found is not None
            assert found.email == "alice@example.com"
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_transaction_to_user_relationship():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            user = User(name="Bob", email="bob@example.com")
            session.add(user)
            await session.flush()

            txn = Transaction(
                user_id=user.id,
                amount=Decimal("49.99"),
                category="Food",
                merchant="Cafe",
                description="Lunch",
                transaction_type="EXPENSE",
            )
            session.add(txn)
            await session.commit()

            result = await session.execute(
                select(Transaction).where(Transaction.user_id == user.id)
            )
            found = result.scalars().first()
            assert found is not None
            assert found.amount == Decimal("49.99")

            await session.refresh(user, attribute_names=["transactions"])
            assert len(user.transactions) == 1
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_budget_to_user_relationship():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            user = User(name="Carol", email="carol@example.com")
            session.add(user)
            await session.flush()

            budget = Budget(
                user_id=user.id,
                category="Food",
                daily_limit=Decimal("20.00"),
                weekly_limit=Decimal("100.00"),
                monthly_limit=Decimal("400.00"),
            )
            session.add(budget)
            await session.commit()

            result = await session.execute(
                select(Budget).where(Budget.user_id == user.id)
            )
            found = result.scalars().first()
            assert found is not None
            assert found.monthly_limit == Decimal("400.00")
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_quest_to_boss_relationship():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            user = User(name="Dave", email="dave@example.com")
            session.add(user)
            await session.flush()

            boss = SpendBoss(
                user_id=user.id,
                name="Impulse Buy",
                category="Entertainment",
                max_hp=100,
                current_hp=100,
                status="ACTIVE",
            )
            session.add(boss)
            await session.flush()

            quest = Quest(
                user_id=user.id,
                boss_id=boss.id,
                title="Resist the sale",
                description="Don't buy the sneakers",
                category="Entertainment",
                token_reward=50,
                xp_reward=100,
                status="ACTIVE",
                start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
                end_date=datetime(2026, 1, 31, tzinfo=timezone.utc),
            )
            session.add(quest)
            await session.commit()

            result = await session.execute(select(Quest).where(Quest.user_id == user.id))
            found = result.scalars().first()
            assert found is not None
            assert found.boss_id == boss.id
            assert found.token_reward == 50
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_token_ledger_insertion():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            user = User(name="Eve", email="eve@example.com")
            session.add(user)
            await session.flush()

            entry = TokenLedger(
                user_id=user.id,
                amount=100,
                transaction_type="EARN",
                reason="Completed quest",
                reference_type="quest",
                reference_id=1,
            )
            session.add(entry)
            await session.commit()

            result = await session.execute(
                select(TokenLedger).where(TokenLedger.user_id == user.id)
            )
            found = result.scalars().first()
            assert found is not None
            assert found.amount == 100
            assert found.transaction_type == "EARN"
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_foreign_key_constraint():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            txn = Transaction(
                user_id=999999,
                amount=Decimal("10.00"),
                category="Food",
                transaction_type="EXPENSE",
            )
            session.add(txn)
            with pytest.raises(IntegrityError):
                await session.commit()
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_unique_email_constraint():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            session.add(User(name="Frank", email="frank@example.com"))
            await session.commit()
            session.add(User(name="Frank2", email="frank@example.com"))
            with pytest.raises(IntegrityError):
                await session.commit()
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_decimal_monetary_precision():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            user = User(name="Grace", email="grace@example.com")
            session.add(user)
            await session.flush()

            txn = Transaction(
                user_id=user.id,
                amount=Decimal("123.45"),
                category="Books",
                transaction_type="EXPENSE",
            )
            session.add(txn)
            await session.commit()

            result = await session.execute(
                select(Transaction).where(Transaction.user_id == user.id)
            )
            found = result.scalars().first()
            assert found.amount == Decimal("123.45")
            assert isinstance(found.amount, Decimal)
    finally:
        await _teardown_db()
