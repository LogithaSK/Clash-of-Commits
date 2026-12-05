"""Adaptive Financial Quest service layer.

Orchestrates existing SpendSense calculations, the user's FlexiFi mode, and the
pure quest engine. This layer is the only place that persists quests.

Financial safety: this module never modifies transactions, budgets, users,
Spend Bosses, token ledger entries, ``User.flex_tokens``, or ``User.xp``. It
only inserts new ``Quest`` rows.
"""

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional, Sequence

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.engines import quest as quest_engine
from app.engines.spendsense import (
    calculate_budget_utilization,
    calculate_category_wise_expenses,
    calculate_total_expenses,
    compare_with_previous_period,
    generate_insights,
    get_expense_transactions,
)
from app.models.budget import Budget
from app.models.quest import Quest, QuestStatus
from app.models.spend_boss import BossStatus, SpendBoss
from app.models.token_ledger import LedgerTransactionType, TokenLedger
from app.models.user import User
from app.schemas.quest import (
    QuestGenerateRequest,
    QuestGenerationItem,
    QuestGenerationResponse,
    QuestResponse,
    QuestRewardContractResponse,
    QuestSkip,
)
from app.schemas.spendsense import BudgetStatusResponse
from app.services.flexifi_service import get_user_current_mode


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _normalize_now(now: Optional[datetime] = None) -> datetime:
    """Return a timezone-aware UTC instant, defaulting to the current time."""
    if now is None:
        return datetime.now(timezone.utc)
    if now.tzinfo is None:
        return now.replace(tzinfo=timezone.utc)
    return now.astimezone(timezone.utc)


async def _get_user_or_404(session: AsyncSession, user_id: int) -> User:
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalars().first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with id {user_id} not found.",
        )
    return user


async def _categories_with_budgets(
    session: AsyncSession, user_id: int
) -> set[str]:
    """Return categories that have at least one configured budget limit."""
    result = await session.execute(select(Budget).where(Budget.user_id == user_id))
    categories: set[str] = set()
    for budget in result.scalars().all():
        limits = (budget.daily_limit, budget.weekly_limit, budget.monthly_limit)
        if any(limit is not None for limit in limits):
            categories.add(budget.category)
    return categories


async def _build_budget_signal(
    session: AsyncSession,
    user_id: int,
    category: str,
    end_date: date,
) -> Optional[BudgetStatusResponse]:
    """Build a period-matched budget signal using existing SpendSense calls.

    Spending is measured over a window whose length matches each configured
    budget period, ending on ``end_date``. A monthly limit is therefore never
    compared against an unrelated analysis-window total.
    """
    statuses = []
    for period in quest_engine.BUDGET_PERIOD_ORDER:
        window_days = quest_engine.BUDGET_PERIOD_DAYS[period]
        window_start = end_date - timedelta(days=window_days - 1)
        spent = await calculate_total_expenses(
            session, user_id, window_start, end_date, category
        )
        budget_status = await calculate_budget_utilization(
            session, user_id, category, spent, period=period
        )
        if budget_status.status != "NO_BUDGET_SET":
            statuses.append(budget_status)
    return quest_engine.select_budget_signal(statuses)


async def build_period_matched_budget_signal(
    session: AsyncSession,
    user_id: int,
    category: str,
    end_date: date,
) -> Optional[BudgetStatusResponse]:
    """Public wrapper for the Phase 6 period-matched budget signal.

    The Spend Boss Engine reuses this so budget-period matching is implemented
    once. It does not recalculate or change any financial formula.
    """
    return await _build_budget_signal(session, user_id, category, end_date)


async def _load_quest_snapshots(
    session: AsyncSession,
    user_id: int,
    categories: Optional[Sequence[str]] = None,
) -> tuple[quest_engine.QuestSnapshot, ...]:
    """Load lightweight read-only quest views for duplicate checks."""
    statement = select(Quest).where(Quest.user_id == user_id)
    if categories:
        statement = statement.where(Quest.category.in_(list(categories)))
    rows = (await session.execute(statement)).scalars().all()
    return tuple(
        quest_engine.QuestSnapshot(
            category=quest.category,
            title=quest.title,
            status=quest.status,
            created_at=quest.created_at,
            end_date=quest.end_date,
        )
        for quest in rows
    )


async def _get_active_boss_id(
    session: AsyncSession, user_id: int, category: str
) -> Optional[int]:
    """Return an existing ACTIVE Spend Boss id for a category, if any.

    This only reads bosses. It never creates or modifies a Spend Boss or HP.
    """
    statement = (
        select(SpendBoss)
        .where(
            SpendBoss.user_id == user_id,
            func.lower(SpendBoss.category) == category.strip().lower(),
            SpendBoss.status == BossStatus.ACTIVE.value,
        )
        .order_by(SpendBoss.id.asc())
    )
    boss = (await session.execute(statement)).scalars().first()
    return boss.id if boss is not None else None


async def _persist_candidates(
    session: AsyncSession,
    user_id: int,
    candidates: Sequence[quest_engine.QuestCandidate],
    now: datetime,
) -> list[tuple[Quest, quest_engine.QuestCandidate]]:
    """Persist a generated batch in a single transaction."""
    if not candidates:
        return []

    persisted: list[tuple[Quest, quest_engine.QuestCandidate]] = []
    try:
        for candidate in candidates:
            boss_id = await _get_active_boss_id(
                session, user_id, candidate.category
            )
            quest = Quest(
                user_id=user_id,
                boss_id=boss_id,
                title=candidate.title,
                description=candidate.description,
                category=candidate.category,
                token_reward=candidate.token_reward,
                xp_reward=candidate.xp_reward,
                status=QuestStatus.ACTIVE.value,
                start_date=now,
                end_date=now + timedelta(days=candidate.duration_days),
                completed_at=None,
            )
            session.add(quest)
            persisted.append((quest, candidate))
        await session.flush()
        await session.commit()
        for quest, _ in persisted:
            await session.refresh(quest)
    except Exception:
        await session.rollback()
        raise
    return persisted


# ---------------------------------------------------------------------------
# Generation
# ---------------------------------------------------------------------------
async def generate_quests_for_user(
    session: AsyncSession,
    request: QuestGenerateRequest,
    *,
    now: Optional[datetime] = None,
) -> QuestGenerationResponse:
    """Generate feasible quests for a user and persist them.

    Generation is deterministic for identical inputs and an injected ``now``.
    It never awards tokens or XP and never changes financial records.
    """
    current = _normalize_now(now)
    await _get_user_or_404(session, request.user_id)
    mode = await get_user_current_mode(session, request.user_id)

    end_date = current.date()
    start_date = end_date - timedelta(days=request.analysis_days - 1)

    category_totals = await calculate_category_wise_expenses(
        session, request.user_id, start_date, end_date
    )
    transactions = await get_expense_transactions(
        session, request.user_id, start_date, end_date
    )
    category_counts: dict[str, int] = defaultdict(int)
    for transaction in transactions:
        category_counts[transaction.category] += 1

    total_expenses = sum(category_totals.values(), Decimal("0"))
    insights = await generate_insights(
        session,
        request.user_id,
        start_date,
        end_date,
        category_totals,
        total_expenses,
        len(transactions),
    )

    high_spending = frozenset(
        insight.category
        for insight in insights
        if insight.category and insight.title == quest_engine.INSIGHT_HIGH_SPENDING
    )
    repeated = frozenset(
        insight.category
        for insight in insights
        if insight.category
        and insight.title == quest_engine.INSIGHT_REPEATED_SPENDING
    )

    increase: set[str] = set()
    for category in category_totals:
        comparison = await compare_with_previous_period(
            session, request.user_id, start_date, end_date, category
        )
        if (
            comparison["increased"]
            and comparison["previous_total"] > 0
            and comparison["change_percent"]
            >= quest_engine.SPENDING_INCREASE_THRESHOLD_PERCENT
        ):
            increase.add(category)

    budget_signal: dict[str, BudgetStatusResponse] = {}
    budgeted_categories = await _categories_with_budgets(session, request.user_id)
    for category in category_totals:
        if category not in budgeted_categories:
            continue
        signal = await _build_budget_signal(
            session, request.user_id, category, end_date
        )
        if signal is not None:
            budget_signal[category] = signal

    requested = (
        quest_engine.normalize_category(request.category)
        if request.category
        else None
    )
    analyzed = sorted(
        category
        for category in category_totals
        if requested is None
        or quest_engine.normalize_category(category) == requested
    )

    existing = await _load_quest_snapshots(
        session, request.user_id, analyzed or None
    )

    context = quest_engine.QuestGenerationContext(
        user_id=request.user_id,
        mode=mode,
        category_totals=dict(category_totals),
        category_counts=dict(category_counts),
        budget_signal=budget_signal,
        high_spending_categories=high_spending,
        repeated_categories=repeated,
        increase_categories=frozenset(increase),
        existing_quests=existing,
        now=current,
        analysis_start=start_date,
        analysis_end=end_date,
        analysis_days=request.analysis_days,
        requested_category=requested,
    )

    plan = quest_engine.generate_quest_plan(context)
    skipped: list[quest_engine.QuestSkip] = list(plan.skipped)

    if requested is not None and not analyzed:
        skipped.append(
            quest_engine.QuestSkip(
                category=request.category.strip() if request.category else requested,
                reason="no expense history in the analysis window",
            )
        )

    # Re-check duplicates immediately before persistence. These checks are
    # application-level only and do not guarantee concurrency-safe uniqueness.
    candidates: list[quest_engine.QuestCandidate] = []
    if plan.candidates:
        latest = await _load_quest_snapshots(
            session,
            request.user_id,
            [candidate.category for candidate in plan.candidates],
        )
        for candidate in plan.candidates:
            reason = quest_engine.find_duplicate_reason(
                candidate,
                latest,
                current,
                quest_engine.DEFAULT_COOLDOWN_DAYS,
            )
            if reason is not None:
                skipped.append(
                    quest_engine.QuestSkip(
                        category=candidate.category, reason=reason
                    )
                )
            else:
                candidates.append(candidate)

    persisted = await _persist_candidates(
        session, request.user_id, candidates, current
    )

    generated = [
        QuestGenerationItem(
            quest=QuestResponse.model_validate(quest),
            template_key=candidate.template_key,
            trigger=candidate.trigger,
            target_kind=candidate.target_kind,
            baseline_daily=candidate.baseline_daily,
            target_daily=candidate.target_daily,
            effective_difficulty=candidate.effective_difficulty,
            duration_days=candidate.duration_days,
        )
        for quest, candidate in persisted
    ]

    return QuestGenerationResponse(
        user_id=request.user_id,
        mode=mode,
        analysis_start=start_date,
        analysis_end=end_date,
        generated=generated,
        skipped=[
            QuestSkip(category=item.category, reason=item.reason)
            for item in skipped
        ],
        analyzed_categories=analyzed,
    )


# ---------------------------------------------------------------------------
# Retrieval
# ---------------------------------------------------------------------------
async def get_user_quests(
    session: AsyncSession,
    user_id: int,
    *,
    quest_status: Optional[str] = None,
    category: Optional[str] = None,
    active_only: bool = False,
    now: Optional[datetime] = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Quest], int]:
    """Return a filtered, paginated list of a user's quests."""
    await _get_user_or_404(session, user_id)

    statement = select(Quest).where(Quest.user_id == user_id)

    if quest_status is not None:
        normalized_status = quest_status.strip().upper()
        valid_statuses = {item.value for item in QuestStatus}
        if normalized_status not in valid_statuses:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="status must be ACTIVE, COMPLETED, or FAILED.",
            )
        statement = statement.where(Quest.status == normalized_status)

    if category:
        statement = statement.where(
            func.lower(Quest.category) == category.strip().lower()
        )

    if active_only:
        current = _normalize_now(now)
        statement = statement.where(
            Quest.status == QuestStatus.ACTIVE.value,
            Quest.end_date >= current,
        )

    total = int(
        (
            await session.execute(
                select(func.count()).select_from(statement.subquery())
            )
        ).scalar_one()
    )

    page = max(1, page)
    page_size = max(1, min(page_size, 100))
    statement = (
        statement.order_by(Quest.created_at.desc(), Quest.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = (await session.execute(statement)).scalars().all()
    return list(rows), total


async def get_active_quests(
    session: AsyncSession,
    user_id: int,
    *,
    now: Optional[datetime] = None,
) -> list[Quest]:
    """Return a user's currently active, unexpired quests."""
    await _get_user_or_404(session, user_id)
    current = _normalize_now(now)
    statement = (
        select(Quest)
        .where(
            Quest.user_id == user_id,
            Quest.status == QuestStatus.ACTIVE.value,
            Quest.end_date >= current,
        )
        .order_by(Quest.end_date.asc(), Quest.id.asc())
    )
    return list((await session.execute(statement)).scalars().all())


async def get_quest_by_id(
    session: AsyncSession, quest_id: int, current_user_id: int
) -> Quest:
    """Fetch a quest, enforcing ownership."""
    quest = (
        await session.execute(select(Quest).where(Quest.id == quest_id))
    ).scalars().first()
    if quest is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Quest with id {quest_id} not found.",
        )
    if quest.user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot view another user's quest.",
        )
    return quest


async def get_quest_reward_contract(
    session: AsyncSession, quest_id: int, current_user_id: int
) -> QuestRewardContractResponse:
    """Return a read-only reward contract for a quest.

    This performs no writes. Eligibility is only reported when the quest is
    COMPLETED, has a completion timestamp, and no matching EARN ledger entry
    exists.
    """
    quest = await get_quest_by_id(session, quest_id, current_user_id)

    existing_award = (
        await session.execute(
            select(TokenLedger.id).where(
                TokenLedger.user_id == quest.user_id,
                TokenLedger.transaction_type
                == LedgerTransactionType.EARN.value,
                TokenLedger.reference_type == "quest",
                TokenLedger.reference_id == quest.id,
            )
        )
    ).first()

    contract = quest_engine.build_quest_reward_contract(
        quest_id=quest.id,
        user_id=quest.user_id,
        token_reward=quest.token_reward,
        xp_reward=quest.xp_reward,
        status=quest.status,
        completed_at=quest.completed_at,
        already_awarded=existing_award is not None,
    )
    return QuestRewardContractResponse(**contract)

