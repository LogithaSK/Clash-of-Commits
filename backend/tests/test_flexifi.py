"""FlexiFi adaptive financial mode tests using the separate test database."""

from datetime import datetime, timezone
from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.database.base import Base
from app.database.connection import AsyncSessionLocal, engine
from app.engines.flexifi import (
    ALERT_LEVEL_HIGH,
    ALERT_LEVEL_NORMAL,
    calculate_alert_level,
    calculate_boss_damage_multiplier,
    calculate_quest_difficulty,
    generate_mode_recommendations,
    get_available_modes,
    get_game_engine_contract,
    get_mode_configuration,
    interpret_budget_utilization,
    validate_mode,
)
from app.main import app
from app.models.budget import Budget
from app.models.quest import Quest
from app.models.spend_boss import SpendBoss
from app.models.token_ledger import TokenLedger
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.flexifi import FlexiFiMode
from app.services.flexifi_service import (
    change_user_mode,
    interpret_user_budget_utilization,
)

BASE_URL = "http://testserver"


async def _setup_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def _teardown_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


async def _clean_all(session):
    await session.execute(TokenLedger.__table__.delete())
    await session.execute(Quest.__table__.delete())
    await session.execute(SpendBoss.__table__.delete())
    await session.execute(Transaction.__table__.delete())
    await session.execute(Budget.__table__.delete())
    await session.execute(User.__table__.delete())
    await session.commit()


async def _create_user(
    session,
    name,
    email,
    flex_tokens=0,
    xp=0,
    current_mode="BALANCED",
):
    user = User(
        name=name,
        email=email,
        flex_tokens=flex_tokens,
        xp=xp,
        current_mode=current_mode,
    )
    session.add(user)
    await session.flush()
    await session.refresh(user)
    await session.commit()
    return user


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


async def _create_transaction_direct(
    session, user_id, amount, category, created_at=None
):
    txn = Transaction(
        user_id=user_id,
        amount=amount,
        category=category,
        merchant=None,
        description=None,
        transaction_type="EXPENSE",
    )
    txn.created_at = created_at or datetime(2026, 1, 10, tzinfo=timezone.utc)
    session.add(txn)
    await session.flush()
    await session.refresh(txn)
    await session.commit()
    return txn


def _client():
    return AsyncClient(transport=ASGITransport(app=app), base_url=BASE_URL)


async def _fetch_modes_payload():
    async with _client() as client:
        response = await client.get("/api/v1/flexifi/modes")
    assert response.status_code == 200, response.text
    return {item["mode"]: item for item in response.json()}


def _as_decimal(value) -> Decimal:
    return Decimal(str(value))


# ---------------------------------------------------------------------------
# 1. All four modes are available
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_all_four_modes_are_available():
    expected = {
        FlexiFiMode.LOCK,
        FlexiFiMode.BALANCED,
        FlexiFiMode.FLEX,
        FlexiFiMode.HARDCORE_FLEX,
    }
    assert set(get_available_modes()) == expected
    assert len(get_available_modes()) == 4

    payload = await _fetch_modes_payload()
    assert set(payload.keys()) == {mode.value for mode in expected}


# ---------------------------------------------------------------------------
# 2-5. Mode configurations
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_lock_configuration():
    config = get_mode_configuration(FlexiFiMode.LOCK)
    assert config.alert_threshold == Decimal("70")
    assert config.quest_difficulty_multiplier == Decimal("2.0")
    assert config.boss_damage_multiplier == Decimal("2.0")

    payload = (await _fetch_modes_payload())["LOCK"]
    assert _as_decimal(payload["alert_threshold"]) == Decimal("70")
    assert _as_decimal(payload["quest_difficulty_multiplier"]) == Decimal("2.0")
    assert _as_decimal(payload["boss_damage_multiplier"]) == Decimal("2.0")


@pytest.mark.asyncio
async def test_balanced_configuration():
    config = get_mode_configuration(FlexiFiMode.BALANCED)
    assert config.alert_threshold == Decimal("80")
    assert config.quest_difficulty_multiplier == Decimal("1.0")
    assert config.boss_damage_multiplier == Decimal("1.0")

    payload = (await _fetch_modes_payload())["BALANCED"]
    assert _as_decimal(payload["alert_threshold"]) == Decimal("80")
    assert _as_decimal(payload["quest_difficulty_multiplier"]) == Decimal("1.0")
    assert _as_decimal(payload["boss_damage_multiplier"]) == Decimal("1.0")


@pytest.mark.asyncio
async def test_flex_configuration():
    config = get_mode_configuration(FlexiFiMode.FLEX)
    assert config.alert_threshold == Decimal("90")
    assert config.quest_difficulty_multiplier == Decimal("0.75")
    assert config.boss_damage_multiplier == Decimal("0.75")

    payload = (await _fetch_modes_payload())["FLEX"]
    assert _as_decimal(payload["alert_threshold"]) == Decimal("90")
    assert _as_decimal(payload["quest_difficulty_multiplier"]) == Decimal("0.75")
    assert _as_decimal(payload["boss_damage_multiplier"]) == Decimal("0.75")


@pytest.mark.asyncio
async def test_hardcore_flex_configuration():
    config = get_mode_configuration(FlexiFiMode.HARDCORE_FLEX)
    assert config.alert_threshold == Decimal("100")
    assert config.quest_difficulty_multiplier == Decimal("0.5")
    assert config.boss_damage_multiplier == Decimal("0.0")

    payload = (await _fetch_modes_payload())["HARDCORE_FLEX"]
    assert _as_decimal(payload["alert_threshold"]) == Decimal("100")
    assert _as_decimal(payload["quest_difficulty_multiplier"]) == Decimal("0.5")
    assert _as_decimal(payload["boss_damage_multiplier"]) == Decimal("0.0")


# ---------------------------------------------------------------------------
# 6. Invalid mode rejection
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_invalid_mode_rejection():
    with pytest.raises(ValueError):
        validate_mode("INVALID")
    with pytest.raises(ValueError):
        validate_mode("lock")  # mode values are strict/case-sensitive
    with pytest.raises(ValueError):
        validate_mode(None)

    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Invalid", "invalid@example.com")

        async with _client() as client:
            response = await client.put(
                "/api/v1/flexifi/change-mode",
                json={"user_id": user.id, "mode": "INVALID"},
                headers={"X-User-Id": str(user.id)},
            )
            assert response.status_code == 422, response.text
    finally:
        await _teardown_db()


# ---------------------------------------------------------------------------
# 7. User current mode retrieval
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_user_current_mode_retrieval():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Current", "current@example.com")

        async with _client() as client:
            response = await client.get(
                f"/api/v1/flexifi/current/{user.id}",
                headers={"X-User-Id": str(user.id)},
            )
            assert response.status_code == 200, response.text
            data = response.json()

        assert data["user_id"] == user.id
        assert data["mode"] == "BALANCED"
        assert _as_decimal(data["alert_threshold"]) == Decimal("80")
        assert _as_decimal(data["quest_difficulty_multiplier"]) == Decimal("1.0")
        assert _as_decimal(data["boss_damage_multiplier"]) == Decimal("1.0")
        assert data["mode_description"]
    finally:
        await _teardown_db()


# ---------------------------------------------------------------------------
# 8. Successful mode change
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_successful_mode_change():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Change", "change@example.com")

        async with _client() as client:
            response = await client.put(
                "/api/v1/flexifi/change-mode",
                json={"user_id": user.id, "mode": "LOCK"},
                headers={"X-User-Id": str(user.id)},
            )
            assert response.status_code == 200, response.text
            data = response.json()

        assert data["mode"] == "LOCK"
        assert _as_decimal(data["alert_threshold"]) == Decimal("70")

        async with AsyncSessionLocal() as session:
            stored = (
                await session.execute(select(User).where(User.id == user.id))
            ).scalars().first()
            assert stored is not None
            assert stored.current_mode == "LOCK"
    finally:
        await _teardown_db()


# ---------------------------------------------------------------------------
# 9. Nonexistent user handling
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_nonexistent_user_handling():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)

        missing_id = 999999
        async with _client() as client:
            response = await client.get(
                f"/api/v1/flexifi/current/{missing_id}",
                headers={"X-User-Id": str(missing_id)},
            )
            assert response.status_code == 404, response.text

            response = await client.put(
                "/api/v1/flexifi/change-mode",
                json={"user_id": missing_id, "mode": "LOCK"},
                headers={"X-User-Id": str(missing_id)},
            )
            assert response.status_code == 404, response.text
    finally:
        await _teardown_db()


# ---------------------------------------------------------------------------
# 10. Cross-user access prevention
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_cross_user_access_prevention():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            owner = await _create_user(session, "Owner", "flex-owner@example.com")
            other = await _create_user(session, "Other", "flex-other@example.com")

        async with _client() as client:
            response = await client.get(
                f"/api/v1/flexifi/current/{owner.id}",
                headers={"X-User-Id": str(other.id)},
            )
            assert response.status_code == 403, response.text

            response = await client.put(
                "/api/v1/flexifi/change-mode",
                json={"user_id": owner.id, "mode": "LOCK"},
                headers={"X-User-Id": str(other.id)},
            )
            assert response.status_code == 403, response.text

            # Missing identity is rejected too.
            response = await client.get(f"/api/v1/flexifi/current/{owner.id}")
            assert response.status_code == 401, response.text

        async with AsyncSessionLocal() as session:
            stored = (
                await session.execute(select(User).where(User.id == owner.id))
            ).scalars().first()
            assert stored is not None
            assert stored.current_mode == "BALANCED"
    finally:
        await _teardown_db()


# ---------------------------------------------------------------------------
# 11. Database persistence
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_database_persistence():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Persist", "persist@example.com")
            await change_user_mode(session, user.id, FlexiFiMode.FLEX)

        # Read back with a completely fresh session.
        async with AsyncSessionLocal() as session:
            stored = (
                await session.execute(select(User).where(User.id == user.id))
            ).scalars().first()
            assert stored is not None
            assert stored.current_mode == "FLEX"
    finally:
        await _teardown_db()


# ---------------------------------------------------------------------------
# 12. SpendSense alert integration
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_spendsense_alert_integration():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Alert", "alert@example.com")
            await _create_budget_direct(
                session, user.id, "Food", daily_limit=Decimal("500.00")
            )
            await _create_transaction_direct(
                session, user.id, Decimal("425.00"), "Food"
            )

        # SpendSense calculates the utilization; FlexiFi only interprets it.
        from app.engines.spendsense import calculate_budget_utilization

        async with AsyncSessionLocal() as session:
            status = await calculate_budget_utilization(
                session, user.id, "Food", Decimal("425.00"), period="daily"
            )
            assert status.utilization_percent == Decimal("85.00")

            assert (
                calculate_alert_level(status.utilization_percent, FlexiFiMode.LOCK)
                == ALERT_LEVEL_HIGH
            )
            assert (
                calculate_alert_level(status.utilization_percent, FlexiFiMode.BALANCED)
                == ALERT_LEVEL_HIGH
            )
            assert (
                calculate_alert_level(status.utilization_percent, FlexiFiMode.FLEX)
                == ALERT_LEVEL_NORMAL
            )
            assert (
                calculate_alert_level(
                    status.utilization_percent, FlexiFiMode.HARDCORE_FLEX
                )
                == ALERT_LEVEL_NORMAL
            )

            interpretation = interpret_budget_utilization(
                FlexiFiMode.LOCK, status.utilization_percent
            )
            assert interpretation["alert_level"] == ALERT_LEVEL_HIGH
            assert interpretation["utilization_percent"] == Decimal("85.00")

            # Service reads the persisted mode from the User model.
            await change_user_mode(session, user.id, FlexiFiMode.FLEX)
            alert = await interpret_user_budget_utilization(
                session, user.id, status.utilization_percent
            )
            assert alert.mode == FlexiFiMode.FLEX
            assert alert.alert_level == ALERT_LEVEL_NORMAL
            assert alert.is_essential_expense is False
    finally:
        await _teardown_db()


# ---------------------------------------------------------------------------
# 13. Quest difficulty multiplier
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_quest_difficulty_multiplier():
    assert calculate_quest_difficulty(FlexiFiMode.LOCK) == Decimal("2.00")
    assert calculate_quest_difficulty(FlexiFiMode.BALANCED) == Decimal("1.00")
    assert calculate_quest_difficulty(FlexiFiMode.FLEX) == Decimal("0.75")
    assert calculate_quest_difficulty(FlexiFiMode.HARDCORE_FLEX) == Decimal("0.50")

    # Applied to a base difficulty.
    assert calculate_quest_difficulty(FlexiFiMode.LOCK, 100) == Decimal("200.00")
    assert calculate_quest_difficulty(FlexiFiMode.FLEX, 100) == Decimal("75.00")

    contract = get_game_engine_contract(FlexiFiMode.LOCK)
    assert contract["quest_difficulty_multiplier"] == Decimal("2.0")
    assert contract["alert_threshold"] == Decimal("70")
    assert contract["mode_description"]


# ---------------------------------------------------------------------------
# 14. Boss damage multiplier
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_boss_damage_multiplier():
    assert calculate_boss_damage_multiplier(FlexiFiMode.LOCK) == Decimal("2.0")
    assert calculate_boss_damage_multiplier(FlexiFiMode.BALANCED) == Decimal("1.0")
    assert calculate_boss_damage_multiplier(FlexiFiMode.FLEX) == Decimal("0.75")
    assert calculate_boss_damage_multiplier(
        FlexiFiMode.HARDCORE_FLEX
    ) == Decimal("0.0")

    contract = get_game_engine_contract(FlexiFiMode.HARDCORE_FLEX)
    assert contract["boss_damage_multiplier"] == Decimal("0.0")


# ---------------------------------------------------------------------------
# 15. Mode change preserves tokens and XP
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_mode_change_preserves_tokens_and_xp():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(
                session,
                "Tokens",
                "tokens@example.com",
                flex_tokens=42,
                xp=1234,
            )

        async with _client() as client:
            response = await client.put(
                "/api/v1/flexifi/change-mode",
                json={"user_id": user.id, "mode": "HARDCORE_FLEX"},
                headers={"X-User-Id": str(user.id)},
            )
            assert response.status_code == 200, response.text

        async with AsyncSessionLocal() as session:
            stored = (
                await session.execute(select(User).where(User.id == user.id))
            ).scalars().first()
            assert stored is not None
            assert stored.current_mode == "HARDCORE_FLEX"
            assert stored.flex_tokens == 42
            assert stored.xp == 1234
    finally:
        await _teardown_db()


# ---------------------------------------------------------------------------
# 16. Mode change preserves budgets and transactions
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_mode_change_preserves_budgets_and_transactions():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "History", "history@example.com")
            await _create_budget_direct(
                session, user.id, "Food", daily_limit=Decimal("500.00")
            )
            await _create_transaction_direct(
                session, user.id, Decimal("425.00"), "Food"
            )

        async with _client() as client:
            response = await client.put(
                "/api/v1/flexifi/change-mode",
                json={"user_id": user.id, "mode": "LOCK"},
                headers={"X-User-Id": str(user.id)},
            )
            assert response.status_code == 200, response.text

        async with AsyncSessionLocal() as session:
            budgets = (
                await session.execute(select(Budget).where(Budget.user_id == user.id))
            ).scalars().all()
            transactions = (
                await session.execute(
                    select(Transaction).where(Transaction.user_id == user.id)
                )
            ).scalars().all()

            assert len(budgets) == 1
            assert budgets[0].daily_limit == Decimal("500.00")
            assert len(transactions) == 1
            assert transactions[0].amount == Decimal("425.00")

            stored = (
                await session.execute(select(User).where(User.id == user.id))
            ).scalars().first()
            assert stored is not None
            assert stored.current_mode == "LOCK"
    finally:
        await _teardown_db()


# ---------------------------------------------------------------------------
# Responsible design: essential expenses are protected
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_essential_expenses_are_not_punitive():
    interpretation = interpret_budget_utilization(
        FlexiFiMode.LOCK,
        Decimal("85"),
        is_essential_expense=True,
    )
    assert interpretation["is_essential_expense"] is True
    assert "essential" in interpretation["message"].lower()
    assert "protected" in interpretation["message"].lower()

    recommendations = generate_mode_recommendations(
        FlexiFiMode.LOCK,
        utilization_percent=Decimal("85"),
        is_essential_expense=True,
    )
    joined = " ".join(recommendations).lower()
    assert "essential" in joined
    assert "protected" in joined
    assert "stop" not in joined
    assert "penalize" not in joined.replace("not penalized", "")
