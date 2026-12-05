"""Pydantic schemas for the FlexiFi adaptive financial mode engine.

FlexiFi lets a student choose how strict their financial discipline should be.
Mode configuration values themselves live in :mod:`app.engines.flexifi` so
routers and services never duplicate them.
"""

from decimal import Decimal
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class FlexiFiMode(str, Enum):
    """The four financial discipline levels supported by FlexiFi."""

    LOCK = "LOCK"
    BALANCED = "BALANCED"
    FLEX = "FLEX"
    HARDCORE_FLEX = "HARDCORE_FLEX"


class FlexiFiModeResponse(BaseModel):
    """Public description of a single FlexiFi mode configuration."""

    model_config = ConfigDict(from_attributes=True)

    mode: FlexiFiMode
    display_name: str
    description: str
    alert_threshold: Decimal
    quest_difficulty_multiplier: Decimal
    boss_damage_multiplier: Decimal
    mode_description: Optional[str] = None


class FlexiFiChangeRequest(BaseModel):
    """Request body for changing a user's financial mode."""

    model_config = ConfigDict(from_attributes=True)

    user_id: int = Field(..., gt=0, description="User ID must be greater than zero.")
    mode: FlexiFiMode = Field(..., description="One of LOCK, BALANCED, FLEX, HARDCORE_FLEX.")

    @field_validator("mode", mode="before")
    @classmethod
    def _validate_mode_value(cls, value):
        """Reject empty/whitespace modes before strict enum validation.

        Pydantic's enum validation is case-sensitive, so only the exact mode
        names are accepted. This keeps mode values strict and deterministic.
        """
        if isinstance(value, FlexiFiMode):
            return value
        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                "mode must be one of: LOCK, BALANCED, FLEX, HARDCORE_FLEX."
            )
        return value.strip()


class FlexiFiConfigurationResponse(BaseModel):
    """The active configuration for a user's current FlexiFi mode.

    The multiplier and threshold fields form the integration contract for the
    future Quest Engine and Spend Boss Engine.
    """

    model_config = ConfigDict(from_attributes=True)

    user_id: int
    mode: FlexiFiMode
    display_name: str
    alert_threshold: Decimal
    quest_difficulty_multiplier: Decimal
    boss_damage_multiplier: Decimal
    mode_description: str
    description: Optional[str] = None


class FlexiFiAlertResponse(BaseModel):
    """A mode-aware interpretation of a SpendSense budget utilization value."""

    model_config = ConfigDict(from_attributes=True)

    user_id: int
    mode: FlexiFiMode
    alert_threshold: Decimal
    alert_level: str  # NORMAL | HIGH
    is_essential_expense: bool
    message: str
    recommendations: List[str]
    utilization_percent: Optional[Decimal] = None
