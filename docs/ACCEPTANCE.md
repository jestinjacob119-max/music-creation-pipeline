# Acceptance matrix, December 2, 2026

Overall: WORKING RESEARCH BUILD, NOT FULL-SCOPE MUSICAL ACCEPTANCE.

Current long-form duration requirement, amended by Jestin at 21:43:04 IST on December 2, 2026: **4–5 minutes (240–300 seconds), not exactly four minutes**. “Four-minute” entries below describe the retained historical fixtures at the lower end of this range. They do not impose an exact-four-minute requirement on future pieces or waive the unresolved lyric/listening gates. No existing WAV or frozen run brief was changed.

| Requirement | Result | Evidence / boundary |
|---|---|---|
| Actual instrumental WAV, not only score/prompt | PASS | Orchestral, jazz, electronic and folk render paths; nine selected packages independently decoded |
| Actual sung verse and chorus | PASS, NARROW | English research route; original 60s fixture: zero ASR edits / 55 supplied words; fresh native repeat: four ASR edits, so repeatable exact lyrics are not established |
| Four-minute instrumental | TECHNICAL PASS | 240.0s delivered WAV; the first tail-release failure was preserved and a real resumed render passed |
| Four-minute sung audio | TECHNICAL PASS ONLY | Both 240.0s files decode; this is not lyric or musical acceptance |
| Four-minute exact lyric fidelity | UNMET | First take: 10 ASR edits; bounded repair: 90. Retain the first, reject the repair |
| Exact supplied-note/syllable singing | UNSUPPORTED | Explicit capability failure; no TTS replacement |
| All genres, traditions, languages and tunings | PARTIAL | Any declared direction can be captured; only four compiler routes and English approximate singing were exercised |
| Originality, emotional effect and meaningful musical complexity | NOT ESTABLISHED | Score decisions/development exist, but no genuine human listening feedback or worldwide originality test |
| Existing expertise integrated | PASS AS REFERENCE | Exact 37-source inventory, bounded cards, pinned local source versions, explicit dispositions; not 37 operational engines |
| Small-model assistance | PASS, BOUNDED CHOICES | Actual loopback 9B default CLI to verified WAV, plus matched assisted/unassisted experiment. No superiority or arbitrary-note competence claim |
| Sourced study | PASS, NARROW | Rights-documented OpenScore passage and retained observations; no automatic research daemon |
| Feedback learning | VERIFIED MECHANISM | Attributable approved genre-scoped values change a compiled score. Synthetic test events excluded by default; no fabricated user feedback |
| Audience-interest learning | NOT ESTABLISHED | No live audience feed or public engagement measurement was acquired |
| Novelty screening | LIMITED CORPUS ONLY | Four prior authored choices plus one OpenScore phrase set; transposition/retiming tests. Not worldwide or mixed-vocal originality clearance |
| Resumable workflow and distinct new requests | PASS | Real CLI resume; independent identical requests get unique owned folders |
| Targeted revision | PASS | Different second WAV, preserved original bytes and frozen brief; acceptance gates reset |
| Human acceptance and rights | PENDING FOR REAL OUTPUTS | Explicit approval interface tested with disposable synthetic fixtures only; no real example was self-approved |
| Complete-package integrity | PASS | Preview and final-file tampering rejected; canonical owned receipt paths checked |
| Upgrade and rollback | PASS AS ENGINEERING | Launcher executes baseline, candidate and restored baseline; undeclared code/bytecode and altered components rejected. No subjective-improvement claim |
| Safe cleanup | VERIFIED PRIMITIVE | Real-filesystem dry-run/apply/interruption/staleness tests; automatic manifest issuance and broad cache scavenging are not claimed |
| Free/local default and private operation | PASS FOR EXECUTED ROUTES | Existing local model/assets reused; no cloud generation, paid fallback, voice clone, public upload or schedule |
| Exact delivery companions | PASS | music.wav, Description.md (170–190 plain-text words), Tags.md and production.json verified on exact target bytes |

The historical qualification test inventory, before the English-controls change, was exercised across two memory-bounded runs: audio/model suite 153 passed, 1 native-singing test skipped there, 87 subtests; separate native-singing run 1 passed. That is 154 tests exercised, not a claim that musical requirements all passed.

## English software controls, December 3, 2026

New requests enforce schema v2 with separate subject/emotion and explicit vocal type. The interactive brief command does not generate audio. Current long-form duration acceptance uses the declared interval; new instrumental receipts also preserve and verify the selected phrase/score clock. Frozen legacy briefs and audio retain their original exact-duration rules.

Listening packets bind expected lyrics and declarations to the rendered receipt, exact audio and take index; changing a take invalidates prior review. A declared listener is not an authenticated identity or a release approval. The retained original packet has no listener, so lyric/voice/phrasing/ending acceptance remains unresolved. Male/female controls in the existing singer are caption-only, not a qualified identity backend.

`docs/reviews/english-controls-review.md` records the independent review and parent regression fixes. Final snapshot, launcher and local-model evidence lives under `Tests/English-Controls-9252172594/continuation-20261203-*/` below Music-Work, outside the immutable code inventory. The selected software version is determined by the verified `Versions/active.json` pointer, not inferred from this document. Native singing is not rerun by these continuation gates; the separately approved repaint budget stays exhausted.

Research exports remain audition-pending. Commercial rights are not inferred from local availability. Atomic filesystem publication is qualified on this Mac, not claimed cross-platform.

## Whole-session scope and adapter audit

`docs/SESSION-AUDIT.md` reconciles the original human requests, identifies the three-part compiler and partial live-manual integration, and preserves outstanding timbre, automatic-learning, cleanup and musical-acceptance work. It also documents reproduced/fixed long-intake prompt budgeting, repair-context overflow and malformed-response receipt failures. Exact candidate testing, digest, launcher rollback and active-pointer verification are retained under `Tests/Session-Audit-20261203-fa18837a/`; do not substitute historical test totals for that release evidence.

## v10 release, December 11, 2026

`ready-local-20261211-v10` (350 components; digest `354fc30315c7aee0…`; promoted from release branch `release/ready-local-20261210-v9` at `89d7e3d`) is the active local software release. It inherits v9's bounded self-improvement engine and adds a real, offline mix-improvement loop. This promotion makes **no** musical, listening, lyric or rights acceptance.

| Added in v10 | Result | Evidence / boundary |
|---|---|---|
| Real audio measurement (`music_pipeline/analysis.py::measure_mix`) | PASS (software) | ffmpeg-decoded EBU R128 integrated loudness + true peak, per-channel balance, band-split spectral tilt; unit-tested on synthetic tones |
| Real mix realisation (`analysis.py::apply_mix`) | PASS (software) | width / tonal tilt / loudness-target / true-peak ceiling via the trusted ffmpeg binary; canonical 48 kHz stereo pcm_s24le |
| Engine driven by real takes (`improvement_session.py`, `coordinator.improve_run`, `improve-run` CLI) | PASS (software) | bounded deterministic candidates; the pure engine accepts only a strict improvement; decision recorded under `evidence['mix_improvement']` |
| Verification | PASS | full offline suite 1124 passed / 10 skipped / 0 failed (183 subtests); Ruff/mypy gate PASS (128 source files); independent snapshot verify |

**Boundaries:** only the `mix` stage is wired; `reverb_amount`/`sidechain_depth` are declared but not yet ffmpeg-realizable; trend/reference recording is not yet exercised end-to-end. It is **not** listening acceptance — the unresolved lyric/listening/rights gates above remain unchanged. `main` is a separate, diverged line and is not reconciled by this release.
