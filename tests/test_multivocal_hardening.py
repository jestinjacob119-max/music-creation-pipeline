"""Hardening tests from the Antigravity review — each maps to a reported issue."""
import pytest

from music_pipeline import vocal_arrangement as va
from music_pipeline.contracts import validate_brief

L = "[Verse 1]\nla la la\n[Chorus]\nna na na\n"


def arr(v1="male", ch="female", **extra):
    return {"sections": [{"section": "Verse 1", "role": v1},
                         {"section": "Chorus", "role": ch, **extra}]}


def plan(lyrics=L, a=None, lang="en", vt="male"):
    return va.plan_vocal_arrangement(lyrics, a if a is not None else arr(),
                                     vocal_type=vt, lyrics_language=lang, base_caption="c")


# --- #2 strip_delivery_markup over-strips ---
def test_strip_preserves_authored_parens_and_spacing():
    lyrics = "[Verse 1]\nsing (ooh) now   \n[Chorus]\nla\n"
    out = va.plan_vocal_arrangement(lyrics, {"sections": [
        {"section": "Verse 1", "role": "male"}, {"section": "Chorus", "role": "group"}]},
        vocal_type="male", lyrics_language="en", base_caption="c")
    assert va.strip_delivery_markup(out["emitted_lyrics"]) == lyrics


def test_strip_preserves_authored_tag_suffix():
    lyrics = "[Verse 1 - Acoustic]\nla\n[Chorus]\nna\n"
    out = va.plan_vocal_arrangement(lyrics, arr(), vocal_type="male", lyrics_language="en", base_caption="c")
    assert va.strip_delivery_markup(out["emitted_lyrics"]) == lyrics


def test_strip_keeps_non_lyric_tag_suffix():
    lyrics = "[Break - choir]\nla\n[Verse 1]\nna\n"
    out = va.plan_vocal_arrangement(lyrics, {"sections": [
        {"section": "Verse 1", "role": "male"}]}, vocal_type="male", lyrics_language="en", base_caption="c")
    assert va.strip_delivery_markup(out["emitted_lyrics"]) == lyrics


# --- #3 untagged text bypasses tagging ---
def test_untagged_text_outside_sections_rejected():
    with pytest.raises(ValueError):
        plan(lyrics="intro words not tagged\n[Verse 1]\nla\n[Chorus]\nna\n")


# --- #4 Hindi gate ---
def test_hindi_gate_applies_with_non_canonical_language_string():
    a = {"sections": [{"section": "Verse 1", "role": "female", "gender_fit": "male"},
                      {"section": "Chorus", "role": "group"}]}
    with pytest.raises(ValueError):
        va.plan_vocal_arrangement(L, a, vocal_type="female", lyrics_language="Hindi", base_caption="c")


def test_hindi_duet_singular_gender_fit_warns():
    a = {"sections": [{"section": "Verse 1", "role": "duet", "gender_fit": "male"},
                      {"section": "Chorus", "role": "group"}]}
    out = va.plan_vocal_arrangement(L, a, vocal_type="duet", lyrics_language="hi", base_caption="c")
    assert any("gender" in w.lower() for w in out["warnings"])


def test_brief_rejects_hindi_gender_contradiction_at_contract():
    b = {"schema_version": 2, "genre_or_tradition": "pop", "subject": "s", "emotion": "e",
         "vocal_type": "female", "duration": 60, "duration_range": [30, 120],
         "instrumental_vs_sung": "sung", "lyrics_language": "hi", "use": "research",
         "subject_emotional_journey": "s; intended emotion: e",
         "vocal_arrangement": {"sections": [
             {"section": "Verse 1", "role": "female", "gender_fit": "male"},
             {"section": "Chorus", "role": "group"}]}}
    with pytest.raises(ValueError):
        validate_brief(b)


# --- #6 input hardening ---
def test_unknown_section_key_rejected():
    with pytest.raises(ValueError):
        va.validate_arrangement({"sections": [{"section": "Verse 1", "role": "male", "gender": "male"}]},
                                vocal_type="male", lyrics_language="en")


def test_arrangement_entry_not_in_lyrics_rejected():
    with pytest.raises(ValueError):
        va.plan_vocal_arrangement(L, {"sections": [
            {"section": "Verse 1", "role": "male"}, {"section": "Chorus", "role": "male"},
            {"section": "Bridge", "role": "group"}]}, vocal_type="male", lyrics_language="en", base_caption="c")


def test_backing_with_parentheses_or_control_chars_rejected():
    for bad in (["(ooh)"], ["a\nb"], ["x" * 0 + "with(paren)"]):
        with pytest.raises(ValueError):
            va.validate_arrangement({"sections": [{"section": "Chorus", "role": "group", "backing": bad}]},
                                    vocal_type="male", lyrics_language="en")


def test_backing_list_capped():
    with pytest.raises(ValueError):
        va.validate_arrangement({"sections": [{"section": "Chorus", "role": "group", "backing": ["a", "b"]}]},
                                vocal_type="male", lyrics_language="en")


def test_falsy_non_list_mods_rejected():
    with pytest.raises(ValueError):
        va.validate_arrangement({"sections": [{"section": "Chorus", "role": "group", "mods": ""}]},
                                vocal_type="male", lyrics_language="en")


def test_section_name_control_chars_rejected():
    with pytest.raises(ValueError):
        va.validate_arrangement({"sections": [{"section": "Ver\nse", "role": "male"}]},
                                vocal_type="male", lyrics_language="en")


def test_non_list_backing_rejected():
    with pytest.raises(ValueError):
        va.validate_arrangement({"sections": [{"section": "Chorus", "role": "group", "backing": "together"}]},
                                vocal_type="male", lyrics_language="en")
