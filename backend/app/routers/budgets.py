"""Category-based budget management API router.

Identity note: endpoints use the temporary ``X-User-Id`` demo identity from
:mod:`app.core.identity`. It is **not authentication** and must not be treated
as production-secure.
"""

from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.identity import ensure_same_user, get_current_user_id
from app.database.connection import get_db
from app.schemas.budget import (
    BudgetCreate,
    BudgetListResponse,
    BudgetResponse,
    BudgetStatusItem,
    BudgetUpdate,
)
from app.services.budget_service import (
    create_budget,
    delete_budget,
    get_budget,
    get_budget_status,
    list_budgets,
    update_budget,
)

router = APIRouter(prefix="/api/v1/budgets", tags=["budgets"])


@router.post(
    "/",
    response_model=BudgetResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a category budget",
)
async def create_budget_endpoint(
    payload: BudgetCreate,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user_id: Annotated[int, Depends(get_current_user_id)],
):
    """Create a budget for the demo caller.

    The body ``user_id`` must match the ``X-User-Id`` demo identity. At least
    one period limit is required and duplicate categories are rejected.
    """
    ensure_same_user(payload.user_id, current_user_id, action="create budgets for")
    return await create_budget(session, payload)


@router.get(
    "/",
    response_model=BudgetListResponse,
    summary="List the caller's budgets",
)
async def list_budgets_endpoint(
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user_id: Annotated[int, Depends(get_current_user_id)],
    user_id: Optional[int] = Query(
        None, description="Filter by user id (defaults to caller)."
    ),
):
    """Return all budgets for the caller, or for a matching ``user_id``."""
    target_user_id = current_user_id if user_id is None else user_id
    ensure_same_user(target_user_id, current_user_id, action="view budgets of")

    budgets = await list_budgets(session, target_user_id)
    return {"budgets": budgets, "total": len(budgets)}


@router.get(
    "/status",
    response_model=List[BudgetStatusItem],
    summary="Get period-matched budget status for the caller",
)
async def budget_status_endpoint(
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user_id: Annotated[int, Depends(get_current_user_id)],
    category: Optional[str] = Query(
        None,
        max_length=100,
        description="Optional category filter (case-insensitive).",
    ),
):
    """Return actual spending and utilization for every configured category.

    Daily spending is compared to daily limits, weekly spending to weekly
    limits, and monthly spending to monthly limits. Periods without a limit
    report ``NO_BUDGET_SET``.
    """
    return await get_budget_status(session, current_user_id, category)


@router.get(
    "/{budget_id}",
    response_model=BudgetResponse,
    summary="Get a budget by id",
)
async def get_budget_endpoint(
    budget_id: int,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user_id: Annotated[int, Depends(get_current_user_id)],
):
    """Return one budget if the demo caller owns it."""
    return await get_budget(session, budget_id, current_user_id)


@router.put(
    "/{budget_id}",
    response_model=BudgetResponse,
    summary="Update a budget",
)
async def update_budget_endpoint(
    budget_id: int,
    payload: BudgetUpdate,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user_id: Annotated[int, Depends(get_current_user_id)],
):
    """Update a budget if the demo caller owns it.

    Explicit ``null`` limits clear that period. At least one limit must remain
    configured.
    """
    return await update_budget(session, budget_id, current_user_id, payload)


@router.delete(
    "/{budget_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a budget",
)
async def delete_budget_endpoint(
    budget_id: int,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user_id: Annotated[int, Depends(get_current_user_id)],
):
    """Delete a budget if the demo caller owns it."""
    await delete_budget(session, budget_id, current_user_id)
    return None
