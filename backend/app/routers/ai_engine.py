"""AI Engine API router bridging deterministic ai/ modules and optional Gemini tips."""

from typing import Annotated, Any, Dict, Optional

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import get_db
from app.routers.world import resolve_demo_user_id
from app.schemas.ai_engine import (
    CoachRequest,
    DecisionSimulateRequest,
    FinancialDnaRequest,
)
from app.services.ai_service import (
    compute_dna_for_state,
    compute_rule_insights_for_state,
    generate_coach_guidance,
    simulate_decision_for_state,
)
from app.services.seed_service import ensure_user_bootstrapped

router = APIRouter(prefix="/api/v1/ai", tags=["ai"])


@router.get(
    "/insights",
    summary="Get deterministic AI insights, micro-lessons, and FlexiFi modes",
)
async def get_ai_insights_endpoint(
    session: Annotated[AsyncSession, Depends(get_db)],
    user_id: Annotated[int, Depends(resolve_demo_user_id)],
) -> Dict[str, Any]:
    _, state = await ensure_user_bootstrapped(session, user_id)
    return compute_rule_insights_for_state(state)


@router.post(
    "/financial-dna",
    summary="Compute Financial DNA trait scores, archetype, and next missions",
)
async def financial_dna_endpoint(
    payload: Optional[FinancialDnaRequest],
    session: Annotated[AsyncSession, Depends(get_db)],
    user_id: Annotated[int, Depends(resolve_demo_user_id)],
) -> Dict[str, Any]:
    _, state = await ensure_user_bootstrapped(session, user_id)
    if payload is not None:
        overrides = payload.model_dump(exclude_none=True)
        state = {**state, **overrides}
    return compute_dna_for_state(state)


@router.post(
    "/simulate-decision",
    summary="Evaluate Buy Now vs Wait 7 Days vs Save Towards Goal",
)
async def simulate_decision_endpoint(
    payload: DecisionSimulateRequest,
    session: Annotated[AsyncSession, Depends(get_db)],
    user_id: Annotated[int, Depends(resolve_demo_user_id)],
) -> Dict[str, Any]:
    _, state = await ensure_user_bootstrapped(session, user_id)
    if payload.transactions is not None:
        state["transactions"] = payload.transactions
    if payload.budgets is not None:
        state["budgets"] = payload.budgets
    if payload.savingsGoal is not None:
        state["savingsGoal"] = payload.savingsGoal
    if payload.flexiFiMode is not None:
        state["flexiFiMode"] = payload.flexiFiMode

    return simulate_decision_for_state(
        state=state,
        title=payload.title,
        amount=payload.amount,
        category=payload.category,
    )


@router.post(
    "/coach",
    summary="Get non-shaming AI coach guidance from deterministic engines (+ optional Gemini)",
)
async def ai_coach_endpoint(
    payload: CoachRequest,
    session: Annotated[AsyncSession, Depends(get_db)],
    user_id: Annotated[int, Depends(resolve_demo_user_id)],
) -> Dict[str, Any]:
    _, state = await ensure_user_bootstrapped(session, user_id)
    if payload.state:
        state = {**state, **payload.state}
    return await generate_coach_guidance(state=state, question=payload.question)
