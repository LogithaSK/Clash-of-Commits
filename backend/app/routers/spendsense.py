"""SpendSense financial intelligence API router."""

from datetime import date
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_db
from app.schemas.spendsense import (
    SpendAnalysisRequest,
    SpendAnalysisResponse,
    SpendInsightResponse,
)
from app.services.spendsense_service import (
    analyze_spending,
    get_budget_status,
    get_category_analysis,
    get_insights,
)

router = APIRouter(prefix="/api/v1/spendsense", tags=["spendsense"])


async def get_current_user_id(
    x_user_id: Annotated[Optional[str], Header()] = None,
) -> int:
    """Resolve the current user id from the X-User-Id request header."""
    if x_user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="X-User-Id header is required.",
        )
    try:
        return int(x_user_id)
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="X-User-Id must be a valid integer.",
        )


@router.post(
    "/analyze",
    response_model=SpendAnalysisResponse,
    summary="Analyze spending over a period",
)
async def analyze_spending_endpoint(
    request: SpendAnalysisRequest,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user_id: Annotated[int, Depends(get_current_user_id)],
):
    """Analyze a user's spending over a date range."""
    if request.user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot analyze another user's spending.",
        )
    return await analyze_spending(session, request)


@router.get(
    "/insights/{user_id}",
    response_model=list[SpendInsightResponse],
    summary="Get explainable spending insights for a user",
)
async def get_insights_endpoint(
    user_id: int,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user_id: Annotated[int, Depends(get_current_user_id)],
):
    """Get explainable insights for a user (last 30 days)."""
    if user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot view another user's insights.",
        )
    return await get_insights(session, user_id)


@router.get(
    "/budget-status/{user_id}",
    summary="Get budget utilization status for a user",
)
async def get_budget_status_endpoint(
    user_id: int,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user_id: Annotated[int, Depends(get_current_user_id)],
    category: Optional[str] = Query(
        None, description="Filter by category."
    ),
):
    """Get budget utilization status for a user's categories (today)."""
    if user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot view another user's budget status.",
        )
    return await get_budget_status(session, user_id, category)


@router.get(
    "/category-analysis/{user_id}",
    summary="Get category-wise spending analysis for a user",
)
async def get_category_analysis_endpoint(
    user_id: int,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user_id: Annotated[int, Depends(get_current_user_id)],
):
    """Get category-wise spending analysis for a user (today)."""
    if user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot view another user's category analysis.",
        )
    return await get_category_analysis(session, user_id)
