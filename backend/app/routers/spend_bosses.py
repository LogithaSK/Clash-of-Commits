"""Spend Boss API router.

Phase 7 exposes boss generation, retrieval, and quest-damage application only.
No endpoint awards tokens or XP, completes quests, or changes financial records.
"""

from typing import Annotated, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_db
from app.schemas.spend_boss import (
    BossDamageResponse,
    BossGenerateRequest,
    BossGenerationResponse,
    SpendBossDetailResponse,
    SpendBossListResponse,
)
from app.services.spend_boss_service import (
    apply_quest_damage,
    generate_bosses_for_user,
    get_boss_detail,
    get_user_bosses,
)

router = APIRouter(prefix="/api/v1/spend-bosses", tags=["spend-bosses"])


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
    "/generate",
    response_model=BossGenerationResponse,
    summary="Generate eligible Spend Bosses for the caller",
)
async def generate_bosses_endpoint(
    request: BossGenerateRequest,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user_id: Annotated[int, Depends(get_current_user_id)],
):
    """Generate bosses from real spending signals. Cross-user calls are forbidden."""
    if request.user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot generate Spend Bosses for another user.",
        )
    return await generate_bosses_for_user(session, request)


@router.get(
    "",
    response_model=SpendBossListResponse,
    summary="List the caller's Spend Bosses",
)
@router.get(
    "/",
    response_model=SpendBossListResponse,
    include_in_schema=False,
)
async def list_bosses_endpoint(
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user_id: Annotated[int, Depends(get_current_user_id)],
    user_id: Optional[int] = Query(
        None, description="Filter by user id (defaults to caller)."
    ),
    boss_status: Optional[str] = Query(
        None, alias="status", description="Filter by ACTIVE or DEFEATED."
    ),
    category: Optional[str] = Query(None, description="Filter by category."),
    page: int = Query(1, ge=1, description="Page number."),
    page_size: int = Query(20, ge=1, le=100, description="Items per page."),
):
    """List the caller's Spend Bosses with optional filters and pagination."""
    target_user_id = user_id if user_id is not None else current_user_id
    if target_user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot list another user's Spend Bosses.",
        )

    bosses, total = await get_user_bosses(
        session,
        target_user_id,
        boss_status=boss_status,
        category=category,
        page=page,
        page_size=page_size,
    )
    return {
        "bosses": bosses,
        "total": total,
        "page": page,
        "page_size": min(page_size, 100),
    }


@router.get(
    "/{boss_id}",
    response_model=SpendBossDetailResponse,
    summary="Get a Spend Boss by id",
)
async def get_boss_endpoint(
    boss_id: int,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user_id: Annotated[int, Depends(get_current_user_id)],
):
    """Return boss details and linked quest summaries for the caller."""
    return await get_boss_detail(session, boss_id, current_user_id)


@router.post(
    "/{boss_id}/apply-quest/{quest_id}",
    response_model=BossDamageResponse,
    summary="Apply damage from a completed linked quest",
)
async def apply_quest_damage_endpoint(
    boss_id: int,
    quest_id: int,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user_id: Annotated[int, Depends(get_current_user_id)],
):
    """Apply one completed quest's damage to one boss.

    Duplicate applications return an idempotent response instead of dealing
    damage twice.
    """
    return await apply_quest_damage(
        session, boss_id, quest_id, current_user_id
    )
