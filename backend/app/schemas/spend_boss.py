"""Pydantic schemas for the Spend Boss Engine.

Phase 7 exposes boss generation, retrieval, and quest-damage application only.
No schema here awards tokens or XP.
"""

from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.flexifi import FlexiFiMode


class BossGenerateRequest(BaseModel):
    """Request to generate eligible Spend Bosses for a user."""

    model_config = ConfigDict(from_attributes=True)

    user_id: int = Field(..., gt=0, description="User ID must be greater than zero.")
    category: Optional[str] = Field(
        None,
        min_length=1,
        max_length=100,
        description="Optional single category to analyze.",
    )
    analysis_days: int = Field(
        30,
        ge=7,
        le=90,
        description="Analysis window length in days (7-90).",
    )

    @field_validator("category")
    @classmethod
    def _strip_category(cls, value: Optional[str]) -> Optional[str]:
        return value.strip() if value else value


class SpendBossResponse(BaseModel):
    """A persisted Spend Boss."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    name: str
    category: str
    max_hp: int
    current_hp: int
    status: str
    created_at: datetime
    updated_at: datetime


class LinkedQuestSummary(BaseModel):
    """A quest linked to a boss, shown without changing its state."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    category: str
    status: str
    token_reward: int
    xp_reward: int
    completed_at: Optional[datetime] = None


class SpendBossDetailResponse(SpendBossResponse):
    """Boss details including supportive copy and linked quests."""

    description: str
    recommendations: List[str]
    linked_quests: List[LinkedQuestSummary]


class SpendBossListResponse(BaseModel):
    """A paginated list of Spend Bosses."""

    model_config = ConfigDict(from_attributes=True)

    bosses: List[SpendBossResponse]
    total: int
    page: int
    page_size: int


class BossGenerationItem(BaseModel):
    """A generated boss with the reason it was created."""

    model_config = ConfigDict(from_attributes=True)

    boss: SpendBossResponse
    trigger: str


class BossSkip(BaseModel):
    """A category that produced no boss, with a deterministic reason."""

    model_config = ConfigDict(from_attributes=True)

    category: str
    reason: str


class BossGenerationResponse(BaseModel):
    """Result of a boss generation request."""

    model_config = ConfigDict(from_attributes=True)

    user_id: int
    mode: FlexiFiMode
    analysis_start: date
    analysis_end: date
    generated: List[BossGenerationItem]
    skipped: List[BossSkip]
    analyzed_categories: List[str]


class BossDamageResponse(BaseModel):
    """Result of applying a completed quest's damage to a boss."""

    model_config = ConfigDict(from_attributes=True)

    boss_id: int
    quest_id: int
    damage_applied: int
    previous_hp: int
    remaining_hp: int
    status: str
    defeated: bool
    already_applied: bool
    applied: bool
    mode: FlexiFiMode
    message: str
