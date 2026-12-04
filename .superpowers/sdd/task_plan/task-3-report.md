# Task3 implementation and recovery report

Status: DONE_WITH_CONCERNS, submitted for parent-owned independent review. This is an implementation report, not independent acceptance, native qualification, or listening approval. Task4 and later tasks were not implemented.

## 1. Candidate, scope, and recovery

- Accepted BASE: `1f0cf83f58498574020bc7c888283365477a928b`.
- Implementation commit: `0d3c2a1a33ce21890f2616dea318d876da3745b1`, `feat(task3): freeze attributable preferences and journal verified-delivery cleanup`.
- Branch/worktree: `feature/finish-engineering`, `/Users/jestin/Desktop/OutPut/Music-Work/Music-Creation-Pipeline/.worktrees/github-publish`.
- That non-amending local commit contains exactly 15 source/test paths, with 1608 insertions and 135 deletions. The report-only follow-up is the commit containing this document; no source changes are part of recovery/report completion. No push, remote publication, merge, or history rewrite was performed.
- A subscription interruption occurred after source commit and completed gates but before this report and the implementer's final identity verification. The parent recovered the same session by inspecting actual Git and receipts. The failed rate-limit turn was not evidence of zero activity. Recovery did not renew any inference, repair, vocal, or music budget.
- At recovery, Git was actually checked: clean, on the branch and implementation commit above. The already-completed covering/full/static gates were not rerun during reporting.
- Parent's retained recovery verification: `/Users/jestin/Desktop/OutPut/Music-Work/Tests/task3-6e8c2b/task3-6e8c2b-source-verification-controller-recovery-58b7e4.json`, SHA256 `35b4496a434acb6c17a3d5e8954f1bbec68db3700828fc17bc3fb358b367580d`. It checks all 20 raw command folders and binds the final three gates to 83 current AND committed Python source files. This is identity verification, not independent Task3 acceptance.
- Post-report final-HEAD binding is the new exclusive receipt `/Users/jestin/Desktop/OutPut/Music-Work/Tests/task3-6e8c2b/task3-6e8c2b-source-verification-implementer-report-final-6e8c2b.json`. It records the report-only commit's HEAD without requiring a self-referential hash in this document. Final handoff requires that receipt to exist and report identity-verification PASS.

The original task brief and global constraints remain binding. No actual pending take was approved, revised, or cleaned. No native model/instrumental/singing generation, real port 1234, lms status/start, engine modification, service startup, model download/install, paid API, global/provider/profile/auth/MCP change, shared-cache sweep, or subagent/reviewer dispatch was used. Original assets, prior source/baseline commits, failed evidence, and historical recordings remain retained. The separately blocked accidental-render archive/tree was not retried, inspected for cleanup, or rerouted. Its original violation/retention risk is unwaived. Parent's recovery checkpoint reports active Versions selection still `measured-orchestration-20261203-v5`, digest `08d85f273c6fd8bebf737c95ea1d6f2f29f21c4b999ef72df5b7258ef47a7824`; this task did not modify Versions or the operational completion worktree.

## 2. Feedback API, source policy, and frozen preferences

### Public compatibility and validation

The public signatures remain `record_feedback(store, feedback)`, `load_history(store)`, `choose_preferences(brief, history, *, allow_test_events=False)`, and `apply_preferences(choice, selection)`.

`music_pipeline/learning.py:15` defines a 1000-event cap and 32768-byte per-event/file ceiling. Attribution, genre/scope, and reason remain nonempty text of at most 2000 characters; timestamps are bounded to 64 characters and require a timezone-aware ISO datetime; canonical absolute record paths are bounded to 4096 characters. Both actual raw reads and the canonical serialized event representation are bounded. Legitimate Unicode is retained; Unicode control/surrogate categories Cc/Cs are rejected. Generated identity remains lowercase UUID4 hex, timezone-aware creation time, `model_retraining=False`, and the exact `feedback-<id>.json` record path.

Inputs have exactly source/by/genre_or_tradition/decision/value/approved/reason; history additionally has exactly id/created_at/model_retraining/record_path. Validation of ALL in-memory records precedes sorting or eligibility filtering, including wrong-genre and unapproved rows. Unsupported keys, scalar/container types, bool/int confusion, unhashable decisions/values, duplicate IDs, malformed UUID/time/path ownership, and nonfinite/malformed JSON are refused. Recording holds the store coordinator lease, validates existing history and the cap, then exclusively publishes: a forced UUID collision cannot overwrite an event.

`owned_records.py` supplies duplicate-key/nonfinite JSON rejection and bounded component-wise no-follow reads. Reads require a one-link regular file and check inode/device/size/mtime/ctime/link count, repeated bytes, the final path binding, and reopened parent identity. `load_history` also bounds filename enumeration, detects aliases, rechecks each record's actual raw hash, and rechecks store identity/name inventory after reading.

Compatibility-safe extension: `load_history` returns a list-compatible `History` with a separate `raw_sha256` map, not extra persisted event fields. Selections retain values/event_ids/model_retraining/scope and add `event_sha256`, `event_sources`, and `policy`. Plain in-memory histories can be selected/validated as utilities but do not fabricate raw-file hashes. Production freezing uses `load_history`, so every selected event has an actual raw-byte identity. All admitted eligible event IDs are retained chronologically, including earlier events superseded by later qualified values; aware timestamp then ID supplies deterministic ordering.

Production policy is exactly:

`approved-matching-genre-nontest-qualified-unlocked-v1; technical-is-not-human-acceptance`

Only explicit `approved=True`, matching-genre, valid non-test events can adapt qualified values. The existing source enum remains human/technical/test: there is no model source, automatic approval, or conversion of machine review into feedback. Human versus technical attribution remains visible in the snapshot. A caller-written human label does not authenticate a listener. Operator-approved technical adaptation is NOT human musical acceptance. `allow_test_events=True` remains utility-only; the production coordinator never enables it. Only actual RHYTHMS rhythm IDs and development fragment/augment/octave_return may change. Locked keys are excluded and brief fields are never overridden. This is external preference adaptation, not foundation-model retraining or demonstrated improvement.

### Versioning, checkpoint, and downstream provenance

`run_policy.py` exclusively publishes `lifecycle-policy.json` with schema_version 1, absolute run owner, brief hash, cleanup_lifecycle_version 1 and the recorded preference marker (1 or null). Its raw SHA256 is saved as `lifecycle_policy_sha256`. New runs initialize an empty `cleanup_inventory`. New qualified instrumental runs use `preference_snapshot_version=1`: the existing specialist eligibility is folk/orchestral/jazz/electronic, 12TET, and 4/4. Historical unmarked runs do not read/select live feedback or gain new preference inference semantics. Singing gains no preference or voice controls.

The exact selection checkpoint is the existing CANDIDATES branch, under the coordinator lease, BEFORE the first motif reservation/inference and before preference application (`learning.py:181`, `coordinator.py` CANDIDATES hook). It exclusively publishes `evidence/preferences-v1.json`, including an empty selection, and persists its canonical path/raw SHA256/mode in run evidence. The snapshot binds owner, brief digest, selection policy, selected IDs, actual event-content hashes, human/technical source labels, and effective qualified values. The snapshot is bounded to 1048576 bytes; lifecycle-policy reads to 4096 bytes.

Modes are `selected` and `disabled_explicit_choice`. Explicit supplied choices persist a disabled empty snapshot without reading feedback. A frozen native checkpoint cannot silently switch to an explicit-choice origin after interruption. An orphan snapshot with no state pointer requires explicit recovery rather than reselection. Saved snapshot bytes, owner, marker, policy, and linkage are validated before workflow adoption/inference, approval/export, and cleanup. Missing/changed/contradictory evidence fails closed; no model receipt is rewritten or spent reservation cleared. Resume uses the saved snapshot, NOT live history. Tests delete/change live feedback after the checkpoint and verify frozen reuse, including an interruption before motif reservation.

For native-origin choices, original model-authored motif/raw response/receipt remain distinct in `motif_original_choice` and existing specialist receipts. `choice_origin` links `preference_snapshot_sha256`, `preference_application=applied`, and Task2 base/effective choice hashes. The actual adjusted `evidence.choice` feeds PLAN, specialist inputs, novelty, and compilation. Specialist reservations additionally bind `preference_snapshot_sha256`; existing dependency/settings/source/attempt/receipt bindings remain intact. Typed musical values, not private reason/by text, enter model prompts. PLAN model output stays its own immutable receipt rather than being rewritten as preference evidence.

Explicit revisions preserve `prior_takes` and the original snapshot, record `disabled_explicit_revision`, a revision source, and the new effective-choice hash; they do not reselect preferences. Existing exhausted singing-reservation prohibition remains. Preview and final `production.json` provenance carry verified `preference_evidence` alongside the retained Task2 `specialist_evidence`; package membership is unchanged. Unchanged completed resumes are tested to preserve file bytes and mtimes.

## 3. Creation ownership and actual producer coverage

New API: `cleanup.create_disposable(run_path, relative, content, *, producer, kind='temporary', references=None)` (`cleanup.py:81`). This produces and registers a new exclusive run-owned file together; it does not adopt arbitrary preexisting directory contents as disposable.

The API validates the complete existing inventory plus proposed row before publication, takes the run lease, uses the current versioned active run, restricts paths below run-owned tmp/cache, publishes exclusively, reads back actual bytes and inode/device, then exclusively publishes `evidence/disposable-<uuid>.json` and persists its path/hash in `cleanup_inventory`. Ownership receipts contain path, sha256, kind, disposability, references, absolute owner, producer, bytes, inode, and device. Inventory verification rechecks receipt bytes/hashes/owner/types/aliases and requires exact agreement with the bounded receipt filename inventory; missing/orphan receipts are not silently adopted. Unregistered files remain retained, never deletion candidates. Reference-bearing rows remain protected.

Limits: 1000 ownership rows/targets, each disposable at most 64*1024*1024 bytes, total disposable inventory at most 256*1024*1024 bytes, manifest/journal reads at most 8*1024*1024 bytes, individual creation receipts at most 32768 bytes. Cleanup relative paths are 1..1024 characters; producer attribution is 1..200; reference identities are bounded unique strings (at most 1000, each 1..1024). No recursive or shared-cache sweep exists.

Actual producer inspection, NOT native execution:

- Existing instrumental wrapper uses trusted `/opt/anaconda3/bin/python3`, installed studio.py, canonical config, and existing doctor/validate/render argv and receipt bindings. Its invocation was NOT changed to guess a cache flag or a different runtime.
- Installed studio.py's actual render interface was read: `--cache` exists, and its default is the cache beside the render output. Installed render.py describes shared-per-piece synthesis entries, entry locks, and cached processed stems; files.py contains creation/staging/journal mechanisms. These useful native artifacts are not automatically declared disposable by this task.
- The singing wrapper's actual job/helper creation sites and pipeline atomic state temporaries were inspected. Raw requests, runtime verification, helper logs/receipts, score/MIDI/lyrics/stems, model evidence, and useful cache/assets remain retained. Atomic state-writing temporaries continue to use the existing transactional persistence behavior, not post-delivery directory guessing.
- No native adapter currently calls this new creation API for a qualifying disposable. Therefore a new marked ordinary production run may verify delivery and clean an empty inventory. No junk was manufactured to claim production cleanup. The positive deletion path explicitly creates SYNTHETIC fixture disposables through the real API. Those files are NOT native producer output.
- No Task3 model/HF assets were downloaded or created. Global HF/shared cache, installed libraries/assets/licenses/config, and the separately blocked accidental-render tree were not deletion targets. A future native producer integration must register genuinely owned unreferenced output at creation, not broaden the present inventory retrospectively.

Case-insensitive protected names/components/extensions cover final packages, input/score/MIDI/lyrics/stems, evidence, model/checkpoint/bank/config/knowledge/library/license material, and common source/audio/text/receipt formats. Noncanonical separators/dot components, absolute paths/traversal, non-NFC spellings, control/surrogate characters, casefold aliases, symlink/hardlink/nonregular targets, changed inode/device/hash/size, stale manifests/plans, malformed keys/types/references, and byte/count overages are refused or protected before destruction. Original/previous-take/preview/final and unregistered canary bytes are verified retained in synthetic tests.

## 4. Actual post-delivery proof, locks, journal, and recovery

`approve_run` still validates the exact AUDITION_PENDING take under its lease, validates the snapshot and `validate_existing(..., require_completed=True)` without inference/adoption, checks scoped approval/brief/rights and sung lyric/voice gates, verifies preview/engine audio, exports, independently decodes the exported WAV, and persists DELIVERED with actual four-file hashes. Only then is its lease released and `finish_delivery` invoked. Resume similarly releases its own orchestration lease before the post-delivery lifecycle.

`coordinator.verify_delivered` is a read-only reproof, not trust in a state label or manifest flags. It validates the policy/snapshot and completed Task2 dependency/receipt/source chain; replays actual technical/brief/listener-source/rights transition gates on a detached object; rechecks sung exact-take lyric/voice review when applicable; verifies preview and canonical final file set/hashes; loads the bound engine receipt; independently probes/full-null-decodes source and final WAV; and checks final production approval, rights, engine, specialist/preference/source linkage and metadata. `require_lyric_review` and its packet helper gained a default-false keyword `allow_delivered` for this read-only recheck; normal pending-review behavior remains the default.

Packages still contain exactly music.wav, Description.md, Tags.md, production.json. Description is checked at 170..190 whitespace-separated words; tags are comma-separated descriptors and validated against supplied vocabulary. Snapshot/ownership/manifest/journal files stay outside both packages. Cleanup never republishes a package, regenerates audio, or resets model/vocal budgets.

Automatic cleanup publishes `cleanup-manifest.json` schema_version 1 only after proof, binding the actual final hashes and creation inventory; state records `cleanup_manifest_sha256`. A valid manifest alone is insufficient: actual run state, approval, final contents, Task2 completion, snapshot, and creation receipts must agree. Pending/unapproved runs and historical unmarked runs do not acquire automatic deletion. Missing/corrupt actual run state/brief cannot downgrade a marked run to a manual manifest. Historical standalone explicit/manual manifests remain compatible for dry-run and explicit application under their original five-field schema, hardened validation and target identity checks; this is not an automatic coordinator bypass for a real persisted run.

Lock order is coordinator `.pipeline.lock` lease, then atomic state/CAS `.run.lock`. `finish_delivery` acquires a lease and reloads/reverifies persisted evidence and plan, RELEASES it, calls `apply_cleanup` (which acquires its own lease and revalidates), then reacquires/reloads/reverifies before DELIVERED->CLEANED via the existing graph/CAS transition. There is no nested coordinator lease.

`cleanup_plan` remains DRY_RUN by default. `apply_cleanup(..., dry_run=True)` preserves targets. Destructive application uses a durable `cleanup-journal.json` schema_version 1, bound complete plan/hash/root, private `.cleanup-<uuid>` directory, and exact per-target item name/disposition. Journal statuses: PREPARING/INCOMPLETE/COMPLETE. Target dispositions: pending/quarantined/unlinking/removed. Complete recovery preflight validates all targets before moves, and all quarantined targets are validated again before any unlink, including inode/device/size/hash/one-link checks and quarantine directory identity at the unlink boundary.

- Journal is durable before the first move; exclusive quarantine moves and parent/quarantine fsyncs precede destructive work.
- Interruption during preparation restores only surviving validated bytes. Bytes already deleted cannot be rolled back; no full rollback claim is made.
- Known durably removed targets are reported as `already_absent` on repetition/recovery, not fabricated new removals. Unexpectedly absent or reappearing targets fail closed. A completed repeated application does not rewrite the receipt; completed resume preserves bytes/mtime.
- If unlink may have succeeded but its removal receipt did not persist, durable `unlinking` is UNCERTAIN and requires explicit operator recovery. Automatic resume refuses rather than guessing a removal count. Remaining useful/protected files and the recoverable journal remain intact.
- A manifest-only publication interruption can adopt ONLY exact canonical expected manifest bytes after rechecking actual delivery and creation evidence. A different orphan manifest is refused. A snapshot orphan is not given this cleanup-manifest recovery rule.
- Cleanup failures preserve persisted verified DELIVERED and make `cleanup_status=INCOMPLETE` plus type/message explicit. State-CAS persistence failure after deletion is covered: resume uses the completed journal, reports already-absent targets truthfully, and never reexports.
- CLEANED resumes require complete journal/state evidence and missing removed targets; tampered marker/snapshot/approval/manifest/creation inventory/journal is refused. CLEANED denotes lifecycle completion, not musical acceptance beyond the separately declared approval.

## 5. Guarded actual TDD and retained command evidence

Before the first RED, `tests/conftest.py` installed subprocess/native/network and owned approval/export barriers. Parent's sitecustomize guard was retained unchanged as extra protection, not a sandbox. Native flags were zero. Protocol HTTP used disposable loopback fixture ports, never port 1234. Real ffprobe and full ffmpeg-null decode were exercised ONLY on owned synthetic PCM WAVs; installed MIDI arithmetic was exercised without rendering. Synthetic approval/producer attribution uses `SYNTHETIC CONTRACT FIXTURE - NOT A LISTENER`. Synthetic silence is technical fixture data, not music or a heard human judgment.

All recorded commands ran from the worktree root. The exact environment prefix was:

    TMPDIR=/Users/jestin/.hermes/profiles/tessa/cache/scratch
    PYTHONPATH=/Users/jestin/Desktop/OutPut/Music-Work/Tests/task2-parent-guard-e584f1
    MUSIC_REAL_AUDIO=0 MUSIC_REAL_MODEL=0 MUSIC_REAL_SINGING=0
    PYTHONDONTWRITEBYTECODE=1

Those assignments were explicitly carried on every actual Python/test invocation. Relevant children inherited them. Recorder invocation was `/opt/anaconda3/bin/python3 -B /Users/jestin/.hermes/profiles/tessa/cache/scratch/task3-6e8c2b-recorder.py <label> <exact argv>`, with the environment above. Recorder requires an absent exclusive output directory and absent basetemp and retains exact command/cwd/environment/precommit HEAD, raw stdout/stderr, exit, and before/after source-file inventories. Each folder below is rooted at `/Users/jestin/Desktop/OutPut/Music-Work/Tests/task3-6e8c2b/`; raw members are `stdout.raw`, `stderr.raw`, `result.json`, `command.json`, `before.json`, `after.json`. No earlier folder/raw evidence was overwritten.

Each label below has prefix `task3-6e8c2b-`. Authoritative results, including failures:

| Label suffix | Exit | Actual retained output / qualification |
|---|---:|---|
| learning-red | 1 | 12 failed; fixture root setup failed outside the allowed output root; not the substantive validation RED |
| learning-red2 | 1 | 8 failed, 4 passed; actual unhashable/schema/collision/duplicate-key/link/identity/raw-hash boundaries |
| learning-green | 0 | 14 passed |
| preferences-red | 1 | 12 failed; missing snapshot/linkage behavior |
| preferences-green | 1 | 1 failed, 76 passed; NAME IS NOT A PASS: old mocked selection was not valid frozen evidence |
| cleanup-red | 1 | 15 failed; creation/automatic lifecycle API absent |
| cleanup-green | 0 | 19 passed, 6 subtests passed |
| static-initial | 1 | Ruff clean; mypy 4 errors in learning/tests, 82 files; FAIL |
| covering-initial | 1 | 1 failed, 239 passed, 4 skipped, 42 subtests; new opted-in supplied run correctly reached CLEANED instead of old DELIVERED expectation |
| boundaries-red | 1 | 12 failed, 27 passed; included unintentionally collected imported unittest cases with fixture-root failures, plus real journal-type/idempotent receipt failures |
| boundaries-green | 0 | 68 passed |
| static-second | 1 | Ruff clean; mypy missing `actual` annotation in cleanup, 83 files; FAIL |
| persistence-red | 1 | 2 failed, 1 passed, 27 deselected; missing explicit post-deletion state-failure status and manifest-publication recovery |
| persistence-green | 0 | 3 passed, 27 deselected |
| static-candidate | 0 | Ruff/mypy clean, 83 files |
| full-candidate | 0 | 747 passed, 10 skipped, 139 subtests; earlier candidate, not final source |
| final-safety-red | 1 | 2 failed, 1 passed, 42 deselected; recording cap and frozen native->supplied mode defect |
| covering-final | 0 | 275 passed, 4 skipped, 42 subtests in 160.92s |
| static-final | 0 | PASS; Ruff clean, mypy no issues in 83 source files, unchanged before/after |
| full-final | 0 | 750 passed, 10 skipped, 139 subtests in 269.82s |

The fixture corrections were scoped, not production-policy weakening: the invalid preference mock was replaced by actual attributable synthetic technical events, and the existing Task2 synthetic final-consumer expectation now distinguishes historical DELIVERED from new opted-in empty-inventory CLEANED while retaining no-inference assertions. The imported unittest collection problem was fixed by importing the module rather than exposing its TestCase class in the new test module. Real boundary defects were fixed in production before their subsequent green/covering/full gates. All prior failures remain visible.

Exact final underlying argv (each under the explicit environment above):

    /bin/sh ./Test.command tests/test_task3_learning.py tests/test_task3_preferences.py tests/test_task3_cleanup.py tests/test_task3_boundaries.py tests/test_learning.py tests/test_cleanup.py tests/test_coordinator_safety.py tests/test_approval.py tests/test_state.py tests/test_state_resume.py tests/test_state_safety.py tests/test_specialist_integration.py tests/test_task2_evidence_boundaries.py tests/test_delivery_safety.py tests/test_motif_budget.py tests/test_listening.py --tb=short --basetemp=/Users/jestin/.hermes/profiles/tessa/cache/scratch/task3-6e8c2b-covering-final-base

    /bin/sh ./Test.command --tb=short --basetemp=/Users/jestin/.hermes/profiles/tessa/cache/scratch/task3-6e8c2b-full-final-base

    /Users/jestin/Desktop/OutPut/Music-Work/Tests/GitHub-Setup-20261203/static-venv/bin/python -B scripts/check_quality.py --root .

All intermediate exact argv, including -k filters and unique basetemp paths, are retained in their command.json and the recovery aggregate. Test.command uses `/opt/anaconda3/bin/python3 -m pytest -q -p no:cacheprovider` with plugin autoload disabled. Recovery aggregate records that interpreter as Anaconda Python 3.14.6. Pinned static environment metadata inspected during recovery identifies Ruff 0.15.1 and mypy 1.20.2; no installation/update occurred. A nonessential recovery `python -c` metadata query was blocked before execution by tool policy; it was not treated as success, and versions were read from installed METADATA instead. No approval/configuration boundary was changed.

Static gate rationale and actual effect: the single check_quality.py delta retains caller PYTHONPATH instead of removing it. MYPYPATH removal, isolated `-I` Ruff/mypy invocations, Ruff F selection, mypy configuration, existing unreleased-experiment exclusions, full source enumeration and before/after hashing are unchanged. Thus the safety environment remains explicitly present in child environments and satisfies the test audit; Python `-I` still ignores PYTHONPATH for import resolution. This is not a claim the sitecustomize guard executes inside isolated tool interpreters. Actual final output is Ruff `All checks passed!`, mypy `Success: no issues found in 83 source files`, both exits 0. No inventory narrowing or failure suppression was used.

### Raw and committed source identities

Final stdout SHA256:

- covering-final: `f9e1d7b30c0717018afbf499b7dccd2692a9c031182725342a30e0a7b3295f8c`
- full-final: `ef5681ffd010aae91f3b1d452ff62e6c122dd2ccbf41ff8c6c7022ec6a373cfc`
- static-final: `28cdfc6e76b5357139b1896efd51372924f63331894a3ff593cc1e999f342391`
- Each final stderr is empty, SHA256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- Each final before.json AND after.json inventory hash: `72babc4171a32b38d7c43dbe0c36a00b8f0e776d003cc8d170d13bdf71201670`.

Representative committed/current source SHA256 (the aggregate contains the complete 83-file map):

- learning.py: `fd719966dfe122e73516dad49933b6495c58c75fb736920eb435cb8d1bab389a`
- cleanup.py: `3ba2bb735394b4ff832ee65189cda958f738794d09e95dcfef3f0d456263503f`
- coordinator.py: `3d60e60b690032c137dba1cc148c0020a424b8a4f91c31a39f0fc0ff7cd2d709`
- owned_records.py: `19fec3235dd89eddd233a91cd9c7ab5a5336c05f2a46ab84ec5054180a1624ff`
- run_policy.py: `35abf7cf3634842eb4fe9d3afe346028280dad20e8aa08b728f41094c874209a`
- specialist_workflow.py: `885d2a117645d147715b20381ac3b1add092ab86e23d752814ed62ee944978de`
- check_quality.py: `6a0dfa91f8c34f304aa59b5ead92f175a562aeb76efbc64185776128ee931b20`

External inspected-source/evidence identities:

- installed studio.py: `53a2f01728bd8d8e3b3db6b47a663c43b62e28702cf6cfc03ffd8d30eedd94c9`
- installed musiclib/render.py: `439f39698d70c7a82c59af3d47476c453aab9b544072d1c6b03551e71d385025`
- installed musiclib/files.py: `396b833ae0da18441adf19d32e095e0c49f32ac7787185671e5681ee05e7fb2a`
- unchanged parent guard sitecustomize.py: `f0f9a4b72b406e9e9e653d323048d26bee76dd3b1e77aa84334d48b4d9fe2b3a`
- exclusive recorder: `9a913ee3bfe6d750310942bfe96af0c855be880134bd72579052772f18ade725`
- identity verifier `/Users/jestin/.hermes/profiles/tessa/cache/scratch/task3-6e8c2b-verify.py`: `d52eb54adb43fb472cd3802507922643974d6f417910907a77aac8a52d1f725c`

The recorder's HEAD labels were precommit BASE while source bytes were the actual candidate. They are not presented as proof the gates ran on unchanged BASE. The verifier compares final gate inventories to both current files and `git show <final HEAD>:<source>`; the report-only commit does not change those source bytes. Its direct invocation is `/opt/anaconda3/bin/python3 -B /Users/jestin/.hermes/profiles/tessa/cache/scratch/task3-6e8c2b-verify.py implementer-report-final-6e8c2b`, under the explicit environment above, without wrapping it in a recorder directory it would enumerate.

IMPORTANT diagnostic qualification: the retained verifier has a display-only fallback bug. When its regex finds no summary in intermediate static JSON, it uses the FINAL static status, so its human `summary` field/printed label says PASS for static-initial and static-second. Their authoritative `result.json` exits are BOTH 1, their raw JSON status is FAIL, and their mypy errors are listed above. The aggregate PASS means its raw-integrity/final-source assertions passed, NOT that every intermediate command passed. Neither parent aggregate nor historical raw evidence was modified to hide this. The same qualification applies to the post-report run of that unchanged verifier.

## 6. Limits and remaining concerns

1. Parent-owned independent Task3 review/acceptance is still pending. Passing software gates and source identity checks do not supply that review.
2. No new native/model/singing/music qualification or real listening was performed or authorized. Synthetic silence, synthetic technical feedback, synthetic human-gate labels, protocol responses and disposable deletion are mechanical contract evidence only. They demonstrate neither musical improvement nor actual human acceptance.
3. Native producer output was inspected, not exercised or newly classified disposable. Current native caches/stems/evidence remain retained, so ordinary new production can correctly delete nothing. Any future qualifying producer integration needs separate owned creation/reference coverage and authorized native qualification; this is not a global asset/reference crawler.
4. Uncertain unlink persistence intentionally requires an explicit operator recovery ruling; no automatic reconstruction or false rollback is claimed. Snapshot orphan recovery likewise remains explicit. Bounds intentionally refuse larger inventories/targets rather than broadening deletion.
5. Hash/owner evidence is not authentication against a malicious same-user rewrite of every linked record. Component no-follow/race checks, exclusive publication and leases are implemented/tested, but neither an OS sandbox nor universal power-loss/hostile-directory-reparenting qualification is claimed. Existing macOS exclusive-publication qualification remains relevant.
6. Original render violation/retention risk and separate native/music acceptance remain unwaived. Reporting recovery did not touch the blocked archive or change the active version.
7. The intermediate static summary display bug is explicitly disclosed; use raw statuses/exits, not that fallback string. All failed command evidence remains retained.

## 7. Task3 corrective round 1/5 — I1/I2/I3/I4

### Review and candidate boundaries

Round status: corrections implemented and exercised; parent-owned scoped re-review and acceptance are pending. No finding is dismissed or treated as accepted by the implementer. This is the original Task3 session's narrow corrective round, not Task4, a replacement implementation, native qualification, or renewed music/vocal/model budget.

FIX_BASE is `ecc78bbb7805d9dd529d0738a1cbbed7631783e0`. Its report prefix above is preserved byte-for-byte, SHA256 `beb1f4f65895a23708f105b5bfd7d3e4f32488ea9445b1b960fae305f11dba69`. The prefix describes the originally submitted candidate, NOT an independent acceptance verdict. In particular, its creation-publication bound, comprehensive retained-alias protection, opt-in-gate preservation, and general final-failure-accounting descriptions were incomplete for the four reviewed cases; this appendix corrects those claims without erasing their history.

Independent INITIAL review requested changes for both Spec Compliance and Task Quality, with four Important findings, no Critical/Minor findings. Review file `.superpowers/sdd/task_plan/task-3-review.md` was read and its SHA256 checked as `890d43b18b25d722e8da5b60141ce0c75507c0ab8d9efaadef5c8f57e62a2471`. Its two actual defect demonstrations were read and all four original stdout/stderr hashes checked:

- `task3-independent-review-9b26a1`: stdout `5823734310d47addab82847df9dcbf31d7e24da719b7f2253dc3aa688243015c`, stderr `10500febdcd94ca202580b2b6e06b91b8e065eadd7f352c078a9bc380405c79d`. I1 really removed an explicitly retained synthetic final through a samefile case alias. Overall exit 1 also contains the reviewer's later I2 brief-setup error; that missing emotion is NOT a production finding.
- `task3-independent-review-c581f2`: stdout `af1e7a9c09a757e8e9e64d7e7297e66e34eedb33415ecf567564562de19b1bb5`, stderr empty (`e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`). Exit 0 means I2 was reproduced: successful 40789-byte receipt publication, then refusal by the 32768-byte reader. It is NOT a Task3 pass.

Reviewer probes and their fixtures remain read-only and were not rerun or altered. I3/I4 were initially static caller findings; this round adds pure nonexecuting policy tests for I3 and a real synthetic resume-path persistence regression for I4, not native executions.

Corrective source/test commit: `89952a40eb5b5bbaa1cf83d68378816f49179773`, `fix(task3): protect retained aliases and bound ownership with shared recovery`. It changes exactly ten explicitly staged source/test paths: cleanup.py, coordinator.py, learning.py, owned_records.py, run_policy.py, tests/conftest.py, tests/music_test_policy.py, tests/test_approval.py, tests/test_task3_cleanup.py, tests/test_task3_fix1.py. The source commit has 448 insertions/75 deletions. The report-only follow-up is the commit containing this appendix. Prior `0d3c2a1` and `ecc78bb` remain preserved, without amend/reset/history rewrite or remote publication.

### I1 — cross-inventory retained aliases

`cleanup._retained_path` is the shared canonical/casefold retained-name lookup for both fresh planning and journal reconstruction. Exact same-name overlap intentionally remains protected for valid legacy/manual manifests. A differently spelled casefold alias is contradictory and raises before any move, even on a case-sensitive filesystem where both files can separately exist. `_retained_lookup` validates all manifest row names against that shared lookup, opens retained files component-wise no-follow as one-link regular files, and records their actual device/inode identities. Fresh target planning and journal target reconstruction also reject a target whose identity overlaps retained identities. Existing hash verification, normalized path/protected suffix/name checks, stale-plan refusal, full quarantine validation and explicit manual dry-run semantics remain.

Named regressions in `tests/test_task3_fix1.py`:

- `test_i1_cross_inventory_case_alias_is_refused_on_any_filesystem`: creates both spellings if the filesystem permits it; still requires refusal, so its negative check is meaningful on case-sensitive volumes. Actual owned-volume output here was `I1 owned volume samefile= True`, and the fixed planner refuses without deleting the retained file.
- `test_i1_exact_same_name_retained_row_stays_protected`: real application with an exact retained overlap removes nothing and preserves retained bytes.
- `test_i1_journal_reconstruction_cannot_restore_unsafe_alias_plan`: an explicitly labelled synthetic old-style dangerous plan/journal cannot recover its alias into eligibility.

Actual RED was 2 failed/1 passed; GREEN with existing test_cleanup.py was 7 passed/6 subtests. The RED journal fixture crossed actual deletion only on its owned synthetic sentinel, as authorized for reproduction; it did not touch real delivery/music/original assets. This fixes the public compatibility path, not merely the standard music.wav protection.

### I2 — canonical UTF-8 write/read budgets

`owned_records.encode_record(value, *, limit=None)` now supplies the single canonical serializer used by publication and preflight: UTF-8, ensure_ascii=False, allow_nan=False, sorted keys, indent 2, trailing newline included. It consumes JSON encoder chunks and stops on the byte ceiling before opening a destination, instead of allocating an entire oversized aggregate first. `publish_record` has a compatibility-safe optional keyword `limit`; all production callers explicitly supply their matching read ceiling. Feedback uses 32768, snapshots 1048576, lifecycle policy 4096, creation receipts 32768, cleanup manifests 8*1024*1024. No cap was raised and no input/reference was truncated or dropped.

Creation first validates row/count/target byte bounds, then `_preflight_ownership` checks individual canonical receipt budgets and the aggregate manifest budget BEFORE publishing the disposable, receipt, or durable ownership reference. The new row reserves 20 decimal digits for each of inode/device using `(1<<64)-1`; actual inode/device values are recorded, never guessed, and must fit that conservative unsigned-64-bit reserve. Consequently a near-limit input may be conservatively rejected even if a particular short actual inode would have fit. This is intentional prepublication headroom, not a ceiling increase. The exact projected four-member delivery-name/hash overhead is included in the aggregate check. Old rows retain their actual recorded identities.

`_delivery_manifest` shares the actual/projection shape. Post-delivery publication ALSO calls the same canonical bounded encoder/publisher before publishing any manifest or storing its hash. This protects existing or externally prepared bounded per-row inventories whose aggregate is too large, as well as ordinary new registrations. The existing receipt reader uses the same `MAX_OWNERSHIP_BYTES=32768`; aggregate reader remains `MAX_METADATA_BYTES=8*1024*1024`. A structurally valid reference-bearing row that fits is readable and stays protected rather than poisoning registration/cleanup. The existing manifest-interruption test seam was extended to forward keyword arguments; its assertions and interruption semantics are retained.

Named I2 regressions in test_task3_fix1.py cover:

- large individually valid Unicode reference strings failing before the disposable/receipt/state reference is published;
- exact canonical byte sizes 32768 and 8*1024*1024 accepted/read back identically, and each plus one byte refused with no destination file;
- Unicode expansion measured in encoded bytes, not character count;
- an ownership row including the full inode/device reserve exactly at 32768 versus 32769 bytes;
- a clearly synthetic 350-receipt inventory fixture whose individual records fit but aggregate exceeds the unchanged manifest ceiling; new creation is refused before publication, and post-delivery manifest publication is refused without leaving an unreadable manifest/hash/journal;
- accepted Unicode reference-bearing creation remaining readable and retained through actual synthetic approved delivery.

The 350-receipt fixture is labelled ownership-metadata boundary data, not native producer output or a claim of 350 real generated assets. It supplies no authority to delete absent target files. Actual I2 RED had 5 failures/3 deselected: public overlarge registration and aggregate publication succeeded when they should not, plus the new bounded-publisher interface was absent. GREEN with cleanup/learning siblings had 42 passed. Later exact-candidate focused/covering/full gates include the additional exact reserve/aggregate boundaries.

### I3 — isolated synthetic safety lane; native gate remains unexecuted

The unconditional import-time audit hook was replaced with a session-selected policy. `--music-test-lane=synthetic` is the default. Before test collection, pytest_configure captures the session environment and installs the irreversible synthetic audit callback only for that lane. The same native/service/download/process/network denials and Python-child environment equality checks remain; later test environment changes cannot disable the captured synthetic hook. Exact-owned fixture approval/export wrappers remain autouse in the synthetic lane.

`tests/music_test_policy.py` exposes pure `select_lane` and `audit_policy` evaluators. A separately selected `--music-test-lane=native` requires at least one real-tool opt-in flag equal to string 1; no synthetic audit hook or synthetic approval/export wrapper is installed for that distinct future lane. MUSIC_REAL_AUDIO=1 by itself does NOT silently disable default synthetic protections. Lane selection is not consent, service permission, or a sandbox. No actual command in this round selected native or changed a real flag to 1.

All native-lane tests here use fabricated argv, environment dictionaries and audit event arguments only. They never spawn the renderer, doctor, lms, a model/service, or any network operation. They demonstrate that this plugin's future native branch does not inherit the synthetic render denial or the synthetic PYTHONPATH-equality rule when the existing renderer constructs its child environment. Actual running commands remain zero-flag synthetic under the unchanged parent guard. That external parent guard was NOT removed or modified and still denies native execution in this round's environment. A future authorized native execution needs a separately approved lane/environment; this fix makes no claim it was run or independently qualified now.

`tests/test_approval.py` retains its MUSIC_REAL_AUDIO skip and all approval, retained preview/final byte, metadata and tampered-final checks. Its new-run expected terminal state is now CLEANED with removed=[] for the versioned empty-inventory lifecycle. It was NOT enabled/executed here; its skip is reported, not counted as native coverage. Trusted renderer argv/interpreter/config/environment code was not changed to accommodate tests.

Named policy regressions test default-synthetic denial even with a fabricated opt-in flag; isolated native evaluation of fabricated doctor/render child arguments that omit PYTHONPATH; refusal of native lane selection without opt-in; unknown lane refusal; and preserved synthetic child-environment/network denials. RED: 3 failures because the new pure policy interface was absent, NOT a newly observed native engine failure. GREEN: 3 passed/1 native skip/11 deselected. No real opt-in lane or guard-disable command was executed.

### I4 — shared final-failure accounting for approval and resume

`cleanup.finish_delivery` now owns the shared exception boundary around the entire internal release/reacquire lifecycle, including final lease acquisition, reproof and DELIVERED->CLEANED CAS. It handles failures only after inner lease contexts have exited, reacquires a fresh lease, reloads persisted state and uses save_run's revision/state CAS. It records INCOMPLETE/error only while the current run is still marked DELIVERED. A newer CLEANED state is not downgraded or rewritten. The former duplicated apply/approval-only recording logic was removed. `approve_run` still returns its persisted delivery on cleanup failure; `resume` still surfaces the exception, now backed by truthful durable recovery status for the same failure.

`test_i4_resume_commit_failure_persists_incomplete_and_recovers_truthfully` creates an owned synthetic silent take, registers its synthetic disposable, exercises real approval/export, and interrupts immediately after persisted DELIVERED but before cleanup. Subsequent resume performs actual disposable deletion, then an injected final CAS failure. Assertions establish COMPLETE removal journal, missing target, explicit DELIVERED/INCOMPLETE/error, unchanged exact final package hashes and active engine reservation, and no new export/inference/native calls. Recovery reaches CLEANED with removed=[] and already_absent=['tmp/owned.tmp'], without republishing any package.

`test_i4_failure_recorder_does_not_downgrade_newer_completed_state` simulates a successful final transition followed by an error and requires the saved CLEANED/COMPLETE state bytes/mtime to remain unchanged. Existing approval-path state-commit interruption, quarantine/partial unlink/uncertain receipt failure, legacy no-auto-cleanup and unchanged-resume tests remain. RED: 1 failed/1 passed/14 deselected, showing PENDING after the resume failure; GREEN with existing task3 cleanup siblings: 33 passed. Lock order, completed-only Task2/snapshot/source proof, four-member package, metadata, frozen preferences, explicit revisions and spent reservations are preserved.

### Round-owned commands, guards, failures and exact final gates

NEW exclusive evidence root: `/Users/jestin/Desktop/OutPut/Music-Work/Tests/task3-fix1-23bf70`. Nothing was added to or overwritten inside Tests/task3-6e8c2b. The new inspected recorder is `/Users/jestin/.hermes/profiles/tessa/cache/scratch/task3-fix1-23bf70-recorder.py`, SHA256 `54aa7d51e4f38d88a1fe55a7e95ddc1f38f223850c305ef76257efcd77fc7793`. It asserts the required environment, uses unique absent output/basetemp names, exclusively retains raw stdout.raw/stderr.raw, actual argv/cwd/environment/HEAD/recorder hash/exit in command.json/result.json, and complete before.json/after.json source inventories. Every command's own status remains authoritative, never a fallback from a later pass.

Before every RED, concrete barriers were already installed: first the original synthetic conftest audit/wrappers, then the selected default synthetic policy before collection; the new fix regression fixture additionally forbids coordinator/native singing/inference/network seams and restricts real cleanup to the exact owned fixture root. Only the existing synthetic engine seam writes owned silent PCM WAVs for approval/persistence tests. No native generation or real take approval occurs. Reviewer setup failures are retained as setup failures, not converted into defects.

Every actual round Python/test command AND its relevant children explicitly retained:

    TMPDIR=/Users/jestin/.hermes/profiles/tessa/cache/scratch
    PYTHONPATH=/Users/jestin/Desktop/OutPut/Music-Work/Tests/task2-parent-guard-e584f1
    MUSIC_REAL_AUDIO=0 MUSIC_REAL_MODEL=0 MUSIC_REAL_SINGING=0
    PYTHONDONTWRITEBYTECODE=1

All gates ran from the worktree root. Recorder command form, under those assignments, was:

    /opt/anaconda3/bin/python3 -B /Users/jestin/.hermes/profiles/tessa/cache/scratch/task3-fix1-23bf70-recorder.py <exclusive-label> <underlying-argv>

The 14 retained command folders, each prefixed `task3-fix1-23bf70-`, are:

| Suffix | Exit | Actual output |
|---|---:|---|
| i1-red | 1 | 2 failed, 1 passed; samefile=True |
| i1-green | 0 | 7 passed, 6 subtests passed |
| i2-red | 1 | 5 failed, 3 deselected |
| i2-green | 0 | 42 passed |
| i3-red | 1 | 3 failed, 11 deselected; pure policy API absent |
| i3-green | 0 | 3 passed, 1 skipped, 11 deselected; native gate stayed skipped |
| i4-red | 1 | 1 failed, 1 passed, 14 deselected |
| i4-green | 0 | 33 passed |
| focused-final | 0 | 18 passed in 7.87s; earlier test bytes before a type annotation correction |
| static-candidate | 1 | FAIL: Ruff clean; mypy one missing arguments annotation in test_task3_fix1.py, 85 files |
| focused-exact | 0 | 18 passed in 8.20s; exact committed candidate |
| covering-final | 0 | 293 passed, 4 skipped, 42 subtests in 173.91s |
| static-final | 0 | PASS: Ruff All checks passed; mypy no issues in 85 files |
| full-final | 0 | 768 passed, 10 skipped, 139 subtests in 283.32s |

Each result's source_unchanged was actually true. The intermediate static failure remains failed with its raw FAIL/exit 1 and original diagnostics. It was corrected with a test-only tuple annotation, followed by a fresh exact focused run and complete final gates, not ignored, narrowed or relabelled. The earlier focused-final pass is not misbound to the later annotated bytes. No static source inventory or configuration selection was suppressed/changed; the new two Python files increase the existing released inventory from 83 to 85. The native skips in approval/audio/singing remain skips, not qualification.

Exact final underlying argv (all with the explicit assignments above and NEW absent basetemps):

    /bin/sh ./Test.command tests/test_task3_fix1.py --music-test-lane=synthetic -s --tb=short --basetemp=/Users/jestin/.hermes/profiles/tessa/cache/scratch/task3-fix1-23bf70-focused-exact-base

    /bin/sh ./Test.command tests/test_task3_fix1.py tests/test_task3_cleanup.py tests/test_task3_boundaries.py tests/test_cleanup.py tests/test_approval.py tests/test_coordinator_safety.py tests/test_state.py tests/test_state_resume.py tests/test_state_safety.py tests/test_delivery_safety.py tests/test_specialist_integration.py tests/test_task2_evidence_boundaries.py tests/test_task3_learning.py tests/test_task3_preferences.py tests/test_learning.py tests/test_motif_budget.py tests/test_listening.py --music-test-lane=synthetic --tb=short --basetemp=/Users/jestin/.hermes/profiles/tessa/cache/scratch/task3-fix1-23bf70-covering-final-base

    /bin/sh ./Test.command --tb=short --music-test-lane=synthetic --basetemp=/Users/jestin/.hermes/profiles/tessa/cache/scratch/task3-fix1-23bf70-full-final-base

    /Users/jestin/Desktop/OutPut/Music-Work/Tests/GitHub-Setup-20261203/static-venv/bin/python -B scripts/check_quality.py --root .

Exact individual RED/GREEN argv and -k selectors are in each command.json and the new verification aggregate. All failed raw records and owned synthetic fixtures are retained, with no prior evidence deletion. Scoped ffprobe/full ffmpeg-null decoding was used only for the owned synthetic WAVs; no model/native/audio engine, port 1234, lms/service/start/status, download/install, paid/remote operation, subagent, provider/profile/auth/MCP change or actual run/original/Versions modification occurred. No incident archive access/retry/reroute occurred. Active v5 and operational completion worktree remain untouched, and the original render violation/retention risk is unwaived.

### Raw identities and current/committed final binding

New verifier `/Users/jestin/.hermes/profiles/tessa/cache/scratch/task3-fix1-23bf70-verify.py`, SHA256 `cf0c95db74477f7f7b7df4246b6dac0b6e82cdb02585cacd078edb38c59f4d65`, checks raw stdout/stderr and complete unchanged inventories for every round command, independently parses each static command's own status/diagnostics, and requires focused-exact/covering-final/full-final/static-final bytes to match all 85 CURRENT AND COMMITTED source files. It also verifies the original 20 raw stdout/stderr and before/after pairs against the untouched original controller aggregate, parent guard hash, and this report's unchanged original prefix. Unlike the old summary fallback, it records static-candidate as FAIL.

Actual source-commit verification PASS receipt:

`/Users/jestin/Desktop/OutPut/Music-Work/Tests/task3-fix1-23bf70/task3-fix1-23bf70-verification-source-89952a4.json`

SHA256 `1fbd3c13922f03d6b8291742b833ef848a3e6ce78d1eeab34f17db3d640c657c`.

The final report-only follow-up binding uses a NEW exclusive flat receipt `task3-fix1-23bf70-verification-report-final-23bf70.json` in the same NEW evidence root. Its HEAD identifies the final report commit without a self-referential hash in this document. It must be present/PASS for final handoff. The verifier is invoked directly under the explicit environment above, not inside a recorder folder it would enumerate:

    /opt/anaconda3/bin/python3 -B /Users/jestin/.hermes/profiles/tessa/cache/scratch/task3-fix1-23bf70-verify.py report-final-23bf70

Exact final stdout SHA256:

- focused-exact: `7281b09e78110676a5547090bff9fca82f8cdcd6373296bcf1a47b10b4b7b02f`
- covering-final: `6aa4dfeb3da6e8c7b23ed48ac49d0a65900b9123571de2d8797dad876d008551`
- full-final: `339a46345418314867a0333838864066c4412b52e946bc71f1c18bec9f360768`
- static-final: `0193dda13b31f431788769ce05c0c634077f7f61c05e9b2f573e4a4231fb68ea`
- Final stderr files are all empty, SHA256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- Each exact final before.json AND after.json hash: `b1377e353c544c19b6e34c10ade2e2067d2008a9d33915e0ade55b192d2e32ee`.

The aggregate retains all 14 commands' raw stdout/stderr hashes, complete argv/environment/exit, own parsed static diagnostics, and all 85 source hashes. Corrected production source SHA256:

- cleanup.py: `6a02d93734c29d4b638ae42606bb8f9f123449f67654be952423341f259affe5`
- coordinator.py: `b72b8e5bdbbda93b00d19f94ac181688e6ecf5af6a73f5c3be4117c96951413f`
- learning.py: `84b1a83c2cddb0b75b9633363a987938449ab70ce878cf1544870c09a18953e4`
- owned_records.py: `5b346dbdc26630e5ec540c4f9f627f1b120f174a577639e767ab98cbcb7298af`
- run_policy.py: `e85f1bd0741cd417c6a111d383f91fb3a8832c8cbb13dd39b37a08014b71919c`
- synthetic conftest.py: `efc24b4326c89014c6a42760a0fe7e127e6a2d60b762563872ed4bd6a668218d`
- music_test_policy.py: `a02b6d39f131a07f2e8864818a09357ce41ad98a5012dd4fc80808583bc35647`
- new fix regression tests: `21c15282137331a718174f6126c4c89823ea775c6d68da9bedc9ee5f3b3e956f`

The parent guard remains `f0f9a4b72b406e9e9e653d323048d26bee76dd3b1e77aa84334d48b4d9fe2b3a`. The old controller aggregate remains `35b4496a434acb6c17a3d5e8954f1bbec68db3700828fc17bc3fb358b367580d`. Original scripts/raw records/reviewer probes were not changed to hide failures; the old verifier display issue remains disclosed in the preserved prefix, while the new verifier does not inherit it. Precommit HEAD labels in raw commands do not by themselves certify source identity; exact before/after hashes and git-show comparison to the final commit do.

### Round1 remaining concerns / handoff

All four requested corrections have implementer RED/GREEN and exact-candidate focused/covering/full/static evidence. None is declared independently accepted; parent owns scoped re-review and acceptance. There are no intentionally unresolved I1/I2/I3/I4 code findings in this submission.

Native/music/listening gates remain unexercised. The pure lane-policy test is not a native run, and no synthetic attribution authenticates a listener. Native producer registration remains the explicitly permitted empty-inventory boundary, not newly claimed output coverage. Existing uncertain unlink and snapshot-orphan operator recovery remain conservative limitations. A failure that prevents any further lock acquisition or state persistence cannot magically produce a successful status write; durable journals and original errors remain the recovery basis, with no rollback of deleted bytes claimed. No cap increase, ownership discard, preference reselection, model budget reset, shared-cache cleanup, active-v5 change or relaxation of the original render/retention risk is part of this corrective round.

## 8. Task3 corrective round 2/5 — F1 unrecordable cleanup failures

### Boundary, review, and preserved history

FIX_BASE: `40e099cbadc9a5780565c4d9aec071f8e8e80c36`, verified clean on feature/finish-engineering before this round. The entire round1-containing report prefix is retained byte-for-byte: 55107 bytes, SHA256 `83444ac973835217752da720b2443d99abd3f8d309a7d079a63e23912509aa3e`. The original task brief was read first, then this report, the scoped re-review, global constraints and named actual source/test consumers. This is a narrow F1 exception-contract correction, not Task4 or a renewed native/music/vocal/model budget.

`.superpowers/sdd/task_plan/task-3-fix-round1-rereview.md` was read and hash-checked as `30dd6d20514c38c62469a2ffc84928a000fdf7aa0004458a731ece15570ebf52`. The original reviewer independently credited original I1/I2/I3/I4 ADDRESSED, with one new Important fix-diff blocker F1 and both scoped verdicts CHANGES REQUESTED. No Critical/Minor/out-of-scope finding was raised. Those credited corrections were not reopened or refactored. The prior appendix's unconditional description of the returned-delivery error contract was incomplete when the recorder itself failed; this section corrects that statement without erasing it.

The original F1 probe and script under scratch/task3-fix1-rereview-b6e740 remain read-only. Its actual stdout was read and SHA256 checked as `daeacc7795607af581e4cf54c27f63aed28d308337914dc7a774e9c4e59895a4`; stderr remains empty, SHA256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`. Its exit 0 means exception masking was reproduced, NOT acceptance. It used labelled in-memory checkpoint/lease/load/save stand-ins, not an actual approved take, disk failure, rendered delivery or deletion. No original probe or historical gate command was rerun as confirmation.

Corrective source/test commit: `322705a0038043a21bb966fa14a902d158f6a445`, `fix(task3): propagate unrecordable cleanup failures with original cause`. Exactly four allowlisted paths changed: music_pipeline/cleanup.py, music_pipeline/coordinator.py, tests/test_task3_cleanup.py, tests/test_task3_fix2.py; 210 insertions/22 deletions. The report-only follow-up is the commit containing this appendix. Prior implementation, fixes, reports, raw evidence and receipts remain preserved; no amend/reset/history rewrite, push or remote publication occurred.

### Exact corrected API and exception contract

`finish_delivery(run_path, *, return_on_recorded_failure=False)` is the narrowly extended shared boundary. The new option must be an actual bool. Default behavior remains suitable for resume: a lifecycle failure is recorded when possible, then the ORIGINAL lifecycle exception is re-raised. The default does not turn resume failure into a normal return.

Approval now calls `finish_delivery(path, return_on_recorded_failure=True)` directly. Its old broad catch/reload/normal-return assumption was removed. There is no approval-layer suppression of failure-recorder lease/load/save errors.

Within the shared handler, after internal lifecycle lease scopes have unwound:

1. Reacquire a fresh coordinator lease and reload actual persisted state. If still marked DELIVERED, prepare INCOMPLETE and this specific lifecycle exception's type/message.
2. Save through the existing revision/state CAS, then load back under that same lease. A returned failed delivery requires a strictly advanced revision and agreement of observed path/state/revision/complete evidence with the just-saved checkpoint. A preexisting INCOMPLETE label, even with identical error text, does not substitute for the new write and confirmation.
3. If error recording cannot acquire its lease, load state, save status, or read back the committed checkpoint, propagate that recorder error explicitly `from` the original lifecycle exception. Both error objects/tracebacks remain available through exception chaining. If a supposedly completed write cannot be confirmed, raise an explicit RuntimeError chained from the original lifecycle error instead of manufacturing a normal approval response.
4. A newer CLEANED state can be returned to approval only after read-only completed-state proof. `_confirmed_cleaned` reuses the previously existing plan/journal/absent-target completion checks, including cleanup_plan's actual delivery proof; it does not rely on a CLEANED label alone. This small extraction is solely the proof needed by the F1 return contract and unchanged completed-resume behavior, not a new cleanup route. It does not rerun export, inference or destruction and does not rewrite/downgrade the newer state.
5. If neither a specific newly recorded failure nor a completed state can be confirmed, the original lifecycle error propagates. No error path retries the internal lifecycle, export, inference or deletion to hide a bookkeeping fault.

The I1 retained alias/identity policy, I2 byte ceilings/serializer, I3 synthetic/native lane split and I4 fresh-lease/CAS/no-downgrade behavior remain intact. Four-member package/source/snapshot/approval linkage, frozen preferences, prior takes, spent reservations and the exhausted vocal budget are unchanged. When storage/locking really prevents recording, the honest remaining signal is the propagated chained error and retained journal—not a fabricated successful write or stale PENDING return.

### RED/GREEN and regression meaning

Before the first RED, selected default synthetic conftest safeguards and the unchanged external parent guard were active. The new pure F1 test module adds autouse process/socket/native/model/export/deletion prohibitions, then only installs exact-owned-path, explicitly labelled checkpoint/lease/state stand-ins. Its synthetic checkpoint contains a labelled canary map, NOT a valid delivery package presented to native/delivery-proof acceptance. It calls the actual approve_run and finish_delivery wrapper with a stand-in internal lifecycle error. All pure cases assert a single lifecycle attempt, no export/inference/destruction retries, and unchanged delivery evidence.

`tests/test_task3_fix2.py` covers:

- Recorder lease refusal, initial load refusal and save refusal, each with both PENDING and a preexisting matching INCOMPLETE/error label: six cases must propagate the actual recorder exception with the original lifecycle exception as `__cause__`, leaving the stand-in saved evidence unchanged.
- A recorded failure's normal approval return only after the specific write, revision advance and readback, preserving the delivery canary map.
- A no-op/unconfirmable status-write injection with a stale matching label: explicit confirmation error, not a stale normal return.
- Failure of readback after a status write: propagate the readback error with original cause rather than asserting that confirmation succeeded.
- Default resume-helper behavior: preserve the original lifecycle exception type/object after successful error recording.

Actual RED: 8 failed, 2 passed in 0.08s, exit 1. Six refusal cases returned normally in the old code, the unconfirmed stale-label case returned normally, and the readback-refusal case lacked the explicit original cause. These are caller/recorder contract defects, not native/disk failure claims or fixture-setup failures. Existing recorded-error and default original-exception behavior passed at RED and remain protected. All RED bytes and owned fixtures were retained.

Actual first GREEN with existing Task3 cleanup/round1 siblings: 45 passed in 18.22s, exit 0. A later necessary positive regression was then added to tests/test_task3_cleanup.py: `test_f1_approval_returns_confirmed_newer_completed_state_without_retries`. It uses the existing owned synthetic-silence engine seam and real local approval/export/deletion mechanics, commits CLEANED, and injects a post-CAS notification error. Approval returns only the proved newer completed state; exact saved state bytes/mtime and package hashes survive, with exactly one final export, one cleanup application and one final commit. This is synthetic technical contract evidence, NOT a listener or native-music acceptance event.

Existing actual synthetic tests also continue to cover recorded approval-path CAS failure, resume-path failure recording/recovery, completed-state no-downgrade, complete journal, truthful already_absent accounting, retained package/source evidence and no budget/inference renewal. The final focused result includes all ten pure F1 cases and the new actual synthetic completed-approval case. The first GREEN is accurately retained as an earlier test checkpoint, not misbound to the final added test bytes.

### Exact round2 commands and actual outputs

NEW exclusive evidence root: `/Users/jestin/Desktop/OutPut/Music-Work/Tests/task3-fix2-a69e20`.

NEW inspected recorder: `/Users/jestin/.hermes/profiles/tessa/cache/scratch/task3-fix2-a69e20-recorder.py`, SHA256 `38440fb7d625d1376dae06365aa84db4da2fe4a3bd498e4da737f996cbfe44ac`. It requires absent exclusive command directories/basetemps and retains exact argv/cwd/environment/HEAD/recorder hash, actual exit, original stdout.raw/stderr.raw and full before.json/after.json source inventories. Each command's own raw exit/status is authoritative. No old root was extended or overwritten, and no reader-formatted text was substituted for raw bytes.

Every actual Python/test/probe/verification command AND relevant child explicitly retained:

    TMPDIR=/Users/jestin/.hermes/profiles/tessa/cache/scratch
    PYTHONPATH=/Users/jestin/Desktop/OutPut/Music-Work/Tests/task2-parent-guard-e584f1
    MUSIC_REAL_AUDIO=0 MUSIC_REAL_MODEL=0 MUSIC_REAL_SINGING=0
    PYTHONDONTWRITEBYTECODE=1

Actual cwd was the github-publish worktree. Recorded command form under that prefix:

    /opt/anaconda3/bin/python3 -B /Users/jestin/.hermes/profiles/tessa/cache/scratch/task3-fix2-a69e20-recorder.py <exclusive-label> <underlying-argv>

All six command-folder labels have prefix `task3-fix2-a69e20-`:

| Suffix | Exit | Actual retained output |
|---|---:|---|
| f1-red | 1 | 8 failed, 2 passed in 0.08s |
| f1-green | 0 | 45 passed in 18.22s |
| focused-final | 0 | 11 passed, 17 deselected in 1.34s |
| covering-final | 0 | 304 passed, 4 skipped, 42 subtests in 179.28s |
| static-final | 0 | PASS: Ruff All checks passed; mypy no issues in 86 source files |
| full-final | 0 | 779 passed, 10 skipped, 139 subtests in 287.08s |

There were no other intermediate failing round2 test/static commands. Source inventories were actually unchanged during each of the six runs. No assertion, source/static inventory, exclusion or configuration was weakened/narrowed. The new pure regression module adds one released Python file, giving 86. Opt-in approval/audio/model/singing skips remain unexercised, not silently counted as qualification. Round1 full768/static85 remains its historical candidate evidence, not qualification automatically transferred to changed F1 source.

Exact RED underlying argv:

    /bin/sh ./Test.command tests/test_task3_fix2.py --music-test-lane=synthetic --tb=short --basetemp=/Users/jestin/.hermes/profiles/tessa/cache/scratch/task3-fix2-a69e20-f1-red-base

Exact first GREEN underlying argv:

    /bin/sh ./Test.command tests/test_task3_fix2.py tests/test_task3_cleanup.py tests/test_task3_fix1.py --music-test-lane=synthetic --tb=short --basetemp=/Users/jestin/.hermes/profiles/tessa/cache/scratch/task3-fix2-a69e20-f1-green-base

Exact final focused/covering/full/static underlying argv, all with the explicit environment above:

    /bin/sh ./Test.command tests/test_task3_fix2.py tests/test_task3_cleanup.py -k f1 --music-test-lane=synthetic --tb=short --basetemp=/Users/jestin/.hermes/profiles/tessa/cache/scratch/task3-fix2-a69e20-focused-final-base

    /bin/sh ./Test.command tests/test_task3_fix2.py tests/test_task3_fix1.py tests/test_task3_cleanup.py tests/test_task3_boundaries.py tests/test_cleanup.py tests/test_coordinator_safety.py tests/test_approval.py tests/test_state.py tests/test_state_resume.py tests/test_state_safety.py tests/test_delivery_safety.py tests/test_specialist_integration.py tests/test_task2_evidence_boundaries.py tests/test_task3_learning.py tests/test_task3_preferences.py tests/test_learning.py tests/test_motif_budget.py tests/test_listening.py --music-test-lane=synthetic --tb=short --basetemp=/Users/jestin/.hermes/profiles/tessa/cache/scratch/task3-fix2-a69e20-covering-final-base

    /bin/sh ./Test.command --tb=short --music-test-lane=synthetic --basetemp=/Users/jestin/.hermes/profiles/tessa/cache/scratch/task3-fix2-a69e20-full-final-base

    /Users/jestin/Desktop/OutPut/Music-Work/Tests/GitHub-Setup-20261203/static-venv/bin/python -B scripts/check_quality.py --root .

### Raw/source/commit binding and remaining concern

New verifier `/Users/jestin/.hermes/profiles/tessa/cache/scratch/task3-fix2-a69e20-verify.py`, SHA256 `61c7bc93d5cefe46d26c8f0b87169102f24344177cf021cc0560a52b13d0efc7`, verifies each round command's original raw pair/status and unchanged full inventory, and binds final focused/covering/full/static inventories to all 86 CURRENT AND COMMITTED source bytes. It checks the 55107-byte report prefix, unchanged parent guard, and original20 plus round1's14 raw pairs against their existing immutable aggregates, without rerunning their commands or changing any old script/record. Static status is parsed from each command's OWN JSON, without the old summary fallback.

Actual source-commit verification PASS receipt:

`/Users/jestin/Desktop/OutPut/Music-Work/Tests/task3-fix2-a69e20/task3-fix2-a69e20-verification-source-322705a.json`

SHA256 `e6a6224861c91ce04005de19093268562afdb47477872b9991ef9c7fe6698d5c`.

After the report-only follow-up, final HEAD binding is the NEW exclusive flat receipt `task3-fix2-a69e20-verification-report-final-a69e20.json` in this new evidence root. It must exist/PASS for final handoff and records that report commit's HEAD without a self-referential hash in this document. Invocation under the explicit environment above, directly rather than inside a recorder folder being enumerated:

    /opt/anaconda3/bin/python3 -B /Users/jestin/.hermes/profiles/tessa/cache/scratch/task3-fix2-a69e20-verify.py report-final-a69e20

Exact raw stdout SHA256:

- f1-red: `72c6d2a9c108bcf9960df9210acddd31fa5329629c7c860b3704ca7dcefa3481`
- f1-green: `14668e78caf697d511e5ee8001bcd5a1b67ae422da38c852c2b86fe7c90a8477`
- focused-final: `f9009042b239af3b178b2fe0279ab31ca6542484beed2fb62eedb81ebd5e3e99`
- covering-final: `d69dea5c5d391db99bd363a13cfd45ad9bff15bb5ef03bb752e34fbb3ea19a72`
- full-final: `4a021f5d3c0d77b21416c761d3b993f4bd1271baae92929ce2f44dcd6f011c5a`
- static-final: `94ece7ff957d458a94c10f298550e9512106f2b5d105d26059990c60f80bf2d8`
- All six stderr files are empty, SHA256 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
- Each final focused/covering/full/static before.json AND after.json hash: `a4e54a3a6ee7454a9ab8d13ed271519511f7a79a19d876de91177b3cb596ccaa`.

Changed source/test SHA256 (complete 86-file map and every exact command are in the aggregate):

- cleanup.py: `9286fc10775f88e996e925d470039690f9ddbd48a20ad725ee55acf56a8c3917`
- coordinator.py: `dbcf6c546216435442e8b9b0d4ddd81f6730a6599e7a73950b66f89eac6ed44e`
- test_task3_cleanup.py: `719736dfaa5189adc987aa6a2ddaed6d5c7634c81fb0de9b1cfff3bbb70aea03`
- test_task3_fix2.py: `81e0ae9e76308e272f23f3de861cb1a048ed59ad2af48ca5e05043e430977af5`

Parent guard remains `f0f9a4b72b406e9e9e653d323048d26bee76dd3b1e77aa84334d48b4d9fe2b3a`. Original aggregate remains `35b4496a434acb6c17a3d5e8954f1bbec68db3700828fc17bc3fb358b367580d`; round1 final aggregate remains `be8e9148c45cfa24a875352110db6117929ab2affcad81a97a29800984cea8f1`. Those historical failures and their report qualifications are preserved. New gate identity relies on actual file hashes/git-show comparison, not precommit HEAD labels alone.

F1 has implementer RED/GREEN and exact-candidate final evidence, but independent F1/new-fix-diff review and Task3 acceptance remain parent-owned and pending. The original credited I1–I4 corrections are not newly self-certified or reopened. Native/model/singing/listening gates remain unexercised; no pure caller stand-in or synthetic approval authenticates a listener. Scoped ffprobe/full ffmpeg-null decoding in existing actual synthetic lifecycle tests is not native music rendering or generation. No actual native-lane/flag1, native doctor/render/model/singing/service/lms/port1234 call, download/install, paid API, remote publication/merge, profile/provider/auth/default/MCP change, operational run/original/Versions modification, shared/HF sweep, incident-archive access/retry/reroute or subagent dispatch occurred. Active v5 stays untouched and original render/retention risk remains unwaived. A genuinely unavailable recorder still cannot promise a durable write; it now produces an explicit propagated error preserving both causes, without retrying destruction or fabricating completion.
