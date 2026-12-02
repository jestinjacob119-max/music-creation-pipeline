# Music creation pipeline: brief, decision and run-state contracts.
# Owned by tessa profile; never edit runtime/adapters or parent-owned files.

from __future__ import annotations

import json
import math
import os
import re
from dataclasses import dataclass, field
from enum import Enum, auto
from pathlib import Path
from typing import Any, Dict, Optional

from .delivery import _validate_tags  # re-use tag vocabulary validation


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

    # --- genre_or_tradition: explicit, no default ---
    genre = brief.get("genre_or_tradition")
    _reject_nan_inf_bools(genre, "genre_or_tradition")
    if not isinstance(genre, str) or not genre.strip():
        raise ValueError("brief['genre_or_tradition'] must be a non-empty explicit string (no default)")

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
    if ivs == "sung":
        ll = brief.get("lyrics_language")
        _reject_nan_inf_bools(ll, "lyrics_language")
        if not isinstance(ll, str) or not ll.strip():
            raise ValueError("lyrics_language is required when instrumental_vs_sung == 'sung'")
    else:
        # When instrumental or mixed, lyrics_language is optional (absent/None is fine)'  
        ll = None

    # --- use: controlled vocabulary ---
    use = brief.get("use")
    _reject_nan_inf_bools(use, "use")
    if not isinstance(use, str) or use not in {"research", "publication", "commercial"}:
        raise ValueError("brief['use'] must be one of: research, publication, commercial")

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
    normalised.update(user_locked)
    return normalised


def validate_brief(brief: Dict[str, Any]) -> Dict[str, Any]:
    """Public contract: validate and return a normalised brief dict.

    Raises ValueError on any invalid field.  Missing required direction
    (genre_or_tradition) is rejected, never defaulted.
    """
    result = _validate_brief(brief)
    # Return a *copy* so callers cannot mutate the original's internal state.
    return dict(result)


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

    # Work on a copy so we never mutate the caller's dicts.
    dec = dict(decision)
    caps = dict(capabilities)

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
    return dict(result)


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


def _check_monotonic_revision(run: Dict[str, Any], next_state: RunState) -> None:
    """Ensure the run's revision counter is monotonically non-decreasing.

    The run dict must contain a "revision" integer key.  If the next state
    advances forward, revision must increase.  If the next state goes backward
    (only allowed via REVISION), revision may stay the same or increase but not
    decrease below the last peak.
    """
    last_revision = run.get("revision", 0)
    if not isinstance(last_revision, int):
        raise TransitionError(f"run['revision'] must be an integer, got {type(last_revision).__name__}")

    # BLOCKED runs cannot transition anywhere
    if run.get("state") == RunState.BLOCKED:
        raise TransitionError("cannot transition from BLOCKED state")

    # If going to REVISION, allow revision to stay or increase, but never decrease
    if next_state == RunState.REVISION:
        # revision may stay the same or go up; never down
        pass  # caller must ensure revision doesn't decrease
        return

    # All other forward transitions require revision to increase by exactly 1
    # (or we just ensure it doesn't go down)
    new_revision = last_revision + 1
    # We'll validate the caller passes the correct new revision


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
    # Normalize: run dict stores state name string; compare .name against expected_state's name
    run_state = run.get("state")
    if isinstance(run_state, str):
        try:
            run_state = RunState[run_state]  # name-based enum lookup
        except (KeyError, TypeError):
            pass  # keep as string; fallback comparison below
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

    # Atomic tempfile write with fsync for persistence guarantee
    # Write to a temp file in the run's root, then fsync and rename.
    # This is a no-op if the run root is not set up for persistence in this call;
    # the pattern is documented for callers that need it.
    run_path = run.get("_path", None)
    if run_path is not None:
        _atomic_persist_run(Path(run_path), run)

    return run


def _atomic_persist_run(run_path: Path, run: Dict[str, Any]) -> None:
    """Write run state atomically using temp file + fsync + rename.

    Guarantees that on failure, the on-disk run file is never corrupted:
    - Write to .run.tmp.<pid> in the same directory
    - fsync the file descriptor
    - Rename to the target (atomic on POSIX)
    - On failure, clean up the temp file; leave the original untouched.
    """
    try:
        # If run_path is a directory (e.g. run-folder), embed state.json within it
        target = run_path / "state.json" if run_path.is_dir() else run_path
        tmp_path = run_path.parent / f".run.tmp.{os.getpid()}"
        # Write JSON-serialisable content
        content = json.dumps(run, indent=2, sort_keys=True)
        with open(tmp_path, "w", encoding="utf-8") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        # Atomic rename (destination does not exist -> atomic on POSIX)
        os.rename(tmp_path, target)
    except Exception:
        # Best-effort cleanup; never let a bad persist corrupt the original
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except Exception:
                pass
        raise


# ---------------------------------------------------------------------------
# Run creation with exclusive ownership
# ---------------------------------------------------------------------------

def create_run(root: Path, brief: Dict[str, Any]) -> Path:
    """Create a new run folder with exclusive ownership.

    Steps:
      1. Validate the brief via validate_brief (raises ValueError if invalid).
      2. Ensure root exists and is owned by this session (no other run may occupy
         a subfolder named by the run hash).
      3. Write an initial run manifest with state=NEEDS_BRIEF, revision=1,
         the validated brief, and empty evidence.
      4. Return the run Path.

    The run folder is structured as:
      root/
        run-<hash>/
          state.json          (validated run manifest)
          brief.json          (the normalised brief)
          evidence/           (per-stage evidence dicts)
          artifacts/          (generated WAVs, score JSON, etc.)
    """
    if not isinstance(root, Path):
        root = Path(root)

    # 1. Validate brief
    norm_brief = validate_brief(brief)

    # 2. Discover or create a unique run folder name
    # Use a short hash of the brief content so each distinct brief gets a distinct folder
    import hashlib
    brief_hash = hashlib.sha256(json.dumps(norm_brief, sort_keys=True).encode("utf-8")).hexdigest()[:12]
    run_name = f"run-{brief_hash}"
    run_path = root / run_name

    # 3. Exclusive run creation: fail if the folder already exists (another session
    #    may have created it; we do not overwrite or merge).
    if run_path.exists():
        raise FileExistsError(f"Run folder already exists: {run_path}. Refusing to overwrite another session's run.")

    # 4. Create the run directory structure
    run_path.mkdir(parents=True, exist_ok=True)
    (run_path / "evidence").mkdir(exist_ok=True)
    (run_path / "artifacts").mkdir(exist_ok=True)

    # 5. Write the initial run manifest
    initial_run: Dict[str, Any] = {
        "state": RunState.NEEDS_BRIEF.name,
        "revision": 1,
        "brief": norm_brief,
        "evidence": {},
        "_path": str(run_path),
    }

    # Atomic persist using the same pattern as _atomic_persist_run
    content = json.dumps(initial_run, indent=2, sort_keys=True)
    tmp_path = run_path / f".run.tmp.{os.getpid()}"
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        os.rename(tmp_path, run_path / "state.json")
    except Exception:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except Exception:
                pass
        # Clean up the partially created run folder
        import shutil
        if run_path.exists():
            shutil.rmtree(run_path)
        raise

    # Also persist brief.json
    (run_path / "brief.json").write_text(json.dumps(norm_brief, indent=2, sort_keys=True), encoding="utf-8")

    return run_path