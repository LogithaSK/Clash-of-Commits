"""Pydantic schemas for transaction management."""

from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class TransactionCreate(BaseModel):
    """Schema for creating a new transaction."""

    model_config = ConfigDict(from_attributes=True)

    user_id: int = Field(..., gt=0)
    amount: Decimal = Field(..., gt=0, description="Amount must be greater than zero.")
    category: str = Field(..., min_length=1, description="Category must not be empty.")
    merchant: Optional[str] = Field(
        None, max_length=100, description="Optional merchant name."
    )
    description: Optional[str] = Field(
        None, description="Optional transaction description."
    )
    transaction_type: str = Field(
        ..., description="Must be INCOME or EXPENSE."
    )

    @field_validator("category")
    @classmethod
    def _category_not_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Category must not be empty.")
        return v.strip()

    @field_validator("transaction_type")
    @classmethod
    def _validate_transaction_type(cls, v: str) -> str:
        if v.upper() not in ("INCOME", "EXPENSE"):
            raise ValueError('Transaction type must be INCOME or EXPENSE.')
        return v.upper()

    @field_validator("merchant")
    @classmethod
    def _strip_merchant(cls, v: Optional[str]) -> Optional[str]:
        return v.strip() if v else v

    @field_validator("description")
    @classmethod
    def _strip_description(cls, v: Optional[str]) -> Optional[str]:
        return v.strip() if v else v


class TransactionUpdate(BaseModel):
    """Schema for updating an existing transaction (all fields optional)."""

    model_config = ConfigDict(from_attributes=True)

    amount: Optional[Decimal] = Field(
        None, gt=0, description="Amount must be greater than zero."
    )
    category: Optional[str] = Field(None, min_length=1)
    merchant: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = None
    transaction_type: Optional[str] = Field(
        None, description="Must be INCOME or EXPENSE."
    )

    @field_validator("category")
    @classmethod
    def _category_not_empty(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not v.strip():
            raise ValueError("Category must not be empty.")
        return v.strip() if v else v

    @field_validator("transaction_type")
    @classmethod
    def _validate_transaction_type(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v.upper() not in ("INCOME", "EXPENSE"):
            raise ValueError('Transaction type must be INCOME or EXPENSE.')
        return v.upper() if v else v

    @field_validator("merchant")
    @classmethod
    def _strip_merchant(cls, v: Optional[str]) -> Optional[str]:
        return v.strip() if v else v

    @field_validator("description")
    @classmethod
    def _strip_description(cls, v: Optional[str]) -> Optional[str]:
        return v.strip() if v else v


class TransactionResponse(BaseModel):
    """Schema for a single transaction response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    amount: Decimal
    category: str
    merchant: Optional[str] = None
    description: Optional[str] = None
    transaction_type: str
    created_at: datetime
    updated_at: datetime


class TransactionListResponse(BaseModel):
    """Schema for a paginated list of transactions."""

    model_config = ConfigDict(from_attributes=True)

    transactions: List[TransactionResponse]
    total: int
    page: int
    page_size: int


class TransactionSummaryResponse(BaseModel):
    """Schema for a user's transaction summary."""

    model_config = ConfigDict(from_attributes=True)

    user_id: int
    total_income: Decimal
    total_expenses: Decimal
    net_balance: Decimal
    transaction_count: int
    category_breakdown: dict[str, Decimal]
