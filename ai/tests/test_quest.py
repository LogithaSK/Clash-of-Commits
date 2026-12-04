"""
Test suite for quest_engine.py
Run from root: python -m ai.tests.test_quests
"""

from ai.quest_engine import generate_quest, apply_mode_switch, calculate_damage_on_complete


def test_food_trigger_balanced():
    """₹300 Swiggy vs ₹300 budget should trigger Hunger Monster in Balanced mode."""
    tx = {"id": 1, "category": "Food", "amount": 300, "merchant": "Swiggy", "date": "2023-10-25"}
    budget = {"category_budget": 300, "category_spent": 0, "monthly_limit": 5000, "monthly_spent": 1200}

    quest = generate_quest(tx, "balanced", budget)

    assert quest is not None
    assert quest["boss_name"] == "Hunger Monster"
    assert quest["boss_max_hp"] == 100          # 100 * 1.0
    assert quest["reward_tokens"] == 50          # 50 * 1.0
    assert quest["status"] == "active"
    print("✅ test_food_trigger_balanced passed")


def test_food_trigger_lock_mode_harder():
    """Same transaction in Lock mode → boss has more HP, bigger reward."""
    tx = {"id": 1, "category": "Food", "amount": 300, "merchant": "Swiggy", "date": "2023-10-25"}
    budget = {"category_budget": 300, "category_spent": 0, "monthly_limit": 5000, "monthly_spent": 1200}

    quest = generate_quest(tx, "lock", budget)

    assert quest["boss_max_hp"] == 120           # 100 * 1.20
    assert quest["reward_tokens"] == 100         # 50 * 2.00
    print("✅ test_food_trigger_lock_mode_harder passed")


def test_no_trigger_small_transaction():
    """₹50 on ₹1000 budget = 5% → no boss."""
    tx = {"id": 1, "category": "Food", "amount": 50, "merchant": "Chai", "date": "2023-10-25"}
    budget = {"category_budget": 1000, "category_spent": 0, "monthly_limit": 5000, "monthly_spent": 200}

    quest = generate_quest(tx, "balanced", budget)

    assert quest is None
    print("✅ test_no_trigger_small_transaction passed")


def test_unknown_category_no_boss():
    """Category with no boss → returns None."""
    tx = {"id": 1, "category": "Books", "amount": 800, "merchant": "Amazon", "date": "2023-10-25"}
    budget = {"category_budget": 500, "category_spent": 0, "monthly_limit": 5000, "monthly_spent": 100}

    quest = generate_quest(tx, "balanced", budget)

    assert quest is None
    print("✅ test_unknown_category_no_boss passed")


def test_mode_switch_stretches_hp():
    """Switch from balanced to lock mid-quest → HP bar extends."""
    tx = {"id": 1, "category": "Food", "amount": 200, "merchant": "Swiggy", "date": "2023-10-25"}
    budget = {"category_budget": 200, "category_spent": 0, "monthly_limit": 5000, "monthly_spent": 500}

    quest = generate_quest(tx, "balanced", budget)
    old_max = quest["boss_max_hp"]

    new_quest = apply_mode_switch(quest, "lock")

    assert new_quest["boss_max_hp"] == 120       # Stretched from 100
    assert new_quest["boss_max_hp"] > old_max
    assert new_quest["reward_tokens"] == 100     # Doubled
    print("✅ test_mode_switch_stretches_hp passed")


def test_damage_on_complete():
    """Completing quest deals 50% max HP damage."""
    quest = {"boss_max_hp": 100, "boss_hp": 50}
    damage = calculate_damage_on_complete(quest, damage_fraction=0.5)
    assert damage == 50
    print("✅ test_damage_on_complete passed")


if __name__ == "__main__":
    test_food_trigger_balanced()
    test_food_trigger_lock_mode_harder()
    test_no_trigger_small_transaction()
    test_unknown_category_no_boss()
    test_mode_switch_stretches_hp()
    test_damage_on_complete()
    print("\n🎉 All Quest Engine Tests Passed!")