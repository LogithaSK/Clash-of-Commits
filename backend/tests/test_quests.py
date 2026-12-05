"""Adaptive Financial Quest Engine tests using the separate test database.

Coverage includes pure engine rules, service orchestration, API behaviour,
persistence, responsible-design protections, FlexiFi mode integration, and
financial-safety guarantees.

Phase 6 is generation/retrieval only: these tests also assert that no tokens,
XP, ledger entries, transactions, budgets, or Spend Bosses are changed.
"""

from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.database.base import Base
from app.database.connection import AsyncSessionLocal, engine
from app.engines import quest as quest_engine
from app.engines.flexifi import calculate_quest_difficulty
from app.engines.spendsense import compare_with_previous_period
from app.main import app
from app.models.budget import Budget
from app.models.quest import Quest
from app.models.spend_boss import SpendBoss
from app.models.token_ledger import TokenLedger
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.flexifi import FlexiFiMode
from app.schemas.quest import QuestGenerateRequest
from app.schemas.spendsense import BudgetStatusResponse
from app.services.flexifi_service import change_user_mode
from app.services.quest_service import generate_quests_for_user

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
        amount=amount,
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


def _client():
    return AsyncClient(transport=ASGITransport(app=app), base_url=BASE_URL)


def _as_decimal(value) -> Decimal:
    return Decimal(str(value))


def _make_context(
    category,
    total,
    count,
    mode=FlexiFiMode.BALANCED,
    repeated=True,
    existing=(),
    requested=None,
    analysis_days=30,
):
    return quest_engine.QuestGenerationContext(
        user_id=1,
        mode=mode,
        category_totals={category: Decimal(total)},
        category_counts={category: count},
        budget_signal={},
        high_spending_categories=frozenset(),
        repeated_categories=frozenset({category}) if repeated else frozenset(),
        increase_categories=frozenset(),
        existing_quests=tuple(existing),
        now=NOW,
        analysis_start=NOW.date() - timedelta(days=analysis_days - 1),
        analysis_end=NOW.date(),
        analysis_days=analysis_days,
        requested_category=requested,
    )


def _budget_status(period, utilization, status="APPROACHING_LIMIT"):
    """Build a BudgetStatusResponse fixture for trigger-selection tests."""
    limit = Decimal("100.00")
    utilization = Decimal(str(utilization))
    return BudgetStatusResponse(
        period=period,
        limit=limit,
        spent=utilization,
        remaining=limit - utilization,
        utilization_percent=utilization,
        status=status,
    )


# ---------------------------------------------------------------------------
# Engine tests
# ---------------------------------------------------------------------------
def test_template_registry_is_complete():
    templates = quest_engine.get_quest_templates()
    keys = {template.key for template in templates}

    assert len(keys) == len(templates)
    assert {
        "FOOD_SPENDING_AWARENESS",
        "FOOD_BUDGET_REVIEW",
        "TRANSPORT_SPENDING_AWARENESS",
        "TRANSPORT_BUDGET_REVIEW",
        "SHOPPING_SPENDING_CAP",
        "ENTERTAINMENT_SPENDING_CAP",
        "GENERIC_SPENDING_AWARENESS",
        "GENERIC_BUDGET_REVIEW",
    }.issubset(keys)

    for template in templates:
        assert template.supported_triggers
        assert template.base_duration_days >= quest_engine.MIN_DURATION_DAYS

    assert quest_engine.get_quest_template("SHOPPING_SPENDING_CAP") is not None
    assert quest_engine.get_quest_template("DOES_NOT_EXIST") is None
    assert len(quest_engine.describe_templates()) == len(templates)


def test_category_policies_protect_essential_spending():
    food = quest_engine.get_category_policy("Food")
    transport = quest_engine.get_category_policy("Transport")
    shopping = quest_engine.get_category_policy("Shopping")
    entertainment = quest_engine.get_category_policy("Entertainment")
    unknown = quest_engine.get_category_policy("Groceries")

    assert food.is_essential_sensitive is True
    assert food.allow_numeric_target is False
    assert transport.is_essential_sensitive is True
    assert transport.allow_numeric_target is False

    assert shopping.is_essential_sensitive is False
    assert shopping.allow_numeric_target is True
    assert entertainment.is_essential_sensitive is False
    assert entertainment.allow_numeric_target is True

    # Unknown categories default to the conservative protected policy.
    assert unknown.is_essential_sensitive is True
    assert unknown.allow_numeric_target is False
    assert quest_engine.normalize_category("  Food  ") == "food"


def test_flexifi_difficulty_all_modes():
    template = quest_engine.get_quest_template("SHOPPING_SPENDING_CAP")
    policy = quest_engine.get_category_policy("Shopping")
    baseline = quest_engine.calculate_baseline_daily(Decimal("1200"), 30)
    assert baseline == Decimal("40.00")

    expected = {
        FlexiFiMode.LOCK: (
            Decimal("2.00"),
            Decimal("30.00"),
            14,
            120,
            Decimal("28.00"),
        ),
        FlexiFiMode.BALANCED: (
            Decimal("1.00"),
            Decimal("20.00"),
            7,
            60,
            Decimal("32.00"),
        ),
        FlexiFiMode.FLEX: (
            Decimal("0.75"),
            Decimal("15.00"),
            5,
            45,
            Decimal("34.00"),
        ),
        FlexiFiMode.HARDCORE_FLEX: (
            Decimal("0.50"),
            Decimal("10.00"),
            4,
            30,
            Decimal("36.00"),
        ),
    }

    for mode, (difficulty, reduction, duration, xp, target) in expected.items():
        effective = quest_engine.calculate_effective_difficulty(template, mode)
        assert effective == difficulty
        assert calculate_quest_difficulty(mode) == difficulty
        assert (
            quest_engine.calculate_reduction_percent(template, effective, policy)
            == reduction
        )
        assert quest_engine.calculate_duration_days(template, effective) == duration
        tokens, calculated_xp = quest_engine.calculate_rewards(template, effective)
        assert tokens == 30
        assert calculated_xp == xp
        assert (
            quest_engine.calculate_target_daily(baseline, reduction, policy) == target
        )

    # HARDCORE_FLEX must be easier than LOCK (higher target, shorter quest).
    lock_target = quest_engine.calculate_target_daily(
        baseline, Decimal("30.00"), policy
    )
    hardcore_target = quest_engine.calculate_target_daily(
        baseline, Decimal("10.00"), policy
    )
    assert hardcore_target > lock_target


def test_essential_candidate_has_no_numeric_target():
    context = _make_context("Food", "1800", 6)
    plan = quest_engine.generate_quest_plan(context)

    assert len(plan.candidates) == 1
    candidate = plan.candidates[0]
    assert candidate.template_key == "FOOD_SPENDING_AWARENESS"
    assert candidate.target_kind == quest_engine.TARGET_KIND_SPENDING_AWARENESS
    assert candidate.target_daily is None
    assert candidate.is_essential_sensitive is True

    description = candidate.description.lower()
    assert "protected" in description
    assert "no reduction is required" in description
    for forbidden in ("unnecessary", "penalty", "punish", "must"):
        assert forbidden not in description


def test_numeric_target_respects_floor():
    context = _make_context("Shopping", "1200", 6)
    plan = quest_engine.generate_quest_plan(context)
    assert len(plan.candidates) == 1

    candidate = plan.candidates[0]
    policy = quest_engine.get_category_policy("Shopping")
    assert candidate.target_kind == quest_engine.TARGET_KIND_DAILY_SOFT_CAP
    assert candidate.baseline_daily == Decimal("40.00")
    assert candidate.target_daily == Decimal("32.00")
    assert candidate.target_daily < candidate.baseline_daily
    assert candidate.target_daily >= (
        candidate.baseline_daily * policy.min_target_ratio
    )


def test_feasibility_rejects_low_spend_and_invalid_duration():
    low_spend = _make_context("Shopping", "50", 6)
    plan = quest_engine.generate_quest_plan(low_spend)
    assert plan.candidates == ()
    assert len(plan.skipped) == 1
    assert "minimum" in plan.skipped[0].reason

    context = _make_context("Shopping", "1200", 6)
    template = quest_engine.get_quest_template("SHOPPING_SPENDING_CAP")
    candidate = quest_engine.build_quest_candidate(
        "Shopping", quest_engine.TRIGGER_REPEATED_SPENDING, template, context
    )
    result = quest_engine.validate_candidate(
        replace(candidate, duration_days=1), context
    )
    assert result.feasible is False
    assert "duration" in result.reason


def test_duplicate_detection_active_and_cooldown():
    context = _make_context("Shopping", "1200", 6)
    template = quest_engine.get_quest_template("SHOPPING_SPENDING_CAP")
    candidate = quest_engine.build_quest_candidate(
        "Shopping", quest_engine.TRIGGER_REPEATED_SPENDING, template, context
    )

    active = quest_engine.QuestSnapshot(
        category="Shopping",
        title=candidate.title,
        status="ACTIVE",
        created_at=NOW,
        end_date=NOW + timedelta(days=1),
    )
    assert (
        quest_engine.find_duplicate_reason(candidate, [active], NOW)
        == "active quest already exists for this category"
    )

    cooling = quest_engine.QuestSnapshot(
        category="Shopping",
        title=candidate.title,
        status="COMPLETED",
        created_at=NOW - timedelta(days=1),
        end_date=NOW - timedelta(days=1),
    )
    assert (
        quest_engine.find_duplicate_reason(candidate, [cooling], NOW)
        == "quest cooldown is active for this category"
    )

    old = quest_engine.QuestSnapshot(
        category="Shopping",
        title=candidate.title,
        status="COMPLETED",
        created_at=NOW - timedelta(days=5),
        end_date=NOW - timedelta(days=5),
    )
    assert quest_engine.find_duplicate_reason(candidate, [old], NOW) is None

    stale_active = quest_engine.QuestSnapshot(
        category="Shopping",
        title=candidate.title,
        status="ACTIVE",
        created_at=NOW - timedelta(days=5),
        end_date=NOW - timedelta(days=1),
    )
    assert (
        quest_engine.find_duplicate_reason(candidate, [stale_active], NOW) is None
    )


def test_reward_contract_read_only_rules():
    active = quest_engine.build_quest_reward_contract(
        quest_id=7,
        user_id=3,
        token_reward=20,
        xp_reward=40,
        status="ACTIVE",
        completed_at=None,
        already_awarded=False,
    )
    assert active["eligible_for_award"] is False
    assert active["reference_type"] == "quest"
    assert active["reference_id"] == 7

    completed_without_timestamp = quest_engine.build_quest_reward_contract(
        quest_id=7,
        user_id=3,
        token_reward=20,
        xp_reward=40,
        status="COMPLETED",
        completed_at=None,
        already_awarded=False,
    )
    assert completed_without_timestamp["eligible_for_award"] is False

    eligible = quest_engine.build_quest_reward_contract(
        quest_id=7,
        user_id=3,
        token_reward=20,
        xp_reward=40,
        status="COMPLETED",
        completed_at=NOW,
        already_awarded=False,
    )
    assert eligible["eligible_for_award"] is True

    already_awarded = quest_engine.build_quest_reward_contract(
        quest_id=7,
        user_id=3,
        token_reward=20,
        xp_reward=40,
        status="COMPLETED",
        completed_at=NOW,
        already_awarded=True,
    )
    assert already_awarded["eligible_for_award"] is False
    assert already_awarded["already_awarded"] is True


def test_trigger_priority_order():
    assert quest_engine.TRIGGER_PRIORITY == (
        quest_engine.TRIGGER_BUDGET_EXCEEDED,
        quest_engine.TRIGGER_BUDGET_ALERT,
        quest_engine.TRIGGER_HIGH_SPENDING,
        quest_engine.TRIGGER_REPEATED_SPENDING,
        quest_engine.TRIGGER_SPENDING_INCREASE,
    )

    base = _make_context("Shopping", "1200", 6)
    all_signals = replace(
        base,
        budget_signal={
            "Shopping": _budget_status(
                "monthly", "120", status="EXCEEDED"
            )
        },
        high_spending_categories=frozenset({"Shopping"}),
        repeated_categories=frozenset({"Shopping"}),
        increase_categories=frozenset({"Shopping"}),
    )

    assert (
        quest_engine.determine_trigger("Shopping", all_signals)
        == quest_engine.TRIGGER_BUDGET_EXCEEDED
    )

    alert = replace(
        all_signals,
        budget_signal={"Shopping": _budget_status("monthly", "90")},
    )
    assert (
        quest_engine.determine_trigger("Shopping", alert)
        == quest_engine.TRIGGER_BUDGET_ALERT
    )

    high = replace(alert, budget_signal={})
    assert (
        quest_engine.determine_trigger("Shopping", high)
        == quest_engine.TRIGGER_HIGH_SPENDING
    )

    repeated = replace(high, high_spending_categories=frozenset())
    assert (
        quest_engine.determine_trigger("Shopping", repeated)
        == quest_engine.TRIGGER_REPEATED_SPENDING
    )

    increase = replace(repeated, repeated_categories=frozenset())
    assert (
        quest_engine.determine_trigger("Shopping", increase)
        == quest_engine.TRIGGER_SPENDING_INCREASE
    )

    no_signal = replace(increase, increase_categories=frozenset())
    assert quest_engine.determine_trigger("Shopping", no_signal) is None


def test_budget_signal_selection_highest_utilization_and_period_tiebreak():
    monthly = _budget_status("monthly", "60")
    weekly = _budget_status("weekly", "90")
    daily = _budget_status("daily", "40")

    selected = quest_engine.select_budget_signal([daily, monthly, weekly])
    assert selected is not None
    assert selected.period == "weekly"
    assert selected.utilization_percent == Decimal("90.00")

    monthly_tie = _budget_status("monthly", "80")
    weekly_tie = _budget_status("weekly", "80")
    daily_tie = _budget_status("daily", "80")

    # Ties prefer the longest period: monthly, then weekly, then daily.
    assert (
        quest_engine.select_budget_signal(
            [daily_tie, weekly_tie, monthly_tie]
        ).period
        == "monthly"
    )
    assert (
        quest_engine.select_budget_signal([daily_tie, weekly_tie]).period
        == "weekly"
    )
    assert quest_engine.select_budget_signal([daily_tie]).period == "daily"

    no_limit = BudgetStatusResponse(
        period="monthly",
        limit=None,
        spent=Decimal("100.00"),
        remaining=None,
        utilization_percent=None,
        status="NO_BUDGET_SET",
    )
    assert quest_engine.select_budget_signal([no_limit]) is None
    assert quest_engine.select_budget_signal([]) is None


# ---------------------------------------------------------------------------
# Service tests
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_generate_food_awareness_quest():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Food", "quest-food@example.com")
            for _ in range(6):
                await _create_txn(session, user.id, Decimal("300.00"), "Food")

        async with AsyncSessionLocal() as session:
            response = await generate_quests_for_user(
                session, QuestGenerateRequest(user_id=user.id), now=NOW
            )

        assert response.user_id == user.id
        assert response.mode == FlexiFiMode.BALANCED
        assert len(response.generated) == 1
        item = response.generated[0]
        assert item.template_key == "FOOD_SPENDING_AWARENESS"
        assert item.trigger == quest_engine.TRIGGER_REPEATED_SPENDING
        assert item.target_kind == quest_engine.TARGET_KIND_SPENDING_AWARENESS
        assert item.target_daily is None
        assert item.quest.category == "Food"
        assert item.quest.status == "ACTIVE"
        assert item.quest.completed_at is None
        assert item.quest.token_reward == 15
        assert item.quest.xp_reward == 30
        assert "protected" in (item.quest.description or "").lower()

        async with AsyncSessionLocal() as session:
            stored = (
                await session.execute(select(Quest).where(Quest.user_id == user.id))
            ).scalars().all()
            assert len(stored) == 1
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_generate_shopping_soft_cap_quest():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Shop", "quest-shop@example.com")
            for _ in range(6):
                await _create_txn(session, user.id, Decimal("200.00"), "Shopping")

        async with AsyncSessionLocal() as session:
            response = await generate_quests_for_user(
                session, QuestGenerateRequest(user_id=user.id), now=NOW
            )

        assert len(response.generated) == 1
        item = response.generated[0]
        assert item.template_key == "SHOPPING_SPENDING_CAP"
        assert item.target_kind == quest_engine.TARGET_KIND_DAILY_SOFT_CAP
        assert item.baseline_daily == Decimal("40.00")
        assert item.target_daily == Decimal("32.00")
        assert item.duration_days == 7
        assert item.quest.token_reward == 30
        assert item.quest.xp_reward == 60
        assert "soft cap" in (item.quest.description or "").lower()
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_budget_exceeded_essential_is_review_only():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "FoodBudget", "quest-fb@example.com")
            await _create_budget(
                session, user.id, "Food", monthly_limit=Decimal("500.00")
            )
            await _create_txn(session, user.id, Decimal("600.00"), "Food")

        async with AsyncSessionLocal() as session:
            response = await generate_quests_for_user(
                session, QuestGenerateRequest(user_id=user.id), now=NOW
            )

        assert len(response.generated) == 1
        item = response.generated[0]
        assert item.template_key == "FOOD_BUDGET_REVIEW"
        assert item.trigger == quest_engine.TRIGGER_BUDGET_EXCEEDED
        assert item.target_kind == quest_engine.TARGET_KIND_BUDGET_REVIEW
        assert item.target_daily is None

        description = (item.quest.description or "").lower()
        assert "protected" in description
        assert "no reduction target" in description
        for forbidden in ("unnecessary", "penalty", "punish"):
            assert forbidden not in description
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_budget_exceeded_discretionary_gets_soft_cap():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "ShopBudget", "quest-sb@example.com")
            await _create_budget(
                session, user.id, "Shopping", monthly_limit=Decimal("500.00")
            )
            await _create_txn(session, user.id, Decimal("600.00"), "Shopping")

        async with AsyncSessionLocal() as session:
            response = await generate_quests_for_user(
                session, QuestGenerateRequest(user_id=user.id), now=NOW
            )

        assert len(response.generated) == 1
        item = response.generated[0]
        assert item.template_key == "SHOPPING_SPENDING_CAP"
        assert item.trigger == quest_engine.TRIGGER_BUDGET_EXCEEDED
        assert item.target_kind == quest_engine.TARGET_KIND_DAILY_SOFT_CAP
        assert item.baseline_daily == Decimal("20.00")
        assert item.target_daily == Decimal("16.00")
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_mode_aware_budget_alert():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            lock_user = await _create_user(
                session, "Lock", "quest-lock@example.com", current_mode="LOCK"
            )
            balanced_user = await _create_user(
                session, "Balanced", "quest-balanced@example.com"
            )
            for user in (lock_user, balanced_user):
                await _create_budget(
                    session, user.id, "Shopping", monthly_limit=Decimal("1000.00")
                )
                await _create_txn(
                    session, user.id, Decimal("750.00"), "Shopping"
                )

        async with AsyncSessionLocal() as session:
            lock_response = await generate_quests_for_user(
                session, QuestGenerateRequest(user_id=lock_user.id), now=NOW
            )
            balanced_response = await generate_quests_for_user(
                session, QuestGenerateRequest(user_id=balanced_user.id), now=NOW
            )

        assert len(lock_response.generated) == 1
        assert (
            lock_response.generated[0].trigger
            == quest_engine.TRIGGER_BUDGET_ALERT
        )

        assert balanced_response.generated == []
        assert balanced_response.skipped
        assert balanced_response.skipped[0].reason == "no actionable spending signal"
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_budget_periods_use_matching_windows_not_analysis_window():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            monthly_user = await _create_user(
                session, "MonthlyWindow", "quest-window-monthly@example.com"
            )
            weekly_user = await _create_user(
                session, "WeeklyWindow", "quest-window-weekly@example.com"
            )
            daily_user = await _create_user(
                session, "DailyWindow", "quest-window-daily@example.com"
            )

            # Monthly: 500 spent over the 30-day window, but only 100 of it
            # falls inside the 7-day analysis window.
            await _create_budget(
                session,
                monthly_user.id,
                "Food",
                monthly_limit=Decimal("300.00"),
            )
            await _create_txn(
                session,
                monthly_user.id,
                Decimal("400.00"),
                "Food",
                created_at=NOW - timedelta(days=10),
            )
            await _create_txn(
                session,
                monthly_user.id,
                Decimal("100.00"),
                "Food",
                created_at=NOW - timedelta(days=5),
            )

            # Weekly: 350 spent over the 30-day analysis window, but only 50
            # falls inside the 7-day weekly window.
            await _create_budget(
                session,
                weekly_user.id,
                "Food",
                weekly_limit=Decimal("40.00"),
            )
            await _create_txn(
                session,
                weekly_user.id,
                Decimal("300.00"),
                "Food",
                created_at=NOW - timedelta(days=10),
            )
            await _create_txn(
                session,
                weekly_user.id,
                Decimal("50.00"),
                "Food",
                created_at=NOW - timedelta(days=3),
            )

            # Daily: 550 spent over the 30-day analysis window, but only 50
            # falls inside today's 1-day window.
            await _create_budget(
                session,
                daily_user.id,
                "Food",
                daily_limit=Decimal("40.00"),
            )
            await _create_txn(
                session,
                daily_user.id,
                Decimal("500.00"),
                "Food",
                created_at=NOW - timedelta(days=5),
            )
            await _create_txn(
                session,
                daily_user.id,
                Decimal("50.00"),
                "Food",
                created_at=NOW,
            )

            monthly_id = monthly_user.id
            weekly_id = weekly_user.id
            daily_id = daily_user.id

        async with AsyncSessionLocal() as session:
            monthly = await generate_quests_for_user(
                session,
                QuestGenerateRequest(user_id=monthly_id, analysis_days=7),
                now=NOW,
            )
            weekly = await generate_quests_for_user(
                session,
                QuestGenerateRequest(user_id=weekly_id, analysis_days=30),
                now=NOW,
            )
            daily = await generate_quests_for_user(
                session,
                QuestGenerateRequest(user_id=daily_id, analysis_days=30),
                now=NOW,
            )

        cases = (
            (monthly, "monthly", "500.00 of 300.00"),
            (weekly, "weekly", "50.00 of 40.00"),
            (daily, "daily", "50.00 of 40.00"),
        )
        for response, period, spent_and_limit in cases:
            assert len(response.generated) == 1
            item = response.generated[0]
            assert item.trigger == quest_engine.TRIGGER_BUDGET_EXCEEDED
            description = (item.quest.description or "").lower()
            assert f"{period} budget" in description
            assert spent_and_limit in description
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_spending_increase_threshold_and_equivalent_periods():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            at_user = await _create_user(
                session, "AtThreshold", "quest-increase-at@example.com"
            )
            below_user = await _create_user(
                session, "BelowThreshold", "quest-increase-below@example.com"
            )

            # Exactly 25%: 200 in the previous 30-day period, 250 current.
            for amount, days_ago in (
                (Decimal("125.00"), 5),
                (Decimal("125.00"), 4),
            ):
                await _create_txn(
                    session,
                    at_user.id,
                    amount,
                    "Shopping",
                    created_at=NOW - timedelta(days=days_ago),
                )
            for amount, days_ago in (
                (Decimal("100.00"), 40),
                (Decimal("100.00"), 41),
            ):
                await _create_txn(
                    session,
                    at_user.id,
                    amount,
                    "Shopping",
                    created_at=NOW - timedelta(days=days_ago),
                )
            # Outside both comparison windows: must not dilute the increase.
            await _create_txn(
                session,
                at_user.id,
                Decimal("1000.00"),
                "Shopping",
                created_at=NOW - timedelta(days=65),
            )

            # Below threshold: 200 previous, 240 current (20%).
            for amount, days_ago in (
                (Decimal("120.00"), 5),
                (Decimal("120.00"), 4),
            ):
                await _create_txn(
                    session,
                    below_user.id,
                    amount,
                    "Shopping",
                    created_at=NOW - timedelta(days=days_ago),
                )
            for amount, days_ago in (
                (Decimal("100.00"), 40),
                (Decimal("100.00"), 41),
            ):
                await _create_txn(
                    session,
                    below_user.id,
                    amount,
                    "Shopping",
                    created_at=NOW - timedelta(days=days_ago),
                )

            at_id = at_user.id
            below_id = below_user.id

        async with AsyncSessionLocal() as session:
            at_response = await generate_quests_for_user(
                session,
                QuestGenerateRequest(user_id=at_id),
                now=NOW,
            )
            below_response = await generate_quests_for_user(
                session,
                QuestGenerateRequest(user_id=below_id),
                now=NOW,
            )

        assert len(at_response.generated) == 1
        assert (
            at_response.generated[0].trigger
            == quest_engine.TRIGGER_SPENDING_INCREASE
        )

        assert below_response.generated == []
        assert any(
            "no actionable spending signal" in skip.reason
            for skip in below_response.skipped
        )

        async with AsyncSessionLocal() as session:
            start_date = NOW.date() - timedelta(days=29)
            end_date = NOW.date()
            comparison = await compare_with_previous_period(
                session, at_id, start_date, end_date, "Shopping"
            )

        assert comparison["current_total"] == Decimal("250.00")
        assert comparison["previous_total"] == Decimal("200.00")
        assert comparison["change"] == Decimal("50.00")
        assert comparison["change_percent"] == Decimal("25.00")
        assert comparison["increased"] is True
        assert comparison["current_period_start"] == start_date.isoformat()
        assert comparison["current_period_end"] == end_date.isoformat()
        assert comparison["previous_period_start"] == (
            start_date - timedelta(days=30)
        ).isoformat()
        assert comparison["previous_period_end"] == (
            start_date - timedelta(days=1)
        ).isoformat()
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_all_four_modes_with_identical_fixture():
    await _setup_db()
    try:
        modes = (
            FlexiFiMode.LOCK,
            FlexiFiMode.BALANCED,
            FlexiFiMode.FLEX,
            FlexiFiMode.HARDCORE_FLEX,
        )
        results = {}

        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            users = {}
            for index, mode in enumerate(modes):
                user = await _create_user(
                    session,
                    mode.value,
                    f"quest-mode-{index}@example.com",
                    current_mode=mode.value,
                )
                users[mode] = user
                for _ in range(6):
                    await _create_txn(
                        session, user.id, Decimal("200.00"), "Shopping"
                    )

            for mode in modes:
                response = await generate_quests_for_user(
                    session,
                    QuestGenerateRequest(user_id=users[mode].id),
                    now=NOW,
                )
                assert len(response.generated) == 1
                results[mode] = response.generated[0]

        lock = results[FlexiFiMode.LOCK]
        balanced = results[FlexiFiMode.BALANCED]
        flex = results[FlexiFiMode.FLEX]
        hardcore = results[FlexiFiMode.HARDCORE_FLEX]

        assert lock.effective_difficulty == Decimal("2.00")
        assert balanced.effective_difficulty == Decimal("1.00")
        assert flex.effective_difficulty == Decimal("0.75")
        assert hardcore.effective_difficulty == Decimal("0.50")

        # More flexible modes produce an easier (higher) soft cap.
        assert (
            lock.target_daily
            < balanced.target_daily
            < flex.target_daily
            < hardcore.target_daily
        )
        # And a shorter quest.
        assert lock.duration_days > balanced.duration_days
        assert balanced.duration_days >= flex.duration_days
        assert flex.duration_days >= hardcore.duration_days

        # HARDCORE_FLEX is explicitly easier than LOCK.
        assert hardcore.target_daily > lock.target_daily
        assert hardcore.duration_days <= lock.duration_days
        assert hardcore.quest.xp_reward < lock.quest.xp_reward

        # Token rewards stay fixed across modes.
        assert lock.quest.token_reward == 30
        assert balanced.quest.token_reward == 30
        assert flex.quest.token_reward == 30
        assert hardcore.quest.token_reward == 30
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_duplicate_prevention():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Dup", "quest-dup@example.com")
            for _ in range(6):
                await _create_txn(session, user.id, Decimal("200.00"), "Shopping")

        async with AsyncSessionLocal() as session:
            first = await generate_quests_for_user(
                session, QuestGenerateRequest(user_id=user.id), now=NOW
            )
            second = await generate_quests_for_user(
                session, QuestGenerateRequest(user_id=user.id), now=NOW
            )

        assert len(first.generated) == 1
        assert second.generated == []
        assert any(
            "active quest already exists" in skip.reason
            for skip in second.skipped
        )

        async with AsyncSessionLocal() as session:
            stored = (
                await session.execute(select(Quest).where(Quest.user_id == user.id))
            ).scalars().all()
            assert len(stored) == 1
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_cooldown_after_completed_quest():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            cooling_user = await _create_user(
                session, "Cooling", "quest-cooling@example.com"
            )
            old_user = await _create_user(
                session, "Old", "quest-old@example.com"
            )

            for user, age_days in ((cooling_user, 1), (old_user, 5)):
                for _ in range(6):
                    await _create_txn(
                        session, user.id, Decimal("200.00"), "Shopping"
                    )
                quest = Quest(
                    user_id=user.id,
                    boss_id=None,
                    title="Shopping: Set a soft cap for discretionary purchases",
                    description="Previous quest",
                    category="Shopping",
                    token_reward=0,
                    xp_reward=0,
                    status="COMPLETED",
                    start_date=NOW - timedelta(days=age_days + 1),
                    end_date=NOW - timedelta(days=age_days),
                    completed_at=NOW - timedelta(days=age_days),
                )
                quest.created_at = NOW - timedelta(days=age_days)
                session.add(quest)
            await session.commit()

        async with AsyncSessionLocal() as session:
            cooling_response = await generate_quests_for_user(
                session, QuestGenerateRequest(user_id=cooling_user.id), now=NOW
            )
            old_response = await generate_quests_for_user(
                session, QuestGenerateRequest(user_id=old_user.id), now=NOW
            )

        assert cooling_response.generated == []
        assert any(
            "cooldown" in skip.reason for skip in cooling_response.skipped
        )
        assert len(old_response.generated) == 1
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_no_history_returns_no_quests():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Empty", "quest-empty@example.com")

        async with AsyncSessionLocal() as session:
            response = await generate_quests_for_user(
                session, QuestGenerateRequest(user_id=user.id), now=NOW
            )
            filtered = await generate_quests_for_user(
                session,
                QuestGenerateRequest(user_id=user.id, category="Food"),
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
                await session.execute(select(Quest).where(Quest.user_id == user.id))
            ).scalars().all()
            assert stored == []
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_generation_is_deterministic():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            first_user = await _create_user(
                session, "First", "quest-det-1@example.com"
            )
            second_user = await _create_user(
                session, "Second", "quest-det-2@example.com"
            )
            for user in (first_user, second_user):
                for _ in range(6):
                    await _create_txn(
                        session, user.id, Decimal("200.00"), "Shopping"
                    )

        async with AsyncSessionLocal() as session:
            first = await generate_quests_for_user(
                session, QuestGenerateRequest(user_id=first_user.id), now=NOW
            )
            second = await generate_quests_for_user(
                session, QuestGenerateRequest(user_id=second_user.id), now=NOW
            )

        first_item = first.generated[0]
        second_item = second.generated[0]

        assert first_item.template_key == second_item.template_key
        assert first_item.trigger == second_item.trigger
        assert first_item.target_daily == second_item.target_daily
        assert first_item.baseline_daily == second_item.baseline_daily
        assert first_item.duration_days == second_item.duration_days
        assert first_item.effective_difficulty == second_item.effective_difficulty
        assert first_item.quest.title == second_item.quest.title
        assert first_item.quest.description == second_item.quest.description
        assert first_item.quest.token_reward == second_item.quest.token_reward
        assert first_item.quest.xp_reward == second_item.quest.xp_reward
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
                "Preserve",
                "quest-preserve@example.com",
                flex_tokens=42,
                xp=1234,
            )
            await _create_budget(
                session, user.id, "Shopping", monthly_limit=Decimal("1000.00")
            )
            for _ in range(6):
                await _create_txn(session, user.id, Decimal("200.00"), "Shopping")

        async with AsyncSessionLocal() as session:
            await generate_quests_for_user(
                session, QuestGenerateRequest(user_id=user.id), now=NOW
            )

        async with AsyncSessionLocal() as session:
            stored_user = (
                await session.execute(select(User).where(User.id == user.id))
            ).scalars().first()
            transactions = (
                await session.execute(
                    select(Transaction).where(Transaction.user_id == user.id)
                )
            ).scalars().all()
            budgets = (
                await session.execute(
                    select(Budget).where(Budget.user_id == user.id)
                )
            ).scalars().all()
            ledger = (
                await session.execute(
                    select(TokenLedger).where(TokenLedger.user_id == user.id)
                )
            ).scalars().all()
            bosses = (
                await session.execute(
                    select(SpendBoss).where(SpendBoss.user_id == user.id)
                )
            ).scalars().all()

            assert stored_user.flex_tokens == 42
            assert stored_user.xp == 1234
            assert len(transactions) == 6
            assert sum(txn.amount for txn in transactions) == Decimal("1200.00")
            assert len(budgets) == 1
            assert budgets[0].monthly_limit == Decimal("1000.00")
            assert ledger == []
            assert bosses == []
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_generation_links_existing_boss_without_modifying():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Boss", "quest-boss@example.com")
            boss = SpendBoss(
                user_id=user.id,
                name="Shopping Spree",
                category="Shopping",
                max_hp=100,
                current_hp=100,
                status="ACTIVE",
            )
            session.add(boss)
            await session.flush()
            await session.refresh(boss)
            await session.commit()
            boss_id = boss.id

            for _ in range(6):
                await _create_txn(session, user.id, Decimal("200.00"), "Shopping")

        async with AsyncSessionLocal() as session:
            response = await generate_quests_for_user(
                session, QuestGenerateRequest(user_id=user.id), now=NOW
            )

        assert len(response.generated) == 1
        assert response.generated[0].quest.boss_id == boss_id

        async with AsyncSessionLocal() as session:
            stored_boss = (
                await session.execute(
                    select(SpendBoss).where(SpendBoss.user_id == user.id)
                )
            ).scalars().all()
            assert len(stored_boss) == 1
            assert stored_boss[0].current_hp == 100
            assert stored_boss[0].status == "ACTIVE"
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_mode_change_does_not_alter_existing_quest():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Mode", "quest-mode-change@example.com")
            for _ in range(6):
                await _create_txn(session, user.id, Decimal("200.00"), "Shopping")

        async with AsyncSessionLocal() as session:
            response = await generate_quests_for_user(
                session, QuestGenerateRequest(user_id=user.id), now=NOW
            )
            quest_id = response.generated[0].quest.id
            snapshot = response.generated[0].quest.model_dump()

        async with AsyncSessionLocal() as session:
            await change_user_mode(session, user.id, FlexiFiMode.LOCK)

        async with AsyncSessionLocal() as session:
            stored = (
                await session.execute(select(Quest).where(Quest.id == quest_id))
            ).scalars().first()

            assert stored is not None
            assert stored.title == snapshot["title"]
            assert stored.description == snapshot["description"]
            assert stored.token_reward == snapshot["token_reward"]
            assert stored.xp_reward == snapshot["xp_reward"]
            assert stored.status == snapshot["status"]
            assert stored.completed_at is None
            assert stored.start_date is not None
            assert stored.end_date > stored.start_date
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_legacy_mode_reads_as_balanced():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(
                session,
                "Legacy",
                "quest-legacy@example.com",
                current_mode="SAVER",
            )
            for _ in range(6):
                await _create_txn(session, user.id, Decimal("200.00"), "Shopping")

        async with AsyncSessionLocal() as session:
            response = await generate_quests_for_user(
                session, QuestGenerateRequest(user_id=user.id), now=NOW
            )

        assert response.mode == FlexiFiMode.BALANCED
        assert len(response.generated) == 1
        item = response.generated[0]
        assert item.target_daily == Decimal("32.00")
        assert item.duration_days == 7
        assert item.quest.xp_reward == 60
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_requested_category_filter():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Filter", "quest-filter@example.com")
            for _ in range(6):
                await _create_txn(session, user.id, Decimal("300.00"), "Food")
            for _ in range(6):
                await _create_txn(session, user.id, Decimal("200.00"), "Shopping")

        async with AsyncSessionLocal() as session:
            response = await generate_quests_for_user(
                session,
                QuestGenerateRequest(user_id=user.id, category="Shopping"),
                now=NOW,
            )

        assert response.analyzed_categories == ["Shopping"]
        assert len(response.generated) == 1
        assert response.generated[0].quest.category == "Shopping"

        async with AsyncSessionLocal() as session:
            stored = (
                await session.execute(select(Quest).where(Quest.user_id == user.id))
            ).scalars().all()
            assert len(stored) == 1
            assert stored[0].category == "Shopping"
    finally:
        await _teardown_db()


# ---------------------------------------------------------------------------
# API tests
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_api_generate_and_retrieve():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Api", "quest-api@example.com")
            real_now = datetime.now(timezone.utc)
            for _ in range(6):
                await _create_txn(
                    session,
                    user.id,
                    Decimal("200.00"),
                    "Shopping",
                    created_at=real_now - timedelta(days=1),
                )

        async with _client() as client:
            headers = {"X-User-Id": str(user.id)}

            response = await client.post(
                "/api/v1/quests/generate",
                json={"user_id": user.id, "analysis_days": 30},
                headers=headers,
            )
            assert response.status_code == 200, response.text
            payload = response.json()
            assert len(payload["generated"]) == 1
            assert payload["generated"][0]["target_kind"] == "DAILY_SOFT_CAP"
            quest_id = payload["generated"][0]["quest"]["id"]

            listing = await client.get("/api/v1/quests", headers=headers)
            assert listing.status_code == 200, listing.text
            assert listing.json()["total"] == 1

            active = await client.get(
                f"/api/v1/quests/active/{user.id}", headers=headers
            )
            assert active.status_code == 200, active.text
            assert len(active.json()) == 1

            single = await client.get(
                f"/api/v1/quests/{quest_id}", headers=headers
            )
            assert single.status_code == 200, single.text
            assert single.json()["id"] == quest_id

            contract = await client.get(
                f"/api/v1/quests/{quest_id}/reward-contract", headers=headers
            )
            assert contract.status_code == 200, contract.text
            contract_data = contract.json()
            assert contract_data["reference_type"] == "quest"
            assert contract_data["reference_id"] == quest_id
            assert contract_data["eligible_for_award"] is False
            assert contract_data["already_awarded"] is False

            templates = await client.get("/api/v1/quests/templates")
            assert templates.status_code == 200, templates.text
            assert len(templates.json()) >= 8
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_api_identity_and_cross_user_protection():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            owner = await _create_user(session, "Owner", "quest-owner@example.com")
            other = await _create_user(session, "Other", "quest-other@example.com")
            for _ in range(6):
                await _create_txn(session, owner.id, Decimal("200.00"), "Shopping")

        async with AsyncSessionLocal() as session:
            response = await generate_quests_for_user(
                session, QuestGenerateRequest(user_id=owner.id), now=NOW
            )
            quest_id = response.generated[0].quest.id

        owner_headers = {"X-User-Id": str(owner.id)}
        other_headers = {"X-User-Id": str(other.id)}

        async with _client() as client:
            # Missing identity.
            response = await client.post(
                "/api/v1/quests/generate", json={"user_id": owner.id}
            )
            assert response.status_code == 401, response.text

            # Cross-user generation.
            response = await client.post(
                "/api/v1/quests/generate",
                json={"user_id": owner.id},
                headers=other_headers,
            )
            assert response.status_code == 403, response.text

            # Cross-user listing.
            response = await client.get(
                f"/api/v1/quests?user_id={owner.id}", headers=other_headers
            )
            assert response.status_code == 403, response.text

            # Cross-user reads.
            response = await client.get(
                f"/api/v1/quests/{quest_id}", headers=other_headers
            )
            assert response.status_code == 403, response.text

            response = await client.get(
                f"/api/v1/quests/active/{owner.id}", headers=other_headers
            )
            assert response.status_code == 403, response.text

            response = await client.get(
                f"/api/v1/quests/{quest_id}/reward-contract",
                headers=other_headers,
            )
            assert response.status_code == 403, response.text

            # Missing user.
            response = await client.post(
                "/api/v1/quests/generate",
                json={"user_id": 999999},
                headers={"X-User-Id": "999999"},
            )
            assert response.status_code == 404, response.text

            # Missing quest.
            response = await client.get(
                "/api/v1/quests/999999", headers=owner_headers
            )
            assert response.status_code == 404, response.text

            # Invalid request values.
            response = await client.post(
                "/api/v1/quests/generate",
                json={"user_id": owner.id, "analysis_days": 3},
                headers=owner_headers,
            )
            assert response.status_code == 422, response.text

            response = await client.get(
                "/api/v1/quests?status=INVALID", headers=owner_headers
            )
            assert response.status_code == 422, response.text
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_api_pagination_and_filters():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(session, "Page", "quest-page@example.com")
            for index, category in enumerate(("Shopping", "Shopping", "Food")):
                quest = Quest(
                    user_id=user.id,
                    boss_id=None,
                    title=f"Quest {index}",
                    description="Fixture quest",
                    category=category,
                    token_reward=0,
                    xp_reward=0,
                    status="ACTIVE",
                    start_date=NOW,
                    end_date=NOW + timedelta(days=7),
                    completed_at=None,
                )
                session.add(quest)
            await session.commit()

        headers = {"X-User-Id": str(user.id)}

        async with _client() as client:
            first_page = await client.get(
                "/api/v1/quests?page=1&page_size=2", headers=headers
            )
            assert first_page.status_code == 200, first_page.text
            assert first_page.json()["total"] == 3
            assert len(first_page.json()["quests"]) == 2

            second_page = await client.get(
                "/api/v1/quests?page=2&page_size=2", headers=headers
            )
            assert second_page.status_code == 200, second_page.text
            assert len(second_page.json()["quests"]) == 1

            active = await client.get(
                "/api/v1/quests?status=ACTIVE", headers=headers
            )
            assert active.status_code == 200, active.text
            assert active.json()["total"] == 3

            completed = await client.get(
                "/api/v1/quests?status=COMPLETED", headers=headers
            )
            assert completed.status_code == 200, completed.text
            assert completed.json()["total"] == 0

            shopping = await client.get(
                "/api/v1/quests?category=Shopping", headers=headers
            )
            assert shopping.status_code == 200, shopping.text
            assert shopping.json()["total"] == 2
    finally:
        await _teardown_db()


@pytest.mark.asyncio
async def test_api_reward_contract_reflects_ledger_without_awarding():
    await _setup_db()
    try:
        async with AsyncSessionLocal() as session:
            await _clean_all(session)
            user = await _create_user(
                session,
                "Reward",
                "quest-reward@example.com",
                flex_tokens=7,
                xp=11,
            )
            quest = Quest(
                user_id=user.id,
                boss_id=None,
                title="Completed fixture quest",
                description="Fixture",
                category="Shopping",
                token_reward=30,
                xp_reward=60,
                status="COMPLETED",
                start_date=NOW - timedelta(days=7),
                end_date=NOW,
                completed_at=NOW,
            )
            session.add(quest)
            await session.flush()
            await session.refresh(quest)
            await session.commit()
            quest_id = quest.id

        headers = {"X-User-Id": str(user.id)}

        async with _client() as client:
            response = await client.get(
                f"/api/v1/quests/{quest_id}/reward-contract", headers=headers
            )
            assert response.status_code == 200, response.text
            assert response.json()["eligible_for_award"] is True
            assert response.json()["already_awarded"] is False

        async with AsyncSessionLocal() as session:
            session.add(
                TokenLedger(
                    user_id=user.id,
                    amount=30,
                    transaction_type="EARN",
                    reason="Quest completion",
                    reference_type="quest",
                    reference_id=quest_id,
                )
            )
            await session.commit()

        async with _client() as client:
            response = await client.get(
                f"/api/v1/quests/{quest_id}/reward-contract", headers=headers
            )
            assert response.status_code == 200, response.text
            assert response.json()["eligible_for_award"] is False
            assert response.json()["already_awarded"] is True

        async with AsyncSessionLocal() as session:
            stored = (
                await session.execute(select(User).where(User.id == user.id))
            ).scalars().first()
            assert stored.flex_tokens == 7
            assert stored.xp == 11
    finally:
        await _teardown_db()


