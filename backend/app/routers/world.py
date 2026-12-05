"""World state & RPG progression API router."""

from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_db
from app.schemas.world import (
    BossMissionClaimResponse,
    SideQuestClaimResponse,
    TokenLedgerEntryResponse,
    WorldBundleResponse,
    WorldStateUpdateRequest,
)
from app.services.world_service import (
    claim_boss_mission,
    claim_side_quest,
    get_world_bundle,
    list_token_ledger,
    reset_world_state,
    save_world_state,
    unlock_vault_item,
)

router = APIRouter(prefix="/api/v1/world", tags=["world"])


async def resolve_demo_user_id(
    x_user_id: Annotated[Optional[str], Header()] = None,
) -> int:
    """Resolve X-User-Id header, defaulting to demo user 1 for seamless SPA usage."""
    if x_user_id is None or not x_user_id.strip():
        return 1
    try:
        user_id = int(x_user_id)
        if user_id <= 0:
            raise ValueError("must be positive")
        return user_id
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="X-User-Id must be a positive integer.",
        )


@router.get(
    "/state",
    response_model=WorldBundleResponse,
    summary="Get or bootstrap the user's complete AuraRupee world state",
)
async def get_world_state_endpoint(
    session: Annotated[AsyncSession, Depends(get_db)],
    user_id: Annotated[int, Depends(resolve_demo_user_id)],
):
    return await get_world_bundle(session, user_id)


@router.put(
    "/state",
    response_model=WorldBundleResponse,
    summary="Persist updated AuraRupee world state to SQLite",
)
async def save_world_state_endpoint(
    payload: WorldStateUpdateRequest,
    session: Annotated[AsyncSession, Depends(get_db)],
    user_id: Annotated[int, Depends(resolve_demo_user_id)],
):
    return await save_world_state(session, user_id, payload.state)


@router.post(
    "/reset",
    response_model=WorldBundleResponse,
    summary="Reset user's world state back to demo defaults",
)
async def reset_world_state_endpoint(
    session: Annotated[AsyncSession, Depends(get_db)],
    user_id: Annotated[int, Depends(resolve_demo_user_id)],
):
    return await reset_world_state(session, user_id)


@router.post(
    "/boss-missions/{boss_id}/{mission_id}/claim",
    response_model=BossMissionClaimResponse,
    summary="Claim a completed boss mission and apply boss HP damage",
)
async def claim_boss_mission_endpoint(
    boss_id: str,
    mission_id: str,
    session: Annotated[AsyncSession, Depends(get_db)],
    user_id: Annotated[int, Depends(resolve_demo_user_id)],
):
    return await claim_boss_mission(session, user_id, boss_id, mission_id)


@router.post(
    "/side-quests/{quest_id}/claim",
    response_model=SideQuestClaimResponse,
    summary="Claim a completed side quest and award Flex Tokens",
)
async def claim_side_quest_endpoint(
    quest_id: str,
    session: Annotated[AsyncSession, Depends(get_db)],
    user_id: Annotated[int, Depends(resolve_demo_user_id)],
):
    return await claim_side_quest(session, user_id, quest_id)


@router.post(
    "/vault/{item_id}/unlock",
    response_model=WorldBundleResponse,
    summary="Unlock an Achievement Vault item using Flex Tokens",
)
async def unlock_vault_item_endpoint(
    item_id: str,
    session: Annotated[AsyncSession, Depends(get_db)],
    user_id: Annotated[int, Depends(resolve_demo_user_id)],
):
    return await unlock_vault_item(session, user_id, item_id)


@router.get(
    "/ledger",
    response_model=List[TokenLedgerEntryResponse],
    summary="List SQLite TokenLedger entries for the user",
)
async def get_token_ledger_endpoint(
    session: Annotated[AsyncSession, Depends(get_db)],
    user_id: Annotated[int, Depends(resolve_demo_user_id)],
):
    return await list_token_ledger(session, user_id)
