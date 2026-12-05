"""
AuraRupee - Deterministic Financial DNA & Coaching Engine
Pure function module: no DB, no network, no required LLM calls.
Supports both AuraRupee RPG categories and core SpendSense categories.
"""

from typing import Any

from ai.difficulty_scaling import describe_mode, normalize_mode
from ai.insights_engine import ESSENTIAL_CATEGORIES, generate_insights

ALL_RPG_CATEGORIES = (
    "Groceries & Staples",
    "Dining & Delivery",
    "Healthcare",
    "Commute & Travel",
    "Shopping & Gear",
    "Impulse & Digital",
    "Entertainment & Misc",
)

RPG_ESSENTIAL_CATEGORIES = {
    "Groceries & Staples",
    "Healthcare",
    "Commute & Travel",
} | set(ESSENTIAL_CATEGORIES)

TRAIT_TO_BOSS = {
    "foodDiscipline": "hunger-monster",
    "impulseControl": "shopping-goblin",
    "planningClarity": "impulse-phantom",
    "patienceIndex": "patience-phantom",
}


def is_transaction_essential(tx: dict[str, Any]) -> bool:
    """Return True if a transaction is explicitly essential or in an essential category."""
    if tx.get("isEssential") or tx.get("is_essential"):
        return True
    return str(tx.get("category", "")).strip() in RPG_ESSENTIAL_CATEGORIES


def _format_inr(value: float | int) -> str:
    """Format an integer rupee amount with standard grouping."""
    rounded = int(round(value))
    return f"₹{rounded:,}"


def compute_financial_dna(
    *,
    monthly_income: float,
    transactions: list[dict[str, Any]],
    budgets: dict[str, float],
    watchlist: list[dict[str, Any]],
    bosses: list[dict[str, Any]],
    flexifi_mode: str = "balanced",
    current_date: str = "2026-12-05",
) -> dict[str, Any]:
    """Compute a deterministic Financial DNA report from user state.

    Returns a dictionary matching the frontend ``FinancialDnaReport`` shape,
    enriched with ``micro_lessons`` and ``mode_summary`` from the AI track.
    """
    essential_spend = 0.0
    discretionary_spend = 0.0
    discretionary_by_cat: dict[str, float] = {c: 0.0 for c in ALL_RPG_CATEGORIES}

    for tx in transactions:
        amount = float(tx.get("amount", 0) or 0)
        cat = str(tx.get("category", ""))
        if is_transaction_essential(tx):
            essential_spend += amount
        else:
            discretionary_spend += amount
            discretionary_by_cat[cat] = discretionary_by_cat.get(cat, 0.0) + amount

    total_spend = essential_spend + discretionary_spend

    # 1. Food Discipline (Hunger Monster)
    dining_spend = discretionary_by_cat.get("Dining & Delivery", 0.0) + discretionary_by_cat.get("Food", 0.0)
    dining_budget = max(1.0, float(budgets.get("Dining & Delivery", budgets.get("Food", 2500)) or 2500))
    dining_ratio = dining_spend / dining_budget
    food_discipline = round(max(15.0, min(98.0, 100.0 - max(0.0, dining_ratio - 0.35) * 65.0)))

    # 2. Impulse Control (Shopping Goblin + Impulse Phantom)
    impulse_spend = (
        discretionary_by_cat.get("Shopping & Gear", 0.0)
        + discretionary_by_cat.get("Impulse & Digital", 0.0)
        + discretionary_by_cat.get("Shopping", 0.0)
    )
    impulse_budget = max(
        1.0,
        float(budgets.get("Shopping & Gear", budgets.get("Shopping", 2500)) or 2500)
        + float(budgets.get("Impulse & Digital", 1500) or 1500),
    )
    impulse_ratio = impulse_spend / impulse_budget
    skipped_count = sum(1 for w in watchlist if w.get("status") == "skipped")
    impulse_control = round(
        max(15.0, min(98.0, 95.0 - max(0.0, impulse_ratio - 0.30) * 60.0 + skipped_count * 6.0))
    )

    # 3. Planning Clarity (Reviewed % + active budgets + income buffer)
    reviewed_count = sum(1 for t in transactions if t.get("reviewed"))
    reviewed_share = reviewed_count / len(transactions) if transactions else 0.5
    active_budgets_count = sum(1 for c in ALL_RPG_CATEGORIES if float(budgets.get(c, 0) or 0) > 0)
    income_buffer = (
        max(0.0, (monthly_income - total_spend) / monthly_income)
        if monthly_income > 0
        else 0.2
    )
    planning_clarity = round(
        max(
            20.0,
            min(
                98.0,
                reviewed_share * 45.0
                + (active_budgets_count / len(ALL_RPG_CATEGORIES)) * 35.0
                + income_buffer * 30.0,
            ),
        )
    )

    # 4. Patience Index (Patience Phantom — Watchlist usage & skipped vs bought)
    waiting_or_skipped = sum(
        1 for w in watchlist if w.get("status") in ("waiting", "skipped")
    )
    bought_from_watchlist = sum(1 for w in watchlist if w.get("status") == "bought")
    entertainment_budget = max(
        1.0,
        float(budgets.get("Entertainment & Misc", budgets.get("Entertainment", 1500)) or 1500),
    )
    entertainment_ratio = (
        discretionary_by_cat.get("Entertainment & Misc", 0.0)
        + discretionary_by_cat.get("Entertainment", 0.0)
    ) / entertainment_budget
    patience_index = round(
        max(
            20.0,
            min(
                98.0,
                52.0
                + waiting_or_skipped * 12.0
                - bought_from_watchlist * 10.0
                - max(0.0, entertainment_ratio - 0.8) * 25.0,
            ),
        )
    )

    traits = [
        {
            "key": "foodDiscipline",
            "label": "Food Discipline",
            "score": food_discipline,
            "bossName": "Hunger Monster",
            "explanation": (
                f"Dining & delivery is {_format_inr(dining_spend)} against your "
                f"{_format_inr(dining_budget)} cap (essential groceries excluded)."
            ),
        },
        {
            "key": "impulseControl",
            "label": "Impulse Control",
            "score": impulse_control,
            "bossName": "Shopping Goblin",
            "explanation": (
                f"Discretionary gear & digital spend is {_format_inr(impulse_spend)} of "
                f"{_format_inr(impulse_budget)} combined budget (+{skipped_count} skipped impulse buys)."
            ),
        },
        {
            "key": "planningClarity",
            "label": "Planning Clarity",
            "score": planning_clarity,
            "bossName": "Impulse Phantom",
            "explanation": (
                f"{reviewed_count}/{len(transactions)} transactions reviewed and "
                f"{active_budgets_count}/{len(ALL_RPG_CATEGORIES)} category budgets configured."
            ),
        },
        {
            "key": "patienceIndex",
            "label": "Patience Index",
            "score": patience_index,
            "bossName": "Patience Phantom",
            "explanation": (
                f"{waiting_or_skipped} active/skipped cooling-off evaluations in Future Simulator "
                f"({bought_from_watchlist} purchased early)."
            ),
        },
    ]

    avg = (food_discipline + impulse_control + planning_clarity + patience_index) / 4.0
    archetype = "Mindful Navigator"
    archetype_summary = (
        "You balance practical essentials with steady awareness of discretionary leaks."
    )

    if avg >= 78 and planning_clarity >= 75:
        archetype = "Tactical Saver"
        archetype_summary = (
            "High budget clarity and disciplined discretionary restraint keep your Aura reserves climbing."
        )
    elif patience_index >= 72 and impulse_control >= 70:
        archetype = "Balanced Strategist"
        archetype_summary = (
            "You pause before discretionary purchases and protect essential needs reliably."
        )
    elif avg < 58:
        archetype = "Spontaneous Explorer"
        archetype_summary = (
            "Unplanned dining or quick impulse purchases are pulling energy from your savings "
            "goals—short missions can quickly reverse this."
        )

    essential_share_percent = (
        round((essential_spend / total_spend) * 100) if total_spend > 0 else 0
    )

    insights: list[str] = []
    if dining_spend > dining_budget * 0.8:
        pct = round((dining_spend / dining_budget) * 100)
        insights.append(
            f"Dining & Delivery has reached {pct}% of its {_format_inr(dining_budget)} budget. "
            "Review entries with Hunger Monster missions."
        )
    else:
        insights.append(
            f"Essential expenses ({essential_share_percent}% of total spend) are shielded by "
            "Essential Protection and never penalise boss challenges."
        )

    if waiting_or_skipped == 0:
        insights.append(
            "Run a potential purchase through the Future Simulator (7-Day Wait) to strengthen your Patience Index."
        )
    else:
        plural = "s" if waiting_or_skipped > 1 else ""
        insights.append(
            f"You have {waiting_or_skipped} cooling-off item{plural} tracked in Future Simulator, reducing impulse drift."
        )

    unreviewed = len(transactions) - reviewed_count
    if unreviewed > 0:
        plural = "s" if unreviewed > 1 else ""
        insights.append(
            f"{unreviewed} transaction{plural} still need review in Economy Terminal."
        )

    # Also evaluate deterministic rules engine micro-lessons
    normalized_txs = [
        {
            "id": tx.get("id", idx),
            "category": tx.get("category", "Other"),
            "amount": float(tx.get("amount", 0) or 0),
            "date": str(tx.get("date", current_date))[:10],
            "merchant": tx.get("title") or tx.get("merchant") or "Merchant",
        }
        for idx, tx in enumerate(transactions)
    ]
    rule_budget = {
        "monthly_limit": float(monthly_income or 0) * 0.7 if monthly_income else sum(float(v or 0) for v in budgets.values()),
        "category_limits": {k: float(v or 0) for k, v in budgets.items()},
    }
    rule_insights = generate_insights(normalized_txs, rule_budget, current_date)
    micro_lessons = []
    seen_tips: set[str] = set()
    for item in rule_insights:
        tip = item.get("contextual_tip")
        if tip and tip not in seen_tips:
            seen_tips.add(tip)
            micro_lessons.append(tip)

    # Suggest top 2 lowest-scoring boss lines that aren't pacified yet
    suggested_mission_ids: list[str] = []
    sorted_traits = sorted(traits, key=lambda t: t["score"])
    boss_by_id = {b.get("id"): b for b in bosses}
    for trait in sorted_traits:
        boss = boss_by_id.get(TRAIT_TO_BOSS[trait["key"]])
        if not boss or boss.get("status") == "pacified":
            continue
        missions = sorted(boss.get("missions", []), key=lambda m: m.get("order", 0))
        next_mission = next((m for m in missions if m.get("status") != "claimed"), None)
        if next_mission and next_mission.get("id"):
            suggested_mission_ids.append(str(next_mission["id"]))
        if len(suggested_mission_ids) >= 2:
            break

    mode_key = normalize_mode(flexifi_mode)

    return {
        "archetype": archetype,
        "archetypeSummary": archetype_summary,
        "traits": traits,
        "essentialSharePercent": essential_share_percent,
        "discretionarySpend": round(discretionary_spend, 2),
        "essentialSpend": round(essential_spend, 2),
        "insights": insights,
        "suggestedMissionIds": suggested_mission_ids,
        "microLessons": micro_lessons,
        "modeSummary": describe_mode(mode_key),
    }
