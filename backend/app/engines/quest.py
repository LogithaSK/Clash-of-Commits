"""Adaptive Financial Quest engine (deterministic and pure).

This module turns real SpendSense signals plus the user's FlexiFi mode into
feasible, non-coercive quests. It performs no database or network access and
never changes financial records. The service layer supplies a context built
from existing SpendSense calculations and persists accepted candidates.

Responsible-design rules enforced here:

* Essential-sensitive categories (Food, Transport, unknown categories) never
  receive numeric reduction targets. They receive spending-awareness or
  budget-review quests instead.
* Numeric soft caps are only produced for categories explicitly classified as
  discretionary (Shopping, Entertainment).
* Quests are only produced when real spending evidence exists in the analysis
  window. Financial history is never invented.
* Budget limits are compared only against spending over an equivalent period.
* Every calculation uses Decimal with deterministic rounding.

Phase 6 scope: generation and retrieval only. No progress tracking, no quest
completion, no token or XP awards.
"""

from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Optional, Sequence

from app.engines.flexifi import (
    ALERT_LEVEL_HIGH,
    calculate_alert_level,
    calculate_quest_difficulty,
)
from app.schemas.flexifi import FlexiFiMode
from app.schemas.spendsense import BudgetStatusResponse


# ---------------------------------------------------------------------------
# Triggers (stable strings; also used in API responses and tests)
# ---------------------------------------------------------------------------
TRIGGER_BUDGET_EXCEEDED = "BUDGET_EXCEEDED"
TRIGGER_BUDGET_ALERT = "BUDGET_ALERT"
TRIGGER_HIGH_SPENDING = "HIGH_SPENDING"
TRIGGER_REPEATED_SPENDING = "REPEATED_SPENDING"
TRIGGER_SPENDING_INCREASE = "SPENDING_INCREASE"

TRIGGER_PRIORITY: tuple[str, ...] = (
    TRIGGER_BUDGET_EXCEEDED,
    TRIGGER_BUDGET_ALERT,
    TRIGGER_HIGH_SPENDING,
    TRIGGER_REPEATED_SPENDING,
    TRIGGER_SPENDING_INCREASE,
)

# SpendSense insight titles consumed by this engine. These are a stable
# contract with app.engines.spendsense.generate_insights().
INSIGHT_HIGH_SPENDING = "High discretionary spending"
INSIGHT_REPEATED_SPENDING = "Repeated spending in category"

# ---------------------------------------------------------------------------
# Target kinds
# ---------------------------------------------------------------------------
TARGET_KIND_DAILY_SOFT_CAP = "DAILY_SOFT_CAP"
TARGET_KIND_SPENDING_AWARENESS = "SPENDING_AWARENESS"
TARGET_KIND_BUDGET_REVIEW = "BUDGET_REVIEW"

# ---------------------------------------------------------------------------
# Budget period matching
#
# Each configured budget period is compared against spending over a window of
# the same length, ending on the analysis end date. A monthly limit is never
# compared against an unrelated analysis-window total.
# ---------------------------------------------------------------------------
BUDGET_PERIOD_DAYS: dict[str, int] = {"daily": 1, "weekly": 7, "monthly": 30}
BUDGET_PERIOD_ORDER: tuple[str, ...] = ("monthly", "weekly", "daily")

# ---------------------------------------------------------------------------
# Quest policy constants
# ---------------------------------------------------------------------------
SPENDING_INCREASE_THRESHOLD_PERCENT = Decimal("25")
DEFAULT_COOLDOWN_DAYS = 3
MIN_DURATION_DAYS = 3
MAX_DURATION_DAYS = 30

_CENT = Decimal("0.01")
_PERCENT = Decimal("100")
_ONE = Decimal("1")

QUEST_STATUS_ACTIVE = "ACTIVE"


def _quantize_money(value: Decimal) -> Decimal:
    """Round a monetary value to two decimal places deterministically."""
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


def _format_money(value: Optional[Decimal]) -> str:
    """Format a Decimal for human-readable quest descriptions."""
    if value is None:
        return ""
    return f"{_quantize_money(value):.2f}"


def normalize_category(category: Optional[str]) -> str:
    """Normalize a free-form category for policy and duplicate lookups."""
    return (category or "").strip().lower()


def _as_utc(value: Optional[datetime]) -> Optional[datetime]:
    """Normalize a possibly naive SQLite datetime to timezone-aware UTC."""
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


# ---------------------------------------------------------------------------
# Category policies
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class CategoryPolicy:
    """How a category may be treated when generating quests."""

    category_key: str
    display_name: str
    is_essential_sensitive: bool
    allow_numeric_target: bool
    max_reduction_percent: Decimal
    min_target_ratio: Decimal
    min_spend_to_quest: Decimal
    min_daily_spend: Decimal


_KNOWN_POLICIES: dict[str, CategoryPolicy] = {
    "food": CategoryPolicy(
        category_key="food",
        display_name="Food",
        is_essential_sensitive=True,
        allow_numeric_target=False,
        max_reduction_percent=Decimal("0"),
        min_target_ratio=_ONE,
        min_spend_to_quest=Decimal("100"),
        min_daily_spend=Decimal("3"),
    ),
    "transport": CategoryPolicy(
        category_key="transport",
        display_name="Transport",
        is_essential_sensitive=True,
        allow_numeric_target=False,
        max_reduction_percent=Decimal("0"),
        min_target_ratio=_ONE,
        min_spend_to_quest=Decimal("100"),
        min_daily_spend=Decimal("3"),
    ),
    "shopping": CategoryPolicy(
        category_key="shopping",
        display_name="Shopping",
        is_essential_sensitive=False,
        allow_numeric_target=True,
        max_reduction_percent=Decimal("30"),
        min_target_ratio=Decimal("0.70"),
        min_spend_to_quest=Decimal("200"),
        min_daily_spend=Decimal("5"),
    ),
    "entertainment": CategoryPolicy(
        category_key="entertainment",
        display_name="Entertainment",
        is_essential_sensitive=False,
        allow_numeric_target=True,
        max_reduction_percent=Decimal("25"),
        min_target_ratio=Decimal("0.75"),
        min_spend_to_quest=Decimal("200"),
        min_daily_spend=Decimal("5"),
    ),
}

_DEFAULT_POLICY = CategoryPolicy(
    category_key="generic",
    display_name="This category",
    is_essential_sensitive=True,
    allow_numeric_target=False,
    max_reduction_percent=Decimal("0"),
    min_target_ratio=_ONE,
    min_spend_to_quest=Decimal("100"),
    min_daily_spend=Decimal("3"),
)


def get_category_policy(category: str) -> CategoryPolicy:
    """Return the conservative policy for a category.

    Unknown categories default to the essential-sensitive policy so that no
    punitive numeric target is ever generated without explicit classification.
    """
    key = normalize_category(category)
    known = _KNOWN_POLICIES.get(key)
    if known is not None:
        return known
    display_name = (category or "").strip() or "This category"
    return replace(_DEFAULT_POLICY, category_key=key or "generic", display_name=display_name)


# ---------------------------------------------------------------------------
# Quest templates
# ---------------------------------------------------------------------------
_AWARENESS_DESCRIPTION = (
    "Track your {category} spending for the next {duration} days. You recorded "
    "{transaction_count} {category} transactions totaling {category_total} over "
    "the last {analysis_days} days. This is a spending-awareness quest only: "
    "essential needs in this category are protected and no reduction is required."
)

_BUDGET_REVIEW_DESCRIPTION = (
    "Your {category} {budget_period} budget is at {budget_utilization}% "
    "({budget_spent} of {budget_limit}). Over the next {duration} days, review "
    "which {category} expenses are essential and which are optional. Essential "
    "spending is protected; this quest has no reduction target."
)

_SOFT_CAP_DESCRIPTION = (
    "Consider keeping average daily {category} spending under {target_daily} "
    "for the next {duration} days. Your recent average is {baseline_daily} per "
    "day ({category_total} over {analysis_days} days). This is a suggested soft "
    "cap for discretionary spending, not a requirement."
)


@dataclass(frozen=True)
class QuestTemplate:
    """A deterministic quest template for a category family and trigger set."""

    key: str
    category_key: Optional[str]
    supported_triggers: tuple[str, ...]
    title_template: str
    description_template: str
    target_kind: str
    base_difficulty: Decimal
    base_reduction_percent: Decimal
    base_duration_days: int
    base_token_reward: int
    base_xp_reward: int
    is_essential_sensitive: bool


_TEMPLATES: tuple[QuestTemplate, ...] = (
    # Essential-sensitive: awareness only, no numeric target.
    QuestTemplate(
        key="FOOD_SPENDING_AWARENESS",
        category_key="food",
        supported_triggers=(
            TRIGGER_HIGH_SPENDING,
            TRIGGER_REPEATED_SPENDING,
            TRIGGER_SPENDING_INCREASE,
        ),
        title_template="Food: Track and plan your spending",
        description_template=_AWARENESS_DESCRIPTION,
        target_kind=TARGET_KIND_SPENDING_AWARENESS,
        base_difficulty=_ONE,
        base_reduction_percent=Decimal("0"),
        base_duration_days=7,
        base_token_reward=15,
        base_xp_reward=30,
        is_essential_sensitive=True,
    ),
    QuestTemplate(
        key="FOOD_BUDGET_REVIEW",
        category_key="food",
        supported_triggers=(TRIGGER_BUDGET_EXCEEDED, TRIGGER_BUDGET_ALERT),
        title_template="Food: Review your food budget",
        description_template=_BUDGET_REVIEW_DESCRIPTION,
        target_kind=TARGET_KIND_BUDGET_REVIEW,
        base_difficulty=_ONE,
        base_reduction_percent=Decimal("0"),
        base_duration_days=7,
        base_token_reward=15,
        base_xp_reward=30,
        is_essential_sensitive=True,
    ),
    QuestTemplate(
        key="TRANSPORT_SPENDING_AWARENESS",
        category_key="transport",
        supported_triggers=(
            TRIGGER_HIGH_SPENDING,
            TRIGGER_REPEATED_SPENDING,
            TRIGGER_SPENDING_INCREASE,
        ),
        title_template="Transport: Track and plan your travel spending",
        description_template=_AWARENESS_DESCRIPTION,
        target_kind=TARGET_KIND_SPENDING_AWARENESS,
        base_difficulty=_ONE,
        base_reduction_percent=Decimal("0"),
        base_duration_days=7,
        base_token_reward=15,
        base_xp_reward=30,
        is_essential_sensitive=True,
    ),
    QuestTemplate(
        key="TRANSPORT_BUDGET_REVIEW",
        category_key="transport",
        supported_triggers=(TRIGGER_BUDGET_EXCEEDED, TRIGGER_BUDGET_ALERT),
        title_template="Transport: Review your transport budget",
        description_template=_BUDGET_REVIEW_DESCRIPTION,
        target_kind=TARGET_KIND_BUDGET_REVIEW,
        base_difficulty=_ONE,
        base_reduction_percent=Decimal("0"),
        base_duration_days=7,
        base_token_reward=15,
        base_xp_reward=30,
        is_essential_sensitive=True,
    ),
    # Discretionary: a conservative numeric soft cap is allowed.
    QuestTemplate(
        key="SHOPPING_SPENDING_CAP",
        category_key="shopping",
        supported_triggers=(
            TRIGGER_BUDGET_EXCEEDED,
            TRIGGER_BUDGET_ALERT,
            TRIGGER_HIGH_SPENDING,
            TRIGGER_REPEATED_SPENDING,
            TRIGGER_SPENDING_INCREASE,
        ),
        title_template="Shopping: Set a soft cap for discretionary purchases",
        description_template=_SOFT_CAP_DESCRIPTION,
        target_kind=TARGET_KIND_DAILY_SOFT_CAP,
        base_difficulty=_ONE,
        base_reduction_percent=Decimal("20"),
        base_duration_days=7,
        base_token_reward=30,
        base_xp_reward=60,
        is_essential_sensitive=False,
    ),
    QuestTemplate(
        key="ENTERTAINMENT_SPENDING_CAP",
        category_key="entertainment",
        supported_triggers=(
            TRIGGER_BUDGET_EXCEEDED,
            TRIGGER_BUDGET_ALERT,
            TRIGGER_HIGH_SPENDING,
            TRIGGER_REPEATED_SPENDING,
            TRIGGER_SPENDING_INCREASE,
        ),
        title_template="Entertainment: Set a soft cap for leisure spending",
        description_template=_SOFT_CAP_DESCRIPTION,
        target_kind=TARGET_KIND_DAILY_SOFT_CAP,
        base_difficulty=_ONE,
        base_reduction_percent=Decimal("15"),
        base_duration_days=7,
        base_token_reward=25,
        base_xp_reward=50,
        is_essential_sensitive=False,
    ),
    # Generic fallback: essential-sensitive by default, never numeric.
    QuestTemplate(
        key="GENERIC_SPENDING_AWARENESS",
        category_key=None,
        supported_triggers=(
            TRIGGER_HIGH_SPENDING,
            TRIGGER_REPEATED_SPENDING,
            TRIGGER_SPENDING_INCREASE,
        ),
        title_template="{category}: Track your spending",
        description_template=_AWARENESS_DESCRIPTION,
        target_kind=TARGET_KIND_SPENDING_AWARENESS,
        base_difficulty=_ONE,
        base_reduction_percent=Decimal("0"),
        base_duration_days=7,
        base_token_reward=15,
        base_xp_reward=30,
        is_essential_sensitive=True,
    ),
    QuestTemplate(
        key="GENERIC_BUDGET_REVIEW",
        category_key=None,
        supported_triggers=(TRIGGER_BUDGET_EXCEEDED, TRIGGER_BUDGET_ALERT),
        title_template="{category}: Review your budget",
        description_template=_BUDGET_REVIEW_DESCRIPTION,
        target_kind=TARGET_KIND_BUDGET_REVIEW,
        base_difficulty=_ONE,
        base_reduction_percent=Decimal("0"),
        base_duration_days=7,
        base_token_reward=15,
        base_xp_reward=30,
        is_essential_sensitive=True,
    ),
)


def get_quest_templates() -> tuple[QuestTemplate, ...]:
    """Return every registered quest template in stable order."""
    return _TEMPLATES


def get_quest_template(template_key: str) -> Optional[QuestTemplate]:
    """Return a template by key, or None when unknown."""
    for template in _TEMPLATES:
        if template.key == template_key:
            return template
    return None


def _template_category_label(template: QuestTemplate) -> str:
    if template.category_key is None:
        return "Any"
    return _KNOWN_POLICIES[template.category_key].display_name


def describe_templates() -> list[dict[str, Any]]:
    """Return public, JSON-friendly descriptions of every template."""
    return [
        {
            "key": template.key,
            "category": _template_category_label(template),
            "title": template.title_template,
            "target_kind": template.target_kind,
            "supported_triggers": list(template.supported_triggers),
            "base_duration_days": template.base_duration_days,
            "base_token_reward": template.base_token_reward,
            "base_xp_reward": template.base_xp_reward,
            "base_reduction_percent": template.base_reduction_percent,
            "is_essential_sensitive": template.is_essential_sensitive,
        }
        for template in _TEMPLATES
    ]


def select_template(category: str, trigger: str) -> Optional[QuestTemplate]:
    """Pick the template for a category/trigger pair, with a generic fallback."""
    key = normalize_category(category)
    for template in _TEMPLATES:
        if template.category_key == key and trigger in template.supported_triggers:
            return template
    for template in _TEMPLATES:
        if template.category_key is None and trigger in template.supported_triggers:
            return template
    return None


# ---------------------------------------------------------------------------
# Context and result data structures
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class QuestSnapshot:
    """A lightweight, read-only view of an existing quest for duplicate checks."""

    category: str
    title: str
    status: str
    created_at: datetime
    end_date: datetime


@dataclass(frozen=True)
class QuestCandidate:
    """A fully calculated quest that has not yet been persisted."""

    template_key: str
    trigger: str
    category: str
    title: str
    description: str
    target_kind: str
    baseline_daily: Optional[Decimal]
    target_daily: Optional[Decimal]
    effective_difficulty: Decimal
    duration_days: int
    token_reward: int
    xp_reward: int
    is_essential_sensitive: bool


@dataclass(frozen=True)
class QuestSkip:
    """Why a category did not produce a quest."""

    category: str
    reason: str


@dataclass(frozen=True)
class FeasibilityResult:
    """Outcome of structural feasibility validation."""

    feasible: bool
    reason: Optional[str] = None


@dataclass(frozen=True)
class QuestGenerationContext:
    """Everything the pure engine needs to produce a quest plan."""

    user_id: int
    mode: FlexiFiMode
    category_totals: dict[str, Decimal]
    category_counts: dict[str, int]
    budget_signal: dict[str, BudgetStatusResponse]
    high_spending_categories: frozenset[str]
    repeated_categories: frozenset[str]
    increase_categories: frozenset[str]
    existing_quests: tuple[QuestSnapshot, ...]
    now: datetime
    analysis_start: date
    analysis_end: date
    analysis_days: int
    requested_category: Optional[str] = None
    cooldown_days: int = DEFAULT_COOLDOWN_DAYS


@dataclass(frozen=True)
class QuestGenerationPlan:
    """The deterministic result of planning quests for a context."""

    candidates: tuple[QuestCandidate, ...]
    skipped: tuple[QuestSkip, ...]
    analyzed_categories: tuple[str, ...]


# ---------------------------------------------------------------------------
# Budget signal selection (period-matched)
# ---------------------------------------------------------------------------
def select_budget_signal(
    statuses: Sequence[BudgetStatusResponse],
) -> Optional[BudgetStatusResponse]:
    """Select the most relevant period-matched budget status.

    The status with the highest utilization wins. Ties prefer the longest
    period (monthly, then weekly, then daily) for stability. Statuses without
    a configured limit are ignored.
    """
    candidates = [
        status for status in statuses if status.utilization_percent is not None
    ]
    if not candidates:
        return None

    def _sort_key(status: BudgetStatusResponse) -> tuple[Decimal, int]:
        try:
            period_rank = BUDGET_PERIOD_ORDER.index(status.period)
        except ValueError:
            period_rank = len(BUDGET_PERIOD_ORDER)
        return (-status.utilization_percent, period_rank)

    return sorted(candidates, key=_sort_key)[0]


# ---------------------------------------------------------------------------
# Trigger selection
# ---------------------------------------------------------------------------
def determine_trigger(category: str, context: QuestGenerationContext) -> Optional[str]:
    """Return the highest-priority real signal for a category, or None."""
    policy = get_category_policy(category)
    signal = context.budget_signal.get(category)

    if signal is not None and signal.status == "EXCEEDED":
        return TRIGGER_BUDGET_EXCEEDED

    # Mode-aware alert. Essential-sensitive categories pass the protected flag,
    # so FlexiFi never raises a punitive alert for them.
    if signal is not None and signal.utilization_percent is not None:
        alert_level = calculate_alert_level(
            signal.utilization_percent,
            context.mode,
            is_essential_expense=policy.is_essential_sensitive,
        )
        if alert_level == ALERT_LEVEL_HIGH:
            return TRIGGER_BUDGET_ALERT

    if category in context.high_spending_categories:
        return TRIGGER_HIGH_SPENDING
    if category in context.repeated_categories:
        return TRIGGER_REPEATED_SPENDING
    if category in context.increase_categories:
        return TRIGGER_SPENDING_INCREASE
    return None


# ---------------------------------------------------------------------------
# Difficulty, duration, rewards and targets
# ---------------------------------------------------------------------------
def calculate_effective_difficulty(
    template: QuestTemplate, mode: FlexiFiMode
) -> Decimal:
    """Apply the FlexiFi quest difficulty multiplier to a template."""
    return calculate_quest_difficulty(mode, template.base_difficulty)


def calculate_reduction_percent(
    template: QuestTemplate,
    effective_difficulty: Decimal,
    policy: CategoryPolicy,
) -> Decimal:
    """Scale the template reduction and cap it by the category policy."""
    if template.base_reduction_percent <= 0 or policy.max_reduction_percent <= 0:
        return Decimal("0")
    raw = template.base_reduction_percent * effective_difficulty
    capped = min(raw, policy.max_reduction_percent)
    return capped.quantize(_CENT, rounding=ROUND_HALF_UP)


def calculate_duration_days(
    template: QuestTemplate, effective_difficulty: Decimal
) -> int:
    """Scale duration by difficulty and clamp it to a safe range."""
    raw = Decimal(template.base_duration_days) * effective_difficulty
    days = int(raw.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return max(MIN_DURATION_DAYS, min(MAX_DURATION_DAYS, days))


def calculate_rewards(
    template: QuestTemplate, effective_difficulty: Decimal
) -> tuple[int, int]:
    """Return (tokens, xp). Tokens stay fixed; XP scales within safe bounds."""
    tokens = template.base_token_reward
    raw_xp = Decimal(template.base_xp_reward) * effective_difficulty
    xp = int(raw_xp.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    lower = max(1, template.base_xp_reward // 2)
    upper = template.base_xp_reward * 2
    return tokens, max(lower, min(upper, xp))


def calculate_baseline_daily(
    category_total: Decimal, analysis_days: int
) -> Decimal:
    """Average daily spend over the analysis window."""
    if analysis_days <= 0:
        return Decimal("0")
    return _quantize_money(category_total / Decimal(analysis_days))


def calculate_target_daily(
    baseline_daily: Decimal,
    reduction_percent: Decimal,
    policy: CategoryPolicy,
) -> Decimal:
    """Apply a reduction to the daily baseline, respecting the protected floor."""
    if baseline_daily <= 0:
        return Decimal("0")
    factor = (_PERCENT - reduction_percent) / _PERCENT
    target = _quantize_money(baseline_daily * factor)
    floor = _quantize_money(baseline_daily * policy.min_target_ratio)
    return max(target, floor)


# ---------------------------------------------------------------------------
# Candidate construction
# ---------------------------------------------------------------------------
def _render_title(template: QuestTemplate, policy: CategoryPolicy) -> str:
    return template.title_template.format(category=policy.display_name)


def _render_description(
    template: QuestTemplate,
    policy: CategoryPolicy,
    category: str,
    context: QuestGenerationContext,
    category_total: Decimal,
    baseline_daily: Decimal,
    target_daily: Optional[Decimal],
    reduction_percent: Decimal,
    duration_days: int,
) -> str:
    signal = context.budget_signal.get(category)

    description_template = template.description_template
    if template.target_kind == TARGET_KIND_BUDGET_REVIEW and signal is None:
        description_template = _AWARENESS_DESCRIPTION

    args = {
        "category": policy.display_name,
        "duration": duration_days,
        "transaction_count": context.category_counts.get(category, 0),
        "category_total": _format_money(category_total),
        "analysis_days": context.analysis_days,
        "baseline_daily": _format_money(baseline_daily),
        "target_daily": _format_money(target_daily),
        "reduction": _format_money(reduction_percent),
        "budget_period": signal.period if signal is not None else "",
        "budget_spent": _format_money(signal.spent) if signal is not None else "",
        "budget_limit": (
            _format_money(signal.limit) if signal is not None else ""
        ),
        "budget_utilization": (
            _format_money(signal.utilization_percent)
            if signal is not None
            else ""
        ),
    }
    return description_template.format(**args)


def build_quest_candidate(
    category: str,
    trigger: str,
    template: QuestTemplate,
    context: QuestGenerationContext,
) -> QuestCandidate:
    """Build a deterministic candidate from a template and real spending data."""
    policy = get_category_policy(category)
    category_total = context.category_totals[category]
    transaction_count = context.category_counts.get(category, 0)

    effective_difficulty = calculate_effective_difficulty(template, context.mode)
    duration_days = calculate_duration_days(template, effective_difficulty)
    token_reward, xp_reward = calculate_rewards(template, effective_difficulty)
    baseline_daily = calculate_baseline_daily(category_total, context.analysis_days)

    reduction_percent = Decimal("0")
    target_daily: Optional[Decimal] = None
    if (
        template.target_kind == TARGET_KIND_DAILY_SOFT_CAP
        and policy.allow_numeric_target
    ):
        reduction_percent = calculate_reduction_percent(
            template, effective_difficulty, policy
        )
        target_daily = calculate_target_daily(
            baseline_daily, reduction_percent, policy
        )

    title = _render_title(template, policy)
    description = _render_description(
        template,
        policy,
        category,
        context,
        category_total,
        baseline_daily,
        target_daily,
        reduction_percent,
        duration_days,
    )

    return QuestCandidate(
        template_key=template.key,
        trigger=trigger,
        category=category,
        title=title,
        description=description,
        target_kind=template.target_kind,
        baseline_daily=baseline_daily,
        target_daily=target_daily,
        effective_difficulty=effective_difficulty,
        duration_days=duration_days,
        token_reward=token_reward,
        xp_reward=xp_reward,
        is_essential_sensitive=policy.is_essential_sensitive,
    )


# ---------------------------------------------------------------------------
# Feasibility validation
# ---------------------------------------------------------------------------
def validate_candidate(
    candidate: QuestCandidate, context: QuestGenerationContext
) -> FeasibilityResult:
    """Reject candidates that are trivial, impossible, or unsafe."""
    policy = get_category_policy(candidate.category)
    category_total = context.category_totals.get(candidate.category, Decimal("0"))

    if category_total <= 0:
        return FeasibilityResult(
            False, "no expense history in the analysis window"
        )
    if category_total < policy.min_spend_to_quest:
        return FeasibilityResult(
            False, "category spending is below the minimum for a meaningful quest"
        )
    if not (MIN_DURATION_DAYS <= candidate.duration_days <= MAX_DURATION_DAYS):
        return FeasibilityResult(
            False, "quest duration is outside the supported range"
        )

    if candidate.target_kind == TARGET_KIND_DAILY_SOFT_CAP:
        if not policy.allow_numeric_target:
            return FeasibilityResult(
                False,
                "essential-sensitive categories do not receive numeric reduction targets",
            )
        if candidate.baseline_daily is None or candidate.baseline_daily <= 0:
            return FeasibilityResult(
                False, "recent daily spending is too low for a meaningful cap"
            )
        if candidate.baseline_daily < policy.min_daily_spend:
            return FeasibilityResult(
                False, "recent daily spending is too low for a meaningful cap"
            )
        if candidate.target_daily is None or candidate.target_daily <= 0:
            return FeasibilityResult(
                False, "calculated target would not be a positive amount"
            )
        if candidate.target_daily >= candidate.baseline_daily:
            return FeasibilityResult(
                False, "calculated target would not reduce spending"
            )
        floor = _quantize_money(candidate.baseline_daily * policy.min_target_ratio)
        if candidate.target_daily < floor:
            return FeasibilityResult(
                False, "target would be below the protected spending floor"
            )

    return FeasibilityResult(True)


# ---------------------------------------------------------------------------
# Duplicate prevention
# ---------------------------------------------------------------------------
def find_duplicate_reason(
    candidate: QuestCandidate,
    existing_quests: Sequence[QuestSnapshot],
    now: datetime,
    cooldown_days: int = DEFAULT_COOLDOWN_DAYS,
) -> Optional[str]:
    """Return a skip reason when an active quest or cooldown blocks this quest.

    One active quest per normalized user/category is enforced. A cooldown
    prevents regenerating a quest for the same category within ``cooldown_days``
    of the last creation, even after the previous quest ended.

    These are application-level checks. They do not provide concurrency-safe
    uniqueness; a database constraint or lock would be required for that.
    """
    normalized = normalize_category(candidate.category)
    current = _as_utc(now) or now

    for quest in existing_quests:
        if normalize_category(quest.category) != normalized:
            continue
        status_value = (quest.status or "").upper()
        end_date = _as_utc(quest.end_date)
        if (
            status_value == QUEST_STATUS_ACTIVE
            and end_date is not None
            and end_date >= current
        ):
            return "active quest already exists for this category"

    cooldown_start = current - timedelta(days=cooldown_days)
    for quest in existing_quests:
        if normalize_category(quest.category) != normalized:
            continue
        created_at = _as_utc(quest.created_at)
        if created_at is not None and created_at >= cooldown_start:
            return "quest cooldown is active for this category"

    return None


# ---------------------------------------------------------------------------
# Plan generation
# ---------------------------------------------------------------------------
def generate_quest_plan(context: QuestGenerationContext) -> QuestGenerationPlan:
    """Produce deterministic candidates and skip reasons for a context."""
    categories = sorted(context.category_totals.keys())
    analyzed: list[str] = []
    candidates: list[QuestCandidate] = []
    skipped: list[QuestSkip] = []

    for category in categories:
        if (
            context.requested_category is not None
            and normalize_category(category) != context.requested_category
        ):
            continue

        analyzed.append(category)
        category_total = context.category_totals[category]

        if category_total <= 0:
            skipped.append(
                QuestSkip(category, "no expense history in the analysis window")
            )
            continue

        trigger = determine_trigger(category, context)
        if trigger is None:
            skipped.append(QuestSkip(category, "no actionable spending signal"))
            continue

        template = select_template(category, trigger)
        if template is None:
            skipped.append(
                QuestSkip(
                    category, "no quest template for this category and signal"
                )
            )
            continue

        candidate = build_quest_candidate(category, trigger, template, context)
        feasibility = validate_candidate(candidate, context)
        if not feasibility.feasible:
            skipped.append(
                QuestSkip(category, feasibility.reason or "quest is not feasible")
            )
            continue

        duplicate_reason = find_duplicate_reason(
            candidate,
            context.existing_quests,
            context.now,
            context.cooldown_days,
        )
        if duplicate_reason is not None:
            skipped.append(QuestSkip(category, duplicate_reason))
            continue

        candidates.append(candidate)

    return QuestGenerationPlan(
        candidates=tuple(candidates),
        skipped=tuple(skipped),
        analyzed_categories=tuple(analyzed),
    )


# ---------------------------------------------------------------------------
# Reward contract (read-only)
# ---------------------------------------------------------------------------
def build_quest_reward_contract(
    *,
    quest_id: int,
    user_id: int,
    token_reward: int,
    xp_reward: int,
    status: str,
    completed_at: Optional[datetime],
    already_awarded: bool,
) -> dict[str, Any]:
    """Build a read-only reward contract for a future token engine.

    Eligibility is only claimed when the quest is reliably COMPLETED, has a
    completion timestamp, and no matching ledger award exists. Phase 6 never
    awards tokens or XP.
    """
    is_completed = (status or "").upper() == "COMPLETED" and completed_at is not None
    return {
        "quest_id": quest_id,
        "user_id": user_id,
        "token_reward": token_reward,
        "xp_reward": xp_reward,
        "reference_type": "quest",
        "reference_id": quest_id,
        "status": status,
        "eligible_for_award": bool(is_completed and not already_awarded),
        "already_awarded": bool(already_awarded),
    }



