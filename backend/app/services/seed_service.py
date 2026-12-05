"""Initial demo seed data and database bootstrapping for AuraRupee."""

from copy import deepcopy
from decimal import Decimal
import json
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.budget import Budget
from app.models.token_ledger import LedgerTransactionType, TokenLedger
from app.models.transaction import Transaction
from app.models.user import FinancialMode, User
from app.models.world_state import UserWorldState


def create_initial_bosses() -> list[dict[str, Any]]:
    return [
        {
            "id": "hunger-monster",
            "name": "Hunger Monster",
            "subtitle": "Unplanned Food & Delivery Surge",
            "domain": "Dining & Delivery",
            "sizeLabel": "Giant",
            "accentColor": "#fb923c",
            "secondaryColor": "#ef4444",
            "maxHp": 100,
            "currentHp": 100,
            "status": "active",
            "trophyTitle": "Furnace Core Crest",
            "missions": [
                {
                    "id": "hm-1",
                    "bossId": "hunger-monster",
                    "order": 1,
                    "title": "Food Detective",
                    "description": "Review at least 2 recent Dining & Delivery transactions in Economy Terminal.",
                    "criteriaText": "Review 2 Dining & Delivery transactions",
                    "damage": 20,
                    "baseTokens": 80,
                    "ability": "Insight Wave",
                    "status": "accepted",
                    "rule": {"type": "review_category", "category": "Dining & Delivery", "minReviewed": 2},
                },
                {
                    "id": "hm-2",
                    "bossId": "hunger-monster",
                    "order": 2,
                    "title": "Budget Barrier",
                    "description": "Set a weekly/monthly Dining & Delivery cap at ₹3,000 or lower.",
                    "criteriaText": "Set Dining & Delivery budget ≤ ₹3,000",
                    "damage": 25,
                    "baseTokens": 100,
                    "ability": "Guardian Shield",
                    "status": "available",
                    "rule": {"type": "set_budget_cap", "category": "Dining & Delivery", "maxBudget": 3000},
                },
                {
                    "id": "hm-3",
                    "bossId": "hunger-monster",
                    "order": 3,
                    "title": "Expense Tracker",
                    "description": "Track at least 3 Dining & Delivery entries while keeping groceries protected.",
                    "criteriaText": "Track 3 Dining & Delivery entries",
                    "damage": 25,
                    "baseTokens": 110,
                    "ability": "Aura Blast",
                    "status": "available",
                    "rule": {"type": "log_or_protect_entries", "category": "Dining & Delivery", "minCount": 3},
                },
                {
                    "id": "hm-4",
                    "bossId": "hunger-monster",
                    "order": 4,
                    "title": "Final Feast",
                    "description": "Keep non-essential Dining & Delivery spend within your set budget cap.",
                    "criteriaText": "Dining & Delivery non-essential spend ≤ budget",
                    "damage": 30,
                    "baseTokens": 150,
                    "ability": "Aura Blast",
                    "status": "available",
                    "rule": {"type": "stay_within_budget", "category": "Dining & Delivery"},
                },
            ],
        },
        {
            "id": "shopping-goblin",
            "name": "Shopping Goblin",
            "subtitle": "Quick-Cart & Gadget Impulse",
            "domain": "Shopping & Gear",
            "sizeLabel": "Small",
            "accentColor": "#a3e635",
            "secondaryColor": "#22c55e",
            "maxHp": 100,
            "currentHp": 100,
            "status": "active",
            "trophyTitle": "Goblin Ledger Key",
            "missions": [
                {
                    "id": "sg-1",
                    "bossId": "shopping-goblin",
                    "order": 1,
                    "title": "Cart Audit",
                    "description": "Review at least 2 Shopping & Gear entries to spot quick-buy triggers.",
                    "criteriaText": "Review 2 Shopping & Gear transactions",
                    "damage": 20,
                    "baseTokens": 80,
                    "ability": "Insight Wave",
                    "status": "accepted",
                    "rule": {"type": "review_category", "category": "Shopping & Gear", "minReviewed": 2},
                },
                {
                    "id": "sg-2",
                    "bossId": "shopping-goblin",
                    "order": 2,
                    "title": "Gear Ceiling",
                    "description": "Anchor your Shopping & Gear budget to ₹2,500 or less.",
                    "criteriaText": "Set Shopping & Gear budget ≤ ₹2,500",
                    "damage": 25,
                    "baseTokens": 100,
                    "ability": "Guardian Shield",
                    "status": "available",
                    "rule": {"type": "set_budget_cap", "category": "Shopping & Gear", "maxBudget": 2500},
                },
                {
                    "id": "sg-3",
                    "bossId": "shopping-goblin",
                    "order": 3,
                    "title": "Cool-Down Snare",
                    "description": "Send at least 1 tempting purchase to the 7-Day Watchlist in Future Simulator.",
                    "criteriaText": "Add 1 item to 7-Day Watchlist",
                    "damage": 25,
                    "baseTokens": 110,
                    "ability": "Time Pulse",
                    "status": "available",
                    "rule": {"type": "wait_watchlist_count", "minCount": 1},
                },
                {
                    "id": "sg-4",
                    "bossId": "shopping-goblin",
                    "order": 4,
                    "title": "Vault Lockdown",
                    "description": "Keep discretionary Shopping & Gear spending within your budget cap.",
                    "criteriaText": "Shopping & Gear non-essential spend ≤ budget",
                    "damage": 30,
                    "baseTokens": 150,
                    "ability": "Aura Blast",
                    "status": "available",
                    "rule": {"type": "stay_within_budget", "category": "Shopping & Gear"},
                },
            ],
        },
        {
            "id": "impulse-phantom",
            "name": "Impulse Phantom",
            "subtitle": "Unplanned Micro-Purchases",
            "domain": "Impulse & Digital",
            "sizeLabel": "Medium",
            "accentColor": "#22d3ee",
            "secondaryColor": "#3b82f6",
            "maxHp": 100,
            "currentHp": 100,
            "status": "active",
            "trophyTitle": "Phantom Prism Shard",
            "missions": [
                {
                    "id": "ip-1",
                    "bossId": "impulse-phantom",
                    "order": 1,
                    "title": "Signal Trace",
                    "description": "Review at least 1 Impulse & Digital transaction in Economy Terminal.",
                    "criteriaText": "Review 1 Impulse & Digital transaction",
                    "damage": 20,
                    "baseTokens": 80,
                    "ability": "Insight Wave",
                    "status": "available",
                    "rule": {"type": "review_category", "category": "Impulse & Digital", "minReviewed": 1},
                },
                {
                    "id": "ip-2",
                    "bossId": "impulse-phantom",
                    "order": 2,
                    "title": "Digital Boundary",
                    "description": "Cap Impulse & Digital spending at ₹1,500 or below.",
                    "criteriaText": "Set Impulse & Digital budget ≤ ₹1,500",
                    "damage": 25,
                    "baseTokens": 100,
                    "ability": "Guardian Shield",
                    "status": "available",
                    "rule": {"type": "set_budget_cap", "category": "Impulse & Digital", "maxBudget": 1500},
                },
                {
                    "id": "ip-3",
                    "bossId": "impulse-phantom",
                    "order": 3,
                    "title": "Essential Shield",
                    "description": "Ensure at least 3 essential expenses (Groceries, Health, Travel) are protected.",
                    "criteriaText": "3 essential transactions protected",
                    "damage": 25,
                    "baseTokens": 110,
                    "ability": "Guardian Shield",
                    "status": "available",
                    "rule": {"type": "essential_protected_count", "minCount": 3},
                },
                {
                    "id": "ip-4",
                    "bossId": "impulse-phantom",
                    "order": 4,
                    "title": "Phase Stabiliser",
                    "description": "Keep Impulse & Digital non-essential spend strictly within your cap.",
                    "criteriaText": "Impulse & Digital non-essential spend ≤ budget",
                    "damage": 30,
                    "baseTokens": 150,
                    "ability": "Aura Blast",
                    "status": "available",
                    "rule": {"type": "stay_within_budget", "category": "Impulse & Digital"},
                },
            ],
        },
        {
            "id": "patience-phantom",
            "name": "Patience Phantom",
            "subtitle": "Urgency & Early-Buy Distortion",
            "domain": "Future Simulator",
            "sizeLabel": "Tall",
            "accentColor": "#e879f9",
            "secondaryColor": "#a855f7",
            "maxHp": 100,
            "currentHp": 100,
            "status": "active",
            "trophyTitle": "Chronos Pendulum Seal",
            "missions": [
                {
                    "id": "pp-1",
                    "bossId": "patience-phantom",
                    "order": 1,
                    "title": "Chrono Pause",
                    "description": "Place at least 2 items on the 7-Day Cooling-Off Watchlist.",
                    "criteriaText": "2 items in Future Simulator Watchlist",
                    "damage": 20,
                    "baseTokens": 90,
                    "ability": "Time Pulse",
                    "status": "accepted",
                    "rule": {"type": "wait_watchlist_count", "minCount": 2},
                },
                {
                    "id": "pp-2",
                    "bossId": "patience-phantom",
                    "order": 2,
                    "title": "Walk Away Clean",
                    "description": "Mark at least 1 cooled-off Watchlist item as Skipped & Saved.",
                    "criteriaText": "Skip 1 impulse item on Watchlist",
                    "damage": 25,
                    "baseTokens": 110,
                    "ability": "Time Pulse",
                    "status": "available",
                    "rule": {"type": "skipped_impulse_count", "minCount": 1},
                },
                {
                    "id": "pp-3",
                    "bossId": "patience-phantom",
                    "order": 3,
                    "title": "Leisure Equilibrium",
                    "description": "Keep Entertainment & Misc within its configured budget.",
                    "criteriaText": "Entertainment & Misc spend ≤ budget",
                    "damage": 25,
                    "baseTokens": 120,
                    "ability": "Guardian Shield",
                    "status": "available",
                    "rule": {"type": "stay_within_budget", "category": "Entertainment & Misc"},
                },
                {
                    "id": "pp-4",
                    "bossId": "patience-phantom",
                    "order": 4,
                    "title": "Master of Waiting",
                    "description": "Complete 2 skipped impulse saves on your Watchlist to pacify Patience Phantom.",
                    "criteriaText": "Skip 2 impulse items on Watchlist",
                    "damage": 30,
                    "baseTokens": 160,
                    "ability": "Aura Blast",
                    "status": "available",
                    "rule": {"type": "skipped_impulse_count", "minCount": 2},
                },
            ],
        },
    ]


def create_initial_side_quests() -> list[dict[str, Any]]:
    return [
        {
            "id": "dq-review",
            "title": "Daily Ledger Check",
            "description": "Log or maintain at least 8 tracked entries in Economy Terminal.",
            "criteriaText": "Maintain 8+ tracked transactions",
            "category": "Daily",
            "ability": "Insight Wave",
            "baseTokens": 45,
            "deadlineLabel": "Resets in 11h",
            "status": "accepted",
            "rule": {"type": "total_transactions", "minCount": 8},
        },
        {
            "id": "dq-shield",
            "title": "Protect Core Needs",
            "description": "Keep at least 3 essential expenses shielded under Essential Protection.",
            "criteriaText": "3+ essential expenses protected",
            "category": "Daily",
            "ability": "Guardian Shield",
            "baseTokens": 50,
            "deadlineLabel": "Resets in 11h",
            "status": "accepted",
            "rule": {"type": "essential_protected_count", "minCount": 3},
        },
        {
            "id": "wq-rematch-food",
            "title": "Weekly Dining Balance",
            "description": "Keep non-essential Dining & Delivery under your set cap all week.",
            "criteriaText": "Dining & Delivery spend ≤ budget",
            "category": "Weekly",
            "bossId": "hunger-monster",
            "ability": "Aura Blast",
            "baseTokens": 120,
            "deadlineLabel": "4 days left",
            "status": "available",
            "repeatableWeekly": True,
            "rule": {"type": "stay_within_budget", "category": "Dining & Delivery"},
        },
        {
            "id": "wq-rematch-patience",
            "title": "Weekly Impulse Shield",
            "description": "Skip at least 1 planned purchase after using the 7-Day Watchlist.",
            "criteriaText": "1+ item skipped on Watchlist",
            "category": "Weekly",
            "bossId": "patience-phantom",
            "ability": "Time Pulse",
            "baseTokens": 130,
            "deadlineLabel": "4 days left",
            "status": "available",
            "repeatableWeekly": True,
            "rule": {"type": "skipped_impulse_count", "minCount": 1},
        },
        {
            "id": "mq-ledger-10",
            "title": "Archive Chronicler",
            "description": "Build a clear 10-entry financial record across essential and discretionary categories.",
            "criteriaText": "10 total transactions recorded",
            "category": "Milestone",
            "ability": "Aura Blast",
            "baseTokens": 180,
            "deadlineLabel": "No expiry",
            "status": "accepted",
            "rule": {"type": "total_transactions", "minCount": 10},
        },
    ]


def create_initial_vault_items() -> list[dict[str, Any]]:
    return [
        {
            "id": "v-visor",
            "name": "Cyber Visor",
            "category": "Avatar Accessory",
            "cost": 120,
            "valueKey": "visor",
            "description": "Sleek translucent HUD visor for your Explorer avatar.",
            "unlocked": False,
        },
        {
            "id": "v-crown",
            "name": "Astral Crown",
            "category": "Avatar Accessory",
            "cost": 240,
            "valueKey": "crown",
            "description": "Crystalline crest earned by disciplined Aura strategists.",
            "unlocked": False,
        },
        {
            "id": "v-starlight",
            "name": "Starlight Orbit",
            "category": "Avatar Aura",
            "cost": 160,
            "valueKey": "starlight",
            "description": "Luminous floating star particles around your Explorer.",
            "unlocked": False,
        },
        {
            "id": "v-shards",
            "name": "Prism Shards",
            "category": "Avatar Aura",
            "cost": 260,
            "valueKey": "orbit-shards",
            "description": "Geometric energy fragments orbiting your avatar.",
            "unlocked": False,
        },
        {
            "id": "v-comp-crown",
            "name": "Wisp Star Crown",
            "category": "Companion Accessory",
            "cost": 140,
            "valueKey": "star-crown",
            "description": "Floating golden-cyan star halo for your Crystal Wisp.",
            "unlocked": False,
        },
        {
            "id": "v-comp-prism",
            "name": "Prism Resonance",
            "category": "Companion Aura",
            "cost": 180,
            "valueKey": "prism",
            "description": "Refractive diamond aura field pulsing behind your companion.",
            "unlocked": False,
        },
    ]


def create_initial_world_state() -> dict[str, Any]:
    return {
        "theme": "neon-cyberpunk",
        "reducedMotion": False,
        "flexiFiMode": "balanced",
        "monthlyIncome": 18500,
        "essentialProtectionStrict": True,
        "transactions": [
            {
                "id": "tx-1",
                "title": "Fresh Mart Weekly Groceries",
                "amount": 1450,
                "category": "Groceries & Staples",
                "date": "2026-12-01",
                "isEssential": True,
                "reviewed": True,
                "note": "Weekly staples, fruits, dairy",
            },
            {
                "id": "tx-2",
                "title": "Metro Pass & Campus Shuttle",
                "amount": 680,
                "category": "Commute & Travel",
                "date": "2026-12-01",
                "isEssential": True,
                "reviewed": True,
                "note": "Monthly commuter pass",
            },
            {
                "id": "tx-3",
                "title": "Late-Night Noodle Delivery",
                "amount": 490,
                "category": "Dining & Delivery",
                "date": "2026-12-02",
                "isEssential": False,
                "reviewed": True,
                "note": "Unplanned late order",
            },
            {
                "id": "tx-4",
                "title": "Pharmacy & Vitamin Refill",
                "amount": 540,
                "category": "Healthcare",
                "date": "2026-12-02",
                "isEssential": True,
                "reviewed": True,
            },
            {
                "id": "tx-5",
                "title": "Campus Iced Matcha & Snack",
                "amount": 320,
                "category": "Dining & Delivery",
                "date": "2026-12-03",
                "isEssential": False,
                "reviewed": False,
            },
            {
                "id": "tx-6",
                "title": "Mechanical Keycap Set",
                "amount": 1290,
                "category": "Shopping & Gear",
                "date": "2026-12-03",
                "isEssential": False,
                "reviewed": True,
            },
            {
                "id": "tx-7",
                "title": "Flash Sale Game Skin Bundle",
                "amount": 450,
                "category": "Impulse & Digital",
                "date": "2026-12-04",
                "isEssential": False,
                "reviewed": False,
            },
            {
                "id": "tx-8",
                "title": "Weekend Boba & Cafe",
                "amount": 390,
                "category": "Dining & Delivery",
                "date": "2026-12-04",
                "isEssential": False,
                "reviewed": False,
            },
            {
                "id": "tx-9",
                "title": "Indie Cinema Ticket",
                "amount": 340,
                "category": "Entertainment & Misc",
                "date": "2026-12-04",
                "isEssential": False,
                "reviewed": True,
            },
        ],
        "budgets": {
            "Groceries & Staples": 4500,
            "Healthcare": 1500,
            "Commute & Travel": 1800,
            "Dining & Delivery": 2400,
            "Shopping & Gear": 2200,
            "Impulse & Digital": 1200,
            "Entertainment & Misc": 1500,
        },
        "savingsGoal": {
            "title": "Studio Monitor & Emergency Cushion",
            "targetAmount": 15000,
            "currentSaved": 6800,
            "monthlyContribution": 3500,
        },
        "watchlist": [
            {
                "id": "wl-1",
                "title": "Wireless Ergonomic Mouse",
                "amount": 2499,
                "category": "Shopping & Gear",
                "createdDate": "2026-12-02",
                "daysRemaining": 5,
                "status": "waiting",
            }
        ],
        "bosses": create_initial_bosses(),
        "sideQuests": create_initial_side_quests(),
        "flexTokens": 240,
        "rewardLedger": [
            {
                "id": "rl-1",
                "title": "Explorer Awakening Bonus",
                "deltaTokens": 150,
                "kind": "bonus",
                "date": "2026-12-01",
            },
            {
                "id": "rl-2",
                "title": "Essential Expense Shield Setup",
                "deltaTokens": 90,
                "kind": "quest",
                "date": "2026-12-02",
                "multiplierUsed": 1.0,
            },
        ],
        "vaultItems": create_initial_vault_items(),
        "avatar": {
            "name": "Kael",
            "template": "vanguard",
            "hairStyle": "spiky",
            "hairColor": "#22d3ee",
            "outfitColor": "#7c3aed",
            "skinTone": "#f5d0b5",
            "accessory": "headset",
            "auraEffect": "pulse-ring",
        },
        "companion": {
            "name": "Lumi",
            "bodyColor": "#38bdf8",
            "eyeColor": "#fef08a",
            "auraEffect": "halo",
            "accessory": "ribbon",
        },
        "audio": {
            "musicVolume": 0.45,
            "ambientVolume": 0.35,
            "sfxVolume": 0.65,
            "muted": False,
        },
    }


async def seed_relational_records_for_user(
    session: AsyncSession, user_id: int, state: dict[str, Any]
) -> None:
    """Populate relational Transaction, Budget, and TokenLedger rows for a user."""
    tx_count = (
        await session.execute(
            select(func.count(Transaction.id)).where(Transaction.user_id == user_id)
        )
    ).scalar_one()

    if tx_count == 0:
        monthly_income = float(state.get("monthlyIncome", 0) or 0)
        if monthly_income > 0:
            session.add(
                Transaction(
                    user_id=user_id,
                    amount=Decimal(f"{monthly_income:.2f}"),
                    category="Income",
                    merchant="Monthly Allowance / Stipend",
                    description="Seeded monthly inflow",
                    transaction_type="INCOME",
                )
            )
        for tx in state.get("transactions", []):
            session.add(
                Transaction(
                    user_id=user_id,
                    amount=Decimal(f"{float(tx['amount']):.2f}"),
                    category=str(tx["category"]),
                    merchant=str(tx["title"])[:100],
                    description=tx.get("note") or str(tx["title"]),
                    transaction_type="EXPENSE",
                )
            )

    budget_count = (
        await session.execute(
            select(func.count(Budget.id)).where(Budget.user_id == user_id)
        )
    ).scalar_one()

    if budget_count == 0:
        for cat, limit_val in (state.get("budgets") or {}).items():
            session.add(
                Budget(
                    user_id=user_id,
                    category=str(cat),
                    monthly_limit=Decimal(f"{float(limit_val):.2f}"),
                )
            )

    ledger_count = (
        await session.execute(
            select(func.count(TokenLedger.id)).where(TokenLedger.user_id == user_id)
        )
    ).scalar_one()

    if ledger_count == 0:
        for entry in state.get("rewardLedger", []):
            delta = int(entry.get("deltaTokens", 0))
            session.add(
                TokenLedger(
                    user_id=user_id,
                    amount=abs(delta),
                    transaction_type=(
                        LedgerTransactionType.EARN.value
                        if delta >= 0
                        else LedgerTransactionType.SPEND.value
                    ),
                    reason=str(entry.get("title", "Reward"))[:200],
                    reference_type=str(entry.get("kind", "bonus")),
                )
            )


async def ensure_user_bootstrapped(
    session: AsyncSession, user_id: int
) -> tuple[User, dict[str, Any]]:
    """Ensure the user and their persisted world state exist in SQLite."""
    user = (
        await session.execute(select(User).where(User.id == user_id))
    ).scalars().first()

    if user is None:
        user = User(
            id=user_id,
            name="Kael" if user_id == 1 else f"Explorer {user_id}",
            email=f"explorer{user_id}@aurarupee.app",
            flex_tokens=240,
            xp=0,
            current_mode=FinancialMode.BALANCED.value,
        )
        session.add(user)
        await session.flush()

    world_row = (
        await session.execute(
            select(UserWorldState).where(UserWorldState.user_id == user_id)
        )
    ).scalars().first()

    if world_row is None:
        state = create_initial_world_state()
        state["avatar"]["name"] = user.name
        world_row = UserWorldState(
            user_id=user_id,
            state_json=json.dumps(state),
        )
        session.add(world_row)
        await seed_relational_records_for_user(session, user_id, state)
        await session.commit()
        await session.refresh(user)
        return user, state

    state = json.loads(world_row.state_json)
    return user, deepcopy(state)


async def reset_user_world_records(
    session: AsyncSession, user: User
) -> dict[str, Any]:
    """Reset a user's relational records and world state back to seed defaults."""
    state = create_initial_world_state()
    user.flex_tokens = int(state["flexTokens"])
    user.xp = 0
    user.current_mode = FinancialMode.BALANCED.value

    await session.execute(delete(Transaction).where(Transaction.user_id == user.id))
    await session.execute(delete(Budget).where(Budget.user_id == user.id))
    await session.execute(delete(TokenLedger).where(TokenLedger.user_id == user.id))
    await session.flush()

    await seed_relational_records_for_user(session, user.id, state)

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

    await session.commit()
    return state
