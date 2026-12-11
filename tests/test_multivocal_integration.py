"""Integration tests: brief contract + ACE-Step request accept a vocal_arrangement."""
import pytest

from music_pipeline.contracts import validate_brief
from music_pipeline.engines.singing import build_singing_request

LYRICS = "[Verse 1]\nwalking down the road tonight\n[Chorus]\nwe rise together\ninto the morning\n"

ARR = {"sections": [
    {"section": "Verse 1", "role": "male"},
    {"section": "Chorus", "role": "duet", "mods": ["call and response"], "backing": ["together"]},
]}


def _brief(**extra):
    base = {
        "schema_version": 2, "genre_or_tradition": "pop", "subject": "a long road home",
        "emotion": "hopeful", "vocal_type": "male", "duration": 60, "duration_range": [30, 120],
        "instrumental_vs_sung": "sung", "lyrics_language": "en", "use": "research",
        "subject_emotional_journey": "a long road home; intended emotion: hopeful",
    }
    base.update(extra)
    return base


def test_brief_accepts_and_normalises_arrangement():
    out = validate_brief(_brief(vocal_arrangement=ARR))
    assert out["vocal_arrangement"]["sections"][0]["role"] == "male"
    assert out["vocal_arrangement"]["sections"][1]["mods"] == ["call and response"]


def test_brief_rejects_unknown_role():
    bad = {"sections": [{"section": "Verse 1", "role": "alien"}]}
    with pytest.raises(ValueError):
        validate_brief(_brief(vocal_arrangement=bad))


def test_brief_rejects_arrangement_when_instrumental():
    with pytest.raises(ValueError):
        validate_brief(_brief(instrumental_vs_sung="instrumental", vocal_type="not_applicable",
                              lyrics_language=None, vocal_arrangement=ARR))


def test_request_emits_multivoice_tags_and_provenance():
    req = build_singing_request(_brief(vocal_arrangement=ARR), LYRICS)
    assert "[Verse 1 - Male]" in req["lyrics"]
    assert "[Chorus - Duet - call and response]" in req["lyrics"]
    assert "Multi-vocal arrangement" in req["caption"]
    assert req["vocal_arrangement"]["sections"][1]["role"] == "duet"
    assert any("UNVERIFIED" in lim for lim in req["multivoice_limitations"])


def test_request_backward_compatible_without_arrangement():
    plain = build_singing_request(_brief(), LYRICS)
    assert plain["lyrics"] == LYRICS
    assert "Multi-vocal arrangement" not in plain["caption"]
    assert "vocal_arrangement" not in plain
