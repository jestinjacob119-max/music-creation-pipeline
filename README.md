# Local Music Creation Pipeline

Private research repository for Jestin's existing Mac. The current local software release is `ready-local-20261211-v10` (relocated under `/Users/jestin/Desktop/OutPut/Music_Works/Music-Work`); see `docs/CURRENT-STATUS.md` for its exact qualification and unresolved outcomes. The default CLI has actually taken a local 9B response through validation, an editable instrumental score, rendering, independent decoding and a WAV review package. This is not a fully qualified artistic-production system.

## What works, and what does not

- Instrumentals: qualified compiler routes for `orchestral`, `jazz`, `electronic` and `folk`; 12TET, 4/4, 48 kHz stereo. These are limited arrangements using the installed bank or synths, not claims of genre mastery. Other traditions and locked controls fail explicitly rather than being silently approximated.
- Vocals: an offline research-only ACE-Step route generated actual verse/chorus singing in English (`en`) and supports `en`, `hi` (Hindi), and `ta` (Tamil) requests. The 60-second English fixture had zero ASR word edits across 55 supplied words. Both four-minute English WAVs decoded, but exact long-form lyrics failed: 10 edits in the first take, 90 in the repair. Keep the first take; the bounded repair is rejected. Non-English (`hi`/`ta`) renders skip English-only Whisper ASR (`UNVERIFIED_NON_ENGLISH_ASR`) and require human listening. ASR and pitched-vocal corroboration are diagnostics, not listening approval.
- Exact note/syllable-controlled singing, commercial clearance, arbitrary languages/tunings and human-certified musical quality are not qualified. Fish speech is optional and is never a substitute for singing.
- Context retrieval, validated choices, run resume, targeted revisions, explicit operator approval, attributable preferences, a declared five-item score comparison corpus, version snapshots/rollback and manifest-only cleanup are implemented. Preferences are workflow choices, not model retraining. The comparison set is finite and not a worldwide copyright search.
- No cloud generation, paid fallback, public upload, voice cloning, provider-default change or scheduled service is performed.
- Current v5 new orchestral runs use a deterministic measured-palette projection with up to eight parts and section-dependent roles. Other qualified routes and legacy runs retain their recorded behavior. Separate bounded motif and PLAN calls are implemented; PLAN follows the motif clock and is not the complete independent specialist chain. Full timbre/articulation coverage, automatic source/audience learning, automatic post-delivery cleanup and musical/listening acceptance remain incomplete. See `docs/CURRENT-STATUS.md`, `docs/MEASURED-ORCHESTRATION.md` and `docs/SESSION-AUDIT.md`.

## Entry points

Working checkout:

`/Users/jestin/Desktop/OutPut/Music_Works/Music-Work/Music-Creation-Pipeline/.worktrees/ready-local`

Run these from that directory. `Start.command` uses a verified active snapshot in `Music-Work/Versions` if one has been explicitly activated; otherwise it uses this checkout. No-argument launch prints help and starts no service.

```sh
./Start.command --help
./Test.command
./Quality.command
```

The default test suite includes the real project-local Ruff/mypy gate and its failure canaries. `Quality.command` runs that gate alone, covering released Python sources in `music_pipeline`, `scripts`, `tests`, and `deliver_song.py`, with both retained regional experiments explicitly excluded. It checks untyped function bodies but does not claim every JSON boundary is strictly typed. See `docs/QUALITY.md`.

Tests are deliberately offline/fast by default. Real integrations are explicit:

```sh
MUSIC_REAL_AUDIO=1 ./Test.command
MUSIC_REAL_AUDIO=1 MUSIC_REAL_MODEL=1 ./Test.command
MUSIC_REAL_SINGING=1 ./Test.command tests/test_real_singing.py
```

The model test needs the already installed local model served first. Do not download another one. These exact local CLI commands were exercised; a full GGUF pathname was not accepted as a load key by this installed CLI, so use the actual catalogue key:

```sh
lms load qwen3.5-9b-uncensored-hauhaucs-aggressive --identifier music-pipeline-completion-9b --context-length 8192 --gpu max --ttl 900 -y
lms server start --port 1234 --bind 127.0.0.1
lms ps
```

Stop only resources started for the task, after the model-dependent phase and before a large singing job:

```sh
lms unload music-pipeline-completion-9b
lms server stop
```

The pipeline itself owns no persistent daemon. No Stop.command is needed for its CLI. Leave unrelated LM Studio models/services alone.

## Current intake and duration controls

New requests require `schema_version: 2`, separate `subject` and `emotion`, and explicit `vocal_type` (`male` or `female` for sung/mixed, `not_applicable` for instrumentals). A missing choice fails before creating the run. English (`en`), Hindi (`hi`), and Tamil (`ta`) are enabled for sung/mixed lyrics; other languages (such as Malayalam) remain deferred. Caption conditioning forwards the requested vocal type and language name but is not verified voice control or cloning consent.

Use the interactive intake to ask and confirm the settings:

```sh
./Start.command brief --output /Users/jestin/Desktop/OutPut/Music_Works/Music-Work/my-brief.json
```

Its default range is 240–300 seconds. `duration` is a target inside `duration_range`, not an exact cutoff. The instrumental compiler selects whole phrases at the selected tempo within that interval. An impossible range/tempo combination fails rather than stretching audio or padding silence. Natural musical completion still requires listening. Explicit short fixtures may provide a shorter range; they do not qualify long-form vocals.

Historical scalar-only briefs stay readable/resumable with their original exact-duration checks. They cannot start a new request until the separate intake is explicitly supplied. Do not rewrite existing run briefs to migrate them.

## New instrumental and resume

Use a settled brief, not a genre guessed from the title. Example fixtures are research demonstrations, not an assumed new user commission.

```sh
./Start.command new --brief configs/example-brief.json --stop-after plan
./Start.command new --brief configs/example-brief.json
./Start.command status --run /absolute/path/to/the/returned/run
./Start.command resume --run /absolute/path/to/the/returned/run
```

`--choices path.json` accepts an explicitly supplied, validated musical choice instead of calling 9B. Its receipt labels that fact; it is not evidence of a model round-trip. Supplied choices are eight MIDI pitches in 60..84, 4..8 allowed chords, a qualified rhythm identifier, and a development operation. Tools compute timing and pitch spelling. Frozen brief/choices cannot be silently changed on resume.

Every normal run ends at `AUDITION_PENDING`, never automatically at `DELIVERED`. Its review folder contains exact `music.wav`, `Description.md` (170–190 plain-text words), `Tags.md` (plain comma-separated descriptors), and `production.json`. Scores, MIDI, lyrics, source receipts and relevant stems remain available for revision.

## Singing

Use a version-2 brief with separate subject/emotion, explicit male/female `vocal_type`, `duration_range`, `instrumental_vs_sung: sung`, `lyrics_language` (`English`/`en`, `Hindi`/`hi`, or `Tamil`/`ta`) and `use: research`. Supply original written lyrics with section labels. The coordinator does not silently invent missing lyrics or use a reference identity.

```sh
./Start.command new --brief /absolute/path/to/sung-brief.json --lyrics /absolute/path/to/original-lyrics.txt
```

All 27 pinned runtime assets and helper identities are checked before native initialization. A missing/changed asset fails without acquisition or fallback. Caption/lyrics conditioning is approximate; `lyric_fidelity` and unsupported exact alignment remain in the receipt.

## Targeted revision and listening approval

```sh
./Start.command revise --run /absolute/path/to/run --choices /absolute/path/to/revised-choice.json --reason 'Replace only the motif after listening feedback'
./Start.command resume --run /absolute/path/to/run
```

A changed take uses `preview-r2`, etc., while preserving the first take and invalidating its acceptance gates. A lyric revision uses `--lyrics` instead. Do not change frozen user controls to make a failed take pass.

Prepare a local exact-take lyric packet without generating new music:

```sh
./Start.command listening-pack --run /absolute/path/to/run --output /Users/jestin/Desktop/OutPut/Music_Works/Music-Work/my-listening-review
./Start.command adjudicate --run /absolute/path/to/run --event /absolute/path/to/actual-listening-declaration.json
```

The packet keeps the full original lyrics, numbered lines and raw ASR failures. The template contains no reviewer or pre-approved verdicts. The operator supplies only actual listening, bound to the exact audio/lyrics hashes and take. `asr_error` is distinct from `singing_error` and `uncertain`; incomplete lines never count as a complete lyric pass. New version-2 sung releases require complete matching lyric, voice, phrasing and ending declarations before separate final approval. A review is an operator attestation, not authenticated identity or automatic delivery. Revisions invalidate its pointer. Legacy packages use retained qualification hashes rather than rewriting their frozen state.

Only after an actual attributable human review, complete a copy of `configs/approval-template.json` with the review decision and applicable rights status:

```sh
./Start.command approve --run /absolute/path/to/run --evidence /absolute/path/to/actual-human-approval.json
```

The template is intentionally not approval. Never fill it with a model judgment, ASR result or invented listener. The operator interface records a declared attestation; it does not independently authenticate a person's identity. Successful approval creates a separate final package and does not overwrite the review copy. A unit test's synthetic approval event is only a contract fixture, not Jestin's listening approval.

## Feedback, comparison and maintenance

```sh
./Start.command feedback --event /absolute/path/to/attributable-feedback.json
./Start.command cleanup --run /absolute/path/to/owned-manifest-root
./Start.command cleanup --run /absolute/path/to/owned-manifest-root --apply
```

Feedback fields are illustrated in `configs/feedback-template.json`. Only approved, matching-genre, qualified values may affect the next model-generated choice. Test events are excluded by default, and user locks take precedence. No actual human feedback has been invented for qualification.

Cleanup requires a verified ownership manifest, unchanged retained files, no references, inactivity and a matching dry-run plan. Without that manifest, it refuses; it is not a recursive disk cleaner. Shared Hugging Face stores, canonical assets, sources, licenses and revisions are not disposable.

Version primitives live in `music_pipeline.versions`: `stage_version`, `verify_version`, `promote`, `rollback`, `active_root`. Promotion binds a real passing test report to the staged digest. The launcher test actually executes A, B and rolled-back A, and rejects a modified snapshot. Promotion does not establish artistic improvement; compare a preserved baseline and held-out briefs before recommending an upgrade.

## Current English improvement evidence

`docs/ENGLISH-CONTROLS-SPEC.md`, `docs/reviews/english-controls-review.md` and `docs/ENGLISH-VOCAL-FEASIBILITY.md` distinguish implemented software controls from the still-uninstalled controlled vocalist and unresolved listening. Current-run evidence is retained in `/Users/jestin/Desktop/OutPut/Music_Works/Music-Work/Tests/English-Controls-9252172594/`. Historical `docs/final-manifest.json` remains the old qualification inventory and must not be rewritten as the new release manifest.

## Evidence and operating manual

- `instructions/MANUAL.md`, `instructions/stages/`, `instructions/examples/`: bounded model-agnostic stage instructions and examples.
- `docs/skill-integration.json`: exact 37-source disposition and runtime caveats, not 37 installed audio engines.
- `docs/evidence/connected-cli-9b.json`: actual default 9B-to-coordinator result.
- `docs/evidence/current-audio-model-suite.json`: actual audio/model regression output.
- `scripts/verify_qualification.py`: independently decode/hash the selected nine qualification packages; it performs no inference or audition.
- `docs/ACCEPTANCE.md` and `docs/FINAL-REPORT.md`: reconciled acceptance, review, remaining limitations and delivery paths when the final handoff is written.

The canonical renderer config is `~/.music-skill/local-config.json`; the existing libraries are reused. Mac-only atomic publication was qualified on this host. Never infer Windows/Linux support from the use of Python.

## Private GitHub workflow and assets

Source history and the improvement backlog live here. Verified historical final orchestra WAVs and editable score/MIDI companions are attached to the private research release, not committed as large Git blobs or metered LFS objects. Model weights, caches, private profiles and raw test renders are excluded. See `docs/GITHUB-WORKFLOW.md`, `docs/ASSET-POLICY.md` and `THIRD_PARTY_NOTICES.md`. Hosted Actions is disabled at the repository level to respect the free-only requirement; no hosted CI pass is claimed.
- [Current status](docs/CURRENT-STATUS.md)
- [Open improvement backlog](docs/ROADMAP.md)
- [Private research release and music downloads](https://github.com/jestinjacob119-max/music-creation-pipeline/releases/tag/local-v5-20261203)

Publication verification: both final WAVs, the 58-file editable companion archive and the asset manifest are uploaded. All four GitHub asset digests match local SHA-256; the small uploaded companions were independently downloaded and checked. This is selected project backup, not all large local files.
