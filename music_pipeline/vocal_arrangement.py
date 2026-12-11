"""Deterministic multi-vocal arrangement planner for ACE-Step 1.5 section tags.

Turns an optional per-section cast (male / female / duet / group) into
singer-attributed section tags plus a multi-voice caption. Deterministic and
unit-testable; it NEVER invents lyric words. Multi-voice distinctness is
tag-conditioned and remains UNVERIFIED until human listening — see LIMITATION.
"""
from __future__ import annotations

import re
from typing import Any, Mapping, Sequence

ROLES: tuple[str, ...] = ("male", "female", "duet", "group")
VOICE_TAGS: dict[str, str] = {"male": "Male", "female": "Female", "duet": "Duet", "group": "Both"}
VOICE_MODS: tuple[str, ...] = ("harmonies", "call and response", "ad-lib", "choir", "layered vocals")
MAX_MODS: int = 2
MAX_BACKING: int = 1
MAX_BACKING_WORDS: int = 4
CAPTION_TOKEN_BUDGET: int = 256
GENDER_FITS: tuple[str, ...] = ("male", "female", "neutral", "addressed_other")

LIMITATION: str = (
    "Multi-voice distinctness is tag-conditioned and UNVERIFIED until human listening; "
    "no musical, lyrical or rights acceptance is implied, and ASR is not an audition."
)

_TAG_RE = re.compile(r"^\[(.+)\]\s*$")
_TRAILING_PAREN_RE = re.compile(r"\s*\([^()]*\)\s*$")
_DELIVERY_TOKENS: frozenset[str] = frozenset(VOICE_TAGS.values()) | frozenset(VOICE_MODS)
_SECTION_KEYS: frozenset[str] = frozenset({"section", "role", "mods", "backing", "gender_fit"})
_NON_LYRIC: frozenset[str] = frozenset({
    "instrumental", "instrumental break", "guitar solo", "synth solo", "piano interlude",
    "drum break", "break", "breakdown", "drop", "silence",
})
_LANG_ALIASES: dict[str, str] = {"en": "en", "english": "en", "hi": "hi", "hindi": "hi",
                                 "ta": "ta", "tamil": "ta"}
_CHARACTER: dict[str, str] = {
    "male": "a clear male lead vocal",
    "female": "a clear female lead vocal",
    "duet": "the two voices in a unified duet",
    "group": "a full group chorus of both voices",
}


def _lang_code(value: Any) -> str:
    return _LANG_ALIASES.get(str(value).strip().casefold(), "") if value is not None else ""


def _has_control(value: str) -> bool:
    return any(ord(c) < 32 or ord(c) == 127 for c in value)


def _base_tag(inner: str) -> str:
    return inner.split(" - ", 1)[0].strip()


def _is_non_lyric(inner: str) -> bool:
    return _base_tag(inner).casefold() in _NON_LYRIC


def parse_lyric_sections(lyrics: str) -> list[dict[str, Any]]:
    """Split lyrics into ordered blocks: {'inner','base','lines'}. inner=None means raw text."""
    blocks: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for line in lyrics.split("\n"):
        stripped = line.strip()
        match = _TAG_RE.match(stripped) if stripped.startswith("[") else None
        if match and "[" not in match.group(1) and "]" not in match.group(1):
            current = {"inner": match.group(1).strip(), "base": _base_tag(match.group(1)), "lines": []}
            blocks.append(current)
        elif current is not None:
            current["lines"].append(line)
        else:
            blocks.append({"inner": None, "base": None, "lines": [line]})
    return blocks


def validate_arrangement(arrangement: Mapping[str, Any], *, vocal_type: str,
                         lyrics_language: str) -> dict[str, Any]:
    """Validate and normalise an arrangement; raise ValueError on any violation."""
    if not isinstance(arrangement, Mapping):
        raise ValueError("vocal_arrangement must be a mapping")
    if any(key not in {"sections", "allow_gender_mismatch"} for key in arrangement):
        raise ValueError("Unknown vocal_arrangement field")
    sections = arrangement.get("sections")
    if not isinstance(sections, Sequence) or isinstance(sections, (str, bytes)) or not sections:
        raise ValueError("vocal_arrangement.sections must be a non-empty list")
    normalised: list[dict[str, Any]] = []
    seen: set[str] = set()
    for entry in sections:
        if not isinstance(entry, Mapping):
            raise ValueError("Each arrangement section must be a mapping")
        unknown = set(entry) - _SECTION_KEYS
        if unknown:
            raise ValueError("Unknown arrangement section field(s): " + ", ".join(sorted(unknown)))
        name = entry.get("section")
        if (not isinstance(name, str) or not name.strip() or _has_control(name)
                or "[" in name or "]" in name or " - " in name):
            raise ValueError("Each arrangement section name must be plain text "
                             "(no brackets, control characters or ' - ')")
        key = name.strip().casefold()
        if key in seen:
            raise ValueError("Duplicate arrangement section: " + name)
        seen.add(key)
        role = entry.get("role")
        if role not in ROLES:
            raise ValueError("role must be one of " + ", ".join(ROLES))
        mods = entry.get("mods", [])
        if not isinstance(mods, Sequence) or isinstance(mods, (str, bytes)):
            raise ValueError("mods must be a list of strings")
        canonical: list[str] = []
        for mod in mods:
            if mod not in VOICE_MODS:
                raise ValueError("Unsupported vocal mod: " + str(mod))
            if mod not in canonical:
                canonical.append(mod)
        if len(mods) > MAX_MODS or len(canonical) > MAX_MODS:
            raise ValueError(f"At most {MAX_MODS} vocal mods per section")
        canonical.sort(key=VOICE_MODS.index)
        backing = entry.get("backing", [])
        if not isinstance(backing, Sequence) or isinstance(backing, (str, bytes)):
            raise ValueError("backing must be a list of strings")
        if len(backing) > MAX_BACKING:
            raise ValueError(f"At most {MAX_BACKING} backing phrase per section")
        clean_backing: list[str] = []
        for phrase in backing:
            if (not isinstance(phrase, str) or not phrase.strip() or _has_control(phrase)
                    or "(" in phrase or ")" in phrase):
                raise ValueError("backing phrases must be plain text without parentheses "
                                 "or control characters")
            if len(phrase.split()) > MAX_BACKING_WORDS:
                raise ValueError(f"backing phrase exceeds {MAX_BACKING_WORDS} words")
            clean_backing.append(phrase.strip())
        gender_fit = entry.get("gender_fit")
        if gender_fit is not None and gender_fit not in GENDER_FITS:
            raise ValueError("gender_fit must be one of " + ", ".join(GENDER_FITS))
        normalised.append({"section": name.strip(), "role": role, "mods": canonical,
                           "backing": clean_backing, "gender_fit": gender_fit})
    if vocal_type not in {item["role"] for item in normalised}:
        raise ValueError("vocal_type must name the primary/lead arrangement section role")
    allow = arrangement.get("allow_gender_mismatch", False)
    if not isinstance(allow, bool):
        raise ValueError("allow_gender_mismatch must be a boolean")
    if _lang_code(lyrics_language) == "hi" and not allow:
        for item in normalised:
            if (item["role"] in ("male", "female") and item["gender_fit"] in ("male", "female")
                    and item["gender_fit"] != item["role"]):
                raise ValueError("Hindi gender mismatch in section '" + item["section"]
                                 + "': voice " + item["role"] + " vs gender_fit " + item["gender_fit"])
    return {"sections": normalised, "allow_gender_mismatch": allow,
            "by_key": {item["section"].casefold(): item for item in normalised}}


def _last_nonempty(lines: Sequence[str]) -> int | None:
    for index in range(len(lines) - 1, -1, -1):
        if lines[index].strip():
            return index
    return None


def _build_caption(base_caption: Any, normalised: Mapping[str, Any]) -> str:
    if base_caption is None:
        base = ""
    elif isinstance(base_caption, str):
        base = base_caption.strip().rstrip(".")
    else:
        raise ValueError("base_caption must be a string or None")
    present = [_CHARACTER[role] for role in ROLES
               if any(item["role"] == role for item in normalised["sections"])]
    prefix = base + ". " if base else ""
    return (prefix + "Multi-vocal arrangement: " + "; ".join(present)
            + ". Distinct, well-separated voices; call-and-response where indicated. No reference voice.")


def plan_vocal_arrangement(lyrics: str, arrangement: Mapping[str, Any], *, vocal_type: str,
                           lyrics_language: str, base_caption: Any) -> dict[str, Any]:
    """Render an arrangement into singer-attributed lyrics + a multi-voice caption."""
    if not isinstance(lyrics, str) or not lyrics.strip():
        raise ValueError("lyrics must be non-empty text")
    normalised = validate_arrangement(arrangement, vocal_type=vocal_type,
                                      lyrics_language=lyrics_language)
    by_key: dict[str, Any] = normalised["by_key"]
    lang = _lang_code(lyrics_language)
    blocks = parse_lyric_sections(lyrics)
    lyrical_keys: set[str] = set()
    for block in blocks:
        if block["inner"] is None:
            if any(line.strip() for line in block["lines"]):
                raise ValueError("Multi-vocal arrangement requires every lyric inside a [Section] tag")
            continue
        if _is_non_lyric(block["inner"]):
            continue
        lyrical_keys.add(block["base"].casefold())
        if block["base"].casefold() not in by_key:
            raise ValueError("Arrangement must cover every lyrical section: " + block["base"])
    for key, entry in by_key.items():
        if key not in lyrical_keys:
            raise ValueError("Arrangement section not present in lyrics: " + entry["section"])
    warnings: list[str] = []
    unverified: list[str] = []
    gender_override = False
    out_lines: list[str] = []
    for block in blocks:
        if block["inner"] is None:
            out_lines.extend(block["lines"])
            continue
        entry = None if _is_non_lyric(block["inner"]) else by_key.get(block["base"].casefold())
        if entry is None:
            out_lines.append("[" + block["inner"] + "]")
            out_lines.extend(block["lines"])
            continue
        if lang == "hi":
            gender_fit = entry["gender_fit"]
            if entry["role"] in ("male", "female"):
                if gender_fit in ("male", "female") and gender_fit != entry["role"]:
                    gender_override = True
                    message = "Hindi gender_mismatch_override in '" + block["base"] + "'"
                    if message not in warnings:
                        warnings.append(message)
                elif gender_fit is None:
                    if block["base"] not in unverified:
                        unverified.append(block["base"])
                    message = "Hindi gender_agreement UNVERIFIED in '" + block["base"] + "'"
                    if message not in warnings:
                        warnings.append(message)
            elif gender_fit in ("male", "female"):
                message = ("Hindi duet/group section '" + block["base"]
                           + "' declares a singular gender_fit (" + gender_fit + ")")
                if message not in warnings:
                    warnings.append(message)
        tag = "[" + block["inner"] + " - " + VOICE_TAGS[entry["role"]] \
            + "".join(" - " + mod for mod in entry["mods"]) + "]"
        body = list(block["lines"])
        backing = entry["backing"]
        if backing:
            index = _last_nonempty(body)
            if index is not None and "(" not in body[index]:
                body[index] = body[index].rstrip() + " (" + backing[0] + ")"
        out_lines.append(tag)
        out_lines.extend(body)
    emitted_lyrics = "\n".join(out_lines)
    caption = _build_caption(base_caption, normalised)
    token_count = len(caption.split())
    if token_count >= CAPTION_TOKEN_BUDGET:
        raise ValueError("Multi-voice caption exceeds the token budget")
    return {"emitted_lyrics": emitted_lyrics, "emitted_caption": caption,
            "caption_token_count": token_count, "warnings": warnings,
            "limitations": [LIMITATION],
            "gender_report": {"gender_mismatch_override": gender_override,
                              "unverified_sections": unverified}}


def strip_delivery_markup(text: str) -> str:
    """Reverse plan_vocal_arrangement's additions (voice/mod tag suffixes and trailing backing parens).

    Only a *trailing* parenthetical (where backing is appended) is removed, and delivery tokens
    are stripped from lyrical tags only — authored parentheses, spacing and non-lyric tag
    suffixes are preserved.
    """
    out: list[str] = []
    for line in text.split("\n"):
        stripped = line.strip()
        match = _TAG_RE.match(stripped) if stripped.startswith("[") else None
        if match and not _is_non_lyric(match.group(1)) and "[" not in match.group(1) and "]" not in match.group(1):
            parts = [part.strip() for part in match.group(1).split(" - ")]
            kept = [parts[0]] + [part for part in parts[1:] if part not in _DELIVERY_TOKENS]
            out.append("[" + " - ".join(kept) + "]")
        elif match:
            out.append(line)
        else:
            out.append(_TRAILING_PAREN_RE.sub("", line))
    return "\n".join(out)
