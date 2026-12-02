# Local Music Creation Pipeline: research handoff

Date: December 2, 2026. Owner: Jestin. Profile: tessa.

## Result

A working local research build is delivered, with real instrumental and singing WAV evidence. The full original musical-quality scope is NOT accepted. The remaining substantive blockers are long-form lyric fidelity, exact score-controlled singing, genuine human musical approval, and unqualified breadth such as all traditions/languages and audience-interest learning.

The ordinary local 9B entry point was exercised without a supplied-choice bypass. It returned a 26-second, independently decoded WAV package and AUDITION_PENDING. Current native/audio/model regressions were exercised in two memory-bounded runs: 153 passed plus one deliberate native-singing skip in the first; the separate native-singing test passed in 98.71 seconds. Thus all 154 tests were exercised, with 87 subtests recorded separately. Technical test success is not artistic success.

## Open or deliberately limited

- The first four-minute song has 10 ASR word edits. The second, bounded repair has 90. Both are retained; the newer, worse repair is rejected. The repair budget is exhausted, not silently reset.
- The retained 60-second verse/chorus example has zero ASR edits over 55 supplied words. A fresh native repeat decoded successfully but had four ASR edits, so word-perfect repeatability is not established. ASR and pitched-vocal corroboration are fallible diagnostics, not listening or supplied-note alignment.
- No real output has human audition approval. Approval tests used clearly synthetic events inside disposable fixtures, not Jestin's voice or judgment.
- Four instrumental compiler routes, 12TET/4/4 and approximate English research singing were exercised. Unknown locked capabilities fail explicitly rather than falling back to a familiar genre or spoken TTS.
- Novelty is relative to an explicit five-item score corpus. Preferences change bounded workflow choices, not foundation-model weights. Corpus expansion and audience research remain deliberate work, not a hidden autonomous service.
- Cleanup is manifest-only and dry-run by default. Broad shared-cache deletion and automatic manifest production are not claimed.
- Research use does not establish commercial clearance. No voice was cloned, nothing was publicly uploaded, and no paid or cloud generation was used.

## Start and verify

Root entry point: `/Users/jestin/Desktop/OutPut/Music-Work/Start.command`.
Root fast tests: `/Users/jestin/Desktop/OutPut/Music-Work/Test.command`.

The working checkout is `/Users/jestin/Desktop/OutPut/Music-Work/Music-Creation-Pipeline/.worktrees/completion`, branch `feature/music-pipeline-completion`. README and OPERATING-RUNBOOK describe exact inputs, model startup, resume, revision, feedback, explicit approval, safe cleanup and version primitives. The launcher prints help when called without arguments, and uses a verified active snapshot if one has been explicitly activated. A snapshot is a code/data checkpoint, not musical promotion; activation evidence and its digest belong in `docs/evidence/release-promotion.json` when present.

Coordinator Python is `/opt/homebrew/bin/python3.12`; the renderer uses its existing configured Python, `/opt/anaconda3/bin/python3`. The first direct doctor probe with the coordinator interpreter lacked NumPy. Running doctor with the renderer interpreter passed; no extra environment was installed. The installed LM Studio CLI also required its catalogue model key rather than a GGUF pathname. Both corrected commands were exercised and documented.

All task-owned model/server resources were returned to their originally stopped state. The native singing test ran after unloading the 9B model, avoiding unnecessary memory contention.

## Retained qualification packages

These are the selected nine qualification packages, not a count of every historical test file. Every listed package was independently decoded, sample-checked and hashed; its metadata was checked on the exact target. All remain audition-pending, including technically valid files with lyric failures.

| Package | Duration | Description words | Folder |
|---|---:|---:|---|
| jazz | 26.0 s | 178 | `/Users/jestin/Desktop/OutPut/Music-Work/Tests/Qualification-90f4c3c778/jazz/runs/run-c04c9e775db3/preview` |
| electronic | 26.0 s | 178 | `/Users/jestin/Desktop/OutPut/Music-Work/Tests/Qualification-90f4c3c778/electronic/runs/run-c7bde49eaa9f/preview` |
| folk | 26.0 s | 178 | `/Users/jestin/Desktop/OutPut/Music-Work/Tests/Qualification-90f4c3c778/folk/runs/run-bd5f42a5740e/preview` |
| instrumental-four-minute | 240.0 s | 178 | `/Users/jestin/Desktop/OutPut/Music-Work/Tests/Qualification-90f4c3c778/instrumental-four-minute/runs/run-8458d9354726/preview` |
| sung-four-minute-first | 240.0 s | 180 | `/Users/jestin/Desktop/OutPut/Music-Work/Tests/Qualification-90f4c3c778/sung-runs/run-b68b00c3ccc2/preview` |
| verse-chorus | 60.0 s | 180 | `/Users/jestin/Desktop/OutPut/Music-Work/Tests/Qualification-90f4c3c778/verse-chorus-60s` |
| sung-four-minute-repair-rejected | 240.0 s | 180 | `/Users/jestin/Desktop/OutPut/Music-Work/Tests/Qualification-90f4c3c778/four-minute-sung-repair-02` |
| orchestral-paired-A | 26.0 s | 177 | `/Users/jestin/Desktop/OutPut/Music-Work/Tests/Qwen9B-Paired-584f227e52/A` |
| orchestral-paired-B | 26.0 s | 177 | `/Users/jestin/Desktop/OutPut/Music-Work/Tests/Qwen9B-Paired-584f227e52/B` |

A separate ordinary-default-CLI package is identified in `docs/evidence/connected-cli-9b.json` and `connected-cli-target-verification.json`. Its audio SHA-256 is `84d1e0f3df93e305112ec9f3b82371d24eae422b4d51dfc6a7f5f3c054fd5e8a`.

Each selected folder contains exact music.wav, Description.md, Tags.md and production.json. Editable scores/MIDI, original lyrics, source receipts and useful stems are retained in the associated run/engine folders. No generic filename overwrote another take.

## Review and durable guidance

The independent review returned no required changes; parent regression probes found and closed final-package-resume and unlisted-version-file gaps that it missed. Details are in `docs/reviews/final-independent-and-parent-review.md` and `docs/evidence/parent-final-regressions.json`.

The source integration contains 37 pinned local source versions with original identities and rights caveats. A live skill edit no longer invalidates an old release or silently changes its interpretation. The existing music-production skill was extended with `references/local-pipeline.md`, not replaced by an isolated competing composition prompt.

Historical rejected handoffs and the old in-progress long-form record remain as history. This report, ACCEPTANCE.md, final-* evidence and final-manifest.json supersede those progress assertions without deleting failed attempts.

## Rulings and scope

1. Preserve the better long-song take and report lyric failure instead of spending more on blind full-song retries. Cost: word-perfect four-minute singing remains unmet.
2. Separate artistic acceptance from decode/ASR/regression checks. Cost: real user audition is still required.
3. Pin source versions locally rather than reverting someone else's live skill update. Cost: future knowledge updates require reviewed snapshots and tests.
4. Refuse changed or undeclared snapshot inputs and changed final packages. Cost: integrity failures require an explicit repair/new version, never silent reuse.

This handoff is usable for local research now. It is not represented as completion of every creative ambition in the original request.
