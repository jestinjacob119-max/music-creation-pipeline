"""RED tests for the multi-vocal arrangement feature.

Contract under test (music_pipeline.vocal_arrangement):
  ROLES, VOICE_TAGS, VOICE_MODS, MAX_MODS, MAX_BACKING_WORDS
  validate_arrangement(arrangement, *, vocal_type, lyrics_language) -> normalized dict
  plan_vocal_arrangement(lyrics, arrangement, *, vocal_type, lyrics_language, base_caption) -> dict
  strip_delivery_markup(emitted_lyrics) -> authored lyrics without added tags/parens
These tests must FAIL first (module does not exist), then pass once implemented.
"""
import pytest

from music_pipeline import vocal_arrangement as va


LYRICS = (
    "[Verse 1]\n"
    "walking down the road tonight\n"
    "carrying a quiet light\n"
    "\n"
    "[Chorus]\n"
    "we rise together\n"
    "into the morning\n"
)


def _plan(lyrics=LYRICS, **arr):
    arrangement = {"sections": [
        {"section": "Verse 1", "role": "male"},
        {"section": "Chorus", "role": "duet", "mods": ["call and response"], "backing": ["together"]},
    ]}
    arrangement.update(arr)
    return va.plan_vocal_arrangement(lyrics, arrangement, vocal_type="male",
                                     lyrics_language="en", base_caption="Original pop song")


def test_roles_and_constants_exist():
    assert set(va.ROLES) == {"male", "female", "duet", "group"}
    assert va.VOICE_TAGS["male"] == "Male"
    assert va.VOICE_TAGS["female"] == "Female"
    assert va.MAX_MODS == 2
    assert va.MAX_BACKING_WORDS == 4
    assert "call and response" in va.VOICE_MODS


def test_emits_voice_tag_on_every_lyrical_section():
    out = _plan()
    assert "[Verse 1 - Male]" in out["emitted_lyrics"]
    assert "[Chorus - Duet - call and response]" in out["emitted_lyrics"]


def test_backing_parenthetical_emitted_on_a_line():
    out = _plan()
    assert "(together)" in out["emitted_lyrics"]
    # at most one parenthetical per line
    for line in out["emitted_lyrics"].splitlines():
        assert line.count("(") <= 1


def test_no_invention_invariant_holds():
    out = _plan()
    assert va.strip_delivery_markup(out["emitted_lyrics"]) == LYRICS


def test_caption_describes_cast_and_budget():
    out = _plan()
    low = out["emitted_caption"].lower()
    assert "male" in low and ("female" in low or "duet" in low)
    assert out["caption_token_count"] < 256


def test_missing_section_coverage_is_rejected():
    arrangement = {"sections": [{"section": "Verse 1", "role": "male"}]}  # Chorus uncovered
    with pytest.raises(ValueError):
        va.plan_vocal_arrangement(LYRICS, arrangement, vocal_type="male",
                                  lyrics_language="en", base_caption="x")


def test_unknown_role_rejected():
    with pytest.raises(ValueError):
        va.validate_arrangement({"sections": [{"section": "Verse 1", "role": "alien"}]},
                                vocal_type="male", lyrics_language="en")


def test_too_many_mods_rejected():
    with pytest.raises(ValueError):
        va.validate_arrangement({"sections": [
            {"section": "Chorus", "role": "group", "mods": ["harmonies", "choir", "ad-lib"]}]},
            vocal_type="male", lyrics_language="en")


def test_backing_word_cap_enforced():
    with pytest.raises(ValueError):
        va.validate_arrangement({"sections": [
            {"section": "Chorus", "role": "duet", "backing": ["one two three four five"]}]},
            vocal_type="male", lyrics_language="en")


def test_vocal_type_must_match_a_section_role():
    with pytest.raises(ValueError):
        va.validate_arrangement({"sections": [
            {"section": "Verse 1", "role": "female"},
            {"section": "Chorus", "role": "group"}]},
            vocal_type="male", lyrics_language="en")


def test_limitation_always_present():
    out = _plan()
    assert any("UNVERIFIED" in lim and "listening" in lim for lim in out["limitations"])


# ---- Hindi gender gate -------------------------------------------------
HI = "[Verse 1]\nmain ghar jaata hoon\n[Chorus]\nsaath gaate hain\n"


def test_hindi_mismatch_hard_fails():
    arrangement = {"sections": [
        {"section": "Verse 1", "role": "female", "gender_fit": "male"},
        {"section": "Chorus", "role": "group"},
    ]}
    with pytest.raises(ValueError):
        va.plan_vocal_arrangement(HI, arrangement, vocal_type="female",
                                  lyrics_language="hi", base_caption="x")


def test_hindi_mismatch_override_records_warning():
    arrangement = {"allow_gender_mismatch": True, "sections": [
        {"section": "Verse 1", "role": "female", "gender_fit": "male"},
        {"section": "Chorus", "role": "group"},
    ]}
    out = va.plan_vocal_arrangement(HI, arrangement, vocal_type="female",
                                    lyrics_language="hi", base_caption="x")
    assert out["gender_report"]["gender_mismatch_override"] is True


def test_hindi_undeclared_gender_is_unverified_not_silent():
    arrangement = {"sections": [
        {"section": "Verse 1", "role": "female"},
        {"section": "Chorus", "role": "group"},
    ]}
    out = va.plan_vocal_arrangement(HI, arrangement, vocal_type="female",
                                    lyrics_language="hi", base_caption="x")
    assert any("gender" in w.lower() for w in out["warnings"])
