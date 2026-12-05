"""Pydantic schemas for category-based budget management.

Money is always ``Decimal``; limits must match the ``DECIMAL(12, 2)`` storage
used by the existing ``Budget`` model.
"""

from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class BudgetCreate(BaseModel):
    """Request body for creating a category budget.

    At least one of ``daily_limit``, ``weekly_limit`` or ``monthly_limit`` must
    be provided. ``user_id`` must match the demo identity header.
    """

    model_config = ConfigDict(from_attributes=True)

    user_id: int = Field(..., gt=0, description="User ID must be greater than zero.")
    category: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Budget category (matched case-insensitively).",
    )
    daily_limit: Optional[Decimal] = Field(
        None, ge=0, max_digits=12, decimal_places=2
    )
    weekly_limit: Optional[Decimal] = Field(
        None, ge=0, max_digits=12, decimal_places=2
    )
    monthly_limit: Optional[Decimal] = Field(
        None, ge=0, max_digits=12, decimal_places=2
    )

    @field_validator("category")
    @classmethod
    def _category_not_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Category must not be empty.")
        return cleaned

    @model_validator(mode="after")
    def _require_at_least_one_limit(self) -> "BudgetCreate":
        if (
            self.daily_limit is None
            and self.weekly_limit is None
            and self.monthly_limit is None
        ):
            raise ValueError(
                "At least one of daily_limit, weekly_limit or monthly_limit is required."
            )
        return self


class BudgetUpdate(BaseModel):
    """Request body for updating a budget (all fields optional).

    Limits set explicitly to ``null`` are cleared. At least one limit must
    remain configured after the update; that cross-field rule is enforced in
    the service layer because it depends on the stored budget.
    """

    model_config = ConfigDict(from_attributes=True)

    category: Optional[str] = Field(None, min_length=1, max_length=100)
    daily_limit: Optional[Decimal] = Field(
        None, ge=0, max_digits=12, decimal_places=2
    )
    weekly_limit: Optional[Decimal] = Field(
        None, ge=0, max_digits=12, decimal_places=2
    )
    monthly_limit: Optional[Decimal] = Field(
        None, ge=0, max_digits=12, decimal_places=2
    )

    @field_validator("category")
    @classmethod
    def _category_not_empty(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Category must not be empty.")
        return cleaned


class BudgetResponse(BaseModel):
    """A persisted category budget."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    category: str
    daily_limit: Optional[Decimal] = None
    weekly_limit: Optional[Decimal] = None
    monthly_limit: Optional[Decimal] = None
    created_at: datetime
    updated_at: datetime


class BudgetListResponse(BaseModel):
    """All budgets belonging to the caller."""

    model_config = ConfigDict(from_attributes=True)

    budgets: List[BudgetResponse]
    total: int


class BudgetStatusItem(BaseModel):
    """Period-matched budget status for one category.

    Actual spending uses a window that matches each configured period:
    daily = today, weekly = last 7 days, monthly = last 30 days (UTC). Periods
    without a configured limit report ``NO_BUDGET_SET`` while still showing the
    actual spend. ``status`` is the worst status among configured periods.
    """

    model_config = ConfigDict(from_attributes=True)

    budget_id: int
    category: str
    daily_limit: Optional[Decimal] = None
    weekly_limit: Optional[Decimal] = None
    monthly_limit: Optional[Decimal] = None
    actual_daily_spending: Decimal
    actual_weekly_spending: Decimal
    actual_monthly_spending: Decimal
    remaining_daily_budget: Optional[Decimal] = None
    remaining_weekly_budget: Optional[Decimal] = None
    remaining_monthly_budget: Optional[Decimal] = None
    daily_utilization_percent: Optional[Decimal] = None
    weekly_utilization_percent: Optional[Decimal] = None
    monthly_utilization_percent: Optional[Decimal] = None
    daily_status: str
    weekly_status: str
    monthly_status: str
    status: str
