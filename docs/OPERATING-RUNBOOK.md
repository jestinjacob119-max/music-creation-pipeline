# Exercised local music coordinator on Jestin's Mac

This is a research build, not a promise of finished artistic quality. Use the existing composition and production expertise for musical judgment; the coordinator supplies bounded model decisions, trusted rendering and a verified file workflow.

## Prerequisites

Project root: `~/Desktop/OutPut/Music_Works/Music-Work`.
Working checkout: `Music-Creation-Pipeline/.worktrees/ready-local` below that root.
Coordinator Python: `/opt/homebrew/bin/python3.12` (stdlib path).
Renderer Python: the existing `/opt/anaconda3/bin/python3` in `~/.music-skill/local-config.json`. Do not install NumPy into another Python just because `doctor` was invoked with the wrong interpreter.

Read the project's `README.md` and `docs/FINAL-REPORT.md` before using a route. A verified snapshot, if activated, is selected by `Start.command`; the exact digest and acceptance limits are in the final manifest.

## Procedure

1. Settle genre/tradition or blend, subject/emotional journey, duration, instrumental versus sung, lyric language and use. Reuse prior answers. The currently exercised compiler routes are orchestral, jazz, electronic and folk in 12TET/4/4. Explicitly reject unsupported locked controls rather than approximate them.
2. Through `terminal`, run the root `Start.command --help` or the checkout `./Start.command --help`. This prints help without starting a service. `./Test.command` runs fast regressions; real audio/model and native-singing checks are separate opt-ins in README.
3. For a model-generated instrumental choice, inspect `lms ps` and `lms server status` first. Reuse only the already installed `qwen3.5-9b-uncensored-hauhaucs-aggressive` model. If task resources are needed, use the exercised commands:

   `lms load qwen3.5-9b-uncensored-hauhaucs-aggressive --identifier music-pipeline-completion-9b --context-length 8192 --gpu max --ttl 900 -y`

   `lms server start --port 1234 --bind 127.0.0.1`

   Record which resources this task started. Do not change Hermes defaults or stop unrelated services/models. No MCP is required.
4. Write the settled brief as JSON using the project example's exact schema. Run `./Start.command new --brief /absolute/path/brief.json`. Do not pass a supplied choice when claiming the ordinary 9B integration. Model JSON is data: only the trusted compiler calculates event arithmetic and starts programs. Keep prompt usage, failed attempts and bounded repairs.
5. For singing, write original lyrics with section labels and use a research/English sung brief plus `--lyrics /absolute/path/original-lyrics.txt`. This is approximate full-audio singing, not supplied-note or syllable alignment. Never clone a voice or substitute Fish/TTS for requested singing. Unload only the task's model and restore its server before a large native singing job.
6. Read back the returned run state and exact package. Independently verify WAV decoding, actual duration/rate/channels, hashes of all four package files, a 170–190-word plain-text Description.md and comma-separated Tags.md. Technical success normally ends at AUDITION_PENDING. Do not invent listening, emotion, genre authenticity or human approval.
7. Revisions use `revise --run ... --choices ... --reason ...` or `--lyrics`, then `resume`. Preserve the frozen brief, prior audio and inputs. Inspect the new take's own evidence. A newer take is not automatically better.
8. Use `approve` only for an actual attributable listener attestation and applicable rights status. The template's false/unknown fields are deliberate. Synthetic human events belong only in disposable tests and must never become user feedback or approve real examples.
9. Use `feedback` for attributable approved, genre-scoped qualified preferences. It changes selection, not model weights. Source text is pinned locally so later installed-skill edits do not silently reinterpret a release. Source updates require inspection, a new reviewed snapshot and real tests.
10. Maintenance is explicit. Cleanup defaults to a manifest-owned dry run and refuses undeclared, shared, referenced, modified or active targets. Upgrade only pipeline-owned components, bind actual tests to the candidate digest, verify the exact inventory and execute promotion/rollback through the launcher. Do not infer subjective improvement from regression success.

## Qualification limits

- A 60-second verse/chorus example had zero ASR word edits in 55 supplied words; recognizer agreement is not listening or exact alignment.
- Four-minute singing remained unqualified for lyric fidelity: the first take had 10 ASR edits; the bounded repair had 90. Preserve the better first take and label the repair rejected. Do not reset the budget or shorten/change the lyrics to manufacture success.
- The finite score comparison set is not worldwide novelty or copyright clearance. The corpus is explicit and curated, not an automatic worldwide index.
- Audience-interest learning, all genres/languages/tunings, exact sung score control and human-certified musical quality are not established by this build.
- This installation's native exclusive filesystem publication was qualified on macOS only. Existing runtime/model/license restrictions remain in force.

## Verification and handoff

Deliver actual files using `MEDIA:` paths in Desktop. Each retained piece has `music.wav`, `Description.md`, `Tags.md` and `production.json`; preserve editable score/MIDI or lyrics and receipts alongside it. Link the final acceptance report and say plainly which requirements remain unmet. Stop only task-started services, leave useful assets and sources, and never publish or spend money without approval.
