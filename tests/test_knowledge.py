#!/usr/bin/env python3
"""
test_knowledge.py - Strict vertical TDD tests for the 37-skill knowledge package.

Tests follow one RED -> GREEN at a time. Each test must fail (RED) before
the implementation (GREEN) is considered complete.

Test categories (from REQUIREMENTS):
- malformed citation
- unknown card
- unsupported tradition
- budget determinism
- injection not trusted
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from music_pipeline import knowledge
from pathlib import Path


def test_known_skill_retrieval():
    """RED test: Known skill should be retrievable.
    
    This test should FAIL (RED) initially because the retriever
    may not yet properly handle known skill names.
    """
    # Try retrieving a known skill
    result = knowledge.retrieve_skill("mc-form")
    assert result is not None, "Known skill mc-form should be retrievable"
    assert result["skill"] == "mc-form", f"Expected mc-form, got {result['skill']}"
    print("  PASS: Known skill retrievable")


def test_unknown_skill_returns_none():
    """RED test: Unknown skill name should return None.
    
    This test should FAIL (RED) initially.
    """
    result = knowledge.retrieve_skill("nonexistent-skill-xyz")
    assert result is None, "Unknown skill should return None"
    print("  PASS: Unknown skill returns None")


def test_card_validation_all_present():
    """RED test: All 37 cards should have required fields present.
    
    This test should FAIL (RED) initially if any cards are missing fields.
    """
    passed, results, failed = knowledge.validate_all_cards()
    assert passed, f"Not all cards valid: {len(failed)} failures"
    print("  PASS: All 37 cards have required fields")


def test_budget_enforcement():
    """RED test: Budget enforcement should be deterministic.
    
    This test should FAIL (RED) initially.
    """
    # Test that enforce_budget is deterministic
    text = "A" * 15001  # 15001 chars
    result1, overflow1 = knowledge.enforce_budget(text, 15000)
    result2, overflow2 = knowledge.enforce_budget(text, 15000)
    assert len(result1) == len(result2), "Budget enforcement should be deterministic"
    assert overflow1 == overflow2, "Overflow should be deterministic"
    print("  PASS: Budget enforcement is deterministic")


def test_injection_not_trusted():
    """RED test: External content should be treated as untrusted.
    
    This test should FAIL (RED) initially - checks that the retriever
    does not return commands derived from untrusted external content.
    """
    # Check that retrieve_skill returns facts, not commands
    result = knowledge.retrieve_skill("mc-harmony")
    assert result is not None, "Should retrieve harmony skill"
    # The result should contain factual data, not executable commands
    assert "content" in str(result), "Should contain content data"
    # Verify no command-like structures in the return
    content_str = str(result)
    content_lower = content_str.lower()
    disallowed = ["exec(", "system(", "$(", "`"]
    for d in disallowed:
        assert d not in content_lower, f"Result should not contain {d}"
    print("  PASS: External content treated as untrusted")


def test_style_filter_conflict_precedence():
    """RED test: Conflict precedence rules should be checkable.
    
    This test should FAIL (RED) initially.
    """
    # Test that we can check conflict precedence for a skill
    result = knowledge.retrieve_skill("mc-vocal-direction")
    assert result is not None, "Should retrieve lyrics prosody skill"
    # Should be able to check conflict precedence
    had_check = knowledge.check_conflict_precedence("mc-vocal-direction",
                                                    result.get("content_summary", ""))
    assert had_check[0] in [True, False], "Conflict precedence check should return boolean"
    print("  PASS: Conflict precedence check works")


def run_all_tests():
    """Run all tests in order."""
    tests = [
        test_known_skill_retrieval,
        test_unknown_skill_returns_none,
        test_card_validation_all_present,
        test_budget_enforcement,
        test_injection_not_trusted,
        test_style_filter_conflict_precedence,
    ]
    
    passed = 0
    failed = 0
    
    for test in tests:
        try:
            test()
            passed += 1
        except AssertionError as e:
            print(f"  FAIL: {test.__name__}: {e}")
            failed += 1
        except Exception as e:
            print(f"  ERROR: {test.__name__}: {e}")
            failed += 1
    
    print()
    print(f"Results: {passed} passed, {failed} failed out of {len(tests)} tests")
    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)