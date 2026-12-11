# Music creation pipeline: brief, decision and run-state contracts.
# Owned by tessa profile; never edit runtime/adapters or parent-owned files.

from __future__ import annotations

import json
import math
import os
import re
from enum import Enum, auto
from pathlib import Path
from typing import Any, Dict

from .vocal_arrangement import validate_arrangement as _validate_arrangement



# ---------------------------------------------------------------------------
# JSON-schema–compatible validation helpers (stdlib only)
# ---------------------------------------------------------------------------

NaN = float("nan")
INF = float("inf")


def _reject_nan_inf_bools(value: Any, label: str) -> None:
    """Raise if value is NaN, INF, -INF, or a bool masquerading as a number."""
    if isinstance(value, bool):
        raise ValueError(f"{label} must not be a boolean: {value!r}")
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            raise ValueError(f"{label} must not be NaN or infinity: {value!r}")


_KEYSCALE_RE = re.compile(
    r'^[A-Ga-g](?:#|b|♭|♯)?(?:\s+(?:major|minor|maj|min|dorian|phrygian|lydian|mixolydian|aeolian|locrian|ionian)|m)?$',
    re.IGNORECASE,
)
_VALID_TIMESIGNATURES = frozenset({'2', '3', '4', '6', '2/4', '3/4', '4/4', '6/8'})
_SINGING_PARAM_FIELDS = frozenset({'keyscale', 'timesignature', 'inference_steps', 'guidance_scale'})


def validate_singing_params(brief: Dict[str, Any]) -> Dict[str, Any]:
    """Validate optional ACE-Step singing musical parameters when present."""
    validated: Dict[str, Any] = {}
    if 'keyscale' in brief:
        keyscale = brief['keyscale']
        _reject_nan_inf_bools(keyscale, 'keyscale')
        if (not isinstance(keyscale, str)
                or any(ord(c) < 32 or ord(c) == 127 for c in keyscale)):
            raise ValueError("brief['keyscale'] must be a valid musical key string")
        normalized_key = ' '.join(keyscale.split())
        if not 1 <= len(normalized_key) <= 32 or not _KEYSCALE_RE.fullmatch(normalized_key):
            raise ValueError("brief['keyscale'] must be a valid musical key (e.g. 'G major', 'Am', 'F# minor')")
        validated['keyscale'] = normalized_key
    if 'timesignature' in brief:
        timesig = brief['timesignature']
        _reject_nan_inf_bools(timesig, 'timesignature')
        if not isinstance(timesig, str) or timesig.strip() not in _VALID_TIMESIGNATURES:
            raise ValueError("brief['timesignature'] must be one of: 2, 3, 4, 6, 2/4, 3/4, 4/4, 6/8")
        validated['timesignature'] = timesig.strip()
    if 'inference_steps' in brief:
        steps = brief['inference_steps']
        _reject_nan_inf_bools(steps, 'inference_steps')
        if type(steps) is not int or not 1 <= steps <= 200:
            raise ValueError("brief['inference_steps'] must be an integer in 1..200")
        validated['inference_steps'] = steps
    if 'guidance_scale' in brief:
        scale = brief['guidance_scale']
        _reject_nan_inf_bools(scale, 'guidance_scale')
        if type(scale) not in (int, float) or not 0.0 <= float(scale) <= 30.0:
            raise ValueError("brief['guidance_scale'] must be a finite number in 0.0..30.0")
        validated['guidance_scale'] = float(scale)
    return validated


def _validate_brief(brief: Dict[str, Any]) -> Dict[str, Any]:
    """Validate and normalise a brief dict.

    Required fields (all must be present and non-empty strings unless noted):
      - genre_or_tradition   (explicit; rejecting default/unspecified)
      - subject_emotional_journey
      - duration             (positive number, not NaN/inf)
      - instrumental_vs_sung  ("instrumental" | "sung" | "mixed")
      - lyrics_language      (required when instrumental_vs_sung != "instrumental")
      - use                  (research | publication | commercial)

    Missing or empty required fields cause rejection (no defaults).
    Booleans masquerading as numbers are rejected.
    """
    if not isinstance(brief, dict):
        raise ValueError("brief must be a dict")

    version = brief.get('schema_version', 1)
    if type(version) is not int or version not in (1, 2):
        raise ValueError('Unknown brief schema_version')
    if any(not isinstance(key, str) for key in brief):
        raise ValueError('Brief keys must be strings')
    current: Dict[str, Any] = {}
    new_fields = {'subject', 'emotion', 'vocal_type', 'duration_range', 'vocal_arrangement'}
    if version == 1:
        if new_fields.intersection(brief):
            raise ValueError('Explicit intake fields require schema_version 2; never discard them')
        allowed_v1 = {'schema_version', 'genre_or_tradition', 'subject_emotional_journey',
                      'duration', 'instrumental_vs_sung', 'lyrics_language', 'use'} | _SINGING_PARAM_FIELDS
        if any(key not in allowed_v1 and not key.startswith('_user_locked_') for key in brief):
            raise ValueError('Unknown brief field')
    if version == 2:
        allowed = new_fields | {'schema_version', 'genre_or_tradition',
            'subject_emotional_journey', 'duration', 'instrumental_vs_sung',
            'lyrics_language', 'use'} | _SINGING_PARAM_FIELDS
        if any(key not in allowed and not key.startswith('_user_locked_') for key in brief):
            raise ValueError('Unknown current brief field')
        for key in ('subject', 'emotion'):
            value = brief.get(key)
            if (not isinstance(value, str) or not 1 <= len(value.strip()) <= 600
                    or any(ord(char) < 32 or ord(char) == 127 for char in value)):
                raise ValueError(key + ' must be separate bounded nonempty text')
            current[key] = value.strip()
        vocal = brief.get('vocal_type')
        mode = brief.get('instrumental_vs_sung')
        expected = {'not_applicable'} if mode == 'instrumental' else {'male', 'female'}
        if not isinstance(vocal, str) or vocal not in expected:
            raise ValueError('Explicit male/female vocal_type required; instrumental voice is not_applicable')
        if mode == 'instrumental' and brief.get('lyrics_language') is not None:
            raise ValueError('Instrumental lyrics_language must be null')
        interval = brief.get('duration_range')
        if (not isinstance(interval, list) or len(interval) != 2
                or any(type(x) not in (int, float) or not math.isfinite(x) for x in interval)
                or not 10 <= interval[0] <= interval[1] <= 1800):
            raise ValueError('duration_range requires two finite ordered seconds in 10..1800')
        target = brief.get('duration')
        if (not isinstance(target, (int, float)) or isinstance(target, bool) or not math.isfinite(target)
                or not interval[0] <= target <= interval[1]):
            raise ValueError('duration target must lie inside duration_range')
        current.update(schema_version=2, vocal_type=vocal, duration_range=list(interval))
        arrangement = brief.get('vocal_arrangement')
        if arrangement is not None:
            if mode == 'instrumental':
                raise ValueError('vocal_arrangement requires a sung or mixed brief')
            va = _validate_arrangement(arrangement, vocal_type=vocal,
                                       lyrics_language=str(brief.get('lyrics_language') or ''))
            current['vocal_arrangement'] = {'sections': va['sections'],
                                            'allow_gender_mismatch': va['allow_gender_mismatch']}
        combined = current['subject'] + '; intended emotion: ' + current['emotion']
        if 'subject_emotional_journey' in brief and brief['subject_emotional_journey'] != combined:
            raise ValueError('Combined direction contradicts the separate subject/emotion')
        brief = {**brief, 'subject_emotional_journey': combined}

    # --- genre_or_tradition: explicit, no default ---
    genre = brief.get("genre_or_tradition")
    _reject_nan_inf_bools(genre, "genre_or_tradition")
    if (not isinstance(genre, str) or not genre.strip()
            or any(ord(c) < 32 or ord(c) == 127 for c in genre)):
        raise ValueError("brief['genre_or_tradition'] must be a non-empty explicit string without control characters")

    # --- subject_emotional_journey: non-empty string ---
    subject = brief.get("subject_emotional_journey")
    _reject_nan_inf_bools(subject, "subject_emotional_journey")
    if not isinstance(subject, str) or not subject.strip():
        raise ValueError("brief['subject_emotional_journey'] must be a non-empty string")

    # --- duration: positive number ---
    duration = brief.get("duration")
    _reject_nan_inf_bools(duration, "duration")
    if not isinstance(duration, (int, float)):
        raise ValueError("brief['duration'] must be a number")
    if isinstance(duration, bool) or duration <= 0:
        raise ValueError("brief['duration'] must be a positive number")

    # --- instrumental_vs_sung: controlled vocabulary ---
    ivs = brief.get("instrumental_vs_sung")
    _reject_nan_inf_bools(ivs, "instrumental_vs_sung")
    if not isinstance(ivs, str) or ivs not in {"instrumental", "sung", "mixed"}:
        raise ValueError("brief['instrumental_vs_sung'] must be one of: instrumental, sung, mixed")

    # --- lyrics_language: required when sung ---
    if ivs in {"sung", "mixed"}:
        ll = brief.get("lyrics_language")
        _reject_nan_inf_bools(ll, "lyrics_language")
        if not isinstance(ll, str) or not ll.strip():
            raise ValueError("lyrics_language is required when instrumental_vs_sung == 'sung'")
    else:
        # When instrumental, lyrics_language is optional (absent/None is fine).
        ll = None

    # --- use: controlled vocabulary ---
    use = brief.get("use")
    _reject_nan_inf_bools(use, "use")
    if not isinstance(use, str) or use not in {"research", "publication", "commercial"}:
        raise ValueError("brief['use'] must be one of: research, publication, commercial")

    singing_params = validate_singing_params(brief)

    # --- Preserve user-locked fields (pass through unchanged) ---
    # Any field prefixed with '_user_locked_' is preserved verbatim; we do not
    # validate or transform it, only ensure it survives the contract round-trip.
    user_locked = {k: v for k, v in brief.items() if k.startswith("_user_locked_")}

    # --- Build the normalised, validated brief ---
    normalised: Dict[str, Any] = {
        "genre_or_tradition": genre.strip(),
        "subject_emotional_journey": subject.strip(),
        "duration": float(duration),
        "instrumental_vs_sung": ivs,
        "lyrics_language": ll.strip() if ll else None,
        "use": use,
    }
    normalised.update(singing_params)
    normalised.update(user_locked)
    normalised.update(current)
    return normalised


def validate_brief(brief: Dict[str, Any]) -> Dict[str, Any]:
    """Public contract: validate and return a normalised brief dict.

    Raises ValueError on any invalid field.  Missing required direction
    (genre_or_tradition) is rejected, never defaulted.
    """
    result = _validate_brief(brief)
    # Return a *copy* so callers cannot mutate the original's internal state.
    return json.loads(json.dumps(result, allow_nan=False))


def duration_matches(brief: Dict[str, Any], seconds: float) -> bool:
    """Actual measured duration: current interval or immutable legacy target."""
    normalized = validate_brief(brief)
    if not isinstance(seconds, (int, float)) or isinstance(seconds, bool) or not math.isfinite(seconds):
        return False
    if normalized.get('schema_version') == 2:
        low, high = normalized['duration_range']
        return low <= seconds <= high
    return abs(seconds-normalized['duration']) <= .01


SUPPORTED_LYRIC_LANGUAGES: dict[str, str] = {
    'en': 'English',
    'hi': 'Hindi',
    'ta': 'Tamil',
}
LYRIC_LANGUAGE_ALIASES: dict[str, str] = {
    'en': 'en',
    'english': 'en',
    'hi': 'hi',
    'hindi': 'hi',
    'ta': 'ta',
    'tamil': 'ta',
}
_SUNGLYRIC_LANGUAGES = frozenset(LYRIC_LANGUAGE_ALIASES)


def normalize_lyric_language(value: Any) -> tuple[str, str] | None:
    """Return (canonical_code, display_name) for supported sung lyric languages, or None."""
    if not isinstance(value, str):
        return None
    code = LYRIC_LANGUAGE_ALIASES.get(value.strip().casefold())
    if code is None:
        return None
    return code, SUPPORTED_LYRIC_LANGUAGES[code]


def require_current_brief(brief: Dict[str, Any]) -> Dict[str, Any]:
    """Require explicit present-day intake only when starting a new request."""
    result = validate_brief(brief)
    if result.get('schema_version') != 2:
        raise ValueError('New requests require schema_version 2 intake: subject, emotion and vocal_type')
    if result['instrumental_vs_sung'] != 'instrumental' and normalize_lyric_language(result['lyrics_language']) is None:
        raise ValueError('New sung intake supports English, Hindi and Tamil; other languages are deferred')
    return result


def _validate_decision(decision: Dict[str, Any], capabilities: Dict[str, Any]) -> Dict[str, Any]:
    """Internal validation of a decision dict against available capabilities.

    Supported decision keys (all optional but at least one must be present):
      - tuning            (str or None)
      - tradition         (str or None) 
      - score_control     (str or None)  -- e.g. "maximize-fit", "strict-quantize"
    """
    if not isinstance(decision, dict):
        raise ValueError("decision must be a dict")
    if not isinstance(capabilities, dict):
        raise ValueError("capabilities must be a dict")

    allowed = {'tuning', 'tradition', 'score_control', 'notes'}
    if not any(key in decision for key in ('tuning', 'tradition', 'score_control')):
        raise ValueError('A decision must declare at least one capability')
    if any(not isinstance(key, str) or (key not in allowed and not key.startswith('_user_locked_'))
           for key in decision):
        raise ValueError('Unknown decision field; executable commands are never accepted')
    # Work on a copy so we never mutate the caller's dicts.
    dec = dict(decision)
    caps = dict(capabilities)
    for key in ('supported_tunings', 'supported_traditions', 'allowed_score_control_modes'):
        if key in caps and (not isinstance(caps[key], list) or
                            not all(isinstance(item, str) and item.strip() for item in caps[key])):
            raise ValueError(f'{key} must be an explicit list of nonempty strings')

    # --- tuning: must be supported by capabilities ---
    tuning = dec.get("tuning")
    if tuning is not None:
        _reject_nan_inf_bools(tuning, "tuning")
        if not isinstance(tuning, str):
            raise ValueError("decision['tuning'] must be a string or None")
        supported_tunings = caps.get("supported_tunings", [])
        if tuning not in supported_tunings:
            raise ValueError(f"tuning '{tuning}' is not supported by available capabilities: {supported_tunings}")

    # --- tradition: must be supported ---
    tradition = dec.get("tradition")
    if tradition is not None:
        _reject_nan_inf_bools(tradition, "tradition")
        if not isinstance(tradition, str):
            raise ValueError("decision['tradition'] must be a string or None")
        supported_traditions = caps.get("supported_traditions", [])
        if tradition not in supported_traditions:
            raise ValueError(f"tradition '{tradition}' is not supported by available capabilities: {supported_traditions}")

    # --- score_control: if present, must be a known mode ---
    score_control = dec.get("score_control")
    if score_control is not None:
        _reject_nan_inf_bools(score_control, "score_control")
        if not isinstance(score_control, str):
            raise ValueError("decision['score_control'] must be a string or None")
        allowed_modes = caps.get("allowed_score_control_modes", [])
        if score_control not in allowed_modes:
            raise ValueError(f"score_control '{score_control}' not in allowed modes: {allowed_modes}")

    # --- malformed notes guard ---
    notes = dec.get("notes")
    if notes is not None:
        if not isinstance(notes, str):
            raise ValueError("decision['notes'], if present, must be a string")
        # Reject obviously malformed note data (control chars, extreme ranges)
        if any(ord(c) < 32 or ord(c) == 127 for c in notes):
            raise ValueError("decision['notes'] contains control characters")

    # Preserve any user-locked keys from the decision (pass-through)
    user_locked = {k: v for k, v in dec.items() if k.startswith("_user_locked_")}
    dec.update(user_locked)

    return dec


def validate_decision(decision: Dict[str, Any], capabilities: Dict[str, Any]) -> Dict[str, Any]:
    """Public contract: validate a decision against available capabilities.

    Returns the validated/normalised decision dict.  Raises ValueError if any
    field is unsupported, unsafe, or masquerading.
    """
    result = _validate_decision(decision, capabilities)
    return json.loads(json.dumps(result, allow_nan=False))


# ---------------------------------------------------------------------------
# Run-state enum and transition logic
# ---------------------------------------------------------------------------

class RunState(Enum):
    """Persistent run state enumeration from DESIGN.md.

    Transition order (monotonic revision, never skip backwards except via REVISION):
      NEEDS_BRIEF -> CAPABILITY_CHECK -> RESEARCH -> PLAN -> CANDIDATES -> ARRANGE ->
        RENDER -> TECHNICAL_REVIEW -> AUDITION_PENDING -> REVISION -> (DELIVERED | BLOCKED) ->
          CLEANED
    """
    NEEDS_BRIEF = auto()
    CAPABILITY_CHECK = auto()
    RESEARCH = auto()
    PLAN = auto()
    CANDIDATES = auto()
    ARRANGE = auto()
    RENDER = auto()
    TECHNICAL_REVIEW = auto()
    AUDITION_PENDING = auto()
    REVISION = auto()
    DELIVERED = auto()
    CLEANED = auto()
    BLOCKED = auto()


# Explicit transition graph: (from_state, next_state) -> bool
# Each entry is permitted only if the monotonic revision condition holds.
_TRANSITION_GRAPH = {
    # Directed edges that advance the run
    (RunState.NEEDS_BRIEF, RunState.CAPABILITY_CHECK): True,
    (RunState.CAPABILITY_CHECK, RunState.RESEARCH): True,
    (RunState.RESEARCH, RunState.PLAN): True,
    (RunState.PLAN, RunState.CANDIDATES): True,
    (RunState.CANDIDATES, RunState.ARRANGE): True,
    (RunState.ARRANGE, RunState.RENDER): True,
    (RunState.RENDER, RunState.TECHNICAL_REVIEW): True,
    (RunState.TECHNICAL_REVIEW, RunState.AUDITION_PENDING): True,
    # AUDITION_PENDING may go to REVISION (if audition fails) or DELIVERED (if approved)
    (RunState.AUDITION_PENDING, RunState.REVISION): True,
    (RunState.AUDITION_PENDING, RunState.DELIVERED): True,
    # REVISION can go back to ARRANGE or CANDIDATES to rework the plan
    (RunState.REVISION, RunState.ARRANGE): True,
    (RunState.REVISION, RunState.CANDIDATES): True,
    # DELIVERED may transition to CLEANED (post-delivery cleanup)
    (RunState.DELIVERED, RunState.CLEANED): True,
    # BLOCKED is a sink — stays blocked; any attempt to leave is a logic error
    # (no outgoing edges from BLOCKED)
    # RENDER can go to REVISION if revision is needed
    (RunState.RENDER, RunState.REVISION): True,
}


class TransitionError(ValueError):
    """Raised when a state transition is illegal under the graph or revision rules."""


def transition(run: Dict[str, Any], expected_state: RunState, next_state: RunState, evidence: Dict[str, Any]) -> Dict[str, Any]:
    """Public contract: transition a run to next_state, validating the graph,
    expected-state match, and monotonic revision.

    Args:
      run: run dict with at least "state" (RunState) and "revision" (int) keys.
      expected_state: the state we *expect* run["state"] to be before transition.
      next_state: the RunState we want to advance to.
      evidence: dict of evidence supporting the transition; stored in run["evidence"].

    Returns:
      The updated run dict (same object, mutated in place with fsync-guaranteed
      temp-file write pattern — the caller is responsible for persisting).

    Raises:
      TransitionError if the transition is illegal.
    """
    if not isinstance(run, dict):
        raise TransitionError("run must be a dict")
    try:
        run = json.loads(json.dumps(run, allow_nan=False))
    except (TypeError, ValueError) as error:
        raise TransitionError("run must contain valid finite JSON data") from error
    if not isinstance(expected_state, RunState) or not isinstance(next_state, RunState):
        raise TransitionError('Expected and next states must be RunState members')
    if type(run.get('revision')) is not int or run['revision'] < 1:
        raise TransitionError('Run revision must be a positive integer, never boolean')
    if not isinstance(evidence, dict) or not isinstance(run.get('evidence', {}), dict):
        raise TransitionError('Stage evidence must be a JSON object')
    # Normalize: run dict stores state name string; compare .name against expected_state's name
    run_state = run.get("state")
    if isinstance(run_state, str):
        try:
            run_state = RunState[run_state]  # name-based enum lookup
        except (KeyError, TypeError) as error:
            raise TransitionError('Unknown run state') from error
    if not isinstance(run_state, RunState):
        raise TransitionError('Unknown run state')
    if run_state.name != expected_state.name:
        raise TransitionError(
            f"run is in state {run_state!r}, expected {expected_state!r} "
            f"before transition to {next_state!r}"
        )

    # Check the transition graph - normalize enum keys
    exp = expected_state if isinstance(expected_state, RunState) else RunState(expected_state)
    nxt = next_state if isinstance(next_state, RunState) else RunState(next_state)
    allowed = _TRANSITION_GRAPH.get((exp, nxt))
    if allowed is None:
        # BLOCKED is a sink - any attempt to leave is a logic error
        if exp == RunState.BLOCKED:
            raise TransitionError("cannot transition from BLOCKED state")
        raise TransitionError(
            f"transition from {expected_state!r} to {next_state!r} is not permitted "
            f"by the explicit transition graph"
        )

    if next_state == RunState.AUDITION_PENDING:
        merged = {**run.get('evidence', {}), **evidence}
        if merged.get('technical_pass') is not True:
            raise TransitionError('Audition readiness requires actual technical validation')
    if next_state == RunState.DELIVERED:
        merged = {**run.get('evidence', {}), **evidence}
        required = ('technical_pass', 'brief_adherence_pass', 'audition_approved')
        if any(merged.get(key) is not True for key in required):
            raise TransitionError('Delivery requires technical, brief and audition approval evidence')
        if merged.get('approval_source') != 'human' or not isinstance(merged.get('approved_by'), str) or not merged['approved_by'].strip():
            raise TransitionError('Delivery requires attributable human listening approval')
        permitted = {'CLEARED'}
        if run.get('brief', {}).get('use') == 'research':
            permitted.add('RESEARCH_ALLOWED')
        if merged.get('rights_status') not in permitted:
            raise TransitionError('Delivery requires rights evidence for the intended use')

    # Monotonic revision check
    last_revision = run.get("revision", 0)
    if not isinstance(last_revision, int):
        raise TransitionError(f"run['revision'] must be an integer, got {type(last_revision).__name__}")

    # When going to REVISION, allow revision to stay same or increase (never decrease)
    # When going forward (not REVISION), revision must increase
    if next_state != RunState.REVISION:
        # Forward transition: revision must increase
        run["revision"] = last_revision + 1
    # If REVISION: revision stays the same or increases — caller's responsibility
    # to not decrease it; we just ensure it doesn't go below the current value.

    # Update state and evidence
    run["state"] = next_state.name
    # Merge evidence in (shallow update; evidence dicts are expected to be small)
    run.setdefault("evidence", {}).update(evidence)
    if next_state == RunState.REVISION:
        for key in ('technical_pass', 'brief_adherence_pass', 'audition_approved',
                    'approval_source', 'approved_by', 'rights_status'):
            run['evidence'].pop(key, None)

    # Atomic tempfile write with fsync for persistence guarantee
    # Write to a temp file in the run's root, then fsync and rename.
    # This is a no-op if the run root is not set up for persistence in this call;
    # the pattern is documented for callers that need it.
    run_path = run.get("_path", None)
    run.pop('_loaded_revision', None)
    run.pop('_loaded_state', None)
    if run_path is not None:
        _atomic_persist_run(Path(run_path), run, expected_revision=last_revision, expected_state=expected_state.name)
        run['_loaded_revision'] = run['revision']
        run['_loaded_state'] = run['state']

    return run


def _encode_run_state(run):
    """Match load_run's character bound before replacing any persisted state."""
    text=json.dumps(run,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n'
    if len(text)>1048576:raise ValueError('Run state exceeds the one-megabyte character limit')
    return text.encode('utf-8')


def _atomic_persist_run(run_path: Path, run: Dict[str, Any], *, expected_revision: int | None = None, expected_state: str | None = None) -> None:
    """Persist JSON under a no-follow directory lock and optional compare-and-swap.

    A successful rename is the commit point. Power-loss durability is limited
    by the filesystem; caller objects are not mutated by failed preparation.
    """
    import fcntl
    import uuid
    from .delivery import _open_directory
    run_path = Path(run_path)
    target = run_path if run_path.name.endswith('.json') else run_path / 'state.json'
    payload = (_encode_run_state(run) if target.name=='state.json' else
               (json.dumps(run, indent=2, sort_keys=True, allow_nan=False) + '\n').encode('utf-8'))
    directory = _open_directory(target.parent.absolute())
    lock = None
    temporary = '.run.tmp.' + uuid.uuid4().hex
    created = False
    try:
        try:
            lock = os.open('.run.lock', os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                           0o600, dir_fd=directory)
        except FileExistsError:
            lock = os.open('.run.lock', os.O_RDWR | os.O_NOFOLLOW, dir_fd=directory)
        fcntl.flock(lock, fcntl.LOCK_EX)
        if expected_revision is not None:
            from .owned_records import strict_json
            fd = os.open(target.name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=directory)
            with os.fdopen(fd, 'r', encoding='utf-8') as current_file:
                current = strict_json(current_file.read(1_048_577))
            if current.get('revision') != expected_revision or current.get('state') != expected_state:
                raise TransitionError('Stale state/revision: another writer already committed')
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     0o600, dir_fd=directory)
        created = True
        with os.fdopen(fd, 'wb') as output:
            output.write(payload)
            output.flush()
            os.fsync(output.fileno())
        os.rename(temporary, target.name, src_dir_fd=directory, dst_dir_fd=directory)
        created = False
        os.fsync(directory)
    finally:
        if created:
            try:
                os.unlink(temporary, dir_fd=directory)
            except FileNotFoundError:
                pass
        if lock is not None:
            os.close(lock)
        os.close(directory)


# ---------------------------------------------------------------------------
# Run creation with exclusive ownership
# ---------------------------------------------------------------------------

def create_run(root: Path, brief: Dict[str, Any]) -> Path:
    """Publish one complete initial run exclusively under an existing root.

    Identical briefs share an exclusive deterministic name within this root;
    use a distinct request root for a new independent realization.
    """
    import hashlib
    import uuid
    from .delivery import (_open_directory, _write_at, _publish_exclusive_dir,
                           _DIRECTORY_FLAGS, _assert_bindings)
    root = Path(root).absolute()
    if '..' in root.parts:
        raise ValueError('Run root cannot contain traversal')
    norm_brief = validate_brief(brief)
    brief_json = json.dumps(norm_brief, sort_keys=True, allow_nan=False)
    name = 'run-' + hashlib.sha256(brief_json.encode()).hexdigest()[:12]
    path = root / name
    run = {'state': 'NEEDS_BRIEF', 'revision': 1, 'brief': norm_brief,
           'evidence': {}, '_path': str(path)}
    payloads = {'state.json': json.dumps(run, sort_keys=True, allow_nan=False).encode(),
                'brief.json': brief_json.encode(), '.run.lock': b''}
    root_fd = _open_directory(root)
    stage_name = '.music-run-' + uuid.uuid4().hex
    stage_fd = None
    published = False
    files, directories = [], []
    try:
        os.mkdir(stage_name, 0o700, dir_fd=root_fd)
        stage_fd = os.open(stage_name, _DIRECTORY_FLAGS, dir_fd=root_fd)
        for directory in ('evidence', 'artifacts'):
            os.mkdir(directory, 0o700, dir_fd=stage_fd)
            directories.append(directory)
        for filename, payload in payloads.items():
            files.append(filename)
            _write_at(stage_fd, filename, payload)
        os.fsync(stage_fd)
        _assert_bindings(root, root_fd, root_fd, (name,))
        _publish_exclusive_dir(root_fd, stage_name, root_fd, name)
        published = True
        os.fsync(root_fd)
    finally:
        if stage_fd is not None:
            if not published:
                for filename in files:
                    try:
                        os.unlink(filename, dir_fd=stage_fd)
                    except FileNotFoundError:
                        pass
                for directory in directories:
                    os.rmdir(directory, dir_fd=stage_fd)
                os.rmdir(stage_name, dir_fd=root_fd)
            os.close(stage_fd)
        os.close(root_fd)
    return path
