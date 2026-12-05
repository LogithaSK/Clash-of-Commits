"""SpendSense service layer.

Retrieves actual transactions and budgets from the database, delegates
calculations to the SpendSense engine, and returns structured results.
Database operations are kept separate from calculation logic.
"""

from datetime import date, timedelta
from decimal import Decimal
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.engines.spendsense import (
    calculate_budget_utilization,
    calculate_category_wise_expenses,
    calculate_daily_spending,
    calculate_total_expenses,
    generate_insights,
    get_expense_transactions,
)
from app.models.budget import Budget
from app.models.transaction import Transaction
from app.models.user import User
from app.schemas.spendsense import (
    BudgetStatusResponse,
    CategoryAnalysisResponse,
    SpendAnalysisRequest,
    SpendAnalysisResponse,
    SpendInsightResponse,
)


def _quantize(value: Decimal) -> Decimal:
    """Round a Decimal to 2 decimal places."""
    return value.quantize(Decimal("0.01"))


async def _get_user_or_404(session: AsyncSession, user_id: int) -> User:
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalars().first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with id {user_id} not found.",
        )
    return user


async def _get_budgets_for_user(
    session: AsyncSession, user_id: int
) -> List[Budget]:
    result = await session.execute(
        select(Budget).where(Budget.user_id == user_id).order_by(Budget.category)
    )
    return result.scalars().all()


def _category_count(category: str, transactions) -> int:
    """Count transactions for a category (pure helper, no DB access)."""
    return sum(1 for t in transactions if t.category == category)


async def analyze_spending(
    session: AsyncSession, request: SpendAnalysisRequest
) -> SpendAnalysisResponse:
    """Run a full spending analysis for a user over a date range."""
    await _get_user_or_404(session, request.user_id)

    start_date = request.start_date
    end_date = request.end_date
    category = request.category

    # Core calculations via the engine.
    total_expenses = await calculate_total_expenses(
        session, request.user_id, start_date, end_date, category
    )
    transactions = await get_expense_transactions(
        session, request.user_id, start_date, end_date, category
    )
    transaction_count = len(transactions)

    # Category-wise breakdown.
    category_totals = await calculate_category_wise_expenses(
        session, request.user_id, start_date, end_date
    )

    # Daily spending series.
    daily_spending = await calculate_daily_spending(
        session, request.user_id, start_date, end_date, category
    )

    # Build per-category analysis with budget status.
    category_breakdown: List[CategoryAnalysisResponse] = []
    days_in_period = (end_date - start_date).days + 1
    for cat, total in sorted(category_totals.items()):
        avg_daily = _quantize(total / Decimal(days_in_period)) if days_in_period else Decimal("0")

        budgets = await _get_budgets_for_user(session, request.user_id)
        matching_budget = next((b for b in budgets if b.category == cat), None)

        if matching_budget is None:
            budget_statuses = [
                BudgetStatusResponse(
                    period="daily",
                    limit=None,
                    spent=total,
                    remaining=None,
                    utilization_percent=None,
                    status="NO_BUDGET_SET",
                )
            ]
        else:
            budget_statuses = [
                await calculate_budget_utilization(
                    session, request.user_id, cat, total, period=period
                )
                for period in ("daily", "weekly", "monthly")
            ]

        category_breakdown.append(
            CategoryAnalysisResponse(
                category=cat,
                total_expense=total,
                transaction_count=_category_count(cat, transactions),
                average_daily_spend=avg_daily,
                budget_status=budget_statuses[0] if budget_statuses else None,
            )
        )

    # Top-level budget status list (for the requested category, if any).
    budget_status_list: List[BudgetStatusResponse] = []
    if category:
        budgets = await _get_budgets_for_user(session, request.user_id)
        matching = next((b for b in budgets if b.category == category), None)
        if matching is None:
            budget_status_list.append(
                BudgetStatusResponse(
                    period="daily",
                    limit=None,
                    spent=total_expenses,
                    remaining=None,
                    utilization_percent=None,
                    status="NO_BUDGET_SET",
                )
            )
        else:
            for period in ("daily", "weekly", "monthly"):
                budget_status_list.append(
                    await calculate_budget_utilization(
                        session, request.user_id, category, total_expenses, period=period
                    )
                )

    # Insights.
    insights = await generate_insights(
        session,
        request.user_id,
        start_date,
        end_date,
        category_totals,
        total_expenses,
        transaction_count,
    )

    return SpendAnalysisResponse(
        user_id=request.user_id,
        start_date=start_date,
        end_date=end_date,
        total_expenses=total_expenses,
        transaction_count=transaction_count,
        category_breakdown=category_breakdown,
        daily_spending=daily_spending,
        budget_status=budget_status_list,
        insights=insights,
    )


async def get_insights(session: AsyncSession, user_id: int) -> List[SpendInsightResponse]:
    """Get explainable insights for a user (default last 30 days)."""
    await _get_user_or_404(session, user_id)

    end_date = date.today()
    start_date = end_date - timedelta(days=29)

    transactions = await get_expense_transactions(
        session, user_id, start_date, end_date
    )
    category_totals = await calculate_category_wise_expenses(
        session, user_id, start_date, end_date
    )
    total_expenses = await calculate_total_expenses(
        session, user_id, start_date, end_date
    )

    return await generate_insights(
        session,
        user_id,
        start_date,
        end_date,
        category_totals,
        total_expenses,
        len(transactions),
    )


async def get_budget_status(
    session: AsyncSession, user_id: int, category: Optional[str] = None
) -> List[BudgetStatusResponse]:
    """Get budget utilization status for a user's categories (today)."""
    await _get_user_or_404(session, user_id)

    today = date.today()
    transactions = await get_expense_transactions(
        session, user_id, today, today
    )
    if category:
        transactions = [t for t in transactions if t.category == category]

    category_totals = await calculate_category_wise_expenses(
        session, user_id, today, today
    )

    statuses: List[BudgetStatusResponse] = []
    categories = [category] if category else list(category_totals.keys())
    for cat in categories:
        spent = category_totals.get(cat, Decimal("0"))
        for period in ("daily", "weekly", "monthly"):
            statuses.append(
                await calculate_budget_utilization(
                    session, user_id, cat, spent, period=period
                )
            )
    return statuses


async def get_category_analysis(
    session: AsyncSession, user_id: int
) -> List[CategoryAnalysisResponse]:
    """Get category-wise spending analysis for today."""
    await _get_user_or_404(session, user_id)

    today = date.today()
    transactions = await get_expense_transactions(
        session, user_id, today, today
    )
    category_totals = await calculate_category_wise_expenses(
        session, user_id, today, today
    )

    results: List[CategoryAnalysisResponse] = []
    for cat, total in sorted(category_totals.items()):
        results.append(
            CategoryAnalysisResponse(
                category=cat,
                total_expense=total,
                transaction_count=_category_count(cat, transactions),
                average_daily_spend=total,
                budget_status=None,
            )
        )
    return results
