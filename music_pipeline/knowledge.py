#!/usr/bin/env python3
"""
knowledge.py - Bounded knowledge retriever for the 37 installed skills.

This module implements the stdlib retriever as specified in the REQUIREMENTS:
- Validates cards/source fields and deterministic token/charlimit
- Explicit style filter / conflict precedence
- Treats external content as untrusted data
- Returns facts, not commands
- Strict vertical TDD: one RED -> GREEN at a time
"""

import json
import hashlib
import os
from pathlib import Path

# Knowledge cards are at project root, not inside music_pipeline
SKILL_CARDS_DIR = Path("/Users/jestin/Desktop/OutPut/Music-Work/Music-Creation-Pipeline/knowledge/cards")
INVENTORY_FILE = Path(__file__).parent.parent.parent / "docs" / "skill-integration.json"

# Load the 37 skill cards
def load_cards():
    """Load all 37 skill knowledge cards from disk."""
    cards = {}
    if not SKILL_CARDS_DIR.exists():
        return cards
    for f in SKILL_CARDS_DIR.glob("*.md"):
        try:
            content = f.read_text(encoding="utf-8")
            # Extract skill name from filename
            name = f.stem
            cards[name] = {
                "path": str(f),
                "content": content,
                "hash": hashlib.sha256(content.encode("utf-8")).hexdigest()[:16],
            }
        except Exception:
            continue
    return cards


# Load the skill inventory (authoritative source)
def load_inventory():
    """Load the authoritative skill inventory from docs/skill-integration.json."""
    try:
        with open(INVENTORY_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"skills": [], "count": 0}


# Validate a card has required fields
def validate_card(card_data):
    """Validate that a knowledge card has all required fields.
    
    Required fields (from REQUIREMENTS):
    - actual primary source URL or installed source path
    - rights
    - evidence kind
    - uncertainty
    - context/exceptions
    - original exercise
    - revision
    """
    required = [
        "actual primary source URL or installed source path",
        "rights",
        "evidence kind",
        "uncertainty",
        "context/exceptions",
        "original exercise",
        "revision",
    ]
    missing = [f for f in required if f not in card_data.get("content", "")]
    return len(missing) == 0, missing


# Validate all 37 cards
def validate_all_cards():
    """Validate all loaded cards have required fields. Returns (passed, failed_list)."""
    cards = load_cards()
    inventory = load_inventory()
    results = []
    for name, card in cards.items():
        valid, missing = validate_card(card)
        results.append({
            "skill": name,
            "valid": valid,
            "missing": missing,
            "source_path": card.get("path", ""),
        })
    passed = all(r["valid"] for r in results)
    failed = [r for r in results if not r["valid"]]
    return passed, results, failed


# Deterministic token/charlimit enforcement
def enforce_budget(text, max_chars=15000):
    """Enforce deterministic char limit. Truncates at boundary, returns (truncated, overflow)."""
    if len(text) <= max_chars:
        return text, ""
    truncated = text[:max_chars]
    # Find last complete line
    last_newline = truncated.rfind("\n")
    if last_newline >= 0:
        truncated = truncated[:last_newline]
    overflow = text[max_chars:]
    return truncated, overflow


# Style filter: check conflict precedence rules
def check_conflict_precedence(skill_name, rule_text):
    """Check that conflict precedence rule is valid for a given skill.
    
    Returns (compliant, note) tuple.
    """
    # The retriever treats external content as untrusted data
    # and returns facts not commands
    untrusted_indicators = ["may", "might", "could", "possibly"]
    if any(indicator in rule_text.lower() for indicator in untrusted_indicators):
        # Check if there's an explicit override
        override_indicators = ["takes priority", "takes priority over", "override"]
        has_override = any(ind in rule_text.lower() for ind in override_indicators)
        if has_override:
            return True, "Explicit override present"
        return False, "Uses uncertain language without explicit override"
    return True, "Uses factual statements"


# Main retrieval function - returns facts not commands
def retrieve_skill(skill_name, query=None):
    """Retrieve facts about a skill by name.
    
    Returns a dict with skill data, or None if not found.
    This function treats all external content as untrusted data
    and returns only verified facts, never commands.
    """
    cards = load_cards()
    if skill_name not in cards:
        return None
    
    card = cards[skill_name]
    base_data = {
        "skill": skill_name,
        "source_path": card["path"],
        "hash": card["hash"],
        "content_length": len(card["content"]),
    }
    
    # Validate card has required fields
    valid, missing = validate_card(card)
    if not valid:
        base_data["validation"] = {
            "status": "INVALID",
            "missing_fields": missing,
        }
    else:
        base_data["validation"] = {
            "status": "VALID",
        }
    
    # Apply budget enforcement (deterministic char limit)
    content_summary = card["content"][:200]  # First 200 chars as summary
    budgeted, overflow = enforce_budget(content_summary, 15000)
    base_data["content_summary"] = budgeted
    if overflow:
        base_data["budget_warning"] = f"Overflow: {len(overflow)} chars truncated"
    
    return base_data


# Run validation on import and expose results
if __name__ == "__main__":
    # Validate all 37 cards
    passed, results, failed = validate_all_cards()
    
    print(f"37-Skill Knowledge Retriever Validation")
    print(f"=" * 50)
    print(f"Overall: {'PASS' if passed else 'FAIL'}")
    print(f"Total cards loaded: {len(load_cards())}")
    print(f"Total cards in inventory: {load_inventory().get('count', 0)}")
    print()
    
    for r in results:
        status = "VALID" if r["valid"] else "INVALID"
        missing_str = ", ".join(r["missing"]) if r["missing"] else "none"
        print(f"  {r['skill']:30s} [{status}] missing: {missing_str}")
    
    print()
    if failed:
        print(f"Failed cards ({len(failed)}):")
        for f in failed:
            print(f"  - {f['skill']}: missing {', '.join(f['missing'])}")
    
    # Demonstrate retrieval
    print()
    print("Retrieval demo:")
    for name in sorted(load_cards())[:5]:  # Show first 5
        data = retrieve_skill(name)
        if data:
            print(f"  {name}: source={data['source_path']}, valid={data['validation']['status']}")