"""TDD tests for music_pipeline.state - RunState enum, transition, persistence.

Run: python -m pytest tests/test_state.py -v  (or: python -m unittest discover)
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile

import pytest

from music_pipeline.state import (
    RunState,
    TransitionError,
    transition,
    create_run,
    EvidenceEnvelope,
    load_run,
    save_run,
    brief_path,
    evidence_path,
    write_evidence,
    read_evidence,
    next_state,
    attempt_transition,
)


@pytest.mark.state
class TestRunStateEnum:
    def test_all_states_are_defined(self):
        assert RunState.NEEDS_BRIEF.value == 1
        assert RunState.CAPABILITY_CHECK.value == 2
        assert RunState.RESEARCH.value == 3
        assert RunState.PLAN.value == 4
        assert RunState.CANDIDATES.value == 5
        assert RunState.ARRANGE.value == 6
        assert RunState.RENDER.value == 7
        assert RunState.TECHNICAL_REVIEW.value == 8
        assert RunState.AUDITION_PENDING.value == 9
        assert RunState.REVISION.value == 10
        assert RunState.DELIVERED.value == 11
        assert RunState.CLEANED.value == 12
        assert RunState.BLOCKED.value == 13

    def test_state_names_match_design_md(self):
        expected = [
            "NEEDS_BRIEF", "CAPABILITY_CHECK", "RESEARCH", "PLAN",
            "CANDIDATES", "ARRANGE", "RENDER", "TECHNICAL_REVIEW",
            "AUDITION_PENDING", "REVISION", "DELIVERED", "CLEANED", "BLOCKED",
        ]
        actual = [s.name for s in RunState]
        assert actual == expected


@pytest.mark.state
class TestTransitionGraph:
    def test_needs_brief_to_capability_check(self, tmp_path):
        run_path = tmp_path / "run-test"
        run_path.mkdir(parents=True, exist_ok=True)
        run = {
            "state": RunState.NEEDS_BRIEF.name,
            "revision": 1,
            "brief": {"genre_or_tradition": "folk", "subject_emotional_journey": "long", "duration": 180,
                       "instrumental_vs_sung": "instrumental", "use": "research"},
            "evidence": {},
            "_path": str(run_path),
        }
        (run_path / "state.json").write_text(json.dumps(run))

        updated = transition(run, RunState.NEEDS_BRIEF, RunState.CAPABILITY_CHECK,
                             {"cap_check": "pass"})
        assert updated["state"] == RunState.CAPABILITY_CHECK.name
        assert updated["revision"] == 2

    def test_audition_pending_to_delivered(self, tmp_path):
        run_path = tmp_path / "run-test"
        run_path.mkdir(parents=True, exist_ok=True)
        run = {
            "state": RunState.AUDITION_PENDING.name,
            "revision": 5,
            "brief": {"genre_or_tradition": "folk", "subject_emotional_journey": "long", "duration": 180,
                       "instrumental_vs_sung": "instrumental", "use": "research"},
            "evidence": {},
            "_path": str(run_path),
        }
        (run_path / "state.json").write_text(json.dumps(run))

        updated = transition(run, RunState.AUDITION_PENDING, RunState.DELIVERED,
                             {"audition_approved": True, "approval_source": "human",
                              "approved_by": "fixture listener", "technical_pass": True,
                              "brief_adherence_pass": True, "rights_status": "RESEARCH_ALLOWED"})
        assert updated["state"] == RunState.DELIVERED.name
        assert updated["revision"] == 6

    def test_audition_pending_to_revision(self, tmp_path):
        run_path = tmp_path / "run-test"
        run_path.mkdir(parents=True, exist_ok=True)
        run = {
            "state": RunState.AUDITION_PENDING.name,
            "revision": 5,
            "brief": {"genre_or_tradition": "folk", "subject_emotional_journey": "long", "duration": 180,
                       "instrumental_vs_sung": "instrumental", "use": "research"},
            "evidence": {},
            "_path": str(run_path),
        }
        (run_path / "state.json").write_text(json.dumps(run))

        updated = transition(run, RunState.AUDITION_PENDING, RunState.REVISION,
                             {"audition_pending_revision": True})
        assert updated["state"] == RunState.REVISION.name
        assert updated["revision"] == 5  # revision stays same

    def test_expected_state_mismatch_raises(self, tmp_path):
        run_path = tmp_path / "run-test"
        run_path.mkdir(parents=True, exist_ok=True)
        run = {
            "state": RunState.CAPABILITY_CHECK.name,
            "revision": 1,
            "brief": {"genre_or_tradition": "folk", "subject_emotional_journey": "long", "duration": 180,
                       "instrumental_vs_sung": "instrumental", "use": "research"},
            "evidence": {},
            "_path": str(run_path),
        }
        (run_path / "state.json").write_text(json.dumps(run))

        with pytest.raises(TransitionError, match="expected"):
            transition(run, RunState.NEEDS_BRIEF, RunState.CAPABILITY_CHECK, {})

    def test_illegal_graph_raises(self, tmp_path):
        run_path = tmp_path / "run-test"
        run_path.mkdir(parents=True, exist_ok=True)
        run = {
            "state": RunState.NEEDS_BRIEF.name,
            "revision": 1,
            "brief": {"genre_or_tradition": "folk", "subject_emotional_journey": "long", "duration": 180,
                       "instrumental_vs_sung": "instrumental", "use": "research"},
            "evidence": {},
            "_path": str(run_path),
        }
        (run_path / "state.json").write_text(json.dumps(run))

        with pytest.raises(TransitionError, match="not permitted"):
            transition(run, RunState.NEEDS_BRIEF, RunState.BLOCKED, {})

    def test_blocked_sink_raises(self, tmp_path):
        run_path = tmp_path / "run-test"
        run_path.mkdir(parents=True, exist_ok=True)
        run = {
            "state": RunState.BLOCKED.name,
            "revision": 1,
            "brief": {"genre_or_tradition": "folk", "subject_emotional_journey": "long", "duration": 180,
                       "instrumental_vs_sung": "instrumental", "use": "research"},
            "evidence": {},
            "_path": str(run_path),
        }
        (run_path / "state.json").write_text(json.dumps(run))

        with pytest.raises(TransitionError, match="cannot transition from BLOCKED"):
            transition(run, RunState.BLOCKED, RunState.DELIVERED, {})

    def test_monotonic_revision_forward(self, tmp_path):
        run_path = tmp_path / "run-test"
        run_path.mkdir(parents=True, exist_ok=True)
        run = {
            "state": RunState.NEEDS_BRIEF.name,
            "revision": 3,
            "brief": {"genre_or_tradition": "folk", "subject_emotional_journey": "long", "duration": 180,
                       "instrumental_vs_sung": "instrumental", "use": "research"},
            "evidence": {},
            "_path": str(run_path),
        }
        (run_path / "state.json").write_text(json.dumps(run))

        updated = transition(run, RunState.NEEDS_BRIEF, RunState.CAPABILITY_CHECK, {})
        assert updated["revision"] == 4

    def test_revision_state_preserves_revision(self, tmp_path):
        run_path = tmp_path / "run-test"
        run_path.mkdir(parents=True, exist_ok=True)
        run = {
            "state": RunState.RENDER.name,
            "revision": 7,
            "brief": {"genre_or_tradition": "folk", "subject_emotional_journey": "long", "duration": 180,
                       "instrumental_vs_sung": "instrumental", "use": "research"},
            "evidence": {},
            "_path": str(run_path),
        }
        (run_path / "state.json").write_text(json.dumps(run))

        updated = transition(run, RunState.RENDER, RunState.REVISION,
                             {"needs_revision": True})
        assert updated["revision"] >= 7

    def test_evidence_merged(self, tmp_path):
        run_path = tmp_path / "run-test"
        run_path.mkdir(parents=True, exist_ok=True)
        run = {
            "state": RunState.NEEDS_BRIEF.name,
            "revision": 1,
            "brief": {"genre_or_tradition": "folk", "subject_emotional_journey": "long", "duration": 180,
                       "instrumental_vs_sung": "instrumental", "use": "research"},
            "evidence": {"prior": "data"},
            "_path": str(run_path),
        }
        (run_path / "state.json").write_text(json.dumps(run))

        updated = transition(run, RunState.NEEDS_BRIEF, RunState.CAPABILITY_CHECK,
                             {"capability_check": "pass", "new_key": "new_val"})
        assert updated["evidence"]["capability_check"] == "pass"
        assert updated["evidence"]["new_key"] == "new_val"
        assert updated["evidence"]["prior"] == "data"


@pytest.mark.state
class TestPersistence:
    def test_load_and_save_run(self, tmp_path):
        run_path = tmp_path / "run-test"
        run_path.mkdir(parents=True, exist_ok=True)

        run = {
            "state": RunState.NEEDS_BRIEF.name,
            "revision": 1,
            "brief": {"genre_or_tradition": "folk", "subject_emotional_journey": "long", "duration": 180,
                       "instrumental_vs_sung": "instrumental", "use": "research"},
            "evidence": {},
            "_path": str(run_path),
        }
        (run_path / "state.json").write_text(json.dumps(run))

        loaded = load_run(run_path)
        assert loaded["state"] == RunState.NEEDS_BRIEF.name
        assert loaded["revision"] == 1

        loaded["state"] = RunState.CAPABILITY_CHECK.name
        loaded["revision"] = 2
        save_run(loaded)

        reloaded = load_run(run_path)
        assert reloaded["state"] == RunState.CAPABILITY_CHECK.name
        assert reloaded["revision"] == 2

    def test_atomic_persist_no_corruption(self, tmp_path, monkeypatch):
        run_path = tmp_path / "run-test"
        run_path.mkdir(parents=True, exist_ok=True)

        run = {
            "state": RunState.NEEDS_BRIEF.name,
            "revision": 1,
            "brief": {"genre_or_tradition": "folk", "subject_emotional_journey": "long", "duration": 180,
                       "instrumental_vs_sung": "instrumental", "use": "research"},
            "evidence": {},
            "_path": str(run_path),
        }
        (run_path / "state.json").write_text(json.dumps(run))

        called = {}

        original_rename = os.rename

        def tracking_rename(src, dst, **kwargs):
            called["rename"] = (src, dst)
            return original_rename(src, dst, **kwargs)

        monkeypatch.setattr(os, "rename", tracking_rename)

        save_run(run)

        assert called.get("rename") is not None, "should call os.rename"
        on_disk = json.loads((run_path / "state.json").read_text())
        assert on_disk["state"] == RunState.NEEDS_BRIEF.name

    def test_evidence_envelope_roundtrip(self, tmp_path):
        from music_pipeline.state import EvidenceEnvelope
        ev = EvidenceEnvelope(
            stage="capability_check",
            observations={"key": "value"},
            checksums={"audio.wav": "abc123"},
            notes="test notes",
        )
        p = evidence_path(tmp_path, "capability_check")
        write_evidence(tmp_path, "capability_check", ev)
        read_back = read_evidence(tmp_path, "capability_check")
        assert read_back.stage == ev.stage
        assert read_back.observations == ev.observations
        assert read_back.checksums == ev.checksums
        assert read_back.notes == ev.notes

    def test_evidence_envelope_defaults(self, tmp_path):
        from music_pipeline.state import EvidenceEnvelope
        ev = EvidenceEnvelope(stage="test_stage")
        p = evidence_path(tmp_path, "test_stage")
        write_evidence(tmp_path, "test_stage", ev)
        read_back = read_evidence(tmp_path, "test_stage")
        assert read_back.stage == "test_stage"
        assert read_back.observations == {}
        assert read_back.checksums == {}
        assert read_back.notes == ""


@pytest.mark.state
class TestNextState:
    def test_next_state_advances_pipeline(self):
        assert next_state(RunState.NEEDS_BRIEF, {}) == RunState.CAPABILITY_CHECK
        assert next_state(RunState.CAPABILITY_CHECK, {}) == RunState.RESEARCH
        assert next_state(RunState.RESEARCH, {}) == RunState.PLAN
        assert next_state(RunState.PLAN, {}) == RunState.CANDIDATES
        assert next_state(RunState.CANDIDATES, {}) == RunState.ARRANGE
        assert next_state(RunState.ARRANGE, {}) == RunState.RENDER
        assert next_state(RunState.RENDER, {}) == RunState.TECHNICAL_REVIEW
        assert next_state(RunState.TECHNICAL_REVIEW, {}) == RunState.AUDITION_PENDING

    def test_next_state_audition_pending_decisions(self):
        assert next_state(RunState.AUDITION_PENDING, {"audition_approved": True}) == RunState.DELIVERED
        assert next_state(RunState.AUDITION_PENDING, {"audition_pending_revision": True}) == RunState.REVISION
        assert next_state(RunState.AUDITION_PENDING, {}) == RunState.AUDITION_PENDING

    def test_next_state_render_revision(self):
        assert next_state(RunState.RENDER, {"needs_revision": True}, allow_revision=True) == RunState.REVISION


@pytest.mark.state
class TestAttemptTransition:
    def test_attempt_transition_basic(self, tmp_path):
        run_path = tmp_path / "run-test"
        run_path.mkdir(parents=True, exist_ok=True)

        run = {
            "state": RunState.NEEDS_BRIEF.name,
            "revision": 1,
            "brief": {"genre_or_tradition": "folk", "subject_emotional_journey": "long", "duration": 180,
                       "instrumental_vs_sung": "instrumental", "use": "research"},
            "evidence": {},
            "_path": str(run_path),
        }
        (run_path / "state.json").write_text(json.dumps(run))

        updated = attempt_transition(run_path, RunState.NEEDS_BRIEF, RunState.CAPABILITY_CHECK,
                                     {"cap_check": "pass"})
        assert updated["state"] == RunState.CAPABILITY_CHECK.name
        assert updated["revision"] == 2

    def test_attempt_transition_loads_persists(self, tmp_path):
        run_path = tmp_path / "run-test"
        run_path.mkdir(parents=True, exist_ok=True)

        run = {
            "state": RunState.CAPABILITY_CHECK.name,
            "revision": 2,
            "brief": {"genre_or_tradition": "folk", "subject_emotional_journey": "long", "duration": 180,
                       "instrumental_vs_sung": "instrumental", "use": "research"},
            "evidence": {"cap_check": "done"},
            "_path": str(run_path),
        }
        (run_path / "state.json").write_text(json.dumps(run))

        updated = attempt_transition(run_path, RunState.CAPABILITY_CHECK, RunState.RESEARCH,
                                     {"next_stage": "started"})
        assert updated["state"] == RunState.RESEARCH.name
        assert updated["revision"] == 3
        assert updated["evidence"]["cap_check"] == "done"
        assert updated["evidence"]["next_stage"] == "started"
