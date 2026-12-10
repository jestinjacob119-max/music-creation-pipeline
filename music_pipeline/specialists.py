"""Pure specialist validators — no HTTP, no filesystem, no examples, no adapters.

Exactly what the parent contract acceptance spec requires:
- validate_specialist(stage, value, *, genre, allowed_source_ids=None)
- Returns deep copy of value with no added stage/genre keys, no stripped fields
- Validates types before set membership
- Exact per-stage fields, exact common field constraints
- Only folk/orchestral/jazz/electronic genres qualified
"""

from __future__ import annotations

import copy
from typing import Any

from .engines.instrumental import CHORDS

# Qualified compiler styles (from parent acceptance)
QUALIFIED_GENRES = {"folk", "orchestral", "jazz", "electronic"}

# Per-stage enum choices (exact strings, no variants)
VOICING_CHOICES = {"close", "open"}
SECTION_TEXTURE_CHOICES = {"thin", "balanced", "full"}
TIMING_CHOICES = {"quantized", "phrase_breathe"}
RECOMMENDATION_CHOICES = {"audition", "revision_suggested"}
FOCUS_CHOICES = {"phrase_coherence", "section_contrast", "ending", "mix_balance"}
HANDOFF_CHOICES = {"none", "flute_contrast", "viola_return"}


def _validate_reason(reason: Any) -> None:
    """reason must be a nonblank single line of 1..240 characters, no ASCII controls/DEL."""
    if type(reason) is not str:
        raise ValueError("reason must be a string")
    if not reason or reason.strip() == "":
        raise ValueError("reason must be nonblank")
    if len(reason) > 240:
        raise ValueError("reason must be at most 240 characters")
    # Printable backslashes are ordinary text, not decoded escapes.
    for ch in reason:
        code = ord(ch)
        if code == 0x7f or code < 0x20:
            raise ValueError("reason must not contain ASCII controls or DEL")


def _validate_source_ids(source_ids: Any, allowed_source_ids: Any = None) -> None:
    """source_ids must be a list of at most 8 unique nonblank strings 1..100 chars, no controls/DEL.

    If allowed_source_ids is supplied, every ID must belong to it."""
    if type(source_ids) is not list:
        raise ValueError("source_ids must be a list")
    if len(source_ids) > 8:
        raise ValueError("source_ids must have at most 8 items")
    seen: set[str] = set()
    for idx, sid in enumerate(source_ids):
        if type(sid) is not str:
            raise ValueError(f"source_ids[{idx}] must be a string")
        if not sid or sid.strip() == "":
            raise ValueError(f"source_ids[{idx}] must be nonblank")
        if len(sid) > 100:
            raise ValueError(f"source_ids[{idx}] must be at most 100 characters")
        if sid in seen:
            raise ValueError(f"source_ids[{idx}] must be unique (duplicate found)")
        seen.add(sid)
        # No ASCII controls or DEL.
        for ch in sid:
            code = ord(ch)
            if code == 0x7f or code < 0x20:
                raise ValueError(f"source_ids[{idx}] must not contain ASCII controls or DEL")
    # If allowed_source_ids supplied, every ID must be in it
    if allowed_source_ids is not None:
        if type(allowed_source_ids) is not list or any(
            type(sid) is not str or not sid.strip() or len(sid) > 100 or
            any(ord(ch) < 32 or ord(ch) == 127 for ch in sid)
            for sid in allowed_source_ids
        ):
            raise ValueError("allowed_source_ids must be a list of bounded nonblank identifiers")
        allowed = set(allowed_source_ids)
        if len(allowed) != len(allowed_source_ids):
            raise ValueError("allowed_source_ids must be unique")
        for sid in source_ids:
            if sid not in allowed:
                raise ValueError(f"source_id '{sid}' not in allowed list")


def _validate_harmony(value: dict[str, Any]) -> None:
    """Exact harmony fields: chords list 4..8 CHORDS IDs; change_every_bars exact int 1/2/4; voicing close/open."""
    chords = value.get("chords")
    if type(chords) is not list or len(chords) < 4 or len(chords) > 8:
        raise ValueError("harmony chords must be a list of 4..8 items")
    for i, c in enumerate(chords):
        if type(c) is not str:
            raise ValueError(f"harmony chords[{i}] must be a string")
        if c not in CHORDS:
            raise ValueError(f"harmony chords[{i}] '{c}' is not a supported CHORDS ID")
    change_every_bars = value.get("change_every_bars")
    if type(change_every_bars) is not int:
        raise ValueError("harmony change_every_bars must be an exact int (not bool/float)")
    if change_every_bars not in (1, 2, 4):
        raise ValueError("harmony change_every_bars must be 1, 2, or 4")
    voicing = value.get("voicing")
    if type(voicing) is not str:
        raise ValueError("harmony voicing must be a string")
    if voicing not in VOICING_CHOICES:
        raise ValueError(f"harmony voicing must be one of {VOICING_CHOICES}")


def _validate_arrangement(value: dict[str, Any], genre: str) -> None:
    """Exact arrangement fields: section_texture exactly 4 from {thin,balanced,full}; lead_handoff none/orchestral-only."""
    section_texture = value.get("section_texture")
    if type(section_texture) is not list or len(section_texture) != 4:
        raise ValueError("arrangement section_texture must be a list of exactly 4 items")
    for i, t in enumerate(section_texture):
        if type(t) is not str or t not in SECTION_TEXTURE_CHOICES:
            raise ValueError(f"arrangement section_texture[{i}] must be one of {SECTION_TEXTURE_CHOICES}")
    lead_handoff = value.get("lead_handoff")
    if type(lead_handoff) is not str:
        raise ValueError("arrangement lead_handoff must be a string")
    if lead_handoff not in HANDOFF_CHOICES:
        raise ValueError(f"arrangement lead_handoff must be one of {HANDOFF_CHOICES}")
    # Non-none handoff is orchestral-only
    if lead_handoff != "none" and genre != "orchestral":
        raise ValueError(f"arrangement lead_handoff '{lead_handoff}' is orchestral-only")


def _validate_performance(value: dict[str, Any]) -> None:
    """Exact performance fields: section_velocity exactly 4 ints -12..12; timing quantized/phrase_breathe; gate connected/detached."""
    section_velocity = value.get("section_velocity")
    if type(section_velocity) is not list or len(section_velocity) != 4:
        raise ValueError("performance section_velocity must be a list of exactly 4 items")
    for i, v in enumerate(section_velocity):
        if type(v) is not int:
            raise ValueError(f"performance section_velocity[{i}] must be an exact int (not bool/float/nan)")
        if v < -12 or v > 12:
            raise ValueError(f"performance section_velocity[{i}] must be in -12..12, got {v}")
    timing = value.get("timing")
    if type(timing) is not str:
        raise ValueError("performance timing must be a string")
    if timing not in TIMING_CHOICES:
        raise ValueError(f"performance timing must be one of {TIMING_CHOICES}")
    gate = value.get("gate")
    if type(gate) is not str:
        raise ValueError("performance gate must be a string")
    if gate not in {"connected", "detached"}:
        raise ValueError("performance gate must be one of {'connected', 'detached'}")


def _validate_review(value: dict[str, Any]) -> None:
    """Exact review fields: focus list 1..4 unique strings from phrase_coherence/section_contrast/ending/mix_balance; recommendation audition/revision_suggested."""
    focus = value.get("focus")
    if type(focus) is not list or len(focus) < 1 or len(focus) > 4:
        raise ValueError("review focus must be a list of 1..4 items")
    seen: set[str] = set()
    for i, f_item in enumerate(focus):
        if type(f_item) is not str:
            raise ValueError(f"review focus[{i}] must be a string")
        if f_item not in FOCUS_CHOICES:
            raise ValueError(f"review focus[{i}] '{f_item}' not in allowed focus choices")
        if f_item in seen:
            raise ValueError(f"review focus[{i}] must be unique (duplicate found)")
        seen.add(f_item)
    recommendation = value.get("recommendation")
    if type(recommendation) is not str:
        raise ValueError("review recommendation must be a string")
    if recommendation not in RECOMMENDATION_CHOICES:
        raise ValueError(f"review recommendation must be one of {RECOMMENDATION_CHOICES}")


def validate_specialist(
    stage: Any,
    value: Any,
    *,
    genre: Any,
    allowed_source_ids: Any = None,
) -> dict[str, Any]:
    """Validate a specialist contract and return a deep copy of value.

    Rules:
    - stage must be one of harmony/arrangement/performance/review
    - genre must be one of folk/orchestral/jazz/electronic
    - reason and source_ids are required common fields
    - Invalid types/unknown keys raise ValueError (not TypeError)
    - Returns deep copy of value with no added stage/genre keys, no stripped fields
    """
    # Validate stage
    if type(stage) is not str or stage not in {"harmony", "arrangement", "performance", "review"}:
        raise ValueError(f"Unknown specialist stage: {stage}")

    # Validate genre
    if type(genre) is not str or genre not in QUALIFIED_GENRES:
        raise ValueError(f"Genre must be one of {QUALIFIED_GENRES}, got {genre!r}")

    # Validate value is a dict (non-object refusal)
    if type(value) is not dict:
        raise ValueError("value must be a dict/object")
    if any(type(key) is not str for key in value):
        raise ValueError("value keys must be strings")

    # Validate required common fields exist
    if "reason" not in value:
        raise ValueError("reason is a required common field")
    if "source_ids" not in value:
        raise ValueError("source_ids is a required common field")

    # Validate reason and source_ids (common fields)
    _validate_reason(value["reason"])
    _validate_source_ids(value["source_ids"], allowed_source_ids)

    # Stage-specific validation — exactly these fields, no extra/unknown keys
    if stage == "harmony":
        # Check for unknown keys (only allowed: chords, change_every_bars, voicing, reason, source_ids)
        allowed_keys = {"chords", "change_every_bars", "voicing", "reason", "source_ids"}
        unknown_keys = set(value.keys()) - allowed_keys
        if unknown_keys:
            raise ValueError(f"harmony unexpected keys: {', '.join(sorted(unknown_keys))}")
        _validate_harmony(value)
    elif stage == "arrangement":
        allowed_keys = {"section_texture", "lead_handoff", "reason", "source_ids"}
        unknown_keys = set(value.keys()) - allowed_keys
        if unknown_keys:
            raise ValueError(f"arrangement unexpected keys: {', '.join(sorted(unknown_keys))}")
        _validate_arrangement(value, genre)
    elif stage == "performance":
        allowed_keys = {"section_velocity", "timing", "gate", "reason", "source_ids"}
        unknown_keys = set(value.keys()) - allowed_keys
        if unknown_keys:
            raise ValueError(f"performance unexpected keys: {', '.join(sorted(unknown_keys))}")
        _validate_performance(value)
    elif stage == "review":
        allowed_keys = {"focus", "recommendation", "reason", "source_ids"}
        unknown_keys = set(value.keys()) - allowed_keys
        if unknown_keys:
            raise ValueError(f"review unexpected keys: {', '.join(sorted(unknown_keys))}")
        _validate_review(value)

    # Return a deep copy equal to the exact validated input,
    # with no added stage/genre keys and no stripped fields
    result = copy.deepcopy(value)
    # Ensure result is not the same object as value (defensive copy)
    # The deep copy already guarantees result is not value
    return result
