"""Pydantic schemas for SpendSense financial intelligence engine."""

from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SpendAnalysisRequest(BaseModel):
    """Request to analyze a user's spending over a period."""

    model_config = ConfigDict(from_attributes=True)

    user_id: int = Field(..., gt=0, description="User ID must be greater than zero.")
    category: Optional[str] = Field(
        None, min_length=1, description="Optional category to filter expenses."
    )
    start_date: date = Field(..., description="Analysis period start date (inclusive).")
    end_date: date = Field(..., description="Analysis period end date (inclusive).")

    @field_validator("end_date")
    @classmethod
    def _validate_date_range(cls, v: date, info) -> date:
        start_date = info.data.get("start_date") if info.data else None
        if start_date is not None and v < start_date:
            raise ValueError("end_date must be on or after start_date.")
        return v


class CategoryAnalysisResponse(BaseModel):
    """Analysis of spending for a single category."""

    model_config = ConfigDict(from_attributes=True)

    category: str
    total_expense: Decimal
    transaction_count: int
    average_daily_spend: Decimal
    budget_status: Optional["BudgetStatusResponse"] = None


class BudgetStatusResponse(BaseModel):
    """Budget utilization status for a period."""

    model_config = ConfigDict(from_attributes=True)

    period: str  # "daily" | "weekly" | "monthly"
    limit: Optional[Decimal] = None
    spent: Decimal
    remaining: Optional[Decimal] = None
    utilization_percent: Optional[Decimal] = None
    status: str  # NO_BUDGET_SET | WITHIN_LIMIT | APPROACHING_LIMIT | EXCEEDED


class SpendInsightResponse(BaseModel):
    """An explainable financial insight."""

    model_config = ConfigDict(from_attributes=True)

    title: str
    description: str
    category: Optional[str] = None
    severity: str  # INFO | WARNING | CRITICAL
    figures: dict[str, Decimal]
    suggested_action: str


class SpendAnalysisResponse(BaseModel):
    """Complete spending analysis for a user over a period."""

    model_config = ConfigDict(from_attributes=True)

    user_id: int
    start_date: date
    end_date: date
    total_expenses: Decimal
    transaction_count: int
    category_breakdown: List[CategoryAnalysisResponse]
    daily_spending: List[dict]
    budget_status: List[BudgetStatusResponse]
    insights: List[SpendInsightResponse]
