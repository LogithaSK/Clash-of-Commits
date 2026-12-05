"""FlexiFi service layer.

Bridges the persisted :class:`~app.models.user.User` record and the pure
FlexiFi engine. Database access stays here; thresholds, multipliers and
recommendations stay in :mod:`app.engines.flexifi`.

Changing a mode only updates ``User.current_mode``. Tokens, XP, quests,
budgets and historical transactions are never touched.
"""

from decimal import Decimal
from typing import Optional, Union

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.engines.flexifi import (
    get_mode_configuration,
    interpret_budget_utilization,
    validate_mode,
)
from app.models.user import User
from app.schemas.flexifi import (
    FlexiFiAlertResponse,
    FlexiFiConfigurationResponse,
    FlexiFiMode,
)


async def _get_user_or_404(session: AsyncSession, user_id: int) -> User:
    """Fetch a user or raise a 404 HTTP error."""
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalars().first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with id {user_id} not found.",
        )
    return user


def _resolve_mode(user: User) -> FlexiFiMode:
    """Resolve a persisted mode to a supported FlexiFi mode.

    Older rows may still contain legacy values (for example ``SAVER`` or
    ``SPLURGE``). Those rows are read as ``BALANCED`` for configuration
    purposes without rewriting the stored value on a read.
    """
    try:
        return validate_mode(user.current_mode)
    except ValueError:
        return FlexiFiMode.BALANCED


def _build_configuration_response(user: User) -> FlexiFiConfigurationResponse:
    """Build the public configuration response for a user."""
    mode = _resolve_mode(user)
    configuration = get_mode_configuration(mode)
    return FlexiFiConfigurationResponse(
        user_id=user.id,
        mode=configuration.mode,
        display_name=configuration.display_name,
        alert_threshold=configuration.alert_threshold,
        quest_difficulty_multiplier=configuration.quest_difficulty_multiplier,
        boss_damage_multiplier=configuration.boss_damage_multiplier,
        mode_description=configuration.description,
        description=configuration.description,
    )


async def get_user_current_mode(session: AsyncSession, user_id: int) -> FlexiFiMode:
    """Return the user's current FlexiFi mode.

    Raises:
        HTTPException: 404 if the user does not exist.
    """
    user = await _get_user_or_404(session, user_id)
    return _resolve_mode(user)


async def change_user_mode(
    session: AsyncSession, user_id: int, new_mode: Union[str, FlexiFiMode]
) -> User:
    """Persist a new FlexiFi mode for a user.

    Only ``current_mode`` is updated. Financial history, tokens, XP, quests and
    budgets are intentionally left untouched.

    Raises:
        ValueError: If the mode is invalid.
        HTTPException: 404 if the user does not exist.
    """
    mode = validate_mode(new_mode)
    user = await _get_user_or_404(session, user_id)

    user.current_mode = mode.value
    try:
        await session.commit()
        await session.refresh(user)
    except Exception:
        await session.rollback()
        raise
    return user


async def get_user_mode_configuration(
    session: AsyncSession, user_id: int
) -> FlexiFiConfigurationResponse:
    """Return the active mode configuration for a user.

    Raises:
        HTTPException: 404 if the user does not exist.
    """
    user = await _get_user_or_404(session, user_id)
    return _build_configuration_response(user)


async def interpret_user_budget_utilization(
    session: AsyncSession,
    user_id: int,
    utilization_percent: Optional[Union[Decimal, int, float, str]],
    is_essential_expense: bool = False,
) -> FlexiFiAlertResponse:
    """Interpret a SpendSense utilization value using the user's current mode.

    The utilization value is supplied by SpendSense (or the caller). This
    function does not recalculate spending or modify budgets.
    """
    user = await _get_user_or_404(session, user_id)
    mode = _resolve_mode(user)
    interpretation = interpret_budget_utilization(
        mode,
        utilization_percent=utilization_percent,
        is_essential_expense=is_essential_expense,
    )
    return FlexiFiAlertResponse(user_id=user.id, **interpretation)
