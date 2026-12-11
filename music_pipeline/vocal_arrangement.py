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
MAX_BACKING_WORDS: int = 4
CAPTION_TOKEN_BUDGET: int = 256
GENDER_FITS: tuple[str, ...] = ("male", "female", "neutral", "addressed_other")

LIMITATION: str = (
    "Multi-voice distinctness is tag-conditioned and UNVERIFIED until human listening; "
    "no musical, lyrical or rights acceptance is implied, and ASR is not an audition."
)

_TAG_RE = re.compile(r"^\[(.+)\]\s*$")
_PAREN_RE = re.compile(r"\([^()]*\)")
_WS_RE = re.compile(r"[ \t]{2,}")
_DELIVERY_TOKENS: frozenset[str] = frozenset(VOICE_TAGS.values()) | frozenset(VOICE_MODS)
_NON_LYRIC: frozenset[str] = frozenset({
    "instrumental", "instrumental break", "guitar solo", "synth solo", "piano interlude",
    "drum break", "break", "breakdown", "drop", "silence",
})
_CHARACTER: dict[str, str] = {
    "male": "a clear male lead vocal",
    "female": "a clear female lead vocal",
    "duet": "the two voices in a unified duet",
    "group": "a full group chorus of both voices",
}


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
        if match:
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
        name = entry.get("section")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Each arrangement section needs a name")
        key = name.strip().casefold()
        if key in seen:
            raise ValueError("Duplicate arrangement section: " + name)
        seen.add(key)
        role = entry.get("role")
        if role not in ROLES:
            raise ValueError("role must be one of " + ", ".join(ROLES))
        mods = entry.get("mods") or []
        if not isinstance(mods, Sequence) or isinstance(mods, (str, bytes)):
            raise ValueError("mods must be a list")
        canonical: list[str] = []
        for mod in mods:
            if mod not in VOICE_MODS:
                raise ValueError("Unsupported vocal mod: " + str(mod))
            if mod not in canonical:
                canonical.append(mod)
        if len(mods) > MAX_MODS or len(canonical) > MAX_MODS:
            raise ValueError(f"At most {MAX_MODS} vocal mods per section")
        canonical.sort(key=VOICE_MODS.index)
        backing = entry.get("backing") or []
        if not isinstance(backing, Sequence) or isinstance(backing, (str, bytes)):
            raise ValueError("backing must be a list")
        for phrase in backing:
            if not isinstance(phrase, str) or not phrase.strip():
                raise ValueError("backing phrases must be non-empty text")
            if len(phrase.split()) > MAX_BACKING_WORDS:
                raise ValueError(f"backing phrase exceeds {MAX_BACKING_WORDS} words")
        gender_fit = entry.get("gender_fit")
        if gender_fit is not None and gender_fit not in GENDER_FITS:
            raise ValueError("gender_fit must be one of " + ", ".join(GENDER_FITS))
        normalised.append({"section": name.strip(), "key": key, "role": role,
                           "mods": canonical, "backing": [p.strip() for p in backing],
                           "gender_fit": gender_fit})
    if vocal_type not in {item["role"] for item in normalised}:
        raise ValueError("vocal_type must name the primary/lead arrangement section role")
    allow = arrangement.get("allow_gender_mismatch", False)
    if not isinstance(allow, bool):
        raise ValueError("allow_gender_mismatch must be a boolean")
    return {"sections": normalised, "allow_gender_mismatch": allow,
            "by_key": {item["key"]: item for item in normalised}}


def _last_nonempty(lines: Sequence[str]) -> int | None:
    for index in range(len(lines) - 1, -1, -1):
        if lines[index].strip():
            return index
    return None


def _build_caption(base_caption: str, normalised: Mapping[str, Any]) -> str:
    base = (base_caption or "").strip().rstrip(".")
    present = [_CHARACTER[role] for role in ROLES
               if any(item["role"] == role for item in normalised["sections"])]
    return (base + ". Multi-vocal arrangement: " + "; ".join(present)
            + ". Distinct, well-separated voices; call-and-response where indicated. No reference voice.")


def plan_vocal_arrangement(lyrics: str, arrangement: Mapping[str, Any], *, vocal_type: str,
                           lyrics_language: str, base_caption: str) -> dict[str, Any]:
    """Render an arrangement into singer-attributed lyrics + a multi-voice caption."""
    if not isinstance(lyrics, str) or not lyrics.strip():
        raise ValueError("lyrics must be non-empty text")
    normalised = validate_arrangement(arrangement, vocal_type=vocal_type,
                                      lyrics_language=lyrics_language)
    by_key: dict[str, Any] = normalised["by_key"]
    blocks = parse_lyric_sections(lyrics)
    for block in blocks:
        if block["inner"] is None or _is_non_lyric(block["inner"]):
            continue
        if block["base"].casefold() not in by_key:
            raise ValueError("Arrangement must cover every lyrical section: " + block["base"])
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
        if lyrics_language == "hi" and entry["role"] in ("male", "female"):
            gender_fit = entry["gender_fit"]
            if gender_fit in ("male", "female") and gender_fit != entry["role"]:
                if not normalised["allow_gender_mismatch"]:
                    raise ValueError("Hindi gender mismatch in section '" + block["base"]
                                     + "': voice " + entry["role"] + " vs gender_fit " + gender_fit)
                gender_override = True
                warnings.append("Hindi gender_mismatch_override in '" + block["base"] + "'")
            elif gender_fit is None:
                unverified.append(block["base"])
                warnings.append("Hindi gender_agreement UNVERIFIED in '" + block["base"] + "'")
        tag = "[" + block["base"] + " - " + VOICE_TAGS[entry["role"]] \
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
    """Reverse plan_vocal_arrangement's added markup (voice/mod tags and backing parens)."""
    out: list[str] = []
    for line in text.split("\n"):
        stripped = line.strip()
        match = _TAG_RE.match(stripped) if stripped.startswith("[") else None
        if match:
            parts = [part.strip() for part in match.group(1).split(" - ")]
            kept = [parts[0]] + [part for part in parts[1:] if part not in _DELIVERY_TOKENS]
            out.append("[" + " - ".join(kept) + "]")
        else:
            out.append(_WS_RE.sub(" ", _PAREN_RE.sub("", line)).rstrip())
    return "\n".join(out)
