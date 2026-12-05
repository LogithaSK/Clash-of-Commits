"""Adaptive Financial Quest API router.

Phase 6 endpoints cover quest generation and retrieval only. No endpoint
tracks progress, completes quests, or awards tokens or XP.
"""

from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_db
from app.engines import quest as quest_engine
from app.schemas.quest import (
    QuestGenerateRequest,
    QuestGenerationResponse,
    QuestListResponse,
    QuestResponse,
    QuestRewardContractResponse,
    QuestTemplateResponse,
)
from app.services.quest_service import (
    generate_quests_for_user,
    get_active_quests,
    get_quest_by_id,
    get_quest_reward_contract,
    get_user_quests,
)

router = APIRouter(prefix="/api/v1/quests", tags=["quests"])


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
    response_model=QuestGenerationResponse,
    summary="Generate feasible quests for the caller",
)
async def generate_quests_endpoint(
    request: QuestGenerateRequest,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user_id: Annotated[int, Depends(get_current_user_id)],
):
    """Generate quests from real spending signals. Cross-user calls are forbidden."""
    if request.user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot generate quests for another user.",
        )
    return await generate_quests_for_user(session, request)


@router.get(
    "",
    response_model=QuestListResponse,
    summary="List the caller's quests",
)
async def list_quests_endpoint(
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user_id: Annotated[int, Depends(get_current_user_id)],
    user_id: Optional[int] = Query(
        None, description="Filter by user id (defaults to caller)."
    ),
    quest_status: Optional[str] = Query(
        None, alias="status", description="Filter by ACTIVE, COMPLETED, or FAILED."
    ),
    category: Optional[str] = Query(None, description="Filter by category."),
    page: int = Query(1, ge=1, description="Page number."),
    page_size: int = Query(20, ge=1, le=100, description="Items per page."),
):
    """List the caller's quests with optional filters and pagination."""
    target_user_id = user_id if user_id is not None else current_user_id
    if target_user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot list another user's quests.",
        )

    quests, total = await get_user_quests(
        session,
        target_user_id,
        quest_status=quest_status,
        category=category,
        page=page,
        page_size=page_size,
    )
    return {
        "quests": quests,
        "total": total,
        "page": page,
        "page_size": min(page_size, 100),
    }


@router.get(
    "/templates",
    response_model=List[QuestTemplateResponse],
    summary="List available quest templates",
)
async def list_templates_endpoint():
    """Return the in-code template registry. Public, no identity required."""
    return quest_engine.describe_templates()


@router.get(
    "/active/{user_id}",
    response_model=List[QuestResponse],
    summary="List a user's active quests",
)
async def list_active_quests_endpoint(
    user_id: int,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user_id: Annotated[int, Depends(get_current_user_id)],
):
    """Return the caller's active, unexpired quests."""
    if user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot view another user's quests.",
        )
    return await get_active_quests(session, user_id)


@router.get(
    "/{quest_id}/reward-contract",
    response_model=QuestRewardContractResponse,
    summary="Get a read-only quest reward contract",
)
async def get_quest_reward_contract_endpoint(
    quest_id: int,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user_id: Annotated[int, Depends(get_current_user_id)],
):
    """Return the read-only reward contract. No tokens or XP are awarded."""
    return await get_quest_reward_contract(session, quest_id, current_user_id)


@router.get(
    "/{quest_id}",
    response_model=QuestResponse,
    summary="Get a quest by id",
)
async def get_quest_endpoint(
    quest_id: int,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user_id: Annotated[int, Depends(get_current_user_id)],
):
    """Get a single quest if the caller owns it."""
    return await get_quest_by_id(session, quest_id, current_user_id)
