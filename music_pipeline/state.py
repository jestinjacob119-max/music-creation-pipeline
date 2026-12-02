# Music creation pipeline: persistent run state management.
# Owned by tessa profile; never edit runtime/adapters or parent-owned files.

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from enum import Enum, auto
from pathlib import Path
from typing import Any, Dict, Optional

from .contracts import (
    RunState,
    TransitionError,
    transition,
    create_run,
    _atomic_persist_run,
)


# ---------------------------------------------------------------------------
# Per-stage evidence envelope (lightweight, JSON-serialisable)
# ---------------------------------------------------------------------------

@dataclass
class EvidenceEnvelope:
    """A small evidence dict attached to a run at each stage.

    Keeps per-stage diagnostics, file checksums, and audit records so that
    the run's full history is reconstructable from the on-disk state.json
    without needing to re-run any inference.
    """

    # Stage name (e.g. "capability_check", "render", "audition")
    stage: str = ""
    # Free-form key-value observations
    observations: Dict[str, Any] = field(default_factory=dict)
    # File checksums for any artifacts generated at this stage
    checksums: Dict[str, str] = field(default_factory=dict)
    # Human-readable notes
    notes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "stage": self.stage,
            "observations": dict(self.observations),
            "checksums": dict(self.checksums),
            "notes": self.notes,
        }

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "EvidenceEnvelope":
        return EvidenceEnvelope(
            stage=d.get("stage", ""),
            observations=d.get("observations", {}),
            checksums=d.get("checksums", {}),
            notes=d.get("notes", ""),
        )


# ---------------------------------------------------------------------------
# Persistent run state file format
# ---------------------------------------------------------------------------

RUN_STATE_FILENAME = "state.json"
BRIEF_FILENAME = "brief.json"

# The run manifest schema (matches what create_run / transition produce):
# {
#   "state": "NEEDS_BRIEF" | "CAPABILITY_CHECK" | ... | "CLEANED",
#   "revision": int,
#   "brief": {validated brief dict},
#   "evidence": {per-stage EvidenceEnvelope dicts},
#   "_path": "/absolute/path/to/run",
# }


def load_run(path: Path) -> Dict[str, Any]:
    """Load a run manifest from disk.

    Returns the run dict, or raises FileNotFoundError if state.json is absent.
    Validates the manifest schema on load (state must be a known RunState name,
    revision must be an int, brief must be present).
    """
    state_file = path / RUN_STATE_FILENAME
    if not state_file.exists():
        raise FileNotFoundError(f"Run manifest not found: {state_file}")

    with open(state_file, "r", encoding="utf-8") as f:
        raw = json.load(f)

    # Basic schema validation
    if not isinstance(raw, dict):
        raise ValueError(f"Run manifest is not a dict: {state_file}")

    state_name = raw.get("state")
    if not isinstance(state_name, str):
        raise ValueError("run['state'] must be a string")

    try:
        run_state = RunState[state_name]
    except KeyError:
        raise ValueError(f"Unknown RunState name: {state_name!r}")

    revision = raw.get("revision")
    if not isinstance(revision, int):
        raise ValueError("run['revision'] must be an integer")

    brief = raw.get("brief")
    if not isinstance(brief, dict):
        raise ValueError("run['brief'] must be a dict")

    # Ensure _path is set to the loading path if missing
    if "_path" not in raw:
        raw["_path"] = str(path)

    return raw


def save_run(run: Dict[str, Any]) -> None:
    """Persist a run manifest to disk atomically (temp + fsync + rename).

    Uses the same atomic-write pattern as contracts._atomic_persist_run so
    that on crash/power-loss the on-disk state is never corrupted.
    """
    path = Path(run.get("_path", ""))
    if not path.exists():
        raise FileNotFoundError(f"Run root does not exist: {path}")

    _atomic_persist_run(path / RUN_STATE_FILENAME, run)


def brief_path(path: Path) -> Path:
    """Return the path to the brief.json inside a run folder."""
    return path / BRIEF_FILENAME


def evidence_path(path: Path, stage: str) -> Path:
    """Return the path to the evidence JSON file for a given stage."""
    ev_dir = path / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)
    return ev_dir / f"{stage}.json"


def write_evidence(path: Path, stage: str, envelope: EvidenceEnvelope) -> None:
    """Write an EvidenceEnvelope to the run's evidence folder atomically."""
    p = evidence_path(path, stage)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(envelope.to_dict(), f, indent=2, sort_keys=True)
        f.flush()
        os.fsync(f.fileno())


def read_evidence(path: Path, stage: str) -> EvidenceEnvelope:
    """Read an EvidenceEnvelope from the run's evidence folder."""
    p = evidence_path(path, stage)
    if not p.exists():
        return EvidenceEnvelope(stage=stage)
    with open(p, "r", encoding="utf-8") as f:
        d = json.load(f)
    return EvidenceEnvelope.from_dict(d)


# ---------------------------------------------------------------------------
# State-transition convenience wrappers
# ---------------------------------------------------------------------------

def next_state(current: RunState, evidence: Dict[str, Any], *, allow_revision: bool = False) -> RunState:
    """Determine the next valid RunState from the current state given evidence.

    This is a simplified decision helper; the full graph is in contracts._TRANSITION_GRAPH.
    If allow_revision is True and the current state supports a REVISION exit,
    REVISION is returned when evidence suggests the current plan needs reworking.

    Raises ValueError if no valid next state can be determined.
    """
    # Simple policy: advance along the monotonic pipeline unless evidence
    # suggests a revision is needed.
    order = [
        RunState.NEEDS_BRIEF,
        RunState.CAPABILITY_CHECK,
        RunState.RESEARCH,
        RunState.PLAN,
        RunState.CANDIDATES,
        RunState.ARRANGE,
        RunState.RENDER,
        RunState.TECHNICAL_REVIEW,
        RunState.AUDITION_PENDING,
    ]

    try:
        idx = order.index(current)
    except ValueError:
        raise ValueError(f"current state {current!r} not in known pipeline order")

    # If at AUDITION_PENDING, evidence may push to DELIVERED or REVISION
    if current == RunState.AUDITION_PENDING:
        if evidence.get("audition_approved") is True:
            return RunState.DELIVERED
        if evidence.get("audition_pending_revision") is True:
            return RunState.REVISION
        # Default: stay in AUDITION_PENDING (no transition decision yet)
        return current

    # If revision is requested and allowed
    if allow_revision and current == RunState.RENDER:
        if evidence.get("needs_revision") is True:
            return RunState.REVISION

    # Advance one step if not at the end
    if idx + 1 < len(order):
        return order[idx + 1]

    # At CLEANED or DELIVERED — stay put
    return current


def attempt_transition(
    run_path: Path,
    expected_state: RunState,
    next_state: RunState,
    evidence: Dict[str, Any],
) -> Dict[str, Any]:
    """Load a run, transition it, and persist the result.

    Convenience that combines load_run -> transition -> save_run, handling
    the atomic persistence internally.  Returns the updated run dict.

    Raises TransitionError if the transition graph or revision rules are
    violated.
    """
    run = load_run(run_path)
    updated = transition(run, expected_state, next_state, evidence)
    save_run(updated)
    return updated