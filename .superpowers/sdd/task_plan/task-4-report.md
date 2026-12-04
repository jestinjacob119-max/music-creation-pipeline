# Task4 implementation report

Status: DONE_WITH_CONCERNS — implementation and local synthetic/static/source-data gates completed; independent parent review is pending. This is not self-acceptance, whole-branch review, native qualification, musical/listening acceptance, or legal clearance.

Base: b8742abb815d7e2e1516835e2d3bfc15f76d48ca.
Implementation commit: b774b79e538247e8827f156b4e777a63b9bb7817 (22 explicitly allowlisted files).
Worktree: /Users/jestin/Desktop/OutPut/Music-Work/Music-Creation-Pipeline/.worktrees/github-publish; branch feature/finish-engineering.
A subsequent report-only commit contains this report. Its identity is available from git history and the dispatch return; it does not change the tested implementation.

## Authority, scope and preservation

Read task-4-brief.md first, then task-4-plan-extract.md, study-prerequisites-adjudication.md, global-constraints.md, and the actual ACQUISITION.json, CONVERSION.json, STUDY-PREFLIGHT.json and complete README/LICENSE notices. Inspected actual study/knowledge/novelty/coordinator, durable specialist dependencies, preference/lifecycle policies, owned-record readers, packet consumers and named regression files. Did not reread the whole planning ledger or repeat accepted Task3 implementation/source acquisition.

No subagents or reviewer dispatch. No native model/audio/music/singing generation, lms/doctor/service/port1234 access, downloads/install/conversion, remote writes/publication, real-take approval/export/deletion/revision, operational Versions/original changes, profile/provider/auth/default/MCP/cron changes, archive workaround, or exhausted-budget renewal. Existing Task2/Task3 policies and unmarked historical behavior remain distinct. Synthetic silent-PCM fixtures and owned ephemeral loopback protocol fixtures are not native qualification. ffprobe/ffmpeg verification in the existing synthetic fixture checks only that owned silent PCM artifact.

Existing full upstream MSCX, raw exports and normalized MusicXML remain in the prerequisite area, unchanged. They were read for offline reproducibility, not reacquired or reconverted. No duplicate full archives were committed. Only bounded opening excerpts, their computed cards and small provenance/corpus/registry data were added. Existing complete README.md and LICENSE.txt are reused byte-for-byte beside the excerpts. Legacy Beethoven material/card and novelty-corpus.json were not rewritten.

## Implemented contracts and actual consumers

- music_pipeline/study.py: read_musicxml(raw, *, measures=8) keeps its valid legacy return shape and document-order interpretation. Added structural ceilings (300000 XML nodes, depth32, bounded attribute counts/text and per-part events). Existing 10000000-byte input, 1..64 opening measures/part, 1..32 parts, UTF8/DTD/entity/NUL/fractional-alter rejection remain. No DTD weakening or onset reconstruction.
- finite_observation(raw, *, measures=16) is explicitly finite-opening-study-v1. Computes actual per-part measures, voice counts, pitched events, pitch spans, duration distributions and successive document-order interval distributions, plus conservative qualified runs. Total pitched events <=32768; <=512 runs of <=64 events; unique bounded part/measure identities. It does not reinterpret legacy observations as melodies.
- Phrase qualification rejects whole measures with backup/forward, chord/tie/grace/cue/unpitched/unsupported note semantics, non-voice1/non-staff1 lines or no notes. Rests break runs. Remaining uninterrupted voice1/staff1 document-order runs are split at64 events. No sorting by pitch/measure text, inferred timestamp, tie-merging or rest-crossing melody claim. Scalar counts still include the legacy reader's notated pitched chord/tie events and are labelled accordingly.
- music_pipeline/source_data.py delegates component-wise no-follow, double-read, regular/unshared/size/identity/parent-stability checks to owned_records.read_record, preserving each caller's byte ceiling. Strict UTF8 JSON rejects duplicate keys, nonfinite/oversized numbers, NUL/surrogates, excessive nesting/counts/strings. Limits: depth16; 50000 total nodes; object128; array4096; string16384 UTF8 bytes; numeric magnitude <=1e12. Serialization validates before publication; no silent trimming.
- music_pipeline/registered_study.py and knowledge/study-registry.json bind the complete study-card inventory to card hashes. Missing/extra/duplicate/alias/changed cards fail rather than disappearing through a glob. Card/material/lineage IDs, shape/version/types/applicability, pinned revision/URL, canonical lowercase relative material paths and raw hashes are validated before applicability filtering. New observations/facts are recomputed from retained exact excerpt bytes. Source work identity, complete notices, rights/attribution and raw/normalized/excerpt hash lineage are checked. Legacy Beethoven observations are recomputed without changing their historical semantics.
- knowledge.load_cards/load_inventory/_source_bytes use bounded stable reads; skill-card version/source/confidence/rights/dependency shapes are checked. build_context retains whole attributed study/skill cards, shared item budgets, exact bytes and omission reporting. The pre-existing cloned-study item-budget fixture was updated to publish a genuine fixture registry; its item-budget assertions were retained, not weakened.
- Both new cards apply only to orchestral/cinematic contexts. Hensel stages: motif/plan. Schubert stages: motif/harmony/arrangement. Existing Beethoven remains first in sorted motif packets. A card may be omitted whole when a real packet cannot fit; no claim that all three studies fit every prompt. In the actual assisted orchestral synthetic workflow, Hensel was consumed in the plan request and Schubert in harmony. Tests compare actual wire reference_data with retained packet JSON, exact source/rights objects, source-identity reservation digest and receipt hash. This exercises existing adapters and Task2 wire/source checks, not just card existence.

## Actual finite source coverage and provenance

Upstream for both new works: OpenScore/StringQuartets at exactly 2614b0b2958dd1ce3f52e172a43e5f4d0e29570f. Exact percent-encoded upstream URLs and decoded upstream paths are retained in each card and adjacent source JSON; no URL was executed.

Hensel: String Quartet in E-flat major, Op.277; sq7577795.mscx.
- Original MSCX SHA256: 1cbb69fc40e09df35012065ae07c28dc010486893f3ca4518aac3b64baaab317.
- Original converted MusicXML SHA256: ce0392c13ff2fa677ab529e22f7e0d5449cf439801c208794e284b961d7c5e93.
- Prerequisite normalized MusicXML SHA256: f5fdc8cb223cdefe4df6e3a1adb4e41a59408bf3e71133eafb6f41d5258bd37f.
- Retained excerpt: knowledge/sources/openscore-string-quartets/hensel-sq7577795-opening.musicxml; 86269 bytes; SHA256 a4e8edad48520614dcf8c63cd86b67a77d84ef2b0590a2e4755fb5109fe174cc.
- Adjacent lineage JSON SHA256 cd31dc8519579c6351d78aad838d3a1e58e50ff320157313cc0907e3c25547b9.
- Study card SHA256 f90728e19eb8edbb011fffbcce8c6c0f92c26bcdd321015de9367da1a6ca71eb; canonical computed observation SHA256 5406023ffac7c973d076fa64f4ecde841245d99086c3b975150839325d706085.
- Actual selected scope: first16 measures in each of4 parts, 64 part-measure instances, 4 observed voice lines; per-part pitched events [47,41,38,31], total157. Conservative extraction produced27 qualified runs containing102 pitched events; these are not an entire-work comparison set.
- Registered comparison phrase: observation phrase_index3; P1/voice1/staff1; 13 events spanning notated measures5..9. Selection is the first qualified run with at least8 events, not a fabricated melodic reduction.

Schubert: String Quartet in C minor, D.703, No.12 (Quartettsatz); sq7648382.mscx.
- Original MSCX SHA256: 385c2488d0b64b7688f32940cc892ef97c9ea811576d5b52da037535d0106414.
- Original converted MusicXML SHA256: e67a0c22eafa86787aecb3d88bee4fc4227c62da3ebed39f782f1163948b68f4.
- Prerequisite normalized MusicXML SHA256: 488f8496b57e70f43ba4357e4c2e04f7a2d9e7a119b0b8807230c559e1c2b2d7.
- Retained excerpt: knowledge/sources/openscore-string-quartets/schubert-sq7648382-opening.musicxml; 126741 bytes; SHA256 66960c4681de725575156ee2892ec3accaa1deb9e00d57e90c1590c40ec254d3.
- Adjacent lineage JSON SHA256 74faa8f0c66113b07145386b7b71e22f9dd56efdf96aa981633bb6f3f5fbcbf1.
- Study card SHA256 6ec99f425512dcc224a5e6f2b3ddfddd77b512ed42963711f3d5310b235781eb; canonical computed observation SHA256 5c6b9b2635120ef021b531b119c5eec3f0243cce9bdfe6361943b94d15c0b628.
- Actual selected scope: first16 measures in each of4 parts, 64 part-measure instances, 4 observed voice lines; per-part pitched events [102,69,57,29], total257. Extraction produced8 qualified runs containing240 pitched events.
- Registered comparison phrase: phrase_index0; P1/voice1/staff1; first64 events of the qualified run, spanning measures1..9. The 64-event chunk boundary is explicit, not an assertion that all of the opening was screened as a melody.

Retained Beethoven study: 4 parts, first8 measures/part, 32 part-measure instances, events [27,22,24,20], total93. Its material hash remains 0da62ae13374ec63f4feeaa31a2488b7bc8dcf69f32d5a13820061a28957d476 and card hash 4e670cd968a9f6143636396e8ec33d5b0c6ce9732af959b9c007dc7f6ca61715. This legacy document-order observation was verified, not silently upgraded to a new qualified melody extraction.

Complete notices reused:
- README.md SHA256 34943a749e2db72928e3982a7667f4ba1401a600f879759aedcc9a4f0954cb17.
- LICENSE.txt SHA256 a2010f343487d3f7618affe54f789f5487602331c0a8d03f49e9a7c547cf0499.

Rights distinctions stay together: OpenScore's CC0 declaration concerns the digital edition; historical composition/arrangement uncertainty remains explicit; no performance or recording was acquired and no worldwide clearance is asserted. Attribution includes OpenScore and the score's actual creator/transcriber credits (markpearse for Hensel; Vinckenbosch for Schubert, with their retained IMSLP references). Transformations: the prerequisite removed only the exact standard external MusicXML4 DOCTYPE; the new offline derivation retains headers/part-list and first16 measure elements per part, serialized with stdlib ElementTree. No converter/upstream program was run.

scripts/build_finite_studies.py actually computes the derived payloads; --check re-derives and compares them without writes. Both final --check and actual source coverage commands passed. Full pitch spans, distributions, intervals, per-measure/per-voice counts and original-prerequisite file hashes are retained in final-source-coverage-corrected/stdout and the generated study cards, not hand-authored numerical claims.

Original exercises ask for a freshly invented different eight-note interval/rhythm signature, redistribution of support register and uniform duration doubling. They are interpretive applications of observed register/duration allocation, not copied source passages labelled original, and no resulting audio was generated/tested.

## Corpus, algorithm, finite coverage and limits

The old corpus actually contains5 rows: four declared pipeline-authored prior-output choices (prior-jazz, prior-electronic, prior-folk, prior-instrumental-four-minute; 8 events each) and the existing Beethoven document-order vector (27 events). No claim of five prior-output choices. Legacy source_path strings remain unverified declarations and are never opened by the new loader or relabelled as original-hash-verified provenance. The existing Beethoven study is separately verified, while its historical comparison row retains its stated extraction limitation.

knowledge/novelty-corpus-v2.json adds exactly2 provenance-linked qualified lines (13 Hensel events and64 Schubert events). New-run load_corpus consumes both registries, checks unique IDs, vector shapes/counts, linked registered studies, recomputed phrase extraction/source/observation hashes, and complete layered rights. Actual combined comparison set: 7 items,136 reference events. Corpus registry hashes: legacy 411492e906239fd9a077bb40e45ab11e805b465d6cdf0dc54af9154816d716bf; new b0a96455c3498ee570eda14b458dd3b2fea9339c949ce9b7420f5234c4f11c0a; study registry f6b81a29e77185b9c24e0940a90640394b903e8b315d4c02f7086c20e733398e.

The original motif_similarity API and historical equal-length .7 pitch-interval/.3 normalized-duration semantics remain unchanged. New near_motif_similarity uses algorithm finite-single-edit-v1:
- Candidate2..64 events, each reference2..4096, <=128 items and <=32768 total reference events. No increased legacy cap.
- For candidate length n, exhaust all contiguous reference windows of lengths max(2,n-1)..n+1. For equal lengths use the old weighted signature score. For unequal lengths enumerate every single event omission in the longer sequence, recompute adjacent intervals and normalized surviving durations, then multiply score by .95. Durations are not merged on omission. Threshold remains .9. Ties select the first deterministic maximum; result records offset/window length/omission.
- Uniform pitch transposition and uniform duration scaling preserve signatures. Numerical tolerance is1e-8. Additional new-method numeric domain: absolute pitches <=1e9, durations1e-9..1e9, excluding bool/nonfinite values; the legacy API is not silently migrated to that domain.
- Precharge work before screening: for every window, (number of omission variants) * (2*shorter_length-1) signature-event comparisons. Work cap5000000. Exceeding it raises an explicit UNASSESSED work-limit failure before partial screening; no truncation or whole-corpus success is reported.
- New results carry algorithm version, actual compared items/events/windows/work, window/edit bounds, threshold, finite limitations and worldwide_uniqueness_established=false. Empty is UNASSESSED_EMPTY_CORPUS. Nonempty with no qualified-length windows is UNASSESSED_NO_QUALIFIED_WINDOWS. Missing/unavailable files, malformed/tampered data and exhausted work budgets raise; they do not become [].

Actual source-data comparison of the first8 events from each newly registered phrase against the combined set screened7 items/136 events/261 declared windows using21881 charged work units per candidate; each corresponding exact-source window scored1.0. This is finite symbolic source coverage, not a corpus-size, originality or musical-quality victory.

Unqualified: arbitrary multiple insertions/deletions, rhythm splitting/merging, expressive timing, polyphonic onset/perceptual reconstruction, complete works, audio transcriptions and worldwide corpora. Short/common patterns may match and the score is not a legal/perceptual similarity judgment. Only the declared two selected new phrases, not all qualified study runs or whole works, enter the comparison registry.

## New-run checkpoint, resume, budgets and package linkage

New instrumental runs get a separate immutable comparison-policy-v1.json and exact version/hash marker; existing Task3 lifecycle policy bytes and frozen preference rules are not changed. At actual CANDIDATES, after freezing preferences and before any motif reservation, freeze the combined vectors, extraction/source/rights metadata, dependency receipt hashes, owner/brief/lifecycle/preference links and fixed algorithm policy into evidence/comparison-v1.json (<=1048576 canonical bytes). It is published exclusively and hash-bound in state. Missing/contradictory markers, orphan checkpoints, owner/path/hash/dependency mismatch and absent saved evidence fail closed.

The effective validated choice, including any existing permitted preference application, is screened before ARRANGE. New results bind both snapshot hash and effective-choice hash. Retained results are recomputed against retained frozen vectors on resume to check their exact identity, not recomputed against live source registries. No live corpus read or new model call is needed to validate a completed finite result. Specialist durable reservations include comparison_snapshot_sha256 alongside existing preference/input/source/settings dependencies. Spent reservations and failed raw attempt accounting remain owned by Task2; no restart/settings change renews them. Assisted jobs retain Task2's conservative source-identity mutation checks as well: mutation may fail closed, never retune existing inference silently.

Old unmarked runs keep their recorded equal-length behavior and do not acquire the new stages/checkpoint/model calls. Their historical missing-corpus fallback is intentionally not retroactively rewritten; only new marked runs require the strengthened corpus path. Explicit owned synthetic revision regressions keep the frozen finite corpus and rescreen the targeted choice without renewing inference. No actual operational take was revised.

Any synthetic package still has exactly music.wav, Description.md, Tags.md, production.json. Comparison policy/snapshot and auxiliary study evidence remain outside that package. production provenance links the snapshot and finite result; it adds no model-JSON path or approval authority. Existing listening/rights approval gates remain necessary and unchanged.

## Barriers and evidence discipline

Exclusive evidence root was checked absent before RED:
/Users/jestin/Desktop/OutPut/Music-Work/Tests/task4-41d92e

Inspected new recorder:
/Users/jestin/.hermes/profiles/tessa/cache/scratch/task4-recorder-41d92e.py
SHA256 b375964da82497016eb0855eab02acfa0212f1b164b3fb89e3cfbd8c71595511.

Before RED, the recorder installed process/native/acquisition/network/destruction audit barriers; existing tests/conftest.py installed synthetic process/network and real-approval/export barriers before collection/use. Unchanged external parent sitecustomize.py guard SHA256 f0f9a4b72b406e9e9e653d323048d26bee76dd3b1e77aa84334d48b4d9fe2b3a remained active. Flags alone were not treated as a sandbox. Every actual Python/test/probe invocation used the following explicit environment, and the recorder passes the same explicit environment to each child. Existing child-policy tests/static tooling preserve it for relevant children:

    TMPDIR=/Users/jestin/.hermes/profiles/tessa/cache/scratch
    PYTHONPATH=/Users/jestin/Desktop/OutPut/Music-Work/Tests/task2-parent-guard-e584f1
    MUSIC_REAL_AUDIO=0
    MUSIC_REAL_MODEL=0
    MUSIC_REAL_SINGING=0
    PYTHONDONTWRITEBYTECODE=1

All test commands explicitly selected --music-test-lane=synthetic. Every command directory and pytest basetemp was new. Each command retains command.json/result.json, unmodified stdout/stderr and full before.json/after.json inventories. Earlier raw roots, aggregates, reviewer probes and operational roots were not overwritten or populated. derive-sources intentionally changed the inventory by creating the bounded new products; all final gates had unchanged inventories. Failed rows remain failures, not relabelled successes.

The background terminal launcher emitted an existing Conda initialization diagnostic outside the recorded child command. No Conda repair/install was attempted. Actual retained final test/stdout/stderr/result records independently show the command results under the explicit canonical environment; no diagnostic was substituted for gate output.

## Vertical RED/GREEN and retained failures

Each label below is the exact evidence-root child directory; its own command.json supplies exact argv/cwd/environment, its stdout/stderr are the raw output, and its result.json supplies the actual exit. The aggregate includes all20 completed command rows before the aggregate itself, without dropping failures.

- red-similarity: exit1; 11 failed,1 passed. Missing new actual API, not a renamed status test.
- red-study: exit1; 20 failed,2 passed. Missing finite observations and actual unsafe/tampered retrieval behavior.
- red-consumers: exit1; 19 failed. Missing new checkpoint/loader and real integration contracts.
- derive-sources: exit0; actual already-acquired source parsing and bounded-product creation; inventory changed as intended.
- green-study-similarity: exit0; 67 passed,46 subtests.
- green-consumers-1: exit1; 1 failed,18 passed. The new protocol assertion guessed a nonexistent job['receipt'] field. Corrected the test to the inspected canonical owner/model-receipt.json path and actual source_identity_sha256 reservation contract; production behavior was not weakened.
- static-preflight: exit1; Ruff passed, mypy found4 errors in3 files (variant-loop variable reuse and missing annotations). Corrected those definitions/annotations.
- source-reproduction: exit0; exact derived-byte reproduction.
- static-second: exit0,94 Python sources.
- green-covering: exit0; 334 passed,46 subtests (before final numeric-domain cases).
- focused-precommit: exit0; 107 passed,41 subtests.
- focused-ready: exit0; 113 passed,41 subtests.
- static-ready: exit0,94 Python sources.
- final-source-coverage: exit1, retained honestly. The scratch inventory probe incorrectly applied the product JSON object's128-key cap to its larger tracked-file audit map. Corrected only that scratch audit serialization; no repository implementation changed.
- final-source-coverage-corrected: exit0; real study/corpus coverage, prerequisites hashes and committed/current byte proof.
- Final focused/covering/full/static/reproduction results are listed below; all exit0.

Source coverage probe: /Users/jestin/.hermes/profiles/tessa/cache/scratch/task4-source-coverage-41d92e.py, final SHA256 327117f0fea9372616ea91beb86371cc730eeaba335b366768e7aabd8e184e9a. Corrected coverage stdout SHA256 eafc3061861d6897ab75eb9f82b820ec88d5f302958d2927581749887d8e8dd0.

Evidence audit: /Users/jestin/.hermes/profiles/tessa/cache/scratch/task4-evidence-audit-41d92e.py, SHA256 6738a39b51c1fc536002eda5560b895e9fa76f581832072174d3d7bf4562928a. final-evidence-audit itself exited0 with unchanged inventory; stdout SHA256 3a03acef4156378139a5a70d717e164d6910da2830972b89212efc6d20a0e6c4. It derives each row status from that row's actual raw result/exit, checks raw stdout/stderr hashes, and compares all final gate/source/committed inventories rather than guessing counts.

## Exact final commands and actual results

All commands below ran at the worktree root with the explicit environment above, wrapped as:

    env [the six exact assignments above] /opt/anaconda3/bin/python3 -B /Users/jestin/.hermes/profiles/tessa/cache/scratch/task4-recorder-41d92e.py LABEL CHILD_ARGV...

The exact expanded arrays (not shell placeholders) are retained in LABEL/command.json and LABEL/result.json, and also enumerated in final-evidence-audit/stdout. Raw outputs are LABEL/stdout and LABEL/stderr.

final-focused CHILD_ARGV:
    /bin/sh ./Test.command tests/test_task4_similarity.py tests/test_task4_study.py tests/test_task4_consumers.py tests/test_task4_boundaries.py --tb=short --music-test-lane=synthetic --basetemp=/Users/jestin/.hermes/profiles/tessa/cache/scratch/task4-41d92e-final-focused
Actual raw summary: 88 passed in 14.49s. Exit0; inventory unchanged.

final-covering CHILD_ARGV:
    /bin/sh ./Test.command tests/test_task4_similarity.py tests/test_task4_study.py tests/test_task4_consumers.py tests/test_task4_boundaries.py tests/test_study.py tests/test_novelty.py tests/test_comparison_corpus.py tests/test_knowledge.py tests/test_knowledge_safety.py tests/test_source_snapshots.py tests/test_specialist_integration.py tests/test_task2_evidence_boundaries.py tests/test_task3_preferences.py tests/test_task3_boundaries.py tests/test_task3_cleanup.py tests/test_task3_fix1.py tests/test_task3_fix2.py --tb=short --music-test-lane=synthetic --basetemp=/Users/jestin/.hermes/profiles/tessa/cache/scratch/task4-41d92e-final-covering
Actual raw summary: 340 passed,46 subtests passed in501.29s. Exit0; inventory unchanged. These are the named focused/covering files, including real registry/parser/retrieval/context, finite comparison, actual CANDIDATES/legacy/new/mutation/reservation behavior, Task2 source/receipt boundaries and Task3 preference/ownership/delivery/cleanup fixes. Full suite additionally covers the other existing plan/budget/state/delivery tests.

final-full CHILD_ARGV:
    /bin/sh ./Test.command --tb=short --music-test-lane=synthetic --basetemp=/Users/jestin/.hermes/profiles/tessa/cache/scratch/task4-41d92e-final-full
Actual raw summary: 867 passed,10 skipped,139 subtests passed in647.73s. Exit0; inventory unchanged. Skips were not converted into passes through installation or native-lane selection.

final-static CHILD_ARGV:
    /Users/jestin/Desktop/OutPut/Music-Work/Tests/GitHub-Setup-20261203/static-venv/bin/python -B scripts/check_quality.py --root .
Actual result: PASS; source_unchanged=true; 94 Python files; Ruff "All checks passed!"; mypy "Success: no issues found in 94 source files". Both child exits0. Exact isolated Ruff/mypy argv arrays and before/after hashes are in its raw JSON stdout; explicit caller environment was retained by the static runner.

final-source-reproduction CHILD_ARGV:
    /opt/anaconda3/bin/python3 -B scripts/build_finite_studies.py --check
Actual result: CHECK; all7 derived product bytes/hashes reproduce. Exit0; inventory unchanged.

final-source-coverage-corrected CHILD_ARGV:
    /opt/anaconda3/bin/python3 -B /Users/jestin/.hermes/profiles/tessa/cache/scratch/task4-source-coverage-41d92e.py
Actual result: current_equals_committed=true at b774b79e538247e8827f156b4e777a63b9bb7817, actual3 registered studies and7-item/136-event corpus. Exit0; inventory unchanged.

final-evidence-audit CHILD_ARGV:
    /opt/anaconda3/bin/python3 -B /Users/jestin/.hermes/profiles/tessa/cache/scratch/task4-evidence-audit-41d92e.py
Actual result: final_gates_and_committed_current_binding_identical=true; 319 tracked-file inventory entries;94 Python sources; independent_review=PENDING_PARENT_DISPATCH_NOT_SELF_ACCEPTED. Exit0; inventory unchanged.

## Current and committed final-source binding

Implementation was committed BEFORE the final focused/covering/full/static/reproduction/coverage commands. All final commands exercised the same clean current bytes as b774b79e538247e8827f156b4e777a63b9bb7817, not an earlier partial candidate. The corrected coverage probe compared each of319 tracked files with actual git-show bytes from that commit and checked current bytes again afterward. Canonical tracked inventory SHA256: 0572482e382667767cf2a3703744345993206d5d190c7b7cd7c922d20bf9e13e.

The final evidence audit independently verified equality of each final before/after inventory, equality across final focused/covering/full/static/reproduction/source-data commands, equality with the committed/current coverage inventory, and equality of the static runner's initial/final94-source hashes. All22 added/changed implementation/data/test files are included. git diff --check and clean git status also passed after final gates. No source change followed those gates; only this ignored planning report was authored and then explicitly force-added in a report-only commit. No amend/reset/history rewrite or remote push.

## Remaining concerns / parent handoff

1. Independent parent task review is REQUIRED and not performed here; no self-acceptance. Parent dispatches any reviewer/fix loop. Whole-branch review and native/music/listening acceptance remain separate.
2. Coverage is exactly finite opening notation from these three works; the two new actual scalar scopes expand beyond the old8-measure preflight, but are not whole works, broad tradition expertise or entire worldwide corpora. Only one qualified comparison run from each new work is registered.
3. Five legacy comparison rows remain visibly declared-vector evidence, not reconstructed original-hash provenance. Four are prior-output choices; the Beethoven row has historical document-order limitations. No source_path text grants authority to open arbitrary files.
4. One-edit finite signatures exclude multiple edits, split/merged durations, expressive/audio/onset/perceptual similarity and unsupported notation. Work-limit failure is unassessed, never a clean screen. Common figures can produce matches. Worldwide uniqueness stays false.
5. CC0 digital-edition notices are not worldwide composition/arrangement, recording/performance or release permissions. Legitimate missing evidence remains missing, not fabricated.
6. Synthetic protocol/engine results and test counts do not substitute for native/model/song/listener evidence. No actual human approval, operational export or deletion was performed.

Report path: .superpowers/sdd/task_plan/task-4-report.md
