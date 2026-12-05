"""World state orchestration service for AuraRupee RPG & financial persistence."""

from datetime import date
from decimal import Decimal
import json
import time
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.budget import Budget
from app.models.token_ledger import LedgerTransactionType, TokenLedger
from app.models.transaction import Transaction
from app.models.user import FinancialMode, User
from app.models.world_state import UserWorldState
from app.services.ai_service import (
    compute_dna_for_state,
    is_transaction_essential,
    scale_tokens,
)
from app.services.seed_service import (
    ensure_user_bootstrapped,
    reset_user_world_records,
)

_FRONTEND_MODE_TO_DB = {
    "lock": "LOCK",
    "balanced": FinancialMode.BALANCED.value,
    "flex": "FLEX",
    "hardcore": "HARDCORE_FLEX",
}


def _now_id(prefix: str) -> str:
    return f"{prefix}-{int(time.time() * 1000)}"


def _calculate_reward_tokens(base_tokens: int, mode: str) -> int:
    """Use AI difficulty scaling while ensuring at least 1 token."""
    scaled = scale_tokens(base_tokens, mode)
    return max(1, scaled)


def _evaluate_rule_met(rule: dict[str, Any], state: dict[str, Any]) -> bool:
    """Server-side deterministic mission/quest completion check."""
    transactions = list(state.get("transactions") or [])
    budgets = state.get("budgets") or {}
    watchlist = list(state.get("watchlist") or [])
    rule_type = rule.get("type")

    if rule_type == "review_category":
        cat = rule.get("category")
        min_rev = int(rule.get("minReviewed", 1))
        count = sum(1 for tx in transactions if tx.get("category") == cat and tx.get("reviewed"))
        return count >= min_rev
    if rule_type == "set_budget_cap":
        cat = rule.get("category")
        max_b = float(rule.get("maxBudget", 0))
        budget = float(budgets.get(cat, 0) or 0)
        return 0 < budget <= max_b
    if rule_type == "log_or_protect_entries":
        cat = rule.get("category")
        min_count = int(rule.get("minCount", 1))
        count = sum(1 for tx in transactions if tx.get("category") == cat)
        return count >= min_count
    if rule_type == "stay_within_budget":
        cat = rule.get("category")
        spend = sum(
            float(tx.get("amount", 0) or 0)
            for tx in transactions
            if tx.get("category") == cat and not is_transaction_essential(tx)
        )
        budget = float(budgets.get(cat, 0) or 0)
        return budget > 0 and spend <= budget
    if rule_type == "wait_watchlist_count":
        min_count = int(rule.get("minCount", 1))
        return len(watchlist) >= min_count
    if rule_type == "skipped_impulse_count":
        min_count = int(rule.get("minCount", 1))
        skipped = sum(1 for w in watchlist if w.get("status") == "skipped")
        return skipped >= min_count
    if rule_type == "essential_protected_count":
        min_count = int(rule.get("minCount", 1))
        count = sum(1 for tx in transactions if is_transaction_essential(tx))
        return count >= min_count
    if rule_type == "total_transactions":
        min_count = int(rule.get("minCount", 1))
        return len(transactions) >= min_count
    return False


async def _sync_user_and_relational(
    session: AsyncSession, user: User, state: dict[str, Any]
) -> None:
    """Persist world state JSON and mirror key fields into relational SQLite tables."""
    user.flex_tokens = int(state.get("flexTokens", user.flex_tokens))
    mode_key = str(state.get("flexiFiMode", "balanced")).lower()
    user.current_mode = _FRONTEND_MODE_TO_DB.get(mode_key, FinancialMode.BALANCED.value)

    world_row = (
        await session.execute(
            select(UserWorldState).where(UserWorldState.user_id == user.id)
        )
    ).scalars().first()
    if world_row is None:
        world_row = UserWorldState(user_id=user.id, state_json=json.dumps(state))
        session.add(world_row)
    else:
        world_row.state_json = json.dumps(state)

    # Sync Budget rows with frontend category budgets
    budgets_map = state.get("budgets") or {}
    existing_budgets = {
        b.category: b
        for b in (
            await session.execute(select(Budget).where(Budget.user_id == user.id))
        )
        .scalars()
        .all()
    }
    for cat, limit_val in budgets_map.items():
        dec_limit = Decimal(f"{float(limit_val or 0):.2f}")
        if cat in existing_budgets:
            existing_budgets[cat].monthly_limit = dec_limit
        else:
            session.add(
                Budget(
                    user_id=user.id,
                    category=str(cat),
                    monthly_limit=dec_limit,
                )
            )

    # Keep EXPENSE Transaction rows synced with frontend transactions
    await session.execute(
        delete(Transaction).where(
            Transaction.user_id == user.id,
            Transaction.transaction_type == "EXPENSE",
        )
    )
    for tx in state.get("transactions", []):
        session.add(
            Transaction(
                user_id=user.id,
                amount=Decimal(f"{float(tx.get('amount', 0) or 0):.2f}"),
                category=str(tx.get("category", "Other")),
                merchant=str(tx.get("title", "Expense"))[:100],
                description=tx.get("note") or str(tx.get("title", "")),
                transaction_type="EXPENSE",
            )
        )

    await session.commit()


async def get_world_bundle(session: AsyncSession, user_id: int) -> dict[str, Any]:
    """Load or bootstrap user's complete state + AI Financial DNA report."""
    user, state = await ensure_user_bootstrapped(session, user_id)
    return {
        "userId": user.id,
        "state": state,
        "dna": compute_dna_for_state(state),
    }


async def save_world_state(
    session: AsyncSession, user_id: int, new_state: dict[str, Any]
) -> dict[str, Any]:
    """Validate, merge, and persist the full AuraRupee world state in SQLite."""
    user, current_state = await ensure_user_bootstrapped(session, user_id)
    merged = {**current_state, **new_state}
    await _sync_user_and_relational(session, user, merged)
    return {
        "userId": user.id,
        "state": merged,
        "dna": compute_dna_for_state(merged),
    }


async def reset_world_state(session: AsyncSession, user_id: int) -> dict[str, Any]:
    """Reset the user's SQLite world state and relational records to seed defaults."""
    user, _ = await ensure_user_bootstrapped(session, user_id)
    state = await reset_user_world_records(session, user)
    return {
        "userId": user.id,
        "state": state,
        "dna": compute_dna_for_state(state),
    }


async def claim_boss_mission(
    session: AsyncSession, user_id: int, boss_id: str, mission_id: str
) -> dict[str, Any]:
    """Claim a completed boss mission on the server, deal HP damage, and record tokens."""
    user, state = await ensure_user_bootstrapped(session, user_id)
    bosses = state.get("bosses", [])
    boss = next((b for b in bosses if b.get("id") == boss_id), None)
    if boss is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Boss '{boss_id}' not found.",
        )

    missions = sorted(boss.get("missions", []), key=lambda m: m.get("order", 0))
    mission = next((m for m in missions if m.get("id") == mission_id), None)
    if mission is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mission '{mission_id}' not found.",
        )

    if mission.get("status") == "claimed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Mission reward has already been claimed.",
        )

    order = int(mission.get("order", 1))
    if order > 1:
        prev = next((m for m in missions if int(m.get("order", 0)) == order - 1), None)
        if prev and prev.get("status") != "claimed":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Previous boss mission must be claimed first.",
            )

    if not _evaluate_rule_met(mission.get("rule", {}), state):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mission completion criteria have not been met yet.",
        )

    mode = str(state.get("flexiFiMode", "balanced"))
    earned = _calculate_reward_tokens(int(mission.get("baseTokens", 0)), mode)
    multiplier_used = _calculate_reward_tokens(100, mode) / 100.0

    damage = int(mission.get("damage", 0))
    next_hp = max(0, int(boss.get("currentHp", 100)) - damage)
    just_pacified = boss.get("status") != "pacified" and next_hp == 0

    boss["currentHp"] = next_hp
    boss["status"] = "pacified" if next_hp == 0 else "active"
    mission["status"] = "claimed"

    bonus_pacify = _calculate_reward_tokens(100, mode) if just_pacified else 0
    total_gain = earned + bonus_pacify
    today_str = date.today().isoformat()

    new_entries = [
        {
            "id": _now_id("rl"),
            "title": f"{boss['name']}: {mission['title']}",
            "deltaTokens": earned,
            "kind": "boss",
            "date": today_str,
            "multiplierUsed": multiplier_used,
        }
    ]
    session.add(
        TokenLedger(
            user_id=user.id,
            amount=earned,
            transaction_type=LedgerTransactionType.EARN.value,
            reason=f"{boss['name']}: {mission['title']}"[:200],
            reference_type="boss_mission",
        )
    )

    if just_pacified:
        new_entries.append(
            {
                "id": _now_id("rl-b"),
                "title": f"{boss['name']} Pacified Bonus",
                "deltaTokens": bonus_pacify,
                "kind": "bonus",
                "date": today_str,
            }
        )
        session.add(
            TokenLedger(
                user_id=user.id,
                amount=bonus_pacify,
                transaction_type=LedgerTransactionType.EARN.value,
                reason=f"{boss['name']} Pacified Bonus"[:200],
                reference_type="boss_pacify",
            )
        )

    state["flexTokens"] = int(state.get("flexTokens", 0)) + total_gain
    state["rewardLedger"] = new_entries + list(state.get("rewardLedger") or [])
    user.xp = int(user.xp) + total_gain

    await _sync_user_and_relational(session, user, state)
    return {
        "userId": user.id,
        "state": state,
        "dna": compute_dna_for_state(state),
        "earnedTokens": earned,
        "bonusTokens": bonus_pacify,
        "justPacified": just_pacified,
    }


async def claim_side_quest(
    session: AsyncSession, user_id: int, quest_id: str
) -> dict[str, Any]:
    """Claim a completed side quest on the server and append TokenLedger."""
    user, state = await ensure_user_bootstrapped(session, user_id)
    quest = next((q for q in state.get("sideQuests", []) if q.get("id") == quest_id), None)
    if quest is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Side quest '{quest_id}' not found.",
        )
    if quest.get("status") == "claimed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Side quest reward has already been claimed.",
        )
    if not _evaluate_rule_met(quest.get("rule", {}), state):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Side quest completion criteria have not been met yet.",
        )

    mode = str(state.get("flexiFiMode", "balanced"))
    earned = _calculate_reward_tokens(int(quest.get("baseTokens", 0)), mode)
    multiplier_used = _calculate_reward_tokens(100, mode) / 100.0
    today_str = date.today().isoformat()

    quest["status"] = "claimed"
    state["flexTokens"] = int(state.get("flexTokens", 0)) + earned
    state["rewardLedger"] = [
        {
            "id": _now_id("rl"),
            "title": quest["title"],
            "deltaTokens": earned,
            "kind": "quest",
            "date": today_str,
            "multiplierUsed": multiplier_used,
        }
    ] + list(state.get("rewardLedger") or [])

    session.add(
        TokenLedger(
            user_id=user.id,
            amount=earned,
            transaction_type=LedgerTransactionType.EARN.value,
            reason=str(quest["title"])[:200],
            reference_type="side_quest",
        )
    )
    user.xp = int(user.xp) + earned

    await _sync_user_and_relational(session, user, state)
    return {
        "userId": user.id,
        "state": state,
        "dna": compute_dna_for_state(state),
        "earnedTokens": earned,
    }


async def unlock_vault_item(
    session: AsyncSession, user_id: int, item_id: str
) -> dict[str, Any]:
    """Spend Flex Tokens on a Vault cosmetic unlock with server-side validation."""
    user, state = await ensure_user_bootstrapped(session, user_id)
    item = next((v for v in state.get("vaultItems", []) if v.get("id") == item_id), None)
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vault item '{item_id}' not found.",
        )
    if item.get("unlocked"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Vault item is already unlocked.",
        )

    cost = int(item.get("cost", 0))
    current_tokens = int(state.get("flexTokens", 0))
    if current_tokens < cost:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Insufficient Flex Tokens ({current_tokens} < {cost}).",
        )

    item["unlocked"] = True
    state["flexTokens"] = current_tokens - cost
    today_str = date.today().isoformat()
    state["rewardLedger"] = [
        {
            "id": _now_id("rl"),
            "title": f"Unlocked {item['name']}",
            "deltaTokens": -cost,
            "kind": "purchase",
            "date": today_str,
        }
    ] + list(state.get("rewardLedger") or [])

    session.add(
        TokenLedger(
            user_id=user.id,
            amount=cost,
            transaction_type=LedgerTransactionType.SPEND.value,
            reason=f"Unlocked {item['name']}"[:200],
            reference_type="vault_unlock",
        )
    )

    await _sync_user_and_relational(session, user, state)
    return {
        "userId": user.id,
        "state": state,
        "dna": compute_dna_for_state(state),
    }


async def list_token_ledger(
    session: AsyncSession, user_id: int
) -> list[TokenLedger]:
    """Return all TokenLedger entries for the user ordered newest-first."""
    await ensure_user_bootstrapped(session, user_id)
    rows = (
        await session.execute(
            select(TokenLedger)
            .where(TokenLedger.user_id == user_id)
            .order_by(TokenLedger.id.desc())
        )
    ).scalars().all()
    return list(rows)
