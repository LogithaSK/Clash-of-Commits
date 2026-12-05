"""Budget management service layer.

Database access and ownership enforcement live here; utilization math is
delegated to the existing SpendSense engine so budget status stays consistent
with the rest of the application.

Identity note: the caller id passed to these functions comes from the temporary
``X-User-Id`` demo mechanism (see :mod:`app.core.identity`). It is not
authentication; the ownership checks below only mirror the rest of the app.
"""

from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional, Sequence

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.engines.quest import BUDGET_PERIOD_DAYS, normalize_category
from app.engines.spendsense import compute_budget_status, get_expense_transactions
from app.models.budget import Budget
from app.models.user import User
from app.schemas.budget import BudgetCreate, BudgetStatusItem, BudgetUpdate

LIMIT_FIELDS = ("daily_limit", "weekly_limit", "monthly_limit")

# Ordering used to collapse per-period statuses into one overall status.
_STATUS_PRIORITY = {
    "NO_BUDGET_SET": 0,
    "WITHIN_LIMIT": 1,
    "APPROACHING_LIMIT": 2,
    "EXCEEDED": 3,
}


def _quantize(value: Decimal) -> Decimal:
    """Round a Decimal to 2 decimal places (currency precision)."""
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


async def _get_user_or_404(session: AsyncSession, user_id: int) -> User:
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalars().first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with id {user_id} not found.",
        )
    return user


async def _get_budget_or_404(session: AsyncSession, budget_id: int) -> Budget:
    result = await session.execute(select(Budget).where(Budget.id == budget_id))
    budget = result.scalars().first()
    if budget is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Budget with id {budget_id} not found.",
        )
    return budget


async def _get_owned_budget(
    session: AsyncSession, budget_id: int, current_user_id: int
) -> Budget:
    """Fetch a budget and enforce ownership."""
    budget = await _get_budget_or_404(session, budget_id)
    if budget.user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this budget.",
        )
    return budget


async def _get_budget_by_category(
    session: AsyncSession,
    user_id: int,
    category: str,
    *,
    exclude_id: Optional[int] = None,
) -> Optional[Budget]:
    """Find an existing budget for a normalized user/category pair.

    Category comparison is case-insensitive so ``Food`` and ``food`` are
    treated as the same budget category.
    """
    statement = select(Budget).where(
        Budget.user_id == user_id,
        func.lower(Budget.category) == normalize_category(category),
    )
    if exclude_id is not None:
        statement = statement.where(Budget.id != exclude_id)
    return (await session.execute(statement)).scalars().first()


def _ensure_one_limit(limits: dict) -> None:
    if all(limits[field] is None for field in LIMIT_FIELDS):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "At least one of daily_limit, weekly_limit or monthly_limit "
                "must be set."
            ),
        )


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------
async def create_budget(session: AsyncSession, payload: BudgetCreate) -> Budget:
    """Create a budget for the payload user after ownership checks.

    The router verifies that ``payload.user_id`` matches the demo identity.
    """
    await _get_user_or_404(session, payload.user_id)

    existing = await _get_budget_by_category(
        session, payload.user_id, payload.category
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"A budget for category '{payload.category}' already exists "
                "for this user."
            ),
        )

    budget = Budget(
        user_id=payload.user_id,
        category=payload.category,
        daily_limit=payload.daily_limit,
        weekly_limit=payload.weekly_limit,
        monthly_limit=payload.monthly_limit,
    )
    session.add(budget)
    try:
        await session.commit()
        await session.refresh(budget)
    except Exception:
        await session.rollback()
        raise
    return budget


async def list_budgets(session: AsyncSession, user_id: int) -> List[Budget]:
    """Return all budgets for a user in deterministic category order."""
    await _get_user_or_404(session, user_id)

    result = await session.execute(
        select(Budget)
        .where(Budget.user_id == user_id)
        .order_by(Budget.category.asc(), Budget.id.asc())
    )
    return list(result.scalars().all())


async def get_budget(
    session: AsyncSession, budget_id: int, current_user_id: int
) -> Budget:
    """Return one budget if the caller owns it."""
    return await _get_owned_budget(session, budget_id, current_user_id)


async def update_budget(
    session: AsyncSession,
    budget_id: int,
    current_user_id: int,
    payload: BudgetUpdate,
) -> Budget:
    """Update a budget, enforcing ownership and duplicate prevention."""
    budget = await _get_owned_budget(session, budget_id, current_user_id)

    updates = payload.model_dump(exclude_unset=True)

    if "category" in updates:
        if updates["category"] is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Category must not be null.",
            )
        duplicate = await _get_budget_by_category(
            session,
            current_user_id,
            updates["category"],
            exclude_id=budget.id,
        )
        if duplicate is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"A budget for category '{updates['category']}' already "
                    "exists for this user."
                ),
            )

    # Validate the merged state before mutating the ORM instance.
    merged_limits = {
        field: updates.get(field, getattr(budget, field)) for field in LIMIT_FIELDS
    }
    _ensure_one_limit(merged_limits)

    for field, value in updates.items():
        setattr(budget, field, value)

    try:
        await session.commit()
        await session.refresh(budget)
    except Exception:
        await session.rollback()
        raise
    return budget


async def delete_budget(
    session: AsyncSession, budget_id: int, current_user_id: int
) -> None:
    """Delete a budget if the caller owns it."""
    budget = await _get_owned_budget(session, budget_id, current_user_id)

    try:
        await session.delete(budget)
        await session.commit()
    except Exception:
        await session.rollback()
        raise


# ---------------------------------------------------------------------------
# Status
# ---------------------------------------------------------------------------
def _overall_status(statuses: Sequence[str]) -> str:
    """Collapse per-period statuses into the worst configured status."""
    configured = [item for item in statuses if item != "NO_BUDGET_SET"]
    if not configured:
        return "NO_BUDGET_SET"
    return max(configured, key=lambda item: _STATUS_PRIORITY.get(item, 0))


async def get_budget_status(
    session: AsyncSession,
    user_id: int,
    category: Optional[str] = None,
) -> List[BudgetStatusItem]:
    """Return period-matched budget status for the user's categories.

    Spending is fetched once for the longest configured window and aggregated
    into daily/weekly/monthly buckets, avoiding per-category queries. Only
    EXPENSE transactions count, matching SpendSense.

    If legacy duplicate rows exist for a category (the application prevents
    new duplicates but the schema has no unique constraint), the newest row is
    used, matching ``engines.spendsense._get_budget_for_category``.
    """
    await _get_user_or_404(session, user_id)

    result = await session.execute(
        select(Budget)
        .where(Budget.user_id == user_id)
        .order_by(Budget.created_at.desc(), Budget.id.desc())
    )
    rows = list(result.scalars().all())

    requested = normalize_category(category) if category else None
    selected: List[Budget] = []
    seen: set[str] = set()
    for budget in rows:
        key = normalize_category(budget.category)
        if requested is not None and key != requested:
            continue
        if key in seen:
            continue
        seen.add(key)
        selected.append(budget)

    if not selected:
        return []

    today = datetime.now(timezone.utc).date()
    daily_start = today - timedelta(days=BUDGET_PERIOD_DAYS["daily"] - 1)
    weekly_start = today - timedelta(days=BUDGET_PERIOD_DAYS["weekly"] - 1)
    window_start = today - timedelta(days=BUDGET_PERIOD_DAYS["monthly"] - 1)

    transactions = await get_expense_transactions(
        session, user_id, window_start, today
    )

    buckets: dict[str, list[Decimal]] = {
        key: [Decimal("0"), Decimal("0"), Decimal("0")] for key in seen
    }
    for txn in transactions:
        bucket = buckets.get(normalize_category(txn.category))
        if bucket is None:
            continue
        amount = txn.amount
        txn_date = txn.created_at.date() if txn.created_at else None
        bucket[2] += amount  # monthly window
        if txn_date is not None and txn_date >= weekly_start:
            bucket[1] += amount
        if txn_date is not None and txn_date >= daily_start:
            bucket[0] += amount

    statuses: List[BudgetStatusItem] = []
    for budget in selected:
        daily_spent, weekly_spent, monthly_spent = (
            _quantize(value) for value in buckets[normalize_category(budget.category)]
        )

        daily = compute_budget_status(budget.daily_limit, daily_spent, "daily")
        weekly = compute_budget_status(budget.weekly_limit, weekly_spent, "weekly")
        monthly = compute_budget_status(
            budget.monthly_limit, monthly_spent, "monthly"
        )

        statuses.append(
            BudgetStatusItem(
                budget_id=budget.id,
                category=budget.category,
                daily_limit=budget.daily_limit,
                weekly_limit=budget.weekly_limit,
                monthly_limit=budget.monthly_limit,
                actual_daily_spending=daily_spent,
                actual_weekly_spending=weekly_spent,
                actual_monthly_spending=monthly_spent,
                remaining_daily_budget=daily.remaining,
                remaining_weekly_budget=weekly.remaining,
                remaining_monthly_budget=monthly.remaining,
                daily_utilization_percent=daily.utilization_percent,
                weekly_utilization_percent=weekly.utilization_percent,
                monthly_utilization_percent=monthly.utilization_percent,
                daily_status=daily.status,
                weekly_status=weekly.status,
                monthly_status=monthly.status,
                status=_overall_status(
                    [daily.status, weekly.status, monthly.status]
                ),
            )
        )

    statuses.sort(key=lambda item: item.category.lower())
    return statuses
