
"""TDD tests for music_pipeline.contracts - validate_brief, validate_decision, create_run, transition.

Run: python -m pytest tests/test_contracts.py -v  (or: python -m unittest discover)
"""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
import tempfile

import pytest

from music_pipeline.contracts import (
    validate_brief,
    validate_decision,
    create_run,
    RunState,
    TransitionError,
    _atomic_persist_run,
)


# validate_brief tests
@pytest.mark.contracts
class TestValidateBrief:
    def test_valid_brief_all_fields(self):
        brief = {
            "genre_or_tradition": "folk",
            "subject_emotional_journey": "longing and return",
            "duration": 180,
            "instrumental_vs_sung": "instrumental",
            "use": "research",
        }
        result = validate_brief(brief)
        assert result["genre_or_tradition"] == "folk"
        assert result["subject_emotional_journey"] == "longing and return"
        assert result["duration"] == 180.0
        assert result["instrumental_vs_sung"] == "instrumental"
        assert result["lyrics_language"] is None
        assert result["use"] == "research"

    def test_brief_with_sung_requires_lyrics_language(self):
        brief = {
            "genre_or_tradition": "pop",
            "subject_emotional_journey": "heartbreak",
            "duration": 210,
            "instrumental_vs_sung": "sung",
            "lyrics_language": "en",
            "use": "commercial",
        }
        result = validate_brief(brief)
        assert result["lyrics_language"] == "en"

    def test_brief_rejects_missing_genre_no_default(self):
        brief = {
            "subject_emotional_journey": "longing",
            "duration": 180,
            "instrumental_vs_sung": "instrumental",
            "use": "research",
        }
        try:
            validate_brief(brief)
            assert False, "Should have raised ValueError"
        except ValueError as e:
            assert "genre_or_tradition" in str(e)

    def test_brief_rejects_empty_genre(self):
        brief = {
            "genre_or_tradition": "",
            "subject_emotional_journey": "longing",
            "duration": 180,
            "instrumental_vs_sung": "instrumental",
            "use": "research",
        }
        try:
            validate_brief(brief)
            assert False, "Should have raised ValueError"
        except ValueError as e:
            assert "genre_or_tradition" in str(e)

    def test_brief_rejects_nan_duration(self):
        import math
        brief = {
            "genre_or_tradition": "folk",
            "subject_emotional_journey": "longing",
            "duration": math.nan,
            "instrumental_vs_sung": "instrumental",
            "use": "research",
        }
        try:
            validate_brief(brief)
            assert False, "Should have raised ValueError"
        except ValueError as e:
            assert "NaN or infinity" in str(e)

    def test_brief_rejects_inf_duration(self):
        brief = {
            "genre_or_tradition": "folk",
            "subject_emotional_journey": "longing",
            "duration": float("inf"),
            "instrumental_vs_sung": "instrumental",
            "use": "research",
        }
        try:
            validate_brief(brief)
            assert False, "Should have raised ValueError"
        except ValueError as e:
            assert "NaN or infinity" in str(e)

    def test_brief_rejects_bool_masquerading_as_duration(self):
        brief = {
            "genre_or_tradition": "folk",
            "subject_emotional_journey": "longing",
            "duration": True,
            "instrumental_vs_sung": "instrumental",
            "use": "research",
        }
        try:
            validate_brief(brief)
            assert False, "Should have raised ValueError"
        except ValueError as e:
            assert "must not be a boolean" in str(e)

    def test_brief_rejects_negative_duration(self):
        brief = {
            "genre_or_tradition": "folk",
            "subject_emotional_journey": "longing",
            "duration": -5,
            "instrumental_vs_sung": "instrumental",
            "use": "research",
        }
        try:
            validate_brief(brief)
            assert False, "Should have raised ValueError"
        except ValueError as e:
            assert "positive number" in str(e)

    def test_brief_requires_lyrics_language_when_sung(self):
        brief = {
            "genre_or_tradition": "pop",
            "subject_emotional_journey": "joy",
            "duration": 180,
            "instrumental_vs_sung": "sung",
            "use": "commercial",
        }
        try:
            validate_brief(brief)
            assert False, "Should have raised ValueError"
        except ValueError as e:
            assert "lyrics_language is required" in str(e)

    def test_brief_requires_lyrics_language_non_empty(self):
        brief = {
            "genre_or_tradition": "pop",
            "subject_emotional_journey": "joy",
            "duration": 180,
            "instrumental_vs_sung": "sung",
            "lyrics_language": "",
            "use": "commercial",
        }
        try:
            validate_brief(brief)
            assert False, "Should have raised ValueError"
        except ValueError as e:
            assert "lyrics_language is required" in str(e)

    def test_brief_controlled_vocab_instrumental_vs_sung(self):
        brief = {
            "genre_or_tradition": "folk",
            "subject_emotional_journey": "longing",
            "duration": 180,
            "instrumental_vs_sung": "mixed",
            "lyrics_language": "English",
            "use": "research",
        }
        result = validate_brief(brief)
        assert result["instrumental_vs_sung"] == "mixed"

    def test_brief_rejects_bad_instrumental_vs_sung(self):
        brief = {
            "genre_or_tradition": "folk",
            "subject_emotional_journey": "longing",
            "duration": 180,
            "instrumental_vs_sung": "operatic",
            "use": "research",
        }
        try:
            validate_brief(brief)
            assert False, "Should have raised ValueError"
        except ValueError:
            pass

    def test_brief_controlled_vocab_use(self):
        brief = {
            "genre_or_tradition": "folk",
            "subject_emotional_journey": "longing",
            "duration": 180,
            "instrumental_vs_sung": "instrumental",
            "use": "publication",
        }
        result = validate_brief(brief)
        assert result["use"] == "publication"

    def test_brief_rejects_bad_use(self):
        brief = {
            "genre_or_tradition": "folk",
            "subject_emotional_journey": "longing",
            "duration": 180,
            "instrumental_vs_sung": "instrumental",
            "use": "monetized",
        }
        try:
            validate_brief(brief)
            assert False, "Should have raised ValueError"
        except ValueError:
            pass

    def test_brief_preserves_user_locked_fields(self):
        brief = {
            "genre_or_tradition": "folk",
            "subject_emotional_journey": "longing",
            "duration": 180,
            "instrumental_vs_sung": "instrumental",
            "use": "research",
            "_user_locked_custom_key": "custom_value",
        }
        result = validate_brief(brief)
        assert result["_user_locked_custom_key"] == "custom_value"

    def test_brief_duration_positive_float(self):
        brief = {
            "genre_or_tradition": "folk",
            "subject_emotional_journey": "longing",
            "duration": 210.5,
            "instrumental_vs_sung": "instrumental",
            "use": "research",
        }
        result = validate_brief(brief)
        assert result["duration"] == 210.5

    def test_brief_duration_integer(self):
        brief = {
            "genre_or_tradition": "folk",
            "subject_emotional_journey": "longing",
            "duration": 180,
            "instrumental_vs_sung": "instrumental",
            "use": "research",
        }
        result = validate_brief(brief)
        assert result["duration"] == 180.0
