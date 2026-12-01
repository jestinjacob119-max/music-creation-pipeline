# Adaptive Music Pipeline Implementation Plan

For execution: use executing-plans with strict test-first vertical slices. User approved the design at 01:01:35 IST, December 2, 2026. No repeated approval of the same design is needed; permission for any large acquisition is separate.

Goal: deliver an executable, reusable local pipeline, detailed small-model instruction package and real instrumental/sung WAV evidence, not a prompt-only system.

Architecture: Python standard-library coordinator and persistent JSON records around separately versioned local inference, instrumental and singing environments. Exchange validated JSON and WAV, never import the engines into one shared Python environment. Technical success, listening approval and publishing rights remain separate states.

Tech stack: Python 3.12+ standard library for coordinator/tests; existing music-production renderer and its setup config; existing LM Studio local Qwen3.5-9B GGUF; isolated qualified singing engine; FFmpeg for decoded WAV checks. No cloud fallback or paid calls.

Spec: docs/DESIGN.md, including its approved delivery addendum; docs/REQUIREMENTS.md.

## Global constraints

- All new artifacts live under `/Users/jestin/Desktop/OutPut/Music-Work`.
- Every completed piece has a unique folder with `music.wav`, `Description.md` and `Tags.md`.
- Both metadata files are UTF-8 plain text. Description: 170–190 whitespace-separated words; preserve the corrected exact filename `Description.md` and do not append `.txt`.
- Genre/subject/vocal/language/duration/use intake precedes ordinary composition. Acceptance-test briefs are predeclared test fixtures, not a guessed user request for a new song.
- Keep the existing working tools and shared model files intact. No global provider/model change, scheduled job, public upload, purchase or voice clone.
- Exact download manifests/licenses and supported environments precede large acquisition.
- No technical pass is an audition approval. Report every untested or unsupported route explicitly.
- Cleanup deletes only eligible manifest-owned, unreferenced, inactive cache/intermediate files. Never recursively purge shared Hugging Face caches or canonical assets.

## Review focus

1. Missing runtime assets after a prior successful doctor: fail closed, recover only a hash-matched owned original if present, never silently swap banks.
2. Malformed or malicious model JSON: schema/range/path validation, bounded repairs, never execute model-generated commands.
3. Interrupted or concurrent delivery: atomic staging/rename, existing pieces preserved, no false delivered state.
4. Unsupported tuning, tradition, lyric alignment or voice rights: explicit capability failure, not Western/TTS approximation.
5. Cleanup and upgrade paths: traversal, symlinks, stale references, active runs and modified assets must be protected.

## Task 1: Runtime and acquisition feasibility gates

Files: docs/evidence/runtime-inventory.json; docs/evidence/qwen9b-roundtrip.json; docs/acquisition/singing-manifest.json; docs/evidence/singing-probe.json; docs/PROGRESS.md.

Inputs: existing setup config, installed CLI help, model catalogue, exact upstream revision and checkpoint metadata.
Outputs: independently verified local identity, structured musical decision and resource observations; a real short sung WAV or an exact blocker; recoverable instrument renderer.

- [ ] Capture local tools, model identity and starting service state, without secrets.
- [ ] Rerun canonical renderer doctor. If a declared asset is missing, search known owned cache/canonical locations and compare exact expected SHA-256 before any restoration.
- [ ] Discover documented LM Studio CLI; estimate/load the existing 9B only under a named temporary identifier, with explicit context/GPU/TTL and loopback-only serving.
- [ ] Run a bounded real JSON music-decision request, validate pitch/rhythm/capability fields, retain actual request/response/latency and observed memory. Unload only this test model before heavy audio work.
- [ ] Resolve official singing source to a full commit; inspect declared Python/dependencies, selected weight files and separate license evidence. Save the exact names, revisions, LFS hashes and aggregate download bytes; present the manifest before acquisition.
- [ ] After acquisition approval, isolate/install the engine; generate a short original-lyrics vocal WAV, decode/probe it and evaluate actual singing/lyrics rather than claiming speech counts.
- [ ] Keep the broad integration gated until both core routes are viable. Record failures and alternatives honestly.

## Task 2: Contracts, state and exact delivery package

Files: music_pipeline/contracts.py, state.py, delivery.py; tests/test_contracts.py, test_state.py, test_delivery.py.

Interfaces: validate_brief(dict)->dict; validate_decision(dict, capabilities)->dict; create_run(root, brief)->Path; transition(run, expected_state, next_state, evidence)->dict; export_piece(source_wav, destination, description, tags, provenance)->Path.

- [ ] Write/run a failing test for one complete UTF-8 WAV+metadata export into a unique destination, checking `170 <= len(description.split()) <= 190` and exact filenames.
- [ ] Implement the smallest safe export; reject missing/non-WAV audio, empty/duplicate/irrelevant supplied tags, incorrect word count and an existing target.
- [ ] Add RED→GREEN tests for staging failure, traversal/symlink escape and preservation of the source and older deliveries.
- [ ] Add intake validation, explicit unsupported capabilities, atomic state writes and expected-state transitions one behavior at a time.
- [ ] Run the whole standard-library suite; record its actual command/count, not an estimated count.

## Task 3: Stage-focused knowledge and small-model instruction package

Files: instructions/MANUAL.md, instructions/stages/*.md, instructions/examples/*.json, knowledge/cards/*.json, docs/skill-integration.json; music_pipeline/knowledge.py; tests/test_knowledge.py.

Inputs: exact 37-skill discovery inventory, their actual source/rule/script prerequisites and licenses, approved conflict precedence.
Outputs: every skill's disposition with actual stage, relevant rule, dependency and test; compact retrieval context, not 37 full prompts.

- [ ] Confirm the inventory count programmatically and inspect actual applicable source bodies/entrypoints.
- [ ] Give all 37 entries an explicit integration disposition. Repair absent local references in the new package rather than pretending absent scripts exist or overwriting upstream skills.
- [ ] Implement validated knowledge cards and scoped retrieval with source/rights/confidence/exception fields, demonstrated by a real primary-source study and original exercise.
- [ ] Provide intake, form/emotion, candidate, harmony/groove, arrangement, performance, lyric/prosody, render, review and repair instructions with schemas and worked examples.
- [ ] Add tests for genre-aware conflict handling, unsupported traditions, invalid citations, untrusted source text and deterministic context limits.
- [ ] Run same-model/same-brief/same-assets assisted and unassisted probes. Preserve actual results and do not infer a quality victory without evidence.

## Task 4: Audio adapters and end-to-end genre evidence

Files: music_pipeline/engines/instrumental.py, singing.py, fish.py, local_llm.py; music_pipeline/cli.py, __main__.py; tests/test_engine_contracts.py, test_cli.py; examples/briefs/*.json; docs/evidence/*.json.

Interfaces: each adapter consumes a validated run-owned spec and returns paths plus explicit capability/format/source provenance. Local LLM HTTP accepts loopback only by default and never runs returned code. Separate original and derived stems.

- [ ] Read the existing renderer builder/schema and canonical setup config before adapter code.
- [ ] RED→GREEN a bounded accepted musical plan → renderer JSON → actual decoded WAV tracer bullet; retain score/MIDI and identity provenance.
- [ ] Implement qualified singing WAV output with fixed lyrics, explicit seed/length/settings, original written lyrics and no claim of exact note control.
- [ ] Keep Fish optional/research-scoped; use its existing environment and a run-owned output directory. No real-person cloning or unapproved cross-model conditioning.
- [ ] Add short orchestral, jazz, electronic and folk test briefs using appropriate tested available sounds and label any approximation. Render/listen/check actual files.
- [ ] Render a four-minute instrumental and four-minute sung test, validate continuity/length/ending/lyric evidence. If a route fails, leave its acceptance criterion unmet.
- [ ] Generate descriptions grounded in accepted score/engine evidence; validate word count and plain-text tags through the real export function.

## Task 5: Novelty, feedback learning, upgrade and safe cleanup

Files: music_pipeline/novelty.py, learning.py, versions.py, cleanup.py; tests/test_novelty.py, test_learning.py, test_versions.py, test_cleanup.py; knowledge/preferences.json; versions/active.json.

Interfaces: motif_similarity(candidate, collection)->bounded report; record_feedback(run, feedback)->event; choose_preferences(brief, history)->traceable decisions; promote(candidate_version, gate_report)->active manifest; rollback(version)->manifest; cleanup_plan(run_manifest)->paths/reasons; apply_cleanup(plan)->verified results.

- [ ] RED→GREEN copied/transposed/retimed motif fixtures while marking limited comparison scope and avoiding infringement conclusions for common cadences.
- [ ] RED→GREEN a real preference event affecting a scoped next-run choice, with provenance and no silent model training.
- [ ] RED→GREEN version staging, rejected bad upgrade, atomic promotion and rollback/reproduction evidence; feedback survives rollback.
- [ ] RED→GREEN manifest ownership, shared assets, input/final/stem/knowledge protection, active-run/concurrent-run locks, symlinks/traversal and interrupted cleanup.
- [ ] Default cleanup to dry-run until the exact owned deletion plan passes tests; remove only genuinely disposable work from completed runs.

## Task 6: Qualification, reusable skill and final handoff

Files: README.md, Start.command, Test.command; docs/ACCEPTANCE.md; docs/FINAL-REPORT.md; docs/final-manifest.json; active-profile music-creation-pipeline skill (authored only after real integration).

- [ ] Run all unit/integration suites and independent decoding against every delivered WAV; aggregate exact counts programmatically.
- [ ] Obtain one fresh independent whole-project review including rights/safety/false-quality-pass risks. Reproduce and test important fixes before shipping.
- [ ] Install a progressive-disclosure coordinator skill in active profile tessa only, pointing to the durable project and qualified routes; verify its registration.
- [ ] Rerun delivered launch/test commands and inspect final external service state. Stop only resources started for this work.
- [ ] Publish a reconciled capability/acceptance matrix with real evidence paths. Mark subjective listening pending where no human approved it.
- [ ] Update relevant procedural skills for actual discovered pitfalls. Deliver WAV examples, manual and compact final report from Music-Work. Never call the whole approved scope done with failed gates.

## Execution decision

Use native inline implementation plus a final independent reviewer. The user's design approval and broad implementation delegation cover this low-stakes execution-method choice; do not require another approval form for the same design. Large acquisitions and security-sensitive/external side effects retain their separate gates.
