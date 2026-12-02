# English Controls Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans task by task. Each code slice is RED then GREEN; the final review is independent.

**Goal:** Enforce current English intake/duration choices and prepare honest lyric listening and controlled-vocal qualification.
**Architecture:** Add a version-2 brief alongside unchanged legacy brief reading. Reuse the coordinator and installed renderers; a separate listening module binds judgments to an exact take. Do not pretend an uninstalled controlled vocalist is implemented.
**Tech Stack:** Existing Python stdlib, pytest, local renderer, FFmpeg and installed ACE-Step adapter.
**Spec:** `docs/ENGLISH-CONTROLS-SPEC.md`

## Global Constraints
- English only now. Tamil, Hindi and Malayalam later, not tested in this change.
- Default long-form interval 240–300 seconds; historical frozen scalar durations remain exact.
- Separate subject/emotion, explicit male/female vocal choice; instrumental voice not applicable.
- No new app/model/voicebank download, cloud generation, paid fallback or voice cloning without the required approval.
- Original recordings, lyrics, diagnostics and exhausted repair budgets are retained.
- Music delivery filenames and plain-text metadata contract remain unchanged.

## Review Focus
- Legacy briefs with new fields must not silently discard those fields.
- New malformed, absent or contradictory intake must fail before creating a run or invoking an engine.
- Duration acceptance must use the interval while legacy exact-length runs still reject drift.
- A custom caption must not bypass the explicit vocal request; caption-only control must not claim verification.
- A changed take or incomplete/ASR/model-only judgment must not pass listening adjudication.

### Task 1: Enforced intake and musical duration
**Files:** contracts.py, cli.py, coordinator.py, engines/instrumental.py, engines/singing.py; add intake.py and test_english_controls.py; adapt test_cli.py's new-request fixture only.
**Interfaces:** validate_brief(dict)->dict preserves v2 subject/emotion/vocal_type/duration_range; require_current_brief(dict)->dict rejects new legacy requests; duration_matches(brief, seconds)->bool preserves legacy exact checks; collect_brief(input_fn)->dict produces explicit v2 settings.
- [ ] Write and run one failing v2 round-trip test, implement minimum normalization, run fast suite.
- [ ] Add rejection tests for missing/contradictory/unknown versions and ranges, prove RED, implement validation, run suite.
- [ ] Prove new requests require current intake before side effects; keep legacy load/resume valid. Add interactive CLI brief collection and safe exclusive output.
- [ ] Prove a v2 whole-bar score preserves selected tempo and fits the interval; use duration_matches in independent renderer/coordinator checks. Legacy tests stay unchanged.
- [ ] Prove singing requests carry all explicit choices including custom-caption cases and still mark voice outcome unverified. Do not run singing without musical intake.
- [ ] Run applicable tests, actual instrumental render and local-model path if safe. Commit only verified task files.

### Task 2: Exact-take listening evidence
**Files:** add music_pipeline/listening.py and tests/test_listening.py; wire CLI listening-pack and adjudicate commands.
**Interfaces:** prepare_review(run_path, output)->dict writes an exclusive immutable review packet bound to preview and lyrics hashes; record_review(run_path, event)->dict validates explicit human input and exact take without promoting music.
- [ ] RED/GREEN packet contains exact source/lyrics, unchanged raw ASR, pending lines and no human approval.
- [ ] RED/GREEN real attributable judgments persist; model/test events, incomplete references, stale audio or unknown lines cannot become accepted listening.
- [ ] RED/GREEN CLI execution and no-overwrite/path checks. Prepare the retained original's real packet without generating new music.
- [ ] Run full regressions and commit verified task files.

### Task 3: Controlled-vocal feasibility and pilot gate
**Files:** docs/ENGLISH-VOCAL-FEASIBILITY.md and docs/evidence/english-controls-verification.json.
**Interfaces:** Primary-source feasibility findings name exact runtime/bank, platform, rights and unknowns. Pilot remains blocked until actual voice choice, any required acquisition approval and real listening are available.
- [ ] Verify read-only research findings independently; record existing versus uninstalled resources.
- [ ] Document a maximum-two-candidate short pilot with exact remaining prerequisites. Do not reset old repair budgets.
- [ ] Obtain one fresh-context independent review of all changes; fix important findings with RED/GREEN and rerun the full suite.
- [ ] Exercise exact launch selection and publish a concise verified status. Do not claim all four stages complete while acquisition/generation/listening is blocked.
