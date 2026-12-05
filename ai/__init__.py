"""AuraRupee deterministic AI & rule engine package."""

from ai.decision_simulator import simulate_decision
from ai.difficulty_scaling import (
    DEFAULT_MODE,
    FLEXIFI_MODES,
    describe_mode,
    get_all_modes,
    get_daily_budget_multiplier,
    get_hp_multiplier,
    get_mode_config,
    get_reward_multiplier,
    normalize_mode,
    scale_boss_hp,
    scale_tokens,
)
from ai.financial_dna import compute_financial_dna
from ai.insights_engine import ESSENTIAL_CATEGORIES, generate_insights
from ai.quest_engine import (
    apply_mode_switch,
    calculate_damage_on_complete,
    generate_quest,
)

__all__ = [
    "DEFAULT_MODE",
    "ESSENTIAL_CATEGORIES",
    "FLEXIFI_MODES",
    "apply_mode_switch",
    "calculate_damage_on_complete",
    "compute_financial_dna",
    "describe_mode",
    "generate_insights",
    "generate_quest",
    "get_all_modes",
    "get_daily_budget_multiplier",
    "get_hp_multiplier",
    "get_mode_config",
    "get_reward_multiplier",
    "normalize_mode",
    "scale_boss_hp",
    "scale_tokens",
    "simulate_decision",
]
