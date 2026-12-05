"""Pydantic schemas for the Adaptive Financial Quest Engine.

Phase 6 exposes quest generation and retrieval only. Reward eligibility is
read-only and never triggers a token or XP award.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.flexifi import FlexiFiMode


class QuestGenerateRequest(BaseModel):
    """Request to generate feasible quests for a user."""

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


class QuestResponse(BaseModel):
    """A persisted quest."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    boss_id: Optional[int] = None
    title: str
    description: Optional[str] = None
    category: str
    token_reward: int
    xp_reward: int
    status: str
    start_date: datetime
    end_date: datetime
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class QuestGenerationItem(BaseModel):
    """A generated quest together with its deterministic planning metadata."""

    model_config = ConfigDict(from_attributes=True)

    quest: QuestResponse
    template_key: str
    trigger: str
    target_kind: str
    baseline_daily: Optional[Decimal] = None
    target_daily: Optional[Decimal] = None
    effective_difficulty: Decimal
    duration_days: int


class QuestSkip(BaseModel):
    """A category that produced no quest, with a deterministic reason."""

    model_config = ConfigDict(from_attributes=True)

    category: str
    reason: str


class QuestGenerationResponse(BaseModel):
    """Result of a quest generation request."""

    model_config = ConfigDict(from_attributes=True)

    user_id: int
    mode: FlexiFiMode
    analysis_start: date
    analysis_end: date
    generated: List[QuestGenerationItem]
    skipped: List[QuestSkip]
    analyzed_categories: List[str]


class QuestListResponse(BaseModel):
    """A paginated list of quests."""

    model_config = ConfigDict(from_attributes=True)

    quests: List[QuestResponse]
    total: int
    page: int
    page_size: int


class QuestTemplateResponse(BaseModel):
    """Public description of a quest template."""

    model_config = ConfigDict(from_attributes=True)

    key: str
    category: str
    title: str
    target_kind: str
    supported_triggers: List[str]
    base_duration_days: int
    base_token_reward: int
    base_xp_reward: int
    base_reduction_percent: Decimal
    is_essential_sensitive: bool


class QuestRewardContractResponse(BaseModel):
    """Read-only reward contract for a quest (no awards are performed)."""

    model_config = ConfigDict(from_attributes=True)

    quest_id: int
    user_id: int
    token_reward: int
    xp_reward: int
    reference_type: str
    reference_id: int
    status: str
    eligible_for_award: bool
    already_awarded: bool
