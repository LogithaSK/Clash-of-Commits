"""FlexiFi adaptive financial mode engine.

FlexiFi is a deterministic, rule-based layer that translates a student's
chosen financial discipline level into:

* spending alert sensitivity,
* quest difficulty,
* Spend Boss difficulty,
* behavioural recommendations.

All mode configuration lives here. Routers and services must read it through
the functions in this module instead of hardcoding thresholds or multipliers.

This engine never changes actual money values, budgets or transactions. It only
provides guidance and gameplay modifiers.
"""

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional, Union

from app.schemas.flexifi import FlexiFiMode


# ---------------------------------------------------------------------------
# Alert levels
# ---------------------------------------------------------------------------
ALERT_LEVEL_NORMAL = "NORMAL"
ALERT_LEVEL_HIGH = "HIGH"

# Money/gameplay multipliers are kept at 2 decimal places for determinism.
_MULTIPLIER_PRECISION = Decimal("0.01")

ModeLike = Union[str, FlexiFiMode]


@dataclass(frozen=True)
class ModeConfiguration:
    """Immutable configuration for a single FlexiFi mode."""

    mode: FlexiFiMode
    display_name: str
    description: str
    alert_threshold: Decimal
    quest_difficulty_multiplier: Decimal
    boss_damage_multiplier: Decimal

    @property
    def mode_description(self) -> str:
        """Alias used by the game-engine integration contract."""
        return self.description

    def to_dict(self) -> dict:
        """Return the configuration as a plain mapping."""
        return {
            "mode": self.mode,
            "display_name": self.display_name,
            "description": self.description,
            "mode_description": self.description,
            "alert_threshold": self.alert_threshold,
            "quest_difficulty_multiplier": self.quest_difficulty_multiplier,
            "boss_damage_multiplier": self.boss_damage_multiplier,
        }

    def __getitem__(self, key: str):
        """Allow mapping-style access (``config["alert_threshold"]``)."""
        return self.to_dict()[key]


# ---------------------------------------------------------------------------
# Central mode configuration table (single source of truth)
# ---------------------------------------------------------------------------
_MODE_CONFIGURATIONS: dict[FlexiFiMode, ModeConfiguration] = {
    FlexiFiMode.LOCK: ModeConfiguration(
        mode=FlexiFiMode.LOCK,
        display_name="Lock",
        description=(
            "Strict financial discipline. Alerts begin at 70% of budget "
            "utilization, quests are harder, and disciplined spending deals "
            "more damage to Spend Bosses. All spending is still recorded."
        ),
        alert_threshold=Decimal("70"),
        quest_difficulty_multiplier=Decimal("2.0"),
        boss_damage_multiplier=Decimal("2.0"),
    ),
    FlexiFiMode.BALANCED: ModeConfiguration(
        mode=FlexiFiMode.BALANCED,
        display_name="Balanced",
        description=(
            "Moderate financial discipline. Alerts begin at 80% of budget "
            "utilization with standard quest and Spend Boss difficulty. "
            "All spending is still recorded."
        ),
        alert_threshold=Decimal("80"),
        quest_difficulty_multiplier=Decimal("1.0"),
        boss_damage_multiplier=Decimal("1.0"),
    ),
    FlexiFiMode.FLEX: ModeConfiguration(
        mode=FlexiFiMode.FLEX,
        display_name="Flex",
        description=(
            "Flexible spending behaviour. Alerts begin at 90% of budget "
            "utilization with reduced quest and Spend Boss difficulty. "
            "All spending is still recorded."
        ),
        alert_threshold=Decimal("90"),
        quest_difficulty_multiplier=Decimal("0.75"),
        boss_damage_multiplier=Decimal("0.75"),
    ),
    FlexiFiMode.HARDCORE_FLEX: ModeConfiguration(
        mode=FlexiFiMode.HARDCORE_FLEX,
        display_name="Hardcore Flex",
        description=(
            "Maximum spending freedom. Alerts only begin at 100% of budget "
            "utilization, quest difficulty is minimal, and Spend Bosses take "
            "no damage from mode modifiers. All transactions and budgets are "
            "still recorded."
        ),
        alert_threshold=Decimal("100"),
        quest_difficulty_multiplier=Decimal("0.5"),
        boss_damage_multiplier=Decimal("0.0"),
    ),
}

# Stable presentation order for the modes endpoint.
_MODE_ORDER: tuple[FlexiFiMode, ...] = (
    FlexiFiMode.LOCK,
    FlexiFiMode.BALANCED,
    FlexiFiMode.FLEX,
    FlexiFiMode.HARDCORE_FLEX,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _to_decimal(value: Union[Decimal, int, float, str]) -> Decimal:
    """Convert a numeric value to Decimal without floating-point surprises."""
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def _quantize_multiplier(value: Decimal) -> Decimal:
    """Round a multiplier to two decimal places deterministically."""
    return value.quantize(_MULTIPLIER_PRECISION, rounding=ROUND_HALF_UP)


def _looks_like_mode(value) -> bool:
    """Return True when a value is a supported mode name or enum member."""
    if isinstance(value, FlexiFiMode):
        return True
    return isinstance(value, str) and value in FlexiFiMode._value2member_map_


# ---------------------------------------------------------------------------
# Public engine API
# ---------------------------------------------------------------------------
def get_available_modes() -> list[FlexiFiMode]:
    """Return all supported modes in a stable, deterministic order."""
    return list(_MODE_ORDER)


def validate_mode(mode: ModeLike) -> FlexiFiMode:
    """Validate and normalize a mode value.

    Accepts a :class:`FlexiFiMode` or its exact string value. Validation is
    strict: only the four documented mode names are accepted.

    Raises:
        ValueError: If the mode is missing or not one of the supported modes.
    """
    if isinstance(mode, FlexiFiMode):
        return mode
    if mode is None:
        raise ValueError(
            "mode is required; expected one of: LOCK, BALANCED, FLEX, HARDCORE_FLEX."
        )
    try:
        return FlexiFiMode(str(mode).strip())
    except ValueError as exc:
        raise ValueError(
            f"Invalid FlexiFi mode {mode!r}; expected one of: "
            "LOCK, BALANCED, FLEX, HARDCORE_FLEX."
        ) from exc


def get_mode_configuration(mode: ModeLike) -> ModeConfiguration:
    """Return the central configuration for a mode.

    Raises:
        ValueError: If the mode is invalid.
    """
    return _MODE_CONFIGURATIONS[validate_mode(mode)]


def calculate_alert_level(
    utilization_percent: Optional[Union[Decimal, int, float, str]],
    mode: ModeLike,
    is_essential_expense: bool = False,
) -> str:
    """Return the alert level for a budget utilization value under a mode.

    The alert is HIGH when utilization is at or above the mode's alert
    threshold, otherwise NORMAL. A missing utilization (for example, when no
    budget is set) is treated as NORMAL.

    Essential expenses are never treated punitively, so they always return
    NORMAL regardless of utilization. This does not affect recordkeeping.

    For convenience the ``(mode, utilization)`` argument order is also
    accepted when the first argument is clearly a mode name.
    """
    # Tolerate the reversed (mode, utilization) calling convention.
    if _looks_like_mode(utilization_percent) and not _looks_like_mode(mode):
        utilization_percent, mode = mode, utilization_percent

    configuration = get_mode_configuration(mode)
    if is_essential_expense:
        return ALERT_LEVEL_NORMAL
    if utilization_percent is None:
        return ALERT_LEVEL_NORMAL

    utilization = _to_decimal(utilization_percent)
    if utilization >= configuration.alert_threshold:
        return ALERT_LEVEL_HIGH
    return ALERT_LEVEL_NORMAL


def calculate_quest_difficulty(
    mode: ModeLike,
    base_difficulty: Union[Decimal, int, float, str] = Decimal("1.0"),
) -> Decimal:
    """Apply the mode's quest difficulty multiplier to a base difficulty.

    With the default base of 1.0 the return value is the multiplier itself.
    """
    configuration = get_mode_configuration(mode)
    base = _to_decimal(base_difficulty)
    return _quantize_multiplier(base * configuration.quest_difficulty_multiplier)


def calculate_boss_damage_multiplier(mode: ModeLike) -> Decimal:
    """Return the Spend Boss damage multiplier for a mode."""
    return get_mode_configuration(mode).boss_damage_multiplier


def generate_mode_recommendations(
    mode: ModeLike,
    utilization_percent: Optional[Union[Decimal, int, float, str]] = None,
    is_essential_expense: bool = False,
) -> list[str]:
    """Generate deterministic, informative recommendations for a mode.

    Recommendations are intentionally non-coercive. Essential expenses are
    explicitly protected and never framed as a failure or penalty.
    """
    configuration = get_mode_configuration(mode)

    recommendations = [
        (
            f"{configuration.display_name} mode is active: alerts begin at "
            f"{configuration.alert_threshold}% of budget utilization."
        )
    ]

    if utilization_percent is not None:
        utilization = _to_decimal(utilization_percent)
        if is_essential_expense:
            recommendations.append(
                f"Budget utilization is {utilization}%. This essential expense "
                "is protected and does not affect game difficulty."
            )
        else:
            alert_level = calculate_alert_level(
                utilization, configuration.mode, is_essential_expense=False
            )
            if alert_level == ALERT_LEVEL_HIGH:
                recommendations.append(
                    f"Budget utilization is {utilization}%, at or above your "
                    f"{configuration.alert_threshold}% alert threshold. Consider "
                    "reviewing upcoming discretionary spending."
                )
            else:
                recommendations.append(
                    f"Budget utilization is {utilization}%, below your "
                    f"{configuration.alert_threshold}% alert threshold. No action "
                    "is required; keep tracking as usual."
                )
    elif is_essential_expense:
        recommendations.append(
            "This expense is marked essential. Essential spending is protected "
            "and does not affect game difficulty."
        )

    return recommendations


def interpret_budget_utilization(
    mode: ModeLike,
    utilization_percent: Optional[Union[Decimal, int, float, str]],
    is_essential_expense: bool = False,
) -> dict:
    """Interpret a SpendSense budget utilization value using a FlexiFi mode.

    This is the modular bridge between SpendSense and FlexiFi. It does not
    recalculate or alter SpendSense figures; it only labels the existing
    utilization according to the selected mode. A missing utilization (for
    example, SpendSense's ``NO_BUDGET_SET`` case) is handled as NORMAL.
    """
    configuration = get_mode_configuration(mode)

    if utilization_percent is None:
        return {
            "mode": configuration.mode,
            "utilization_percent": None,
            "alert_threshold": configuration.alert_threshold,
            "alert_level": ALERT_LEVEL_NORMAL,
            "is_essential_expense": bool(is_essential_expense),
            "message": (
                f"{configuration.display_name} mode: no budget utilization is "
                "available; no alert is raised."
            ),
            "recommendations": generate_mode_recommendations(
                configuration.mode,
                utilization_percent=None,
                is_essential_expense=is_essential_expense,
            ),
        }

    utilization = _to_decimal(utilization_percent)
    alert_level = calculate_alert_level(
        utilization, configuration.mode, is_essential_expense=is_essential_expense
    )

    if is_essential_expense:
        message = (
            f"{configuration.display_name} mode: budget utilization is "
            f"{utilization}%. This essential expense is protected and is not "
            "treated punitively."
        )
    elif alert_level == ALERT_LEVEL_HIGH:
        message = (
            f"{configuration.display_name} mode: budget utilization is "
            f"{utilization}%, at or above the {configuration.alert_threshold}% "
            "alert threshold."
        )
    else:
        message = (
            f"{configuration.display_name} mode: budget utilization is "
            f"{utilization}%, below the {configuration.alert_threshold}% alert "
            "threshold."
        )

    return {
        "mode": configuration.mode,
        "utilization_percent": utilization,
        "alert_threshold": configuration.alert_threshold,
        "alert_level": alert_level,
        "is_essential_expense": bool(is_essential_expense),
        "message": message,
        "recommendations": generate_mode_recommendations(
            configuration.mode,
            utilization_percent=utilization,
            is_essential_expense=is_essential_expense,
        ),
    }


def get_game_engine_contract(mode: ModeLike) -> dict:
    """Expose the values future game engines must consume.

    The Quest Engine and Spend Boss Engine should call this function (or the
    configuration endpoint) rather than reimplementing FlexiFi rules.
    """
    configuration = get_mode_configuration(mode)
    return {
        "quest_difficulty_multiplier": configuration.quest_difficulty_multiplier,
        "boss_damage_multiplier": configuration.boss_damage_multiplier,
        "alert_threshold": configuration.alert_threshold,
        "mode_description": configuration.description,
    }
