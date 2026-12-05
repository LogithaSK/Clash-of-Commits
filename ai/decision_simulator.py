"""
AuraRupee - Deterministic Decision Lab / Future Simulator Engine
Pure function module: no DB, no network, no required LLM calls.
Compares Buy Now vs Wait 7 Days vs Save Towards Goal with Essential Protection.
"""

from typing import Any

from ai.difficulty_scaling import get_reward_multiplier, normalize_mode
from ai.financial_dna import RPG_ESSENTIAL_CATEGORIES, is_transaction_essential


def _format_inr(value: float | int) -> str:
    rounded = int(round(value))
    return f"₹{rounded:,}"


def simulate_decision(
    *,
    title: str,
    amount: float,
    category: str,
    transactions: list[dict[str, Any]],
    budgets: dict[str, float],
    savings_goal: dict[str, Any],
    flexifi_mode: str = "balanced",
) -> dict[str, Any]:
    """Evaluate a prospective purchase across 3 deterministic paths.

    Returns a dictionary matching the frontend ``DecisionLabResult`` shape,
    plus ``essentialProtected`` and ``contextualTip`` metadata.
    """
    safe_amount = max(0.0, float(amount or 0))
    clean_title = (title or "Planned Item").strip() or "Planned Item"
    essential_protected = category in RPG_ESSENTIAL_CATEGORIES

    current_cat_spend = sum(
        float(tx.get("amount", 0) or 0)
        for tx in transactions
        if tx.get("category") == category and not is_transaction_essential(tx)
    )
    budget_cap = float(budgets.get(category, 0) or 0)
    remaining_before = budget_cap - current_cat_spend
    remaining_after = remaining_before - safe_amount
    exceeds_budget = budget_cap > 0 and remaining_after < 0
    overrun_amount = abs(remaining_after) if exceeds_budget else 0.0

    monthly_contribution = float(savings_goal.get("monthlyContribution", 0) or 0)
    daily_saving_rate = max(1.0, monthly_contribution / 30.0)
    goal_delay_days = round(safe_amount / daily_saving_rate)

    current_saved = float(savings_goal.get("currentSaved", 0) or 0)
    target_amount = float(savings_goal.get("targetAmount", 0) or 0)
    goal_title = str(savings_goal.get("title", "Savings Goal"))

    new_saved_total = current_saved + safe_amount
    goal_completion_percent = (
        min(100, round((new_saved_total / target_amount) * 100))
        if target_amount > 0
        else 100
    )

    if exceeds_budget:
        buy_now_summary = (
            f'Buying "{clean_title}" pushes {category} {_format_inr(overrun_amount)} over its '
            f'{_format_inr(budget_cap)} budget and delays "{goal_title}" by ~{goal_delay_days} days.'
        )
    else:
        buy_now_summary = (
            f'Leaves {_format_inr(remaining_after)} in {category} budget and shifts '
            f'"{goal_title}" back by ~{goal_delay_days} days.'
        )

    mode_key = normalize_mode(flexifi_mode)
    multiplier = get_reward_multiplier(mode_key)

    if essential_protected:
        contextual_tip = (
            f"{category} is covered by Essential Expense Protection—prioritize needs cleanly without guilt."
        )
    elif exceeds_budget:
        contextual_tip = (
            "Rule of Thumb: Waiting 7 days eliminates ~70% of impulse regret while protecting your monthly goal."
        )
    else:
        contextual_tip = (
            f"Current FlexiFi mode ({mode_key}) grants ×{multiplier:g} token rewards on Patience missions."
        )

    return {
        "buyNow": {
            "remainingCategoryBudget": round(remaining_after, 2),
            "exceedsBudget": exceeds_budget,
            "overrunAmount": round(overrun_amount, 2),
            "goalDelayDays": goal_delay_days,
            "summary": buy_now_summary,
        },
        "wait7Days": {
            "coolingOffDays": 7,
            "potentialSavings": round(safe_amount, 2),
            "patienceGainLabel": "Advances Patience Phantom progress",
            "summary": (
                f'Adding "{clean_title}" to the 7-day Watchlist preserves {_format_inr(safe_amount)} '
                "immediately and tests whether the urge lasts."
            ),
        },
        "saveTowardsGoal": {
            "newSavedTotal": round(new_saved_total, 2),
            "goalCompletionPercent": goal_completion_percent,
            "daysAccelerated": goal_delay_days,
            "summary": (
                f'Redirecting {_format_inr(safe_amount)} brings "{goal_title}" to {goal_completion_percent}% '
                f'({_format_inr(new_saved_total)} / {_format_inr(target_amount)}) and saves ~{goal_delay_days} days.'
            ),
        },
        "essentialProtected": essential_protected,
        "contextualTip": contextual_tip,
    }
