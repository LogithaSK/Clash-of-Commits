"""Spend Boss Engine tests using the separate test database.

Coverage includes pure engine rules, generation and persistence, quest linking,
idempotent damage, FlexiFi mode integration, API security, and financial-safety
guarantees.

Phase 7 is generation/retrieval/damage only: these tests assert that no tokens,
XP, ledger entries, transactions, budgets, or quest rewards are changed.
"""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.database.base import Base
from app.database.connection import AsyncSessionLocal, engine
from app.engines import spend_boss as boss_engine
from app.main import app
from app.models.boss_damage import BossDamageRecord
from app.models.budget import Budget
from app.models.quest import Quest, QuestStatus
from app.models.spend_boss import BossStatus, SpendBoss
from app.models.token_ledger import TokenLedger
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.flexifi import FlexiFiMode
from app.schemas.spend_boss import BossGenerateRequest
from app.services.flexifi_service import change_user_mode
from app.services.spend_boss_service import (
    apply_quest_damage,
    generate_bosses_for_user,
    get_boss_by_id,
    get_boss_detail,
    get_user_bosses,
)

BASE_URL = "http://testserver"
NOW = datetime(2026, 12, 5, 12, 0, tzinfo=timezone.utc)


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
    # Damage records reference both quests and bosses, so delete them first.
    await session.execute(BossDamageRecord.__table__.delete())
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
    current_mode="BALANCED",
    flex_tokens=0,
    xp=0,
):
    user = User(
        name=name,
        email=email,
        current_mode=current_mode,
        flex_tokens=flex_tokens,
        xp=xp,
    )
    session.add(user)
    await session.flush()
    await session.refresh(user)
    await session.commit()
    return user


async def _create_budget(
    session,
    user_id,
    category,
    daily_limit=None,
    weekly_limit=None,
    monthly_limit=None,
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


async def _create_txn(
    session,
    user_id,
    amount,
    category,
    created_at=None,
    txn_type="EXPENSE",
):
    transaction = Transaction(
        user_id=user_id,
        amount=Decimal(str(amount)),
        category=category,
        merchant=None,
        description=None,
        transaction_type=txn_type,
    )
    transaction.created_at = created_at or (NOW - timedelta(days=5))
    session.add(transaction)
    await session.flush()
    await session.refresh(transaction)
    await session.commit()
    return transaction


async def _create_boss(
    session,
    user_id,
    category="Shopping",
    max_hp=200,
    current_hp=None,
    status=BossStatus.ACTIVE.value,
    name=None,
):
    boss = SpendBoss(
        user_id=user_id,
        name=name or boss_engine.generate_boss_name(category),
        category=category,
        max_hp=max_hp,
        current_hp=max_hp if current_hp is None else current_hp,
        status=status,
    )
    session.add(boss)
    await session.flush()
    await session.refresh(boss)
    await session.commit()
    return boss


async def _create_quest(
    session,
    user_id,
    category="Shopping",
    status=QuestStatus.COMPLETED.value,
    token_reward=30,
    xp_reward=60,
    boss_id=None,
    completed_at=NOW,
    title=None,
):
    quest = Quest(
        user_id=user_id,
        boss_id=boss_id,
        title=title or f"{category}: Test quest",
        description="Deterministic test quest.",
        category=category,
        token_reward=token_reward,
        xp_reward=xp_reward,
        status=status,
        start_date=NOW - timedelta(days=1),
        end_date=NOW + timedelta(days=7),
        completed_at=completed_at if status == QuestStatus.COMPLETED.value else None,
    )
    session.add(quest)
    await session.flush()
    await session.refresh(quest)
    await session.commit()
    return quest


def _client():
    return AsyncClient(transport=ASGITransport(app=app), base_url=BASE_URL)


# ---------------------------------------------------------------------------
# Engine tests
# ---------------------------------------------------------------------------
def test_boss_hp_normal_spending():
    hp = boss_engine.calculate_boss_hp(
        category_total=Decimal("600"),
        budget_utilization_percent=Decimal("120"),
        transaction_count=3,
        insight_severity=None,
        is_essential_sensitive=False,
        analysis_days=30,
    )

    # 100 base + 90 (>=100%) + 10 (>=2 transactions) + 20 (>=20/day).
    assert hp == 220
    assert boss_engine.MIN_BOSS_HP <= hp <= boss_engine.MAX_BOSS_HP


def test_higher_overspending_produces_stronger_boss():
    weaker = boss_engine.calculate_boss_hp(
        category_total=Decimal("600"),
        budget_utilization_percent=Decimal("120"),
        transaction_count=3,
        insight_severity=None,
        is_essential_sensitive=False,
        analysis_days=30,
    )
    stronger = boss_engine.calculate_boss_hp(
        category_total=Decimal("1500"),
        budget_utilization_percent=Decimal("250"),
        transaction_count=3,
        insight_severity=None,
        is_essential_sensitive=False,
        analysis_days=30,
    )

    assert stronger > weaker
    assert boss_engine.MIN_BOSS_HP <= weaker <= boss_engine.MAX_BOSS_HP
    assert boss_engine.MIN_BOSS_HP <= stronger <= boss_engine.MAX_BOSS_HP


def test_boss_hp_bounds():
    assert boss_engine.clamp_boss_hp(-100) == boss_engine.MIN_BOSS_HP
    assert boss_engine.clamp_boss_hp(10_000) == boss_engine.MAX_BOSS_HP

    extreme = boss_engine.calculate_boss_hp(
        category_total=Decimal("999999"),
        budget_utilization_percent=Decimal("9999"),
        transaction_count=100,
        insight_severity="CRITICAL",
        is_essential_sensitive=False,
        analysis_days=1,
    )
    assert extreme == boss_engine.MAX_BOSS_HP


def test_essential_categories_are_protected():
    assert boss_engine.is_boss_eligible_category("Food") is False
    assert boss_engine.is_boss_eligible_category("Transport") is False
    # Unknown categories default to the conservative protected policy.
    assert boss_engine.is_boss_eligible_category("Groceries") is False

    assert boss_engine.is_boss_eligible_category("Shopping") is True
    assert boss_engine.is_boss_eligible_category("Entertainment") is True

    protected_hp = boss_engine.calculate_boss_hp(
        category_total=Decimal("9999"),
        budget_utilization_percent=Decimal("999"),
        transaction_count=100,
        insight_severity="CRITICAL",
        is_essential_sensitive=True,
        analysis_days=1,
    )
    assert protected_hp == boss_engine.ESSENTIAL_BOSS_HP


def test_damage_multipliers_and_hp_floor():
    assert boss_engine.calculate_boss_damage(30, FlexiFiMode.LOCK) == 60
    assert boss_engine.calculate_boss_damage(30, FlexiFiMode.BALANCED) == 30
    assert boss_engine.calculate_boss_damage(30, FlexiFiMode.FLEX) == 23
    assert boss_engine.calculate_boss_damage(30, FlexiFiMode.HARDCORE_FLEX) == 0

    # Damage is never negative, even with a negative or zero base.
    assert boss_engine.calculate_boss_damage(-10, FlexiFiMode.BALANCED) == 0
    assert boss_engine.calculate_boss_damage(0, FlexiFiMode.LOCK) == 0

    assert boss_engine.calculate_remaining_hp(100, 30) == 70
    assert boss_engine.calculate_remaining_hp(10, 30) == 0
    assert boss_engine.calculate_remaining_hp(100, -10) == 100

    assert boss_engine.determine_boss_status(0) == BossStatus.DEFEATED.value
    assert boss_engine.determine_boss_status(1) == BossStatus.ACTIVE.value


def test_boss_copy_is_supportive_and_separates_hp_from_money():
    description = boss_engine.generate_boss_description("Shopping", 200).lower()
    assert "game score" in description
    assert "not a real amount of money" in description
    assert "essential" in description
    for forbidden in ("unnecessary", "penalty", "punish", "failure", "must"):
        assert forbidden not in description

    essential_description = boss_engine.generate_boss_description(
        "Food", 50, is_essential_sensitive=True
    ).lower()
    assert "protected" in essential_description
    assert "never treated as a failure" in essential_description

    recommendations = boss_engine.get_boss_recommendations(
        "Shopping", Decimal("120")
    )
    assert recommendations
    assert any("essential" in item.lower() for item in recommendations)
    assert any("real budget" in item.lower() for item in recommendations)


# ---------------------------------------------------------------------------
# Generation and persistence tests
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_generate_boss_persists():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Normal", "boss-normal@example.com")
            await _create_budget(
                session, user.id, "Shopping", monthly_limit=Decimal("500.00")
            )
            await _create_txn(session, user.id, Decimal("600.00"), "Shopping")

        async with AsyncSessionLocal() as session:
            response = await generate_bosses_for_user(
                session, BossGenerateRequest(user_id=user.id), now=NOW
            )

        assert response.user_id == user.id
        assert response.mode == FlexiFiMode.BALANCED
        assert response.analyzed_categories == ["Shopping"]
        assert len(response.generated) == 1

        item = response.generated[0]
        assert item.trigger == boss_engine.TRIGGER_BUDGET_EXCEEDED
        assert item.boss.category == "Shopping"
        assert item.boss.status == BossStatus.ACTIVE.value
        assert item.boss.max_hp == 210
        assert item.boss.current_hp == 210
        assert item.boss.name == boss_engine.generate_boss_name("Shopping")

        async with AsyncSessionLocal() as session:
            stored = (
                await session.execute(
                    select(SpendBoss).where(SpendBoss.user_id == user.id)
                )
            ).scalars().all()
            assert len(stored) == 1
            assert stored[0].id == item.boss.id
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_duplicate_active_boss_generation_prevented():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Dup", "boss-dup@example.com")
            await _create_budget(
                session, user.id, "Shopping", monthly_limit=Decimal("500.00")
            )
            await _create_txn(session, user.id, Decimal("600.00"), "Shopping")

        async with AsyncSessionLocal() as session:
            first = await generate_bosses_for_user(
                session, BossGenerateRequest(user_id=user.id), now=NOW
            )
            second = await generate_bosses_for_user(
                session, BossGenerateRequest(user_id=user.id), now=NOW
            )

        assert len(first.generated) == 1
        assert second.generated == []
        assert any(
            "active boss already exists" in skip.reason
            for skip in second.skipped
        )

        async with AsyncSessionLocal() as session:
            stored = (
                await session.execute(
                    select(SpendBoss).where(SpendBoss.user_id == user.id)
                )
            ).scalars().all()
            assert len(stored) == 1
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_multiple_categories_generate_separate_bosses():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Multi", "boss-multi@example.com")
            for category in ("Shopping", "Entertainment"):
                await _create_budget(
                    session, user.id, category, monthly_limit=Decimal("500.00")
                )
                await _create_txn(
                    session, user.id, Decimal("600.00"), category
                )

        async with AsyncSessionLocal() as session:
            response = await generate_bosses_for_user(
                session, BossGenerateRequest(user_id=user.id), now=NOW
            )

        assert response.analyzed_categories == ["Entertainment", "Shopping"]
        assert len(response.generated) == 2
        categories = {item.boss.category for item in response.generated}
        assert categories == {"Shopping", "Entertainment"}
        assert all(item.trigger == boss_engine.TRIGGER_BUDGET_EXCEEDED for item in response.generated)

        async with AsyncSessionLocal() as session:
            stored = (
                await session.execute(
                    select(SpendBoss).where(SpendBoss.user_id == user.id)
                )
            ).scalars().all()
            assert len(stored) == 2
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_essential_categories_are_not_generated():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Food", "boss-food@example.com")
            await _create_budget(
                session, user.id, "Food", monthly_limit=Decimal("500.00")
            )
            await _create_txn(session, user.id, Decimal("600.00"), "Food")

        async with AsyncSessionLocal() as session:
            response = await generate_bosses_for_user(
                session, BossGenerateRequest(user_id=user.id), now=NOW
            )

        assert response.analyzed_categories == ["Food"]
        assert response.generated == []
        assert any(
            "essential-sensitive category is protected" in skip.reason
            for skip in response.skipped
        )

        async with AsyncSessionLocal() as session:
            stored = (
                await session.execute(
                    select(SpendBoss).where(SpendBoss.user_id == user.id)
                )
            ).scalars().all()
            assert stored == []
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_missing_budget_data_uses_structured_insight_safely():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "NoBudget", "boss-nobudget@example.com")
            await _create_txn(session, user.id, Decimal("1000.00"), "Shopping")
            await _create_txn(session, user.id, Decimal("100.00"), "Food")

        async with AsyncSessionLocal() as session:
            response = await generate_bosses_for_user(
                session, BossGenerateRequest(user_id=user.id), now=NOW
            )

        assert len(response.generated) == 1
        item = response.generated[0]
        assert item.boss.category == "Shopping"
        assert item.trigger == boss_engine.TRIGGER_SPEND_INSIGHT
        assert item.boss.max_hp == 160
        assert any(skip.category == "Food" for skip in response.skipped)

        async with AsyncSessionLocal() as session:
            stored = (
                await session.execute(
                    select(SpendBoss).where(SpendBoss.user_id == user.id)
                )
            ).scalars().all()
            assert len(stored) == 1
            assert stored[0].category == "Shopping"
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_empty_transaction_history_is_handled_safely():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Empty", "boss-empty@example.com")

        async with AsyncSessionLocal() as session:
            response = await generate_bosses_for_user(
                session, BossGenerateRequest(user_id=user.id), now=NOW
            )
            filtered = await generate_bosses_for_user(
                session,
                BossGenerateRequest(user_id=user.id, category="Shopping"),
                now=NOW,
            )

        assert response.generated == []
        assert response.analyzed_categories == []
        assert filtered.generated == []
        assert any(
            "no expense history" in skip.reason for skip in filtered.skipped
        )

        async with AsyncSessionLocal() as session:
            stored = (
                await session.execute(
                    select(SpendBoss).where(SpendBoss.user_id == user.id)
                )
            ).scalars().all()
            assert stored == []
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_generation_links_quests_without_changing_them():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Link", "boss-link@example.com")
            await _create_budget(
                session, user.id, "Shopping", monthly_limit=Decimal("500.00")
            )
            await _create_txn(session, user.id, Decimal("600.00"), "Shopping")

            shopping_quest = await _create_quest(
                session,
                user.id,
                category="Shopping",
                status=QuestStatus.ACTIVE.value,
                token_reward=30,
                xp_reward=60,
                completed_at=None,
            )
            other_quest = await _create_quest(
                session,
                user.id,
                category="Entertainment",
                status=QuestStatus.ACTIVE.value,
                token_reward=15,
                xp_reward=30,
                completed_at=None,
            )
            shopping_quest_id = shopping_quest.id
            other_quest_id = other_quest.id

        async with AsyncSessionLocal() as session:
            response = await generate_bosses_for_user(
                session, BossGenerateRequest(user_id=user.id), now=NOW
            )
            boss_id = response.generated[0].boss.id

        async with AsyncSessionLocal() as session:
            linked = (
                await session.execute(
                    select(Quest).where(Quest.id == shopping_quest_id)
                )
            ).scalars().first()
            untouched = (
                await session.execute(
                    select(Quest).where(Quest.id == other_quest_id)
                )
            ).scalars().first()

            assert linked.boss_id == boss_id
            assert linked.status == QuestStatus.ACTIVE.value
            assert linked.token_reward == 30
            assert linked.xp_reward == 60
            assert linked.completed_at is None

            assert untouched.boss_id is None
            assert untouched.status == QuestStatus.ACTIVE.value
            assert untouched.token_reward == 15
            assert untouched.xp_reward == 30
    finally:
        await _teardown_db()


# ---------------------------------------------------------------------------
# Damage rules and persistence tests
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_incomplete_quest_cannot_damage():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Incomplete", "boss-incomplete@example.com")
            boss = await _create_boss(session, user.id, max_hp=200)
            quest = await _create_quest(
                session,
                user.id,
                status=QuestStatus.ACTIVE.value,
                boss_id=boss.id,
                completed_at=None,
            )
            boss_id, quest_id = boss.id, quest.id

        async with AsyncSessionLocal() as session:
            with pytest.raises(HTTPException) as exc_info:
                await apply_quest_damage(
                    session, boss_id, quest_id, user.id
                )
            assert exc_info.value.status_code == 409

        async with AsyncSessionLocal() as session:
            stored_boss = (
                await session.execute(
                    select(SpendBoss).where(SpendBoss.id == boss_id)
                )
            ).scalars().first()
            records = (
                await session.execute(select(BossDamageRecord))
            ).scalars().all()
            assert stored_boss.current_hp == 200
            assert stored_boss.status == BossStatus.ACTIVE.value
            assert records == []
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_unlinked_quest_cannot_damage():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Unlinked", "boss-unlinked@example.com")
            boss = await _create_boss(session, user.id, max_hp=200)
            quest = await _create_quest(
                session, user.id, boss_id=None
            )
            boss_id, quest_id = boss.id, quest.id

        async with AsyncSessionLocal() as session:
            with pytest.raises(HTTPException) as exc_info:
                await apply_quest_damage(session, boss_id, quest_id, user.id)
            assert exc_info.value.status_code == 409

        async with AsyncSessionLocal() as session:
            stored_boss = (
                await session.execute(
                    select(SpendBoss).where(SpendBoss.id == boss_id)
                )
            ).scalars().first()
            assert stored_boss.current_hp == 200
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_cross_user_quest_damage_is_rejected():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            owner = await _create_user(session, "Owner", "boss-owner@example.com")
            other = await _create_user(session, "Other", "boss-other@example.com")
            boss = await _create_boss(session, owner.id, max_hp=200)
            foreign_quest = await _create_quest(
                session, other.id, boss_id=boss.id
            )
            boss_id, quest_id = boss.id, foreign_quest.id

        async with AsyncSessionLocal() as session:
            # The quest belongs to another user.
            with pytest.raises(HTTPException) as quest_exc:
                await apply_quest_damage(session, boss_id, quest_id, owner.id)
            assert quest_exc.value.status_code == 403

            # The boss belongs to another user.
            with pytest.raises(HTTPException) as boss_exc:
                await apply_quest_damage(session, boss_id, quest_id, other.id)
            assert boss_exc.value.status_code == 403

        async with AsyncSessionLocal() as session:
            stored_boss = (
                await session.execute(
                    select(SpendBoss).where(SpendBoss.id == boss_id)
                )
            ).scalars().first()
            assert stored_boss.current_hp == 200
            records = (
                await session.execute(select(BossDamageRecord))
            ).scalars().all()
            assert records == []
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_duplicate_damage_is_prevented():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "DupDamage", "boss-dupdamage@example.com")
            boss = await _create_boss(session, user.id, max_hp=200)
            quest = await _create_quest(
                session, user.id, boss_id=boss.id, token_reward=30
            )
            boss_id, quest_id = boss.id, quest.id

        async with AsyncSessionLocal() as session:
            first = await apply_quest_damage(
                session, boss_id, quest_id, user.id
            )
            second = await apply_quest_damage(
                session, boss_id, quest_id, user.id
            )

        assert first.applied is True
        assert first.already_applied is False
        assert first.damage_applied == 30
        assert first.previous_hp == 200
        assert first.remaining_hp == 170
        assert first.status == BossStatus.ACTIVE.value
        assert first.defeated is False
        assert first.mode == FlexiFiMode.BALANCED

        assert second.applied is False
        assert second.already_applied is True
        assert second.damage_applied == 0
        assert second.previous_hp == 170
        assert second.remaining_hp == 170
        assert second.defeated is False

        async with AsyncSessionLocal() as session:
            records = (
                await session.execute(select(BossDamageRecord))
            ).scalars().all()
            assert len(records) == 1
            assert records[0].damage == 30
            assert records[0].remaining_hp == 170
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_damage_respects_all_flexifi_modes():
    await _setup_db()
    try:
        expected = {
            FlexiFiMode.LOCK: (60, 140),
            FlexiFiMode.BALANCED: (30, 170),
            FlexiFiMode.FLEX: (23, 177),
            FlexiFiMode.HARDCORE_FLEX: (0, 200),
        }

        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            fixtures = {}
            for index, mode in enumerate(expected):
                user = await _create_user(
                    session,
                    mode.value,
                    f"boss-mode-{index}@example.com",
                    current_mode=mode.value,
                )
                boss = await _create_boss(session, user.id, max_hp=200)
                quest = await _create_quest(
                    session, user.id, boss_id=boss.id, token_reward=30
                )
                fixtures[mode] = (user.id, boss.id, quest.id)

        async with AsyncSessionLocal() as session:
            results = {}
            for mode, (user_id, boss_id, quest_id) in fixtures.items():
                results[mode] = await apply_quest_damage(
                    session, boss_id, quest_id, user_id
                )

        for mode, (damage, remaining) in expected.items():
            result = results[mode]
            assert result.mode == mode
            assert result.damage_applied == damage
            assert result.remaining_hp == remaining
            assert result.status == BossStatus.ACTIVE.value
            assert result.defeated is False
            assert result.applied is True

        # HARDCORE_FLEX must respect its zero multiplier and still be
        # idempotent on a second call.
        hardcore = results[FlexiFiMode.HARDCORE_FLEX]
        async with AsyncSessionLocal() as session:
            user_id, boss_id, quest_id = fixtures[FlexiFiMode.HARDCORE_FLEX]
            again = await apply_quest_damage(
                session, boss_id, quest_id, user_id
            )
        assert hardcore.damage_applied == 0
        assert "zero boss-damage multiplier" in hardcore.message
        assert again.applied is False
        assert again.already_applied is True
        assert again.remaining_hp == 200
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_boss_defeated_at_zero_and_no_negative_hp():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Defeat", "boss-defeat@example.com")
            boss = await _create_boss(session, user.id, max_hp=10)
            first_quest = await _create_quest(
                session, user.id, boss_id=boss.id, token_reward=30
            )
            second_quest = await _create_quest(
                session, user.id, boss_id=boss.id, token_reward=15
            )
            boss_id = boss.id
            first_id, second_id = first_quest.id, second_quest.id

        async with AsyncSessionLocal() as session:
            first = await apply_quest_damage(
                session, boss_id, first_id, user.id
            )
            second = await apply_quest_damage(
                session, boss_id, second_id, user.id
            )

        assert first.damage_applied == 30
        assert first.remaining_hp == 0
        assert first.status == BossStatus.DEFEATED.value
        assert first.defeated is True

        assert second.applied is False
        assert second.already_applied is False
        assert second.damage_applied == 0
        assert second.remaining_hp == 0
        assert second.status == BossStatus.DEFEATED.value
        assert second.defeated is True

        async with AsyncSessionLocal() as session:
            stored = (
                await session.execute(
                    select(SpendBoss).where(SpendBoss.id == boss_id)
                )
            ).scalars().first()
            assert stored.current_hp == 0
            assert stored.status == BossStatus.DEFEATED.value
            records = (
                await session.execute(select(BossDamageRecord))
            ).scalars().all()
            assert len(records) == 1
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_mode_change_preserves_boss_and_quest_state():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(
                session,
                "ModeChange",
                "boss-modechange@example.com",
                flex_tokens=42,
                xp=1234,
            )
            boss = await _create_boss(
                session, user.id, max_hp=200, current_hp=150
            )
            quest = await _create_quest(
                session, user.id, boss_id=boss.id, token_reward=30
            )
            user_id, boss_id, quest_id = user.id, boss.id, quest.id

        async with AsyncSessionLocal() as session:
            await change_user_mode(session, user_id, FlexiFiMode.LOCK)

        async with AsyncSessionLocal() as session:
            stored_user = (
                await session.execute(select(User).where(User.id == user_id))
            ).scalars().first()
            stored_boss = (
                await session.execute(
                    select(SpendBoss).where(SpendBoss.id == boss_id)
                )
            ).scalars().first()
            stored_quest = (
                await session.execute(select(Quest).where(Quest.id == quest_id))
            ).scalars().first()

            assert stored_user.current_mode == FlexiFiMode.LOCK.value
            assert stored_user.flex_tokens == 42
            assert stored_user.xp == 1234

            assert stored_boss.max_hp == 200
            assert stored_boss.current_hp == 150
            assert stored_boss.status == BossStatus.ACTIVE.value

            assert stored_quest.status == QuestStatus.COMPLETED.value
            assert stored_quest.token_reward == 30
            assert stored_quest.xp_reward == 60
            assert stored_quest.completed_at is not None
            assert stored_quest.boss_id == boss_id
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_damage_preserves_financial_and_quest_records():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(
                session,
                "Preserve",
                "boss-preserve@example.com",
                flex_tokens=42,
                xp=1234,
            )
            await _create_budget(
                session, user.id, "Shopping", monthly_limit=Decimal("500.00")
            )
            for _ in range(6):
                await _create_txn(
                    session, user.id, Decimal("100.00"), "Shopping"
                )
            boss = await _create_boss(session, user.id, max_hp=200)
            quest = await _create_quest(
                session, user.id, boss_id=boss.id, token_reward=30, xp_reward=60
            )
            user_id, boss_id, quest_id = user.id, boss.id, quest.id

        async with AsyncSessionLocal() as session:
            before_txns = (
                await session.execute(
                    select(Transaction).where(Transaction.user_id == user_id)
                )
            ).scalars().all()
            before_budgets = (
                await session.execute(
                    select(Budget).where(Budget.user_id == user_id)
                )
            ).scalars().all()
            before_ledger = (
                await session.execute(
                    select(TokenLedger).where(TokenLedger.user_id == user_id)
                )
            ).scalars().all()
            before_quest = (
                await session.execute(select(Quest).where(Quest.id == quest_id))
            ).scalars().first()
            before_txn_total = sum(txn.amount for txn in before_txns)
            before_budget_limit = before_budgets[0].monthly_limit
            before_completed_at = before_quest.completed_at
            before_quest_values = (
                before_quest.status,
                before_quest.token_reward,
                before_quest.xp_reward,
                before_quest.boss_id,
            )

        async with AsyncSessionLocal() as session:
            result = await apply_quest_damage(
                session, boss_id, quest_id, user_id
            )
        assert result.remaining_hp == 170

        async with AsyncSessionLocal() as session:
            stored_user = (
                await session.execute(select(User).where(User.id == user_id))
            ).scalars().first()
            stored_boss = (
                await session.execute(
                    select(SpendBoss).where(SpendBoss.id == boss_id)
                )
            ).scalars().first()
            after_txns = (
                await session.execute(
                    select(Transaction).where(Transaction.user_id == user_id)
                )
            ).scalars().all()
            after_budgets = (
                await session.execute(
                    select(Budget).where(Budget.user_id == user_id)
                )
            ).scalars().all()
            after_ledger = (
                await session.execute(
                    select(TokenLedger).where(TokenLedger.user_id == user_id)
                )
            ).scalars().all()
            after_quest = (
                await session.execute(select(Quest).where(Quest.id == quest_id))
            ).scalars().first()

            assert stored_user.flex_tokens == 42
            assert stored_user.xp == 1234
            assert len(after_txns) == len(before_txns) == 6
            assert sum(txn.amount for txn in after_txns) == before_txn_total
            assert len(after_budgets) == len(before_budgets) == 1
            assert after_budgets[0].monthly_limit == before_budget_limit
            assert after_ledger == []
            assert len(before_ledger) == 0

            assert (
                after_quest.status,
                after_quest.token_reward,
                after_quest.xp_reward,
                after_quest.boss_id,
            ) == before_quest_values
            assert after_quest.completed_at == before_completed_at

            assert stored_boss.current_hp == 170
            assert stored_boss.max_hp == 200
            assert stored_boss.status == BossStatus.ACTIVE.value
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_generation_preserves_financial_records():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(
                session,
                "GenPreserve",
                "boss-genpreserve@example.com",
                flex_tokens=42,
                xp=1234,
            )
            await _create_budget(
                session, user.id, "Shopping", monthly_limit=Decimal("500.00")
            )
            for _ in range(6):
                await _create_txn(
                    session, user.id, Decimal("100.00"), "Shopping"
                )
            user_id = user.id

        async with AsyncSessionLocal() as session:
            response = await generate_bosses_for_user(
                session, BossGenerateRequest(user_id=user_id), now=NOW
            )
        assert len(response.generated) == 1

        async with AsyncSessionLocal() as session:
            stored_user = (
                await session.execute(select(User).where(User.id == user_id))
            ).scalars().first()
            transactions = (
                await session.execute(
                    select(Transaction).where(Transaction.user_id == user_id)
                )
            ).scalars().all()
            budgets = (
                await session.execute(
                    select(Budget).where(Budget.user_id == user_id)
                )
            ).scalars().all()
            ledger = (
                await session.execute(
                    select(TokenLedger).where(TokenLedger.user_id == user_id)
                )
            ).scalars().all()
            bosses = (
                await session.execute(
                    select(SpendBoss).where(SpendBoss.user_id == user_id)
                )
            ).scalars().all()

            assert stored_user.flex_tokens == 42
            assert stored_user.xp == 1234
            assert len(transactions) == 6
            assert sum(txn.amount for txn in transactions) == Decimal("600.00")
            assert len(budgets) == 1
            assert budgets[0].monthly_limit == Decimal("500.00")
            assert ledger == []
            assert len(bosses) == 1
    finally:
        await _teardown_db()


# ---------------------------------------------------------------------------
# Retrieval tests
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_retrieval_filters_pagination_and_ownership():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            owner = await _create_user(session, "ListOwner", "boss-listowner@example.com")
            other = await _create_user(session, "ListOther", "boss-listother@example.com")

            active_shopping = await _create_boss(
                session, owner.id, category="Shopping", max_hp=200
            )
            await _create_boss(
                session, owner.id, category="Entertainment", max_hp=150
            )
            await _create_boss(
                session,
                owner.id,
                category="Shopping",
                max_hp=100,
                status=BossStatus.DEFEATED.value,
            )
            await _create_boss(session, other.id, category="Shopping", max_hp=200)
            await _create_quest(
                session, owner.id, boss_id=active_shopping.id
            )
            owner_id, other_id = owner.id, other.id
            active_shopping_id = active_shopping.id

        async with AsyncSessionLocal() as session:
            all_bosses, total = await get_user_bosses(session, owner_id)
            assert total == 3
            assert len(all_bosses) == 3

            active, active_total = await get_user_bosses(
                session, owner_id, boss_status="ACTIVE"
            )
            assert active_total == 2
            assert all(boss.status == BossStatus.ACTIVE.value for boss in active)

            shopping, shopping_total = await get_user_bosses(
                session, owner_id, category="shopping"
            )
            assert shopping_total == 2

            page_one, page_total = await get_user_bosses(
                session, owner_id, page=1, page_size=2
            )
            page_two, _ = await get_user_bosses(
                session, owner_id, page=2, page_size=2
            )
            assert page_total == 3
            assert len(page_one) == 2
            assert len(page_two) == 1

            detail = await get_boss_detail(
                session, active_shopping_id, owner_id
            )
            assert detail.id == active_shopping_id
            assert "game score" in detail.description.lower()
            assert detail.recommendations
            assert len(detail.linked_quests) == 1
            assert detail.linked_quests[0].id is not None

            with pytest.raises(HTTPException) as exc_info:
                await get_boss_by_id(session, active_shopping_id, other_id)
            assert exc_info.value.status_code == 403

            with pytest.raises(HTTPException) as missing:
                await get_user_bosses(session, 999999)
            assert missing.value.status_code == 404
    finally:
        await _teardown_db()


# ---------------------------------------------------------------------------
# API tests
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_api_generate_list_detail_and_apply():
    await _setup_db()
    try:
        real_now = datetime.now(timezone.utc)
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Api", "boss-api@example.com")
            await _create_budget(
                session, user.id, "Shopping", monthly_limit=Decimal("500.00")
            )
            await _create_txn(
                session,
                user.id,
                Decimal("600.00"),
                "Shopping",
                created_at=real_now - timedelta(days=1),
            )
            user_id = user.id

        headers = {"X-User-Id": str(user_id)}

        async with _client() as client:
            response = await client.post(
                "/api/v1/spend-bosses/generate",
                json={"user_id": user_id, "analysis_days": 30},
                headers=headers,
            )
            assert response.status_code == 200, response.text
            payload = response.json()
            assert payload["user_id"] == user_id
            assert payload["mode"] == FlexiFiMode.BALANCED.value
            assert len(payload["generated"]) == 1
            item = payload["generated"][0]
            assert item["trigger"] == boss_engine.TRIGGER_BUDGET_EXCEEDED
            boss_id = item["boss"]["id"]
            boss_hp = item["boss"]["max_hp"]
            assert boss_hp >= boss_engine.MIN_BOSS_HP

            # A completed quest can only be linked after generation because
            # generation links ACTIVE quests only.
            async with AsyncSessionLocal() as session:
                quest = await _create_quest(
                    session,
                    user_id,
                    boss_id=boss_id,
                    token_reward=30,
                    completed_at=real_now,
                )
                quest_id = quest.id

            listing = await client.get(
                "/api/v1/spend-bosses/", headers=headers
            )
            assert listing.status_code == 200, listing.text
            assert listing.json()["total"] == 1

            listing_no_slash = await client.get(
                "/api/v1/spend-bosses", headers=headers
            )
            assert listing_no_slash.status_code == 200, listing_no_slash.text
            assert listing_no_slash.json()["total"] == 1

            detail = await client.get(
                f"/api/v1/spend-bosses/{boss_id}", headers=headers
            )
            assert detail.status_code == 200, detail.text
            detail_payload = detail.json()
            assert detail_payload["id"] == boss_id
            assert "game score" in detail_payload["description"].lower()
            assert len(detail_payload["linked_quests"]) == 1
            assert detail_payload["linked_quests"][0]["id"] == quest_id

            applied = await client.post(
                f"/api/v1/spend-bosses/{boss_id}/apply-quest/{quest_id}",
                headers=headers,
            )
            assert applied.status_code == 200, applied.text
            applied_payload = applied.json()
            assert applied_payload["applied"] is True
            assert applied_payload["already_applied"] is False
            assert applied_payload["damage_applied"] == 30
            assert applied_payload["previous_hp"] == boss_hp
            assert applied_payload["remaining_hp"] == boss_hp - 30
            assert applied_payload["status"] == BossStatus.ACTIVE.value
            assert applied_payload["defeated"] is False

            duplicate = await client.post(
                f"/api/v1/spend-bosses/{boss_id}/apply-quest/{quest_id}",
                headers=headers,
            )
            assert duplicate.status_code == 200, duplicate.text
            duplicate_payload = duplicate.json()
            assert duplicate_payload["applied"] is False
            assert duplicate_payload["already_applied"] is True
            assert duplicate_payload["damage_applied"] == 0
            assert duplicate_payload["remaining_hp"] == boss_hp - 30

            refreshed = await client.get(
                f"/api/v1/spend-bosses/{boss_id}", headers=headers
            )
            assert refreshed.status_code == 200, refreshed.text
            assert refreshed.json()["current_hp"] == boss_hp - 30

        async with AsyncSessionLocal() as session:
            stored_user = (
                await session.execute(select(User).where(User.id == user_id))
            ).scalars().first()
            ledger = (
                await session.execute(
                    select(TokenLedger).where(TokenLedger.user_id == user_id)
                )
            ).scalars().all()
            assert stored_user.flex_tokens == 0
            assert stored_user.xp == 0
            assert ledger == []
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_api_security_and_error_responses():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            owner = await _create_user(session, "ApiOwner", "boss-apiowner@example.com")
            other = await _create_user(session, "ApiOther", "boss-apiother@example.com")
            boss = await _create_boss(session, owner.id, max_hp=200)
            active_quest = await _create_quest(
                session,
                owner.id,
                status=QuestStatus.ACTIVE.value,
                boss_id=boss.id,
                completed_at=None,
            )
            unlinked_quest = await _create_quest(
                session, owner.id, boss_id=None
            )
            owner_id, other_id = owner.id, other.id
            boss_id = boss.id
            active_quest_id = active_quest.id
            unlinked_quest_id = unlinked_quest.id

        owner_headers = {"X-User-Id": str(owner_id)}
        other_headers = {"X-User-Id": str(other_id)}

        async with _client() as client:
            # Missing identity header: 401.
            assert (
                await client.post(
                    "/api/v1/spend-bosses/generate",
                    json={"user_id": owner_id},
                )
            ).status_code == 401
            assert (await client.get("/api/v1/spend-bosses/")).status_code == 401
            assert (
                await client.get(f"/api/v1/spend-bosses/{boss_id}")
            ).status_code == 401
            assert (
                await client.post(
                    f"/api/v1/spend-bosses/{boss_id}/apply-quest/{active_quest_id}"
                )
            ).status_code == 401

            # Invalid identity value: existing convention is 400.
            assert (
                await client.get(
                    "/api/v1/spend-bosses/",
                    headers={"X-User-Id": "not-an-int"},
                )
            ).status_code == 400

            # Cross-user access: 403.
            assert (
                await client.post(
                    "/api/v1/spend-bosses/generate",
                    json={"user_id": owner_id},
                    headers=other_headers,
                )
            ).status_code == 403
            assert (
                await client.get(
                    f"/api/v1/spend-bosses/?user_id={owner_id}",
                    headers=other_headers,
                )
            ).status_code == 403
            assert (
                await client.get(
                    f"/api/v1/spend-bosses/{boss_id}", headers=other_headers
                )
            ).status_code == 403
            assert (
                await client.post(
                    f"/api/v1/spend-bosses/{boss_id}/apply-quest/{active_quest_id}",
                    headers=other_headers,
                )
            ).status_code == 403

            # Missing resources: 404.
            assert (
                await client.post(
                    "/api/v1/spend-bosses/generate",
                    json={"user_id": 999999},
                    headers={"X-User-Id": "999999"},
                )
            ).status_code == 404
            assert (
                await client.get(
                    "/api/v1/spend-bosses/999999", headers=owner_headers
                )
            ).status_code == 404
            assert (
                await client.post(
                    f"/api/v1/spend-bosses/{boss_id}/apply-quest/999999",
                    headers=owner_headers,
                )
            ).status_code == 404
            assert (
                await client.post(
                    f"/api/v1/spend-bosses/999999/apply-quest/{unlinked_quest_id}",
                    headers=owner_headers,
                )
            ).status_code == 404

            # Invalid request values: 422.
            assert (
                await client.post(
                    "/api/v1/spend-bosses/generate",
                    json={"user_id": owner_id, "analysis_days": 3},
                    headers=owner_headers,
                )
            ).status_code == 422
            assert (
                await client.get(
                    "/api/v1/spend-bosses/?status=INVALID",
                    headers=owner_headers,
                )
            ).status_code == 422

            # Incomplete or unlinked quests cannot damage a boss: 409.
            assert (
                await client.post(
                    f"/api/v1/spend-bosses/{boss_id}/apply-quest/{active_quest_id}",
                    headers=owner_headers,
                )
            ).status_code == 409
            assert (
                await client.post(
                    f"/api/v1/spend-bosses/{boss_id}/apply-quest/{unlinked_quest_id}",
                    headers=owner_headers,
                )
            ).status_code == 409

        async with AsyncSessionLocal() as session:
            stored_boss = (
                await session.execute(
                    select(SpendBoss).where(SpendBoss.id == boss_id)
                )
            ).scalars().first()
            records = (
                await session.execute(select(BossDamageRecord))
            ).scalars().all()
            assert stored_boss.current_hp == 200
            assert records == []
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_api_filters_and_pagination():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "ApiPage", "boss-apipage@example.com")
            shopping = await _create_boss(
                session, user.id, category="Shopping", max_hp=200
            )
            await _create_boss(
                session, user.id, category="Entertainment", max_hp=150
            )
            await _create_boss(
                session,
                user.id,
                category="Shopping",
                max_hp=100,
                status=BossStatus.DEFEATED.value,
            )
            user_id, shopping_id = user.id, shopping.id

        headers = {"X-User-Id": str(user_id)}

        async with _client() as client:
            active = await client.get(
                "/api/v1/spend-bosses/?status=ACTIVE", headers=headers
            )
            assert active.status_code == 200, active.text
            assert active.json()["total"] == 2

            shopping_only = await client.get(
                "/api/v1/spend-bosses/?category=Shopping", headers=headers
            )
            assert shopping_only.status_code == 200, shopping_only.text
            assert shopping_only.json()["total"] == 2

            page_one = await client.get(
                "/api/v1/spend-bosses/?page=1&page_size=2", headers=headers
            )
            assert page_one.status_code == 200, page_one.text
            assert page_one.json()["total"] == 3
            assert len(page_one.json()["bosses"]) == 2

            page_two = await client.get(
                "/api/v1/spend-bosses/?page=2&page_size=2", headers=headers
            )
            assert page_two.status_code == 200, page_two.text
            assert len(page_two.json()["bosses"]) == 1

            detail = await client.get(
                f"/api/v1/spend-bosses/{shopping_id}", headers=headers
            )
            assert detail.status_code == 200, detail.text
            assert detail.json()["linked_quests"] == []
            assert detail.json()["recommendations"]
    finally:
        await _teardown_db()


