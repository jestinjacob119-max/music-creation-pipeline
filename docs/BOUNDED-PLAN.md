# Bounded PLAN execution

Status: bounded executable subset, not complete specialist integration. Activation state is recorded in the root operator ledger and Versions/active.json; the verification checkpoint below is historical.

## Executed behavior

New model-origin instrumental runs execute the existing motif/choice request followed by a separate local PLAN request. PLAN consumes the complete `instructions/stages/plan.md`, the authored `instructions/examples/plan.bounded.json`, the bounded executable schema and a stage/style-filtered knowledge packet. Receipts retain the exact request, raw failures, source hashes, omissions, actual server usage and validated output.

The general manual envelope is not the executable wire schema. This deliberately narrow adapter returns only:

- `section_weights`: four integers in 1..4, for opening, contrast, return and ending.
- `high_point`: one of those sections, translated into section-specific note velocities.
- `ending`: `taper` or `held_release`, translated into ending note velocities.
- `reason`: one bounded line, retained as data, never executed.
- `source_ids`: unique relevant identifiers present in the supplied packet.

Tools preserve the already computed tempo, whole-score duration and release tail. A largest-remainder allocator distributes complete four-bar phrases for normal long-form clocks; short engineering fixtures may have one-bar units. Planned section starts and note performance differ in the actual rendered score, not merely its metadata. These controls do not establish orchestral richness, exact articulation, a satisfactory musical ending or perceptual improvement.

PLAN currently runs after the motif fixes the clock. The provisional PLAN state before CANDIDATES is still a pre-inference checkpoint. This is not the full intended plan-to-motif-to-harmony-to-arrangement-to-performance-to-review chain. Independent harmony, arrangement, performance and review inference are still open work.

## Resume and compatibility

The coordinator reserves a canonical run-owned PLAN job before inference. One attempt and at most two validation repairs share its fixed budget. A failed or interrupted job cannot silently create a new budget on resume. Accepted receipts are hash-bound to the frozen brief, their original accepted choice and recorded controls; later resume verifies them even at the pre-render checkpoint.

Existing runs are not silently migrated. Explicit supplied-choice routes do not claim model PLAN execution. Explicit targeted choice revisions retain the relative form controls and their original-choice provenance, recomputing the clock in tools without another model call. This reuse is a deliberate bounded behavior, not a new PLAN judgment on the revision.

`--stop-after render` stops at the RENDER state before audio rendering. `--stop-after plan` retains its earlier pre-inference behavior. In the working checkout, the public module CLI is:

```sh
/opt/homebrew/bin/python3.12 -B -m music_pipeline new --brief /absolute/settled-brief.json --stop-after render
/opt/homebrew/bin/python3.12 -B -m music_pipeline resume --run /absolute/run
```

`Start.command` selects the hash-verified active snapshot from Versions/active.json. A working-checkout change is not active until its exact combined candidate passes the separate promotion procedure.

## Verification checkpoint, December 3, 2026

Evidence root: `/Users/jestin/Desktop/OutPut/Music-Work/Tests/Nine-Fixes-20261203-668e5ede`.

- New PLAN behavior and coordinator budget tests were observed RED before implementation, then GREEN.
- Real Ruff and mypy: PASS over 61 released Python files, unchanged source identity.
- Fast suite: 200 passed, 9 skipped, 134 subtests.
- Actual audio plus existing local-model gates: 208 passed, 1 skipped, 134 subtests in 118.32 seconds. Native singing is the intentionally skipped gate.
- Separate ordinary CLI, without supplied choices: one actual 9B choice attempt and one actual 9B PLAN attempt, then a decoded 25.333333-second stereo 48-kHz PCM24 WAV with a 178-word description and unchanged resume. Requested engineering range was 24–30 seconds. PLAN used 1,645 prompt tokens and 75 completion tokens as reported by the server.
- The actual score had changed section boundaries and note performance in all three tracks while retaining its clock. Evidence: `actual-plan-cli/verification.json`.
- A verification-harness exact-float assertion initially failed on the ffprobe six-decimal duration versus the fractional score clock. The independently measured difference was 0.00000033333333249174757 seconds. Verification resumed against the same audio with a one-sample tolerance; no rerender or new inference was used to repair the harness.
- Task-owned local model and loopback server were stopped after verification. No downloads, vocal generations, voice cloning, publication, listening approval or default-version change occurred.

Fresh-context review is now adjudicated in `docs/reviews/plan-tracer-review.md`: none of its nine claimed production defects reproduced; six additional preserved-behavior tests pass. Current static scope is 62 Python files, and the fast suite is 206 passed/9 skipped/134 subtests. The preceding actual model/audio numbers remain the earlier checkpoint, not a newly repeated run. Technical evidence is not musical acceptance, all-specialist execution or completion of the nine-fix request.
