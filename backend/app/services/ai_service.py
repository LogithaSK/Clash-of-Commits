"""AI bridge service connecting FastAPI endpoints to the deterministic ai/ engines.

Optionally enriches coach advice with Gemini when GEMINI_API_KEY is configured,
while guaranteeing 100% deterministic offline operation by default.
"""

from datetime import date
import logging
from pathlib import Path
import sys
from typing import Any, Optional

import httpx

from app.core.config import settings

logger = logging.getLogger("aurarupee.ai")


def _ensure_ai_package_importable() -> None:
    """Ensure the top-level ``ai/`` package directory is on sys.path."""
    current = Path(__file__).resolve()
    for parent in current.parents:
        if (parent / "ai" / "difficulty_scaling.py").is_file():
            root_str = str(parent)
            if root_str not in sys.path:
                sys.path.insert(0, root_str)
            return


_ensure_ai_package_importable()

from ai.decision_simulator import simulate_decision  # noqa: E402
from ai.difficulty_scaling import describe_mode, get_all_modes, normalize_mode, scale_tokens  # noqa: E402
from ai.financial_dna import compute_financial_dna, is_transaction_essential  # noqa: E402
from ai.insights_engine import generate_insights  # noqa: E402


def compute_dna_for_state(state: dict[str, Any]) -> dict[str, Any]:
    """Compute Financial DNA report for an AuraRupee world state dict."""
    return compute_financial_dna(
        monthly_income=float(state.get("monthlyIncome", 0) or 0),
        transactions=list(state.get("transactions") or []),
        budgets={k: float(v or 0) for k, v in (state.get("budgets") or {}).items()},
        watchlist=list(state.get("watchlist") or []),
        bosses=list(state.get("bosses") or []),
        flexifi_mode=str(state.get("flexiFiMode", "balanced")),
        current_date=date.today().isoformat(),
    )


def compute_rule_insights_for_state(state: dict[str, Any]) -> dict[str, Any]:
    """Generate deterministic SpendSense + AI rules insights for a world state."""
    transactions = list(state.get("transactions") or [])
    budgets = {k: float(v or 0) for k, v in (state.get("budgets") or {}).items()}
    monthly_income = float(state.get("monthlyIncome", 0) or 0)

    normalized_txs = [
        {
            "id": tx.get("id", idx),
            "category": tx.get("category", "Other"),
            "amount": float(tx.get("amount", 0) or 0),
            "date": str(tx.get("date", date.today().isoformat()))[:10],
            "merchant": tx.get("title") or tx.get("merchant") or "Merchant",
        }
        for idx, tx in enumerate(transactions)
    ]

    monthly_limit = sum(budgets.values()) if budgets else monthly_income * 0.7
    rule_budget = {
        "monthly_limit": monthly_limit,
        "category_limits": budgets,
    }
    raw_insights = generate_insights(normalized_txs, rule_budget, date.today().isoformat())
    mode_key = normalize_mode(str(state.get("flexiFiMode", "balanced")))

    return {
        "mode": mode_key,
        "modeSummary": describe_mode(mode_key),
        "availableModes": get_all_modes(),
        "insights": raw_insights,
    }


def simulate_decision_for_state(
    *,
    state: dict[str, Any],
    title: str,
    amount: float,
    category: str,
) -> dict[str, Any]:
    """Run Decision Lab simulation against the user's current state."""
    return simulate_decision(
        title=title,
        amount=amount,
        category=category,
        transactions=list(state.get("transactions") or []),
        budgets={k: float(v or 0) for k, v in (state.get("budgets") or {}).items()},
        savings_goal=dict(state.get("savingsGoal") or {}),
        flexifi_mode=str(state.get("flexiFiMode", "balanced")),
    )


async def generate_coach_guidance(
    *,
    state: dict[str, Any],
    question: Optional[str] = None,
) -> dict[str, Any]:
    """Produce deterministic AI coach guidance, optionally enhanced by Gemini."""
    dna = compute_dna_for_state(state)
    rule_insights = compute_rule_insights_for_state(state)

    top_insight = (
        dna["insights"][0]
        if dna.get("insights")
        else "Keep protecting essential needs and reviewing your discretionary transactions."
    )
    weakest_trait = min(dna["traits"], key=lambda t: t["score"]) if dna.get("traits") else None

    deterministic_advice = (
        f"Archetype: {dna['archetype']}. {top_insight} "
        + (
            f"Focus next on {weakest_trait['label']} ({weakest_trait['score']}%) against {weakest_trait['bossName']}."
            if weakest_trait
            else ""
        )
    ).strip()

    source = "deterministic-ai"
    advice = deterministic_advice

    api_key = (settings.GEMINI_API_KEY or "").strip()
    if api_key and api_key != "MY_GEMINI_API_KEY":
        prompt = (
            "You are Lumi, AuraRupee's supportive non-shaming financial companion. "
            "Respond in 2 concise sentences with practical student budget advice. "
            f"Archetype: {dna['archetype']}. Essential spend: ₹{dna['essentialSpend']}, "
            f"Discretionary spend: ₹{dna['discretionarySpend']}. "
            f"Key signal: {top_insight}. "
            + (f"Student asks: {question}" if question else "")
        )
        try:
            url = (
                "https://generativelanguage.googleapis.com/v1beta/models/"
                f"gemini-2.0-flash:generateContent?key={api_key}"
            )
            async with httpx.AsyncClient(timeout=6.0) as client:
                resp = await client.post(
                    url,
                    json={"contents": [{"parts": [{"text": prompt}]}]},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    text = (
                        data.get("candidates", [{}])[0]
                        .get("content", {})
                        .get("parts", [{}])[0]
                        .get("text", "")
                        .strip()
                    )
                    if text:
                        advice = text
                        source = "gemini+deterministic"
        except Exception as exc:
            logger.debug("Gemini enrichment unavailable, using deterministic AI: %s", exc)

    return {
        "advice": advice,
        "source": source,
        "archetype": dna["archetype"],
        "modeSummary": rule_insights["modeSummary"],
        "microLessons": dna.get("microLessons", []),
        "suggestedMissionIds": dna.get("suggestedMissionIds", []),
    }


__all__ = [
    "compute_dna_for_state",
    "compute_rule_insights_for_state",
    "generate_coach_guidance",
    "is_transaction_essential",
    "scale_tokens",
    "simulate_decision_for_state",
]
