from ai.insights_engine import generate_insights

def test_budget_warning():
    # Setup: 850 spent out of 1000 budget (Should trigger 80% warning)
    tx = [{"id": 1, "category": "Food", "amount": 850, "date": "2023-10-25", "merchant": "Swiggy"}]
    budget = {"monthly_limit": 1000, "category_limits": {"Food": 1000}}
    
    result = generate_insights(tx, budget, "2023-10-25")
    
    assert len(result) > 0
    assert result[0]["type"] == "budget_warning"
    assert "85%" in result[0]["message"]
    print("✅ Test INS-01 Passed")

def test_no_warning():
    # Setup: 500 spent out of 1000 budget (Should trigger NO 80% warning)
    tx = [{"id": 1, "category": "Food", "amount": 500, "date": "2023-10-25", "merchant": "Swiggy"}]
    budget = {"monthly_limit": 1000, "category_limits": {"Food": 1000}}
    
    result = generate_insights(tx, budget, "2023-10-25")
    
    # It shouldn't have a budget_warning, though it might have essential_spend if category was Transport
    has_warning = any(i["type"] == "budget_warning" for i in result)
    assert has_warning == False
    print("✅ Test INS-01 Negative Case Passed")

def test_essential_protection():
    # Setup: Spending on Transport (Essential)
    tx = [{"id": 1, "category": "Transport", "amount": 300, "date": "2023-10-25", "merchant": "Uber"}]
    budget = {"monthly_limit": 1000, "category_limits": {"Transport": 400}}
    
    result = generate_insights(tx, budget, "2023-10-25")
    
    # Should trigger the positive reinforcement, not a penalty warning
    has_essential = any(i["type"] == "essential_spend" for i in result)
    assert has_essential == True
    print("✅ Test Essential Protection Passed")

if __name__ == "__main__":
    test_budget_warning()
    test_no_warning()
    test_essential_protection()
    print("All Insights Engine Tests Passed!")