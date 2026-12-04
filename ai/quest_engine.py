"""
AuraRupee - Adaptive Financial Quest Engine
Owner: Logitha (AI Track)

Pure function module. No DB, no network, no LLM.
Takes transaction + user mode + budget status → returns quest dict or None.
"""

# ==========================================
# BOSS MAP (from RULES.md Section 1.2)
# ==========================================
BOSS_MAP = {
    "Food":         {"name": "Hunger Monster",   "base_hp": 100, "sprite": "hunger-monster.png"},
    "Transport":    {"name": "Fuel Phantom",     "base_hp": 80,  "sprite": "fuel-phantom.png"},
    "Shopping":     {"name": "Impulse Dragon",   "base_hp": 120, "sprite": "impulse-dragon.png"},
    "Entertainment":{"name": "Distraction Demon","base_hp": 90,  "sprite": "distraction-demon.png"},
}

# ==========================================
# FLEXIFI MODE MULTIPLIERS (RULES.md Section 1.1)
# ==========================================
MODE_MULTIPLIERS = {
    "lock":      {"hp_multiplier": 1.20, "reward_multiplier": 2.00},
    "balanced":  {"hp_multiplier": 1.00, "reward_multiplier": 1.00},
    "flex":      {"hp_multiplier": 0.80, "reward_multiplier": 0.60},
    "hardcore":  {"hp_multiplier": 0.60, "reward_multiplier": 0.30},
}

# Base reward for any quest (before mode multiplier)
BASE_REWARD_TOKENS = 50

# Threshold: Only trigger a boss if the transaction is at least 80% of category budget
# OR if category spend already exceeded budget
TRIGGER_THRESHOLD = 0.80


def _get_mode_stats(mode: str) -> dict:
    """Safe lookup for mode multipliers. Defaults to balanced if unknown."""
    return MODE_MULTIPLIERS.get(mode.lower().strip(), MODE_MULTIPLIERS["balanced"])


def _get_boss_for_category(category: str) -> dict:
    """Safe lookup for boss mapping. Returns None if category has no boss."""
    return BOSS_MAP.get(category)


def generate_quest(transaction: dict, mode: str, budget_status: dict) -> dict | None:
    """
    Generate a Spend Boss quest based on a transaction.

    Args:
        transaction: {
            'id': int,
            'category': str,       # e.g., "Food"
            'amount': float,       # e.g., 300.0
            'merchant': str,       # e.g., "Swiggy"
            'date': str            # 'YYYY-MM-DD'
        }
        mode: str                  # 'lock' | 'balanced' | 'flex' | 'hardcore'
        budget_status: {
            'category_budget': float,   # Total budget for this category this month
            'category_spent': float,    # Amount already spent in this category
            'monthly_limit': float,
            'monthly_spent': float
        }

    Returns:
        quest dict matching CONTRACT.md shape, or None if no trigger.
    """
    if not transaction or not isinstance(transaction, dict):
        return None

    category = transaction.get("category", "").strip()
    amount = float(transaction.get("amount", 0))
    merchant = transaction.get("merchant", "Unknown")

    # Step 1: Does this category have a boss?
    boss = _get_boss_for_category(category)
    if boss is None:
        return None  # Category has no boss → no quest

    # Step 2: Is the transaction large enough to trigger?
    cat_budget = float(budget_status.get("category_budget", 0))
    cat_spent = float(budget_status.get("category_spent", 0))

    if cat_budget <= 0:
        return None  # No budget set for this category → can't measure

    # Trigger if: single transaction is 80%+ of budget, OR already exceeded budget
    single_tx_ratio = amount / cat_budget
    total_spent_ratio = (cat_spent + amount) / cat_budget

    if single_tx_ratio < TRIGGER_THRESHOLD and total_spent_ratio < 1.0:
        return None  # Not significant enough → no boss appears

    # Step 3: Apply mode multipliers (ADAPTIVE DIFFICULTY)
    mode_stats = _get_mode_stats(mode)
    boss_max_hp = int(boss["base_hp"] * mode_stats["hp_multiplier"])
    reward_tokens = int(BASE_REWARD_TOKENS * mode_stats["reward_multiplier"])

    # Step 4: Calculate initial damage already dealt by this transaction
    # (The boss takes damage proportional to how much was spent)
    damage = int(boss_max_hp * min(single_tx_ratio, 1.0))
    current_hp = max(boss_max_hp - damage, 10)  # Never insta-kill; min 10 HP

    # Step 5: Build the quest object
    return {
        "boss_name": boss["name"],
        "boss_sprite": boss["sprite"],
        "boss_max_hp": boss_max_hp,
        "boss_hp": current_hp,
        "title": f"Stay under ₹{int(cat_budget)} on {category} for 24h",
        "reward_tokens": reward_tokens,
        "status": "active",
        "category": category,
        "mode": mode.lower(),
        "triggered_by": merchant,
    }


def calculate_damage_on_complete(quest: dict, damage_fraction: float = 0.5) -> int:
    """
    When user clicks 'Complete Quest', calculate how much HP the boss loses.
    Default: 50% of max HP. (Kavi Nisha calls this from POST /complete)
    """
    if not quest:
        return 0
    return int(quest.get("boss_max_hp", 0) * damage_fraction)


def apply_mode_switch(active_quest: dict, new_mode: str) -> dict:
    """
    When user switches FlexiFi mode mid-quest, scale the boss HP + reward.
    This is your LIVE DEMO MOMENT: switch to Lock → HP bar visibly extends.
    """
    if not active_quest:
        return active_quest

    boss = _get_boss_for_category(active_quest.get("category", ""))
    if boss is None:
        return active_quest

    old_mode = active_quest.get("mode", "balanced")
    old_stats = _get_mode_stats(old_mode)
    new_stats = _get_mode_stats(new_mode)

    # Scale relative to new mode
    new_max_hp = int(boss["base_hp"] * new_stats["hp_multiplier"])
    new_reward = int(BASE_REWARD_TOKENS * new_stats["reward_multiplier"])

    # Preserve HP percentage so bar visually "stretches"
    old_max = active_quest.get("boss_max_hp", 100)
    old_hp = active_quest.get("boss_hp", old_max)
    hp_percent = old_hp / old_max if old_max > 0 else 1.0

    updated = active_quest.copy()
    updated["boss_max_hp"] = new_max_hp
    updated["boss_hp"] = int(new_max_hp * hp_percent)
    updated["reward_tokens"] = new_reward
    updated["mode"] = new_mode.lower()

    return updated