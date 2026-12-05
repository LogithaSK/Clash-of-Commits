"""
AuraRupee - Difficulty Scaling Helper
Owner: Logitha (AI Track)

Single source of truth for FlexiFi mode math.
Imported by:
  - ai/quest_engine.py     (boss HP + reward generation)
  - backend/services/token_engine.py  (Kavi Nisha's token awards)
  - backend/services/flexifi_engine.py (mode switch logic)

RULE: Never hardcode mode multipliers anywhere else. Always import from here.
"""

# ==========================================
# FLEXIFI MODE DEFINITIONS (RULES.md Section 1.1)
# ==========================================
FLEXIFI_MODES = {
    "lock": {
        "label": "Lock",
        "description": "Strict budget commitments. Highest rewards.",
        "hp_multiplier": 1.20,
        "reward_multiplier": 2.00,
        "daily_budget_multiplier": 1.00,   # budget stays as set
    },
    "balanced": {
        "label": "Balanced",
        "description": "Planned spending with some flexibility.",
        "hp_multiplier": 1.00,
        "reward_multiplier": 1.00,
        "daily_budget_multiplier": 1.00,
    },
    "flex": {
        "label": "Flex",
        "description": "More spending freedom, softer limits.",
        "hp_multiplier": 0.80,
        "reward_multiplier": 0.60,
        "daily_budget_multiplier": 1.10,   # 10% buffer on daily budget
    },
    "hardcore": {
        "label": "Hardcore Flex",
        "description": "Maximum flexibility. Lowest rewards.",
        "hp_multiplier": 0.60,
        "reward_multiplier": 0.30,
        "daily_budget_multiplier": 1.25,   # 25% buffer on daily budget
    },
}

DEFAULT_MODE = "balanced"


# ==========================================
# PUBLIC HELPER FUNCTIONS
# ==========================================

def normalize_mode(mode: str) -> str:
    """Convert any user input to a valid mode key. Defaults to 'balanced'."""
    if not isinstance(mode, str):
        return DEFAULT_MODE
    key = mode.lower().strip()
    return key if key in FLEXIFI_MODES else DEFAULT_MODE


def get_mode_config(mode: str) -> dict:
    """Return the full config dict for a mode. Always safe to call."""
    return FLEXIFI_MODES[normalize_mode(mode)]


def get_hp_multiplier(mode: str) -> float:
    """Boss HP scale factor for this mode."""
    return get_mode_config(mode)["hp_multiplier"]


def get_reward_multiplier(mode: str) -> float:
    """Token reward scale factor for this mode."""
    return get_mode_config(mode)["reward_multiplier"]


def get_daily_budget_multiplier(mode: str) -> float:
    """Daily budget buffer (FlexiFi modes allow extra slack)."""
    return get_mode_config(mode)["daily_budget_multiplier"]


def scale_tokens(base_tokens: int, mode: str) -> int:
    """Apply mode multiplier to a base token amount. Always returns int."""
    multiplier = get_reward_multiplier(mode)
    return int(base_tokens * multiplier)


def scale_boss_hp(base_hp: int, mode: str) -> int:
    """Apply mode multiplier to a base boss HP. Always returns int >= 1."""
    multiplier = get_hp_multiplier(mode)
    return max(int(base_hp * multiplier), 1)


def get_all_modes() -> list:
    """Return list of all modes for the frontend mode selector."""
    return [
        {
            "key": key,
            "label": cfg["label"],
            "description": cfg["description"],
            "hp_multiplier": cfg["hp_multiplier"],
            "reward_multiplier": cfg["reward_multiplier"],
        }
        for key, cfg in FLEXIFI_MODES.items()
    ]


# ==========================================
# CONVENIENCE: Token Award Preview
# ==========================================

def describe_mode(mode: str) -> str:
    """Human-readable summary for toast messages."""
    cfg = get_mode_config(mode)
    return f"{cfg['label']} mode: ×{cfg['reward_multiplier']} rewards, ×{cfg['hp_multiplier']} boss HP"