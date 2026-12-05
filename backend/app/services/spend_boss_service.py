"""Spend Boss service layer.

Orchestrates existing SpendSense calculations, the user's FlexiFi mode, the
Phase 6 Quest Engine, and the pure Spend Boss engine. This is the only place
that persists bosses and boss damage.

Financial safety: this module never modifies transactions, budgets, users,
``User.flex_tokens``, ``User.xp``, quest rewards, quest completion state, or
TokenLedger entries. It only writes ``SpendBoss`` rows, ``BossDamageRecord``
rows, and the existing ``Quest.boss_id`` link.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.engines import quest as quest_engine
from app.engines import spend_boss as boss_engine
from app.engines.flexifi import ALERT_LEVEL_HIGH, calculate_alert_level
from app.engines.spendsense import (
    calculate_category_wise_expenses,
    generate_insights,
    get_expense_transactions,
)
from app.models.boss_damage import BossDamageRecord
from app.models.quest import Quest, QuestStatus
from app.models.spend_boss import BossStatus, SpendBoss
from app.models.user import User
from app.schemas.flexifi import FlexiFiMode
from app.schemas.spend_boss import (
    BossDamageResponse,
    BossGenerateRequest,
    BossGenerationItem,
    BossGenerationResponse,
    BossSkip,
    LinkedQuestSummary,
    SpendBossDetailResponse,
    SpendBossResponse,
)
from app.services.flexifi_service import get_user_current_mode
from app.services.quest_service import build_period_matched_budget_signal


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _normalize_now(now: Optional[datetime] = None) -> datetime:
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


async def _get_quest_or_404(session: AsyncSession, quest_id: int) -> Quest:
    result = await session.execute(select(Quest).where(Quest.id == quest_id))
    quest = result.scalars().first()
    if quest is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Quest with id {quest_id} not found.",
        )
    return quest


async def _get_active_boss_categories(
    session: AsyncSession, user_id: int
) -> set[str]:
    rows = (
        await session.execute(
            select(SpendBoss.category).where(
                SpendBoss.user_id == user_id,
                SpendBoss.status == BossStatus.ACTIVE.value,
            )
        )
    ).scalars().all()
    return {quest_engine.normalize_category(category) for category in rows}


@dataclass(frozen=True)
class _BossCandidate:
    category: str
    hp: int
    trigger: str


# ---------------------------------------------------------------------------
# Generation
# ---------------------------------------------------------------------------
async def generate_bosses_for_user(
    session: AsyncSession,
    request: BossGenerateRequest,
    *,
    now: Optional[datetime] = None,
) -> BossGenerationResponse:
    """Generate deterministic bosses from real spending signals.

    Only explicitly discretionary categories are eligible. A category must
    also show a meaningful concern: an exceeded budget, a mode-aware high
    budget alert, or a structured WARNING/CRITICAL SpendSense insight.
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
    counts: dict[str, int] = defaultdict(int)
    for transaction in transactions:
        counts[transaction.category] += 1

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

    active_categories = await _get_active_boss_categories(session, request.user_id)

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

    candidates: list[_BossCandidate] = []
    skipped: list[BossSkip] = []

    for category in analyzed:
        if not boss_engine.is_boss_eligible_category(category):
            skipped.append(
                BossSkip(
                    category=category,
                    reason=(
                        "essential-sensitive category is protected from boss "
                        "generation"
                    ),
                )
            )
            continue

        if quest_engine.normalize_category(category) in active_categories:
            skipped.append(
                BossSkip(
                    category=category,
                    reason="active boss already exists for this category",
                )
            )
            continue

        if (
            category_totals.get(category, Decimal("0")) <= 0
            or counts.get(category, 0) == 0
        ):
            skipped.append(
                BossSkip(
                    category=category,
                    reason="no expense history in the analysis window",
                )
            )
            continue

        signal = await build_period_matched_budget_signal(
            session, request.user_id, category, end_date
        )
        severity = boss_engine.get_insight_severity_for_category(insights, category)
        alert_level = None
        if signal is not None and signal.utilization_percent is not None:
            alert_level = calculate_alert_level(
                signal.utilization_percent, mode, is_essential_expense=False
            )

        if signal is not None and signal.status == "EXCEEDED":
            trigger = boss_engine.TRIGGER_BUDGET_EXCEEDED
        elif alert_level == ALERT_LEVEL_HIGH:
            trigger = boss_engine.TRIGGER_BUDGET_ALERT
        elif severity in ("WARNING", "CRITICAL"):
            trigger = boss_engine.TRIGGER_SPEND_INSIGHT
        else:
            skipped.append(
                BossSkip(
                    category=category,
                    reason="no meaningful financial concern",
                )
            )
            continue

        hp = boss_engine.calculate_boss_hp(
            category_total=category_totals[category],
            budget_utilization_percent=(
                signal.utilization_percent if signal is not None else None
            ),
            transaction_count=counts.get(category, 0),
            insight_severity=severity,
            is_essential_sensitive=False,
            analysis_days=request.analysis_days,
        )
        candidates.append(
            _BossCandidate(category=category, hp=hp, trigger=trigger)
        )

    if requested is not None and not analyzed:
        skipped.append(
            BossSkip(
                category=request.category.strip() if request.category else requested,
                reason="no expense history in the analysis window",
            )
        )

    # Re-check duplicates immediately before persistence. This closes the gap
    # between the initial read and the write. The check is still application
    # level: two truly concurrent requests could both pass it. A database
    # unique index on (user_id, normalized category, ACTIVE) would be needed
    # for a hard guarantee; that schema change is intentionally deferred.
    if candidates:
        latest_active = await _get_active_boss_categories(session, request.user_id)
        confirmed: list[_BossCandidate] = []
        for candidate in candidates:
            if quest_engine.normalize_category(candidate.category) in latest_active:
                skipped.append(
                    BossSkip(
                        category=candidate.category,
                        reason="active boss already exists for this category",
                    )
                )
            else:
                confirmed.append(candidate)
        candidates = confirmed

    persisted = await _persist_bosses(session, request.user_id, candidates)

    return BossGenerationResponse(
        user_id=request.user_id,
        mode=mode,
        analysis_start=start_date,
        analysis_end=end_date,
        generated=[
            BossGenerationItem(
                boss=SpendBossResponse.model_validate(boss),
                trigger=candidate.trigger,
            )
            for boss, candidate in persisted
        ],
        skipped=skipped,
        analyzed_categories=analyzed,
    )


async def _link_active_quests(
    session: AsyncSession, user_id: int, category: str, boss_id: int
) -> None:
    """Link existing unlinked ACTIVE quests for a category to a new boss.

    This is the Phase 6 integration point. It never changes quest rewards,
    status, or completion state.
    """
    statement = (
        select(Quest)
        .where(
            Quest.user_id == user_id,
            func.lower(Quest.category) == category.strip().lower(),
            Quest.boss_id.is_(None),
            Quest.status == QuestStatus.ACTIVE.value,
        )
        .order_by(Quest.id.asc())
    )
    quests = (await session.execute(statement)).scalars().all()
    for quest in quests:
        quest.boss_id = boss_id


async def _persist_bosses(
    session: AsyncSession,
    user_id: int,
    candidates: list[_BossCandidate],
) -> list[tuple[SpendBoss, _BossCandidate]]:
    """Persist a generated boss batch in a single transaction."""
    if not candidates:
        return []

    persisted: list[tuple[SpendBoss, _BossCandidate]] = []
    try:
        for candidate in candidates:
            boss = SpendBoss(
                user_id=user_id,
                name=boss_engine.generate_boss_name(candidate.category),
                category=candidate.category,
                max_hp=candidate.hp,
                current_hp=candidate.hp,
                status=BossStatus.ACTIVE.value,
            )
            session.add(boss)
            await session.flush()
            await _link_active_quests(
                session, user_id, candidate.category, boss.id
            )
            persisted.append((boss, candidate))
        await session.commit()
        for boss, _ in persisted:
            await session.refresh(boss)
    except Exception:
        await session.rollback()
        raise
    return persisted


# ---------------------------------------------------------------------------
# Retrieval
# ---------------------------------------------------------------------------
async def get_user_bosses(
    session: AsyncSession,
    user_id: int,
    *,
    boss_status: Optional[str] = None,
    category: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[SpendBoss], int]:
    """Return a filtered, paginated list of a user's Spend Bosses."""
    await _get_user_or_404(session, user_id)

    statement = select(SpendBoss).where(SpendBoss.user_id == user_id)

    if boss_status is not None:
        normalized_status = boss_status.strip().upper()
        valid_statuses = {item.value for item in BossStatus}
        if normalized_status not in valid_statuses:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="status must be ACTIVE or DEFEATED.",
            )
        statement = statement.where(SpendBoss.status == normalized_status)

    if category:
        statement = statement.where(
            func.lower(SpendBoss.category) == category.strip().lower()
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
        statement.order_by(SpendBoss.created_at.desc(), SpendBoss.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = (await session.execute(statement)).scalars().all()
    return list(rows), total


async def get_boss_by_id(
    session: AsyncSession, boss_id: int, current_user_id: int
) -> SpendBoss:
    """Fetch a boss, enforcing ownership."""
    boss = (
        await session.execute(select(SpendBoss).where(SpendBoss.id == boss_id))
    ).scalars().first()
    if boss is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Spend Boss with id {boss_id} not found.",
        )
    if boss.user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot view another user's Spend Boss.",
        )
    return boss


async def get_boss_detail(
    session: AsyncSession, boss_id: int, current_user_id: int
) -> SpendBossDetailResponse:
    """Return boss details with supportive copy and linked quest summaries.

    This performs no writes and does not change quest state or rewards.
    """
    boss = await get_boss_by_id(session, boss_id, current_user_id)

    linked = (
        await session.execute(
            select(Quest)
            .where(Quest.boss_id == boss.id, Quest.user_id == boss.user_id)
            .order_by(Quest.id.asc())
        )
    ).scalars().all()

    is_protected = not boss_engine.is_boss_eligible_category(boss.category)
    return SpendBossDetailResponse(
        id=boss.id,
        user_id=boss.user_id,
        name=boss.name,
        category=boss.category,
        max_hp=boss.max_hp,
        current_hp=boss.current_hp,
        status=boss.status,
        created_at=boss.created_at,
        updated_at=boss.updated_at,
        description=boss_engine.generate_boss_description(
            boss.category,
            boss.max_hp,
            is_essential_sensitive=is_protected,
        ),
        recommendations=boss_engine.get_boss_recommendations(
            boss.category,
            is_essential_sensitive=is_protected,
        ),
        linked_quests=[
            LinkedQuestSummary.model_validate(quest) for quest in linked
        ],
    )


# ---------------------------------------------------------------------------
# Damage application
# ---------------------------------------------------------------------------
def _damage_response(
    *,
    boss: SpendBoss,
    quest_id: int,
    damage_applied: int,
    previous_hp: int,
    mode: FlexiFiMode,
    applied: bool,
    already_applied: bool,
    message: str,
) -> BossDamageResponse:
    """Build a consistent damage response from current boss state."""
    return BossDamageResponse(
        boss_id=boss.id,
        quest_id=quest_id,
        damage_applied=damage_applied,
        previous_hp=previous_hp,
        remaining_hp=boss.current_hp,
        status=boss.status,
        defeated=boss.status == BossStatus.DEFEATED.value,
        already_applied=already_applied,
        applied=applied,
        mode=mode,
        message=message,
    )


async def apply_quest_damage(
    session: AsyncSession,
    boss_id: int,
    quest_id: int,
    current_user_id: int,
) -> BossDamageResponse:
    """Apply damage from one completed, linked quest to one boss.

    Rules enforced here:

    * The boss and quest must belong to the caller.
    * The quest must be linked to the specified boss.
    * The quest must be COMPLETED.
    * A defeated boss never receives more damage.
    * A quest can deal damage at most once, enforced by a unique constraint on
      ``BossDamageRecord.quest_id``.

    No quest status, reward, token, XP, ledger, transaction, or budget value is
    changed.
    """
    boss = await get_boss_by_id(session, boss_id, current_user_id)
    quest = await _get_quest_or_404(session, quest_id)

    if quest.user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot apply another user's quest to a Spend Boss.",
        )

    mode = await get_user_current_mode(session, current_user_id)

    if quest.boss_id != boss.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Quest is not linked to this Spend Boss.",
        )

    existing_record = (
        await session.execute(
            select(BossDamageRecord).where(
                BossDamageRecord.quest_id == quest.id
            )
        )
    ).scalars().first()
    if existing_record is not None:
        return _damage_response(
            boss=boss,
            quest_id=quest.id,
            damage_applied=0,
            previous_hp=boss.current_hp,
            mode=mode,
            applied=False,
            already_applied=True,
            message=(
                "Damage from this quest has already been applied; "
                "no additional damage was dealt."
            ),
        )

    if quest.status != QuestStatus.COMPLETED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Quest must be COMPLETED before it can damage a Spend Boss.",
        )

    if boss.status == BossStatus.DEFEATED.value:
        return _damage_response(
            boss=boss,
            quest_id=quest.id,
            damage_applied=0,
            previous_hp=boss.current_hp,
            mode=mode,
            applied=False,
            already_applied=False,
            message="This Spend Boss is already defeated and cannot take more damage.",
        )

    base_damage = boss_engine.get_quest_base_damage(quest)
    damage = boss_engine.calculate_boss_damage(base_damage, mode)
    previous_hp = boss.current_hp
    remaining_hp = boss_engine.calculate_remaining_hp(previous_hp, damage)
    new_status = boss_engine.determine_boss_status(remaining_hp)

    boss.current_hp = remaining_hp
    boss.status = new_status
    record = BossDamageRecord(
        boss_id=boss.id,
        quest_id=quest.id,
        user_id=current_user_id,
        damage=damage,
        mode=mode.value,
        remaining_hp=remaining_hp,
        boss_status=new_status,
    )
    session.add(record)

    try:
        await session.commit()
    except IntegrityError:
        # A concurrent request inserted the damage record first. Roll back so
        # the HP update is not double-counted, then report idempotently.
        await session.rollback()
        await session.refresh(boss)
        return _damage_response(
            boss=boss,
            quest_id=quest.id,
            damage_applied=0,
            previous_hp=boss.current_hp,
            mode=mode,
            applied=False,
            already_applied=True,
            message=(
                "Damage from this quest has already been applied; "
                "no additional damage was dealt."
            ),
        )
    except Exception:
        await session.rollback()
        raise

    await session.refresh(boss)
    if damage == 0:
        message = (
            "No damage was applied because the current FlexiFi mode has a "
            "zero boss-damage multiplier."
        )
    elif new_status == BossStatus.DEFEATED.value:
        message = "Spend Boss defeated!"
    else:
        message = "Damage applied."

    return _damage_response(
        boss=boss,
        quest_id=quest.id,
        damage_applied=damage,
        previous_hp=previous_hp,
        mode=mode,
        applied=True,
        already_applied=False,
        message=message,
    )
