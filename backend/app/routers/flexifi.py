"""FlexiFi adaptive financial mode API router."""

from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_db
from app.engines.flexifi import get_available_modes, get_mode_configuration
from app.schemas.flexifi import (
    FlexiFiChangeRequest,
    FlexiFiConfigurationResponse,
    FlexiFiModeResponse,
)
from app.services.flexifi_service import (
    change_user_mode,
    get_user_mode_configuration,
)

router = APIRouter(prefix="/api/v1/flexifi", tags=["flexifi"])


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


@router.get(
    "/modes",
    response_model=List[FlexiFiModeResponse],
    summary="List all available FlexiFi modes",
)
async def list_modes_endpoint():
    """Return the four supported modes and their central configuration."""
    return [
        FlexiFiModeResponse.model_validate(
            get_mode_configuration(mode), from_attributes=True
        )
        for mode in get_available_modes()
    ]


@router.get(
    "/current/{user_id}",
    response_model=FlexiFiConfigurationResponse,
    summary="Get a user's current FlexiFi mode configuration",
)
async def get_current_mode_endpoint(
    user_id: int,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user_id: Annotated[int, Depends(get_current_user_id)],
):
    """Return the caller's current mode. Cross-user access is forbidden."""
    if user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot view another user's financial mode.",
        )
    return await get_user_mode_configuration(session, user_id)


@router.put(
    "/change-mode",
    response_model=FlexiFiConfigurationResponse,
    summary="Change a user's FlexiFi mode",
)
async def change_mode_endpoint(
    request: FlexiFiChangeRequest,
    session: Annotated[AsyncSession, Depends(get_db)],
    current_user_id: Annotated[int, Depends(get_current_user_id)],
):
    """Change the caller's mode. Cross-user changes are forbidden.

    Only ``User.current_mode`` is updated; tokens, XP, quests, budgets and
    historical transactions are preserved.
    """
    if request.user_id != current_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot change another user's financial mode.",
        )
    await change_user_mode(session, request.user_id, request.mode)
    return await get_user_mode_configuration(session, request.user_id)
