"""SpendSense financial intelligence engine.

All calculations are deterministic and rule-based. No ML model or LLM is used
for financial calculations. All monetary values use Decimal to avoid
floating-point errors.

Only EXPENSE transactions contribute to expense analysis.
"""

from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional, Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.budget import Budget
from app.models.transaction import Transaction
from app.schemas.spendsense import BudgetStatusResponse, SpendInsightResponse


# ---------------------------------------------------------------------------
# Severity thresholds
# ---------------------------------------------------------------------------
APPROACHING_THRESHOLD = Decimal("80")  # % utilization considered "approaching"
HIGH_SPENDING_MULTIPLIER = Decimal("1.5")  # vs category average


def _quantize(value: Decimal) -> Decimal:
    """Round a Decimal to 2 decimal places (currency precision)."""
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _parse_date(value) -> date:
    """Coerce a datetime/date/str into a date."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


async def get_expense_transactions(
    session: AsyncSession,
    user_id: int,
    start_date: date,
    end_date: date,
    category: Optional[str] = None,
) -> Sequence[Transaction]:
    """Retrieve EXPENSE transactions for a user within a date range."""
    start_dt = datetime.combine(start_date, datetime.min.time(), tzinfo=timezone.utc)
    end_dt = datetime.combine(end_date, datetime.max.time(), tzinfo=timezone.utc)

    statement = select(Transaction).where(
        Transaction.user_id == user_id,
        Transaction.transaction_type == "EXPENSE",
        Transaction.created_at >= start_dt,
        Transaction.created_at <= end_dt,
    )
    if category:
        statement = statement.where(Transaction.category == category)

    statement = statement.order_by(Transaction.created_at.asc(), Transaction.id.asc())
    result = await session.execute(statement)
    return result.scalars().all()


# ---------------------------------------------------------------------------
# 1. Total expenses
# ---------------------------------------------------------------------------
async def calculate_total_expenses(
    session: AsyncSession,
    user_id: int,
    start_date: date,
    end_date: date,
    category: Optional[str] = None,
) -> Decimal:
    """Calculate total expenses for a user in a period (EXPENSE only)."""
    transactions = await get_expense_transactions(
        session, user_id, start_date, end_date, category
    )
    total = Decimal("0")
    for txn in transactions:
        total += txn.amount
    return _quantize(total)


# ---------------------------------------------------------------------------
# 2. Category-wise expenses
# ---------------------------------------------------------------------------
async def calculate_category_wise_expenses(
    session: AsyncSession,
    user_id: int,
    start_date: date,
    end_date: date,
) -> dict[str, Decimal]:
    """Calculate expenses grouped by category (EXPENSE only)."""
    transactions = await get_expense_transactions(
        session, user_id, start_date, end_date
    )
    totals: dict[str, Decimal] = defaultdict(Decimal)
    for txn in transactions:
        totals[txn.category] += txn.amount
    return {cat: _quantize(total) for cat, total in totals.items()}


# ---------------------------------------------------------------------------
# 3. Daily spending
# ---------------------------------------------------------------------------
async def calculate_daily_spending(
    session: AsyncSession,
    user_id: int,
    start_date: date,
    end_date: date,
    category: Optional[str] = None,
) -> list[dict]:
    """Calculate spending per day (EXPENSE only)."""
    transactions = await get_expense_transactions(
        session, user_id, start_date, end_date, category
    )
    daily: dict[date, Decimal] = defaultdict(Decimal)
    for txn in transactions:
        txn_date = _parse_date(txn.created_at)
        daily[txn_date] += txn.amount
    return [
        {"date": day.isoformat(), "amount": _quantize(amount)}
        for day, amount in sorted(daily.items())
    ]


# ---------------------------------------------------------------------------
# Budget helpers
# ---------------------------------------------------------------------------
async def _get_budget_for_category(
    session: AsyncSession, user_id: int, category: str
) -> Optional[Budget]:
    """Fetch the most recent budget record for a user/category."""
    statement = (
        select(Budget)
        .where(Budget.user_id == user_id, Budget.category == category)
        .order_by(Budget.created_at.desc())
    )
    result = await session.execute(statement)
    return result.scalars().first()


# ---------------------------------------------------------------------------
# 4 & 5 & 6 & 7. Budget utilization / remaining / overspending
# ---------------------------------------------------------------------------
def compute_budget_status(
    limit: Optional[Decimal],
    spent: Decimal,
    period: str = "daily",
) -> BudgetStatusResponse:
    """Compute utilization/remaining/status for one limit and period.

    This is the pure calculation used by
    :func:`calculate_budget_utilization` and by callers that already hold the
    budget row (for example the budget API status endpoint). A missing limit
    returns ``NO_BUDGET_SET`` while still reporting the actual spend.
    """
    if limit is None:
        return BudgetStatusResponse(
            period=period,
            limit=None,
            spent=_quantize(spent),
            remaining=None,
            utilization_percent=None,
            status="NO_BUDGET_SET",
        )

    spent_q = _quantize(spent)
    remaining = _quantize(limit - spent_q)
    utilization = _quantize((spent_q / limit) * Decimal("100")) if limit > 0 else Decimal("0")

    if spent_q > limit:
        status = "EXCEEDED"
    elif utilization >= APPROACHING_THRESHOLD:
        status = "APPROACHING_LIMIT"
    else:
        status = "WITHIN_LIMIT"

    return BudgetStatusResponse(
        period=period,
        limit=limit,
        spent=spent_q,
        remaining=remaining,
        utilization_percent=utilization,
        status=status,
    )


async def calculate_budget_utilization(
    session: AsyncSession,
    user_id: int,
    category: str,
    spent: Decimal,
    period: str = "daily",
) -> BudgetStatusResponse:
    """Calculate budget utilization status for a category/period.

    period: "daily" | "weekly" | "monthly"
    Returns NO_BUDGET_SET when no budget exists for the category.
    """
    budget = await _get_budget_for_category(session, user_id, category)

    limit = None
    if budget is not None:
        limit_map = {
            "daily": budget.daily_limit,
            "weekly": budget.weekly_limit,
            "monthly": budget.monthly_limit,
        }
        limit = limit_map.get(period)

    return compute_budget_status(limit, spent, period)


# ---------------------------------------------------------------------------
# 8. Compare across previous periods
# ---------------------------------------------------------------------------
async def compare_with_previous_period(
    session: AsyncSession,
    user_id: int,
    start_date: date,
    end_date: date,
    category: Optional[str] = None,
) -> dict:
    """Compare current period expenses with the immediately preceding period.

    The previous period has the same length as the current period and ends
    one day before the current period starts.
    """
    period_days = (end_date - start_date).days + 1
    prev_end = start_date - timedelta(days=1)
    prev_start = prev_end - timedelta(days=period_days - 1)

    current_total = await calculate_total_expenses(
        session, user_id, start_date, end_date, category
    )
    previous_total = await calculate_total_expenses(
        session, user_id, prev_start, prev_end, category
    )

    change = Decimal("0")
    change_percent = Decimal("0")
    if previous_total > 0:
        change = current_total - previous_total
        change_percent = _quantize((change / previous_total) * Decimal("100"))

    return {
        "current_period_start": start_date.isoformat(),
        "current_period_end": end_date.isoformat(),
        "current_total": _quantize(current_total),
        "previous_period_start": prev_start.isoformat(),
        "previous_period_end": prev_end.isoformat(),
        "previous_total": _quantize(previous_total),
        "change": _quantize(change),
        "change_percent": change_percent,
        "increased": change > 0,
    }


# ---------------------------------------------------------------------------
# 9. Generate explainable insights
# ---------------------------------------------------------------------------
async def generate_insights(
    session: AsyncSession,
    user_id: int,
    start_date: date,
    end_date: date,
    category_breakdown: dict[str, Decimal],
    total_expenses: Decimal,
    transaction_count: int,
) -> list[SpendInsightResponse]:
    """Generate deterministic, explainable financial insights."""
    insights: list[SpendInsightResponse] = []

    # High discretionary spending per category vs overall average.
    if category_breakdown and transaction_count > 0:
        avg_per_category = total_expenses / Decimal(len(category_breakdown))
        for category, amount in category_breakdown.items():
            if amount > avg_per_category * HIGH_SPENDING_MULTIPLIER:
                insights.append(
                    SpendInsightResponse(
                        title="High discretionary spending",
                        description=(
                            f"Spending on {category} ({amount}) is {_quantize(amount / avg_per_category)}x "
                            f"the per-category average ({_quantize(avg_per_category)})."
                        ),
                        category=category,
                        severity="WARNING",
                        figures={
                            "category_spend": amount,
                            "category_average": _quantize(avg_per_category),
                        },
                        suggested_action=(
                            f"Review {category} expenses and consider setting a stricter budget."
                        ),
                    )
                )

    # Repeated spending in one category (more than 5 transactions).
    transactions = await get_expense_transactions(
        session, user_id, start_date, end_date
    )
    category_counts: dict[str, int] = defaultdict(int)
    category_totals: dict[str, Decimal] = defaultdict(Decimal)
    for txn in transactions:
        category_counts[txn.category] += 1
        category_totals[txn.category] += txn.amount

    for category, count in category_counts.items():
        if count >= 5:
            insights.append(
                SpendInsightResponse(
                    title="Repeated spending in category",
                    description=(
                        f"{count} {category} transactions totaling {_quantize(category_totals[category])} "
                        f"during the analysis period."
                    ),
                    category=category,
                    severity="INFO",
                    figures={
                        "transaction_count": Decimal(count),
                        "category_total": _quantize(category_totals[category]),
                    },
                    suggested_action=(
                        f"Consider consolidating {category} purchases or setting a category budget."
                    ),
                )
            )

    # Previous-period comparison.
    comparison = await compare_with_previous_period(
        session, user_id, start_date, end_date
    )
    if comparison["increased"] and comparison["previous_total"] > 0:
        insights.append(
            SpendInsightResponse(
                title="Unusual increase compared with previous period",
                description=(
                    f"Spending increased by {comparison['change_percent']}% "
                    f"({comparison['change']}) versus the previous period."
                ),
                category=None,
                severity="WARNING",
                figures={
                    "current_total": comparison["current_total"],
                    "previous_total": comparison["previous_total"],
                    "change_percent": comparison["change_percent"],
                },
                suggested_action=(
                    "Review recent expenses to identify the cause of the increase."
                ),
            )
        )

    # Budget limit insights (approaching / exceeded).
    for category, amount in category_breakdown.items():
        budget_status = await calculate_budget_utilization(
            session, user_id, category, amount, period="daily"
        )
        if budget_status.status == "EXCEEDED":
            insights.append(
                SpendInsightResponse(
                    title="Budget limit exceeded",
                    description=(
                        f"{category} spending ({budget_status.spent}) exceeds the daily budget "
                        f"({budget_status.limit})."
                    ),
                    category=category,
                    severity="CRITICAL",
                    figures={
                        "spent": budget_status.spent,
                        "limit": budget_status.limit,
                        "remaining": budget_status.remaining,
                    },
                    suggested_action=(
                        f"Stop {category} spending for today or adjust the budget."
                    ),
                )
            )
        elif budget_status.status == "APPROACHING_LIMIT":
            insights.append(
                SpendInsightResponse(
                    title="Approaching budget limit",
                    description=(
                        f"{category} spending is at {budget_status.utilization_percent}% of the daily budget. "
                        f"{budget_status.remaining} remaining."
                    ),
                    category=category,
                    severity="WARNING",
                    figures={
                        "spent": budget_status.spent,
                        "limit": budget_status.limit,
                        "remaining": budget_status.remaining,
                        "utilization_percent": budget_status.utilization_percent,
                    },
                    suggested_action=(
                        f"Slow down {category} spending to stay within budget."
                    ),
                )
            )

    return insights
