from ai.decision_simulator import simulate_decision


def test_simulate_decision_detects_overrun_and_goal_impact():
    transactions = [
        {"category": "Shopping & Gear", "amount": 1800, "isEssential": False},
        {"category": "Groceries & Staples", "amount": 3000, "isEssential": True},
    ]
    budgets = {"Shopping & Gear": 2200, "Groceries & Staples": 4500}
    savings_goal = {
        "title": "Emergency Cushion",
        "targetAmount": 15000,
        "currentSaved": 6000,
        "monthlyContribution": 3000,
    }

    result = simulate_decision(
        title="Studio Headphones",
        amount=1200,
        category="Shopping & Gear",
        transactions=transactions,
        budgets=budgets,
        savings_goal=savings_goal,
        flexifi_mode="lock",
    )

    assert result["buyNow"]["exceedsBudget"] is True
    assert result["buyNow"]["overrunAmount"] == 800
    assert result["buyNow"]["remainingCategoryBudget"] == -800
    assert result["buyNow"]["goalDelayDays"] == 12
    assert result["wait7Days"]["coolingOffDays"] == 7
    assert result["wait7Days"]["potentialSavings"] == 1200
    assert result["saveTowardsGoal"]["newSavedTotal"] == 7200
    assert result["saveTowardsGoal"]["goalCompletionPercent"] == 48
    assert result["essentialProtected"] is False


def test_simulate_decision_protects_essential_categories():
    result = simulate_decision(
        title="Clinic Checkup",
        amount=1000,
        category="Healthcare",
        transactions=[],
        budgets={"Healthcare": 1500},
        savings_goal={
            "title": "Cushion",
            "targetAmount": 10000,
            "currentSaved": 5000,
            "monthlyContribution": 3000,
        },
    )

    assert result["essentialProtected"] is True
    assert "Essential Expense Protection" in result["contextualTip"]
