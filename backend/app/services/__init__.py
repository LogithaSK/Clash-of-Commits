"""Business services package."""

from app.services.budget_service import (
    create_budget,
    delete_budget,
    get_budget,
    get_budget_status,
    list_budgets,
    update_budget,
)
from app.services.flexifi_service import (
    change_user_mode,
    get_user_current_mode,
    get_user_mode_configuration,
    interpret_user_budget_utilization,
)
from app.services.quest_service import (
    build_period_matched_budget_signal,
    generate_quests_for_user,
    get_active_quests,
    get_quest_by_id,
    get_quest_reward_contract,
    get_user_quests,
)
from app.services.spend_boss_service import (
    apply_quest_damage,
    generate_bosses_for_user,
    get_boss_by_id,
    get_boss_detail,
    get_user_bosses,
)
from app.services.spendsense_service import (
    analyze_spending,
    get_budget_status,
    get_category_analysis,
    get_insights,
)
from app.services.transaction_service import (
    create_transaction,
    delete_transaction,
    get_transaction_by_id,
    get_transaction_summary,
    get_user_transactions,
    update_transaction,
)

__all__ = [
    "create_budget",
    "list_budgets",
    "get_budget",
    "update_budget",
    "delete_budget",
    "get_budget_status",
    "create_transaction",
    "get_transaction_by_id",
    "get_user_transactions",
    "update_transaction",
    "delete_transaction",
    "get_transaction_summary",
    "analyze_spending",
    "get_insights",
    "get_budget_status",
    "get_category_analysis",
    "get_user_current_mode",
    "change_user_mode",
    "get_user_mode_configuration",
    "interpret_user_budget_utilization",
    "generate_quests_for_user",
    "get_user_quests",
    "get_active_quests",
    "get_quest_by_id",
    "get_quest_reward_contract",
    "build_period_matched_budget_signal",
    "generate_bosses_for_user",
    "get_user_bosses",
    "get_boss_by_id",
    "get_boss_detail",
    "apply_quest_damage",
]
