"""Pydantic schemas for AI Engine endpoints."""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class FinancialDnaRequest(BaseModel):
    """Optional override payload; omits fields to analyze persisted user state."""

    monthlyIncome: Optional[float] = None
    transactions: Optional[List[Dict[str, Any]]] = None
    budgets: Optional[Dict[str, float]] = None
    watchlist: Optional[List[Dict[str, Any]]] = None
    bosses: Optional[List[Dict[str, Any]]] = None
    flexiFiMode: Optional[str] = None


class DecisionSimulateRequest(BaseModel):
    """Request to evaluate a prospective purchase in Future Simulator."""

    title: str = Field(..., min_length=1, max_length=200)
    amount: float = Field(..., ge=0)
    category: str = Field(..., min_length=1, max_length=100)
    transactions: Optional[List[Dict[str, Any]]] = None
    budgets: Optional[Dict[str, float]] = None
    savingsGoal: Optional[Dict[str, Any]] = None
    flexiFiMode: Optional[str] = None


class CoachRequest(BaseModel):
    """Request for personalized non-shaming AI coach guidance."""

    question: Optional[str] = Field(None, max_length=500)
    state: Optional[Dict[str, Any]] = None
