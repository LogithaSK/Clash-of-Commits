import datetime

# Define categories that are considered essential (Novelty: Non-Punitive)
ESSENTIAL_CATEGORIES = {"Transport", "Bills", "Education"}

def get_week_number(date_str):
    """Helper to group transactions by ISO week."""
    try:
        dt = datetime.datetime.strptime(date_str, "%Y-%m-%d").date()
        return dt.isocalendar()[1]
    except Exception:
        return 0

def generate_insights(transactions: list, budget: dict, current_date: str) -> list:
    """
    Generate rule-based financial insights based on transaction history.
    
    Args:
        transactions: List of dicts [{'id', 'category', 'amount', 'date', 'merchant'}]
        budget: Dict {'monthly_limit': float, 'daily_limit': float, 'category_limits': {'Food': 2000, ...}}
        current_date: String 'YYYY-MM-DD' representing 'today'
        
    Returns:
        List of dicts matching the CONTRACT.md insight shape.
    """
    insights = []
    insight_id_counter = 1

    # 1. Calculate Totals
    total_spent = sum(tx['amount'] for tx in transactions)
    monthly_limit = budget.get('monthly_limit', 0)
    
    # 2. Calculate Category Spends
    category_spends = {}
    for tx in transactions:
        cat = tx['category']
        category_spends[cat] = category_spends.get(cat, 0) + tx['amount']

    # 3. Calculate Weekly Spends (for Spike detection)
    current_week = get_week_number(current_date)
    this_week_spends = {}
    last_week_spends = {}
    
    for tx in transactions:
        tx_week = get_week_number(tx['date'])
        if tx_week == current_week:
            this_week_spends[tx['category']] = this_week_spends.get(tx['category'], 0) + tx['amount']
        elif tx_week == current_week - 1:
            last_week_spends[tx['category']] = last_week_spends.get(tx['category'], 0) + tx['amount']

    # ==========================================
    # RULE INS-01: 80% Monthly Budget Warning
    # ==========================================
    if monthly_limit > 0 and total_spent >= (monthly_limit * 0.80):
        insights.append({
            "id": insight_id_counter,
            "type": "budget_warning",
            "severity": "high",
            "message": f"You have used {int((total_spent/monthly_limit)*100)}% of your monthly budget.",
            "contextual_tip": "Rule of Thumb: The 50/30/20 rule suggests 50% for needs, 30% for wants, and 20% for savings."
        })
        insight_id_counter += 1

    # ==========================================
    # RULE INS-02: Category Overspend
    # ==========================================
    category_limits = budget.get('category_limits', {})
    for cat, spent in category_spends.items():
        limit = category_limits.get(cat, 0)
        if limit > 0 and spent >= (limit * 0.90):
            insights.append({
                "id": insight_id_counter,
                "type": "category_limit",
                "severity": "medium",
                "message": f"You are close to your {cat} limit ({int((spent/limit)*100)}% used).",
                "contextual_tip": "Categorizing your spending is the first step to controlling it."
            })
            insight_id_counter += 1

    # ==========================================
    # RULE INS-03: Spending Spike (Week over Week)
    # ==========================================
    for cat, current_spend in this_week_spends.items():
        last_spend = last_week_spends.get(cat, 0)
        if last_spend > 0 and current_spend > (last_spend * 1.5):
            insights.append({
                "id": insight_id_counter,
                "type": "spike",
                "severity": "medium",
                "message": f"Your {cat} spending is up significantly from last week.",
                "contextual_tip": "Spikes often happen on weekends. Pre-planning your weekend spend can prevent this."
            })
            insight_id_counter += 1

    # ==========================================
    # RULE INS-04: Essential Expense Protection (Novelty Highlight)
    # ==========================================
    # If a category is essential and they are spending a lot on it, 
    # we provide a positive reinforcement insight instead of a warning.
    for cat, spent in category_spends.items():
        if cat in ESSENTIAL_CATEGORIES and spent > 0:
            insights.append({
                "id": insight_id_counter,
                "type": "essential_spend",
                "severity": "info",
                "message": f"You spent ₹{spent} on {cat} (Essential). No penalties applied.",
                "contextual_tip": "Essential expenses are protected. We focus on reducing discretionary spending."
            })
            insight_id_counter += 1

    return insights