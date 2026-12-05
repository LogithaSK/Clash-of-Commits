import pytest
from ai.financial_dna import compute_financial_dna, is_transaction_essential


def test_essential_expense_protection_for_rpg_and_core_categories():
    assert is_transaction_essential({"category": "Groceries & Staples", "isEssential": False})
    assert is_transaction_essential({"category": "Healthcare", "isEssential": False})
    assert is_transaction_essential({"category": "Commute & Travel", "isEssential": False})
    assert is_transaction_essential({"category": "Transport", "isEssential": False})
    assert is_transaction_essential({"category": "Dining & Delivery", "isEssential": True})
    assert not is_transaction_essential({"category": "Dining & Delivery", "isEssential": False})


def test_compute_financial_dna_produces_4_traits_and_suggestions():
    transactions = [
        {"id": "1", "category": "Groceries & Staples", "amount": 2000, "date": "2026-12-01", "isEssential": True, "reviewed": True},
        {"id": "2", "category": "Dining & Delivery", "amount": 2200, "date": "2026-12-02", "isEssential": False, "reviewed": False},
        {"id": "3", "category": "Shopping & Gear", "amount": 1800, "date": "2026-12-03", "isEssential": False, "reviewed": True},
    ]
    budgets = {
        "Groceries & Staples": 4500,
        "Healthcare": 1500,
        "Commute & Travel": 1800,
        "Dining & Delivery": 2400,
        "Shopping & Gear": 2200,
        "Impulse & Digital": 1200,
        "Entertainment & Misc": 1500,
    }
    watchlist = [
        {"id": "wl-1", "title": "Mouse", "amount": 2000, "status": "waiting"},
        {"id": "wl-2", "title": "Skin", "amount": 500, "status": "skipped"},
    ]
    bosses = [
        {
            "id": "hunger-monster",
            "status": "active",
            "missions": [
                {"id": "hm-1", "order": 1, "status": "accepted"},
                {"id": "hm-2", "order": 2, "status": "available"},
            ],
        },
        {
            "id": "shopping-goblin",
            "status": "active",
            "missions": [{"id": "sg-1", "order": 1, "status": "available"}],
        },
    ]

    report = compute_financial_dna(
        monthly_income=20000,
        transactions=transactions,
        budgets=budgets,
        watchlist=watchlist,
        bosses=bosses,
        flexifi_mode="lock",
    )

    assert report["essentialSpend"] == 2000
    assert report["discretionarySpend"] == 4000
    assert report["essentialSharePercent"] == 33
    assert len(report["traits"]) == 4
    assert {t["key"] for t in report["traits"]} == {
        "foodDiscipline",
        "impulseControl",
        "planningClarity",
        "patienceIndex",
    }
    assert any("Dining & Delivery" in ins for ins in report["insights"])
    assert len(report["suggestedMissionIds"]) >= 1
    assert "Lock mode" in report["modeSummary"]
