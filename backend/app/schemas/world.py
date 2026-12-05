"""Pydantic schemas for AuraRupee world state and reward ledger endpoints."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class WorldStateUpdateRequest(BaseModel):
    """Partial or full world state update payload."""

    state: Dict[str, Any] = Field(..., description="AuraRupeeState object.")


class WorldBundleResponse(BaseModel):
    """Complete world state plus AI Financial DNA report."""

    userId: int
    state: Dict[str, Any]
    dna: Dict[str, Any]


class BossMissionClaimResponse(WorldBundleResponse):
    earnedTokens: int
    bonusTokens: int
    justPacified: bool


class SideQuestClaimResponse(WorldBundleResponse):
    earnedTokens: int


class TokenLedgerEntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    amount: int
    transaction_type: str
    reason: str
    reference_type: Optional[str] = None
    reference_id: Optional[int] = None
    created_at: datetime
