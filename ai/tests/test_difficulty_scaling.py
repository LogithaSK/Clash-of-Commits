"""
Test suite for difficulty_scaling.py
Run from root: python -m ai.tests.test_difficulty_scaling
"""

from ai.difficulty_scaling import (
    normalize_mode,
    get_mode_config,
    scale_tokens,
    scale_boss_hp,
    get_all_modes,
    describe_mode,
    DEFAULT_MODE,
)


def test_normalize_known_modes():
    assert normalize_mode("lock") == "lock"
    assert normalize_mode("LOCK") == "lock"
    assert normalize_mode("  Balanced  ") == "balanced"
    assert normalize_mode("hardcore") == "hardcore"
    print("✅ test_normalize_known_modes passed")


def test_normalize_unknown_falls_back():
    assert normalize_mode("chaos") == DEFAULT_MODE
    assert normalize_mode("") == DEFAULT_MODE
    assert normalize_mode(None) == DEFAULT_MODE
    print("✅ test_normalize_unknown_falls_back passed")


def test_scale_tokens_per_mode():
    assert scale_tokens(50, "lock") == 100       # 50 * 2.0
    assert scale_tokens(50, "balanced") == 50    # 50 * 1.0
    assert scale_tokens(50, "flex") == 30        # 50 * 0.6
    assert scale_tokens(50, "hardcore") == 15    # 50 * 0.3
    print("✅ test_scale_tokens_per_mode passed")


def test_scale_boss_hp_per_mode():
    assert scale_boss_hp(100, "lock") == 120     # 100 * 1.2
    assert scale_boss_hp(100, "balanced") == 100
    assert scale_boss_hp(100, "flex") == 80
    assert scale_boss_hp(100, "hardcore") == 60
    print("✅ test_scale_boss_hp_per_mode passed")


def test_scale_never_returns_zero():
    """Edge case: tiny base values must still return at least 1 HP."""
    assert scale_boss_hp(1, "hardcore") >= 1
    print("✅ test_scale_never_returns_zero passed")


def test_get_all_modes_for_frontend():
    modes = get_all_modes()
    assert len(modes) == 4
    keys = [m["key"] for m in modes]
    assert "lock" in keys
    assert "hardcore" in keys
    # Each entry must have label + description for Pragathi's UI
    for m in modes:
        assert "label" in m
        assert "description" in m
    print("✅ test_get_all_modes_for_frontend passed")


def test_describe_mode():
    text = describe_mode("lock")
    assert "Lock" in text
    assert "×2.0" in text
    print("✅ test_describe_mode passed")


if __name__ == "__main__":
    test_normalize_known_modes()
    test_normalize_unknown_falls_back()
    test_scale_tokens_per_mode()
    test_scale_boss_hp_per_mode()
    test_scale_never_returns_zero()
    test_get_all_modes_for_frontend()
    test_describe_mode()
    print("\n🎉 All Difficulty Scaling Tests Passed!")  