"""Spend Boss engine (deterministic and pure).

The Spend Boss engine converts real spending signals into a game-only boss
challenge. It performs no database or network access and never changes real
financial records.

Responsible-design rules enforced here:

* Essential-sensitive categories are never eligible for boss generation.
* HP is a game score, never a real amount of money.
* HP and damage are deterministic integers with configured bounds.
* Damage uses the FlexiFi boss-damage multiplier from the existing engine.
* Descriptions and recommendations are supportive and non-shaming.
"""

from decimal import Decimal, ROUND_HALF_UP
from typing import Optional, Sequence, Union

from app.engines.flexifi import calculate_boss_damage_multiplier
from app.engines.quest import get_category_policy, normalize_category
from app.schemas.flexifi import FlexiFiMode
from app.schemas.spendsense import SpendInsightResponse


# ---------------------------------------------------------------------------
# Boss states
# ---------------------------------------------------------------------------
BOSS_STATUS_ACTIVE = "ACTIVE"
BOSS_STATUS_DEFEATED = "DEFEATED"

# Boss generation triggers (uppercase, matching the Quest Engine convention).
TRIGGER_BUDGET_EXCEEDED = "BUDGET_EXCEEDED"
TRIGGER_BUDGET_ALERT = "BUDGET_ALERT"
TRIGGER_SPEND_INSIGHT = "SPEND_INSIGHT"

# ---------------------------------------------------------------------------
# Central HP configuration
# ---------------------------------------------------------------------------
BASE_BOSS_HP = 100
MIN_BOSS_HP = 50
MAX_BOSS_HP = 500
ESSENTIAL_BOSS_HP = MIN_BOSS_HP

# Budget-utilization tiers: (threshold percent, HP bonus). First match wins.
UTILIZATION_HP_TIERS: tuple[tuple[Decimal, int], ...] = (
    (Decimal("300"), 200),
    (Decimal("200"), 150),
    (Decimal("150"), 120),
    (Decimal("100"), 90),
    (Decimal("80"), 60),
    (Decimal("50"), 30),
)

# Repeated-spending tiers: (transaction count, HP bonus). First match wins.
TRANSACTION_HP_TIERS: tuple[tuple[int, int], ...] = (
    (10, 60),
    (5, 30),
    (2, 10),
)

# SpendSense insight severity bonuses.
SEVERITY_HP_BONUS: dict[str, int] = {
    "CRITICAL": 80,
    "WARNING": 40,
    "INFO": 20,
}

# Average daily spend tiers: (average amount, HP bonus). First match wins.
DAILY_SPEND_HP_TIERS: tuple[tuple[Decimal, int], ...] = (
    (Decimal("100"), 60),
    (Decimal("50"), 40),
    (Decimal("20"), 20),
)

_SEVERITY_ORDER: dict[str, int] = {
    "INFO": 1,
    "WARNING": 2,
    "CRITICAL": 3,
}

# Deterministic, category-specific boss names.
_BOSS_NAMES: dict[str, str] = {
    "shopping": "The Impulse Shopper",
    "entertainment": "The Leisure Lurker",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _to_decimal(value: Union[Decimal, int, float, str]) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def clamp_boss_hp(value: int) -> int:
    """Clamp game HP to the configured minimum and maximum."""
    return max(MIN_BOSS_HP, min(MAX_BOSS_HP, int(value)))


def is_boss_eligible_category(category: str) -> bool:
    """Return True only for explicitly discretionary categories.

    The Quest Engine's category policy is the single source of truth. Essential
    and unknown categories are excluded because transactions have no
    ``is_essential`` flag and their spending cannot be assumed discretionary.
    """
    policy = get_category_policy(category)
    return policy.allow_numeric_target and not policy.is_essential_sensitive


def get_insight_severity_for_category(
    insights: Sequence[SpendInsightResponse], category: str
) -> Optional[str]:
    """Return the highest structured severity for a category, if any.

    This uses the structured ``severity`` and ``category`` fields rather than
    matching human-readable insight titles.
    """
    normalized = normalize_category(category)
    highest: Optional[str] = None
    for insight in insights:
        if not insight.category:
            continue
        if normalize_category(insight.category) != normalized:
            continue
        severity = (insight.severity or "").upper()
        if _SEVERITY_ORDER.get(severity, 0) > _SEVERITY_ORDER.get(highest or "", 0):
            highest = severity
    return highest


# ---------------------------------------------------------------------------
# HP calculation
# ---------------------------------------------------------------------------
def calculate_boss_hp(
    category_total: Union[Decimal, int, float, str],
    budget_utilization_percent: Optional[Union[Decimal, int, float, str]] = None,
    transaction_count: int = 0,
    insight_severity: Optional[str] = None,
    is_essential_sensitive: bool = False,
    analysis_days: int = 30,
) -> int:
    """Calculate deterministic boss HP from real spending signals.

    Essential-sensitive categories always receive the protected minimum HP.
    Missing budget data and empty histories are handled safely: they simply
    contribute no bonus. The result is always within the configured bounds.
    """
    if is_essential_sensitive:
        return ESSENTIAL_BOSS_HP

    hp = BASE_BOSS_HP

    if budget_utilization_percent is not None:
        utilization = _to_decimal(budget_utilization_percent)
        for threshold, bonus in UTILIZATION_HP_TIERS:
            if utilization >= threshold:
                hp += bonus
                break

    for count, bonus in TRANSACTION_HP_TIERS:
        if transaction_count >= count:
            hp += bonus
            break

    hp += SEVERITY_HP_BONUS.get((insight_severity or "").upper(), 0)

    days = max(1, int(analysis_days))
    daily_average = _to_decimal(category_total) / Decimal(days)
    for threshold, bonus in DAILY_SPEND_HP_TIERS:
        if daily_average >= threshold:
            hp += bonus
            break

    return clamp_boss_hp(hp)


# ---------------------------------------------------------------------------
# Damage calculation
# ---------------------------------------------------------------------------
def get_quest_base_damage(quest) -> int:
    """Return a quest's mode-independent base damage.

    ``token_reward`` is fixed per quest template in Phase 6 and does not change
    with FlexiFi mode, which makes it a stable difficulty proxy. The current
    mode multiplier is applied separately at damage time.
    """
    return max(0, int(getattr(quest, "token_reward", 0) or 0))


def calculate_boss_damage(
    base_damage: Union[Decimal, int, float, str], mode: FlexiFiMode
) -> int:
    """Apply the FlexiFi boss damage multiplier to a quest's base damage.

    The multiplier comes from the existing FlexiFi engine, so LOCK, BALANCED,
    FLEX, and HARDCORE_FLEX always match their configured values. Damage is
    never negative; HARDCORE_FLEX's zero multiplier yields zero damage.
    """
    base = max(0, int(_to_decimal(base_damage)))
    if base == 0:
        return 0
    multiplier = calculate_boss_damage_multiplier(mode)
    raw = Decimal(base) * multiplier
    return max(0, int(raw.quantize(Decimal("1"), rounding=ROUND_HALF_UP)))


def calculate_remaining_hp(current_hp: int, damage: int) -> int:
    """Subtract damage, clamping remaining HP at zero."""
    return max(0, int(current_hp) - max(0, int(damage)))


def determine_boss_status(remaining_hp: int) -> str:
    """Return DEFEATED at zero HP, otherwise ACTIVE."""
    return BOSS_STATUS_DEFEATED if int(remaining_hp) <= 0 else BOSS_STATUS_ACTIVE


# ---------------------------------------------------------------------------
# Presentation helpers
# ---------------------------------------------------------------------------
def generate_boss_name(category: str) -> str:
    """Return a deterministic, category-specific boss name."""
    key = normalize_category(category)
    known = _BOSS_NAMES.get(key)
    if known is not None:
        return known
    label = (category or "Spending").strip() or "Spending"
    return f"The {label} Overspending Boss"


def generate_boss_description(
    category: str,
    max_hp: int,
    is_essential_sensitive: bool = False,
) -> str:
    """Return a supportive description that separates game HP from money."""
    label = (category or "spending").strip() or "spending"
    if is_essential_sensitive:
        return (
            f"This is a supportive awareness challenge for {label}. Its "
            f"{int(max_hp)} HP is a game score, not a real amount of money. "
            "Essential spending is protected and is never treated as a failure."
        )
    return (
        f"This boss represents a gameplay challenge for optional {label} "
        f"spending. Its {int(max_hp)} HP is a game score, not a real amount of "
        "money. Your real transactions and budgets are unchanged, and essential "
        "expenses are never part of this challenge."
    )


def get_boss_recommendations(
    category: str,
    utilization_percent: Optional[Union[Decimal, int, float, str]] = None,
    is_essential_sensitive: bool = False,
) -> list[str]:
    """Return deterministic, non-shaming recommendations."""
    label = (category or "spending").strip() or "spending"
    recommendations = [
        f"Review optional {label} purchases before checking out.",
        "Your real budget and transaction history stay exactly the same.",
        "Essential expenses are always protected.",
    ]
    if utilization_percent is not None:
        utilization = _to_decimal(utilization_percent)
        recommendations.append(
            f"Current {label} budget utilization is {utilization}%."
        )
    if is_essential_sensitive:
        recommendations.append(
            "This category is treated as essential-sensitive, so no reduction "
            "target is required."
        )
    return recommendations
