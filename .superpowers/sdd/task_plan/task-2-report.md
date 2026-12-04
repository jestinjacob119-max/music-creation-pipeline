# Task 2 implementation report

Status: DONE_WITH_CONCERNS. Implementation is qualified by the synthetic/local protocol and static gates below, not independently reviewed or qualified with a native model/music render. The initial red fixture had a renderer-isolation error, disclosed under Scope incident. Parent review is required before downstream use.

## Source and commits

- Accepted BASE / implementation parent: 3b9049547024694193f949d99aa7b1f72ef87f6a.
- Implementation commit: cc0412bfe2590056d02867e0e020b41f807c2f28 (non-amending, local only).
- This report is a separate documentation-only follow-up commit; its exact object ID is returned with the final handoff rather than attempting a self-referential hash inside this file.
- Branch: feature/finish-engineering, isolated github-publish worktree. No push, merge, PR, provider/profile/service/configuration change, installation, download, real approval or Versions/original/active-run edit.
- The implementation diff was self-reviewed, including the new persistence/compiler helpers. `git diff --check` and the staged equivalent passed before the source commit.

Source/tests allowlist in the implementation commit:

    music_pipeline/cli.py
    music_pipeline/coordinator.py
    music_pipeline/engines/instrumental.py
    music_pipeline/engines/specialists.py
    music_pipeline/listening.py
    music_pipeline/orchestration.py
    music_pipeline/specialist_controls.py
    music_pipeline/specialist_workflow.py
    tests/test_specialist_integration.py
    tests/test_motif_budget.py
    tests/test_plan_stage.py
    tests/test_plan_review_claims.py

Documentation allowlist: this report only. No installed engine CLI wrapper was edited. The specialist adapter change is documentation/limitation wording only; its reviewed schema/transport/API behavior was not replaced.

## API, state and version contracts

`new_run` retains `plan_stage_version=1` for every new run and `orchestration_version=1` only for orchestral instrumentals. It records `specialist_workflow_version=1` on new eligible instrumental routes: folk/orchestral/jazz/electronic, 12TET, 4/4. Historical unmarked runs do not acquire the four new calls. Singing is excluded.

`resume(..., assisted=None, endpoint=None, model=None, seed=None, max_repairs=None)` distinguishes unspecified settings from explicit changes. Ordinary CLI adds mutually exclusive `--assisted` / `--unassisted`, plus `--seed` and `--max-repairs {0,1,2}`. New unspecified assistance is true; unspecified resume settings adopt recorded values. Changes remain possible before any model reservation, but after the first reservation all recorded workflow settings are frozen, including at early stop/terminal states. Default motif seed remains 20261202; PLAN and specialist seeds remain 20261203. An explicitly supplied seed overrides all stages. Default model remains music-pipeline-completion-9b, endpoint http://127.0.0.1:1234/v1, maximum repairs 2 (three total attempts). These are configuration defaults, not services started or contacted for this task.

Mode values:

- `native`: separately reserved motif, PLAN, harmony, arrangement, performance and post-render review.
- `supplied_offline_bypass_native_qualification`: explicit choices before the first reservation bind an offline bypass. Eligible-run version metadata remains available to govern this mode; it does not assert native qualification. No model job is created. A reserved/failed native job cannot be erased by supplying choices. Matching supplied choices on an already completed native-origin take do not rewrite its origin. Receipt-only motif interruptions also retain model origin when matching choices are supplied on resume.
- `native_revision_explicit_choice`: an explicit revised effective choice, not newly model-authored motif output; see revision policy below.

New evidence fields:

- `workflow_settings`: assisted, endpoint, model, seed override or null, max_repairs.
- `specialist_jobs[stage]`: canonical owner, reservation, reservation_sha256; validated completions add receipt_sha256, decision_sha256 and attempt_sha256. Failed adapter receipts add failure_receipt_sha256 and failure_attempt_sha256 and remain stopped.
- Reservation: schema_version=1, stage, owner, canonical run path, mode, take_index, settings, attempt_allowance, dependencies, source_identity_sha256.
- `specialist_order`: actual reservation order, not a conceptual teaching order.
- `specialist_controls`: separately validated harmony/arrangement/performance dictionaries. `choice` and the original motif receipt are not rewritten to contain them.
- `machine_review`: the review decision, never approval. `machine_checklist`: focus/recommendation rows requiring human listening.
- Existing motif/PLAN aliases remain: motif_job/settings/receipt_sha256/original_choice; plan_job/bounded_plan/receipt_sha256/origin_choice_sha256.

`compile_score` and `render_choices` accept optional `controls=None`. A supplied controls dictionary must contain exactly harmony, arrangement and performance. Existing no-controls callers retain their note behavior. `orchestrate` adds optional `lead_handoff=None`; null retains legacy flute contrast, while explicit specialist `none` disables it.

## Artifact and dependency policy

    frozen brief
      -> motif reservation -> actual shared-adapter HTTP -> attempts + motif receipt
      -> immutable motif_original_choice
      -> existing CANDIDATES preference hook -> effective choice + explicit origin hashes
      -> PLAN reservation -> bounded PLAN receipt
      -> harmony reservation/receipt
      -> arrangement reservation/receipt (depends on harmony)
      -> performance reservation/receipt (depends on harmony and arrangement)
      -> compile_score(brief, effective choice, PLAN, separate controls)
      -> reserved engine job -> score + engine receipt + WAV
      -> independent ffprobe / full ffmpeg decode / exact WAV hash verification
      -> review reservation/receipt with bounded actual score/audio facts and hashes
      -> machine checklist -> listening-pack consumer
      -> AUDITION_PENDING four-file preview, never inferred approval

Each reservation exists in run state and an exclusive fsynced `evidence/<owner>-reservation.json` BEFORE invoking the adapter. Adapters exclusively create their job directories. Motif owner uses model-UUID, PLAN plan-UUID, and later jobs specialist-<stage>-UUID. Input dependencies bind canonical brief/choice/PLAN/prior/observations hashes as applicable, original motif identity, effective choice origin and all earlier raw receipt hashes. Reservations also bind stage/mode/owner/take/settings/attempt allowance and source revision.

The source-revision manifest conservatively freezes all knowledge registry/snapshot bytes plus that stage's required instruction bytes for assisted jobs; it is not a claim that every frozen reference was sent. Actual consumed manual/example/schema and reference projections are checked against the adapter receipt, on-wire prompt and raw source bytes. Unassisted jobs bind only their applicable bounded schema, not assisted knowledge. Changes to even unused registry bytes can conservatively stop an assisted resume. No hot migration/rebase mechanism is implemented.

Completed jobs validate their reservation file, stage/settings/input identities, actual on-wire locked/prior inputs, supplied source projection/identities, actual final model response/decision, raw attempt files and raw receipt hash. Recorded controls, aliases, job inventory and stage order are checked too. Missing completed outputs/checklists fail closed. Completed reuse writes neither job files nor timestamps; unchanged terminal resume does not change state/package bytes. Missing/incomplete reservations never allocate a replacement UUID. A complete receipt-only interruption is adopted only after these checks. Failed evidence stays failed. The RENDER reservation-without-receipt hole is closed for both instrumental and singing routes, using guarded fixtures for singing.

CANDIDATES preference interface retained for Task 3:

- `motif_original_choice` and the raw motif receipt remain the base model decision.
- `choice` remains the effective downstream validated choice after `apply_preferences`.
- `choice_origin` retains model_receipt and preference_overrides and adds base_choice_sha256 and effective_choice_sha256.
- PLAN and later jobs consume/hash the effective choice. Preference-derived rhythm/development is not presented as a changed model receipt. History selection itself is not hardened/frozen by this task; that remains Task 3.

Explicit revision policy is deliberately coarse: preserve prior take evidence/jobs/files and the original motif job; invalidate and rerun the complete downstream PLAN -> harmony -> arrangement -> performance -> engine -> review chain against the explicitly revised effective choice. `prior_takes` holds the previous evidence without recursively duplicating its history. No fine-grained decision reuse is claimed. Original motif origin remains attributable, and revision provenance explicitly labels supplied changes as non-model-authored. Already-spent singing engine budgets cannot be renewed by this revision API; an operator ruling is required instead.

## Actual compiler and review consumption

Harmony selected chords and change_every_bars change the harmonic map, backing notes and bass events. Open voicing deterministically raises alternating chord members an octave. Motif intent, written clock, tempo and whole-bar allocation are retained. `specialist_resolutions.unreached_harmonic_cells` lists zero-based selected cell indexes not reached by short scores; it is not an audibility assertion.

The four ordered section_texture values affect actual support density. Thin retains downbeat harmony/bass support; balanced retains written support; full adds bounded half-beat support events. Explicit melodic ownership survives filtering, including when a supporting-role viola temporarily carries the tune. Handoffs are genuinely none/flute contrast/viola return. The measured orchestral palette uses conservative octave-equivalent writing ranges. Nonorchestral handoffs are rejected rather than approximated.

Performance changes real per-note MIDI velocity, gate (.98 connected / .62 detached) and bounded timing (zero or positive <=18ms, section-contained). Specialist timing replaces legacy style swing rather than leaving a hidden jazz timing override. Every final SoundFont note is checked against paired key/velocity zones. Nearest admissible velocity resolution is deterministic and disclosed per note; no independent-range shortcut or acoustic dynamic/articulation/legato/humanization claim is made. Synth notes have no sample-zone claim. Pure installed MIDI math tests exercise real resulting tick/release/velocity differences and section containment without invoking audio rendering.

Score provenance contains specialist_controls and specialist_resolutions; engine receipts record those and score_sha256. After independent WAV verification, review receives bounded score counts, clock, sections, decoded format facts and exact score/audio/engine hashes, never raw audio, paths, file contents, commands or an assertion that the model listened. Expected score contents are independently recompiled and compared before supplying review facts. The real listening-pack consumer revalidates jobs and consumes machine_review/machine_checklist. A revision suggestion does not trigger automatic generation, repair or approval.

Preview remains exactly music.wav, Description.md, Tags.md, production.json. Extra controls/review/source receipts remain outside this four-file package and are linked from production provenance. Tests check 170..190 description words, comma-separated tags, exact package membership and byte/timestamp stability on resume. Existing lyric/voice/listening gates are retained; no real output was approved.

## Actual commands, red/green and qualification receipts

All raw evidence is outside tracked production at:

    /Users/jestin/Desktop/OutPut/Music-Work/Tests/task2-7f82d1/

Each prefix below has `.json`, `.stdout` and `.stderr`. The recorder checked all targets absent before command execution and used exclusive creation. stdout/stderr were written as original bytes, preserving final newlines. Each JSON records exact argv, cwd, exit code, HEAD, per-file Python SHA-256 inventory, diff hash and raw stdout/stderr hashes. No old Task1 receipt name was reused. All recorded stderr files are empty; pytest failures/errors and static JSON appear in stdout, not suppressed. The recorder itself is task-owned scratch: /Users/jestin/.hermes/profiles/tessa/cache/scratch/task2_record_7f82d1.py.

Execution wrapper for every listed test/static command:

    /opt/anaconda3/bin/python3 /Users/jestin/.hermes/profiles/tessa/cache/scratch/task2_record_7f82d1.py <unique-prefix> <exact-command-below>

Primary commands:

    /bin/sh ./Test.command tests/test_specialist_integration.py --tb=short
    /bin/sh ./Test.command tests/test_specialist_integration.py -k 'inventory or supplied_match or real_packet_consumer' --tb=short
    /bin/sh ./Test.command tests/test_specialist_integration.py -k actual_locked_wire --tb=short
    /bin/sh ./Test.command tests/test_motif_budget.py --tb=short
    /bin/sh ./Test.command tests/test_specialist_integration.py tests/test_motif_budget.py --tb=short
    /bin/sh ./Test.command tests/test_specialist_integration.py -k installed_midi --tb=short
    /bin/sh ./Test.command tests/test_specialist_integration.py -k 'installed_midi or terminal_missing_checklist' --tb=short

Final covering command:

    /bin/sh ./Test.command tests/test_specialist_integration.py tests/test_motif_budget.py tests/test_plan_stage.py tests/test_plan_review_claims.py tests/test_orchestration.py tests/test_instrumental.py tests/test_cli.py tests/test_listening.py tests/test_specialists.py --tb=short

Full and static commands, executed on the clean implementation commit:

    /bin/sh ./Test.command --tb=short
    /Users/jestin/Desktop/OutPut/Music-Work/Tests/GitHub-Setup-20261203/static-venv/bin/python -B scripts/check_quality.py --root .

Actual chronological results (all intermediate failures retained):

- red-integration-01: exit 1; 38 failed, 22.85s. Written before implementation. Also exposed the scope incident below.
- green-integration-01: exit 1; 28 failed, 10 passed, 21.10s. Fixed a real nested-state reference invalidation after atomic save; no fabricated result substituted.
- green-integration-02: exit 0; 38 passed, 28.39s.
- red-hardening-01: exit 1; 6 failed, 1 passed, 46 deselected, 6.40s (inventory, missing decisions, mode/order, receipt-only origin and checklist consumer).
- green-hardening-01: exit 0; 53 passed, 42.92s.
- covering-01: exit 0; 183 passed, 5 skipped, 15 subtests, 96.18s. Same covering list except motif-budget suite was not yet included.
- static-first-01: exit 0; Ruff and mypy clean for 75 source files, earlier candidate only.
- covering-motif-red-01: exit 1; 7 failed, 1 passed, 5.97s. Old fixtures assumed no later specialist calls and patched the historical seam. Historical motif/PLAN tests now explicitly construct unmarked runs and retain their assertions; new marked budgets/interruption/failed settings are separately exercised in test_specialist_integration. No inventory exclusion or skip was added.
- red-wire-01: exit 1; 1 failed, 56 deselected, 1.12s. Receipt-only corruption of the actual locked wire was accepted before the fix.
- green-wire-motif-01: exit 0; 65 passed, 52.97s.
- midi-boundary-01: exit 0; 6 passed, 57 deselected, 2.65s.
- covering-final-01: exit 0; 202 passed, 5 skipped, 15 subtests, 108.91s, before final self-review hardening.
- red-final-review-01: exit 1; 2 failed, 5 passed, 58 deselected, 4.00s. Found hidden jazz swing overriding quantized timing, and missing terminal checklist acceptance.
- covering-final-02: exit 0; 203 passed, 5 skipped, 15 subtests, 110.83s. Final source bytes.
- full-qualified-01: exit 0; 614 passed, 10 skipped, 139 subtests, 163.00s. No inventory narrowing or native-gate skip changes.
- static-qualified-01: exit 0; status PASS, Ruff `All checks passed!`, mypy `Success: no issues found in 75 source files`; both child exits 0 and stderr empty. No excluded unreleased files reported.
- qualification-identity-01: exit 0; PASS. Command: /opt/anaconda3/bin/python3 /Users/jestin/.hermes/profiles/tessa/cache/scratch/task2_verify_evidence_7f82d1.py. Checks every raw receipt hash and directly compares final covering/full/static source inventories to committed/current Python bytes.

Final canonical Python source-manifest SHA-256:

    fae66d39c7985802905b1fc85881cafd52dc463dd2c23aa48e6583856c3bbdcd

This is SHA-256 of sorted compact JSON for the per-file source hashes. Full/static receipts both identify cc0412bfe2590056d02867e0e020b41f807c2f28 and an empty working diff. The covering command ran immediately before that commit; its per-file hashes equal the full/static/committed inventories. `source_unchanged` in the static report only means unchanged during that command; it is NOT asserted to equal an older baseline. The separate identity verifier establishes exact candidate equality.

Final raw stdout identities:

- covering-final-02.stdout: e44ef70aeb7d0996ac85b014c95b5772149b424e9e9523a8bd57d24f27c42ce3
- full-qualified-01.stdout: 57607e8bebb7b6ff04368a96fb82b4549b90f678f106c82d913b8c8168100cfc
- static-qualified-01.stdout: 9ee81f1aeae58c475f866286c3a6de04cad76cfaf43f3e4ef98a9eb29768e0ed

Installed source identities used by the pure MIDI boundary test:

- studio.py: 53a2f01728bd8d8e3b3db6b47a663c43b62e28702cf6cfc03ffd8d30eedd94c9
- musiclib/model.py: eee911571f24427d9724497326a3235465589fd5e8b7498c6cd01d621233df9a
- musiclib/played.py: 91b20d84662e84f5037591c71e244890fb1bb43f72d64ad84f0f8babec9318b0

## Scope incident and concrete concerns

The first red test `test_reserved_engine_missing_receipt_stays_stopped_instrumental_and_singing` initially omitted renderer monkeypatch guards. Because BASE really had the missing-receipt reroll hole, its instrumental branch invoked the installed studio doctor/validate/render commands on the explicitly disposable synthetic-choice fixture. This violated the task's no-native-renderer constraint. It generated a 27-second sampled instrumental fixture, not a singing/model-service run, and no listener approval. The loop failed on the instrumental assertion before reaching singing. Its receipt actually records all three tool exits 0, audio SHA-256 d2f3094be949305647a663f1e27ae25dfe1f6384876f64c0810a195aa1525dfd, and audition_approved=false. This output is NOT used as Task2 native music qualification.

Original incident receipt (left unchanged):

    /private/var/folders/4l/166q0_hj6n98qttdjk48ln_r0000gn/T/pytest-of-jestin/pytest-149/test_reserved_engine_missing_r0/instrumental/run-0db9979a3e31/engine-6b63d3656e594b238d661aaa5e6cd92d/receipt.json

Receipt SHA-256: 0e9008dc9377733ec5b9f11f52eda5de3a4e25c487be375ff262b7a246170695. The original disposable engine/preview tree was not deleted or overwritten. An attempted `cp -R` archive to the task evidence folder was blocked by the approval layer; no approval/configuration change or bypass was attempted. The original remains in pytest's system temporary tree and therefore has external-retention risk. The initial tests also inherited that system TMPDIR; subsequent execution explicitly exported /Users/jestin/.hermes/profiles/tessa/cache/scratch as TMPDIR. Both instrumental/singing renderer seams in the reservation fixture are now forbidden-call guards, and all subsequent intended engine execution uses the declared synthetic silent-WAV fixture. Actual ffprobe/ffmpeg verification decodes that owned synthetic WAV; pure installed MIDI math does not render audio.

No native model was requested, no real 1234 service was called by the task fixtures, no singing was generated, no asset was acquired, and no real/active pending run was approved or changed. The incident is disclosed rather than presented as synthetic-only compliance.

Runtime limitations and required parent follow-up:

- Parent independent Task2 review is still required. No helpers/reviewers/subagents were used.
- Parent native qualification must exercise installed 9B with ordinary CLI, no --choices, separate successful jobs, real downstream rendering and exact unchanged resume. The synthetic WAV tests are silent protocol/technical fixtures, not sound/artistic evidence.
- The pure installed MIDI/schema boundary and catalogue/configuration bindings remain host-dependent. Portability is not implemented here. No dependency was installed or added.
- Matched assisted/unassisted behavior is supported and fixture-tested; native comparative quality/listening is not established.
- Long-form/native audio, acoustic role balance, musical endings, sampled articulation/dynamics/legato and genre authenticity require native rendering and genuine human listening. No subjective acceptance is inferred.
- New review observations intentionally cover bounded technical/score facts, not an invented perceptual analysis or claim that the text model listened.
- Revision policy is full downstream invalidation, not fine-grained reuse. A supplied offline run stays offline. Native-origin revised choices are explicitly supplied controls, while the original motif remains preserved evidence.
- Failed/incomplete reservations require explicit operator review, not an automatic retry/reset tool. Exhausted vocal budgets are not reopened.
- Task3 preference-history hardening, later study/cleanup/portability tasks and original/Versions operations are intentionally untouched.

## Task 2 fix round 1/5 — existing-evidence and final-delivery boundaries

Disposition: I1, I2, I3 and M1 have source corrections and actual synthetic regression coverage; parent scoped re-review still owns acceptance. The completed independent review at 2e073267bfba2286da3a641002e5b6ca08c6dc0f was CHANGES REQUESTED for both compliance and quality. Its HTTP429 interruption was not an absent verdict or a reset of this implementation round. This append does not replace or waive the historical claims/incident above.

Starting reviewed HEAD: 2e073267bfba2286da3a641002e5b6ca08c6dc0f. Original source implementation: cc0412bfe2590056d02867e0e020b41f807c2f28. Fix source commit: 78368fbcf42c5159002f257bbd8c9da8cf1ba755, non-amending and local only. This appended report is committed separately; the documentation commit ID is returned in the handoff. No shared merge or remote write occurred.

Exact fix source/tests allowlist:

    music_pipeline/coordinator.py
    music_pipeline/engines/local_llm.py
    music_pipeline/engines/specialists.py
    music_pipeline/specialist_workflow.py
    tests/test_specialist_integration.py
    tests/test_task2_evidence_boundaries.py

Documentation allowlist: append to this report only. The independent review, reviewer probes/records, parent guard and original parent contract probes were not edited. No installed engine wrapper, workflow version, model default, provider/profile, global configuration, credential, asset or dependency was changed. The original mode/revision/dependency policy remains unchanged.

### I1 — actual effective response-format identity on every retained attempt

The original adapters and shared transport now use pure shared `response_format`, `choice_schema`, `plan_schema` and `specialist_schema` constructors. Schema projection was factored from the existing literal implementations, not replaced by another protocol. Request transport, duplicate/Unicode handling, prompt bounds, repair semantics and attempt allowances remain intact.

`_validate_wire` reconstructs the effective schema from the consumed schema source and already-validated source IDs, using those same constructors. Every retained attempt, including earlier failed attempts before successful repair, must match the complete effective response_format. Canonical JSON identity covers schema fields, compiler CHORDS authority, source enum and bounds, nonorchestral/qualified orchestral handoff choices, response schema name, envelope type and strictness. It distinguishes JSON true from integer 1, which ordinary Python dictionary equality would not.

Receipt-only corruption regressions cover motif, PLAN and every later specialist, not just harmony. They mutate schema/type, name, strictness or source enums after a real ephemeral-loopback adapter call but before workflow completion. Additional cases change chord/genre authority and the nonfinal repaired attempt. On resume, rejection precedes any downstream inference, engine or export; repeated stopped resumes preserve the spent job, reservation, raw evidence bytes and timestamps. No replacement UUID/budget is consumed.

### I2 — independent audio facts and interrupted RENDER adoption

`verify_render` now returns a bounded facts dictionary derived from real ffprobe/full ffmpeg-null decoding and actual WAV bytes: duration, sample_rate, channels, codec, decoded, sha256 and bytes. It still enforces run ownership, required stereo/48kHz/requested duration, planned clock, actual decoding and exact audio identity. Review observations use this returned object rather than unverified receipt duration/rate/channel assertions; score recompile comparison and exact score/audio/engine receipt hashes remain intact. Preview/final descriptions also use the independently derived audio facts.

For a freshly returned engine result, untrusted format/duration claims are not normalized into its receipt or consumed as verified facts: the original raw receipt remains evidence, while independently verified values feed review and metadata. This behavior passes the unchanged reviewer probe, which deliberately supplies false initial receipt claims. It is not a claim that every fresh receipt metadata mismatch is rejected.

At the interrupted RENDER adoption boundary, `verify_render(..., require_metadata_match=True)` additionally rejects mismatches in declared duration/sample_rate/channels/codec/bytes before binding the engine receipt or calling review. Integer/float representations of the same duration are equivalent; format identities remain exact. Regression cases leave a complete engine receipt beside a reserved active_job, interrupt before binding, then attempt repeated resumes. Every mismatch stays in RENDER with the same owner, unmodified engine evidence, no review reservation/call and no new engine execution. A separate fresh-result regression checks actual review facts and description values while preserving the inconsistent original receipt unchanged.

### I3 — no-inference final-consumer validation and retained provenance

Under the existing approval lease, before detached transition checks or export, `approve_run` calls `validate_existing(..., require_completed=True)`. `ensure(..., completed_only=True)` refuses incomplete jobs rather than adopting receipts or reserving/invoking anything. Partial completion-identity records are rejected rather than silently filling missing decision/attempt hash fields. The shared validator also checks recorded marker/route/mode, including a missing marker with residual workflow evidence. Historical unmarked runs remain no-op at this new validator; supplied offline runs do not acquire inference.

Preview and final exports share `_specialist_provenance`. Final production.json now carries the same verified workflow/job/review/checklist/source linkage as preview: all canonical job owners/reservations, receipt/attempt/output hashes, source-revision hashes and the machine checklist. The later review job is linked, not merely the earlier engine pointer. No fifth package file is added.

Wholly synthetic pending runs exercise missing/changed checklist, changed decision, altered receipt/attempt/score bytes, missing marker, incomplete review and missing attempt identity. Approval must reject before an export barrier, without any file/state change, network call, reservation or engine. The valid synthetic case uses the real four-file exporter, inspects final production provenance and all job/source hashes, checks 170..190 description words/comma-separated tags, and verifies original preview/job bytes and timestamps remain unchanged. Additional synthetic cases retain legacy/offline no-call behavior and the explicit audition/brief/source/rights gates. Existing sung lyric/voice gates remain in the caller and covering tests.

These are isolated contract fixtures only. The human-source field is exercised with the literal attribution `SYNTHETIC CONTRACT FIXTURE - NOT A LISTENER`; it is never submitted against an actual take or reported as real listening. Native engines/model calls and undeclared approval/export seams are forbidden before fixture execution. Only explicitly registered synthetic-silence runs may reach the fixture approval/export wrappers.

### M1 — accurate attribution and actual score mutation

The checklist-only regression is retained as `test_machine_checklist_tampering_rejected_by_real_packet_consumer`. The earlier multi-control difference case is now explicitly named `test_combined_harmony_density_and_performance_changes_preserve_intent_clock`; it is combined integration evidence, not isolated empirical proof of each changed control. The existing MIDI comparison likewise changes performance settings together and is not recharacterized as an isolated experiment.

New real score-file cases independently alter whitespace bytes, embedded specialist controls or a rendered note and verify the listening-pack consumer rejects with zero new calls. Three separate harmony tests vary only progression, change_every_bars or voicing and inspect the specifically attributed map/backing/bass differences while preserving tune and clock. M1 is a test-coverage/claim correction, not a new musical-quality claim.

### Safety, commands and raw evidence

Every Python/test/recorder invocation in this round was explicitly prefixed with:

    TMPDIR=/Users/jestin/.hermes/profiles/tessa/cache/scratch PYTHONPATH=/Users/jestin/Desktop/OutPut/Music-Work/Tests/task2-parent-guard-e584f1 MUSIC_REAL_AUDIO=0 MUSIC_REAL_MODEL=0 MUSIC_REAL_SINGING=0 PYTHONDONTWRITEBYTECODE=1

The new fixture asserts those environment values, restricts HTTP connections to its allocated 127.0.0.1 port, forbids native instrumental/singing seams, guards approval/export by owned synthetic target, and permits only ffprobe/full ffmpeg-null child operations. No child environment replacement is permitted by those focused fixtures. The saved parent audit guard is retained unchanged. The existing static gate still deliberately isolates Ruff/mypy and removes PYTHONPATH for those non-native static children; the gate itself and its inventory were not weakened or edited.

Each pytest basetemp below was checked absent and exclusively created under the declared scratch root before execution; none uses the system temporary tree. The unchanged recorder `/Users/jestin/.hermes/profiles/tessa/cache/scratch/task2_record_7f82d1.py` checked all new raw targets absent and created stdout/stderr/JSON exclusively. Raw bytes, including final newlines, remain under:

    /Users/jestin/Desktop/OutPut/Music-Work/Tests/task2-7f82d1/fix1-4a61d7-*

Recorder form, with the explicit safety prefix above on each invocation:

    /opt/anaconda3/bin/python3 /Users/jestin/.hermes/profiles/tessa/cache/scratch/task2_record_7f82d1.py <unique-prefix> <child-command>

Focused red/green child commands (`<suffix>` is exactly red-01, green-01 or green-02 for the corresponding record):

    /bin/sh ./Test.command tests/test_task2_evidence_boundaries.py --basetemp=/Users/jestin/.hermes/profiles/tessa/cache/scratch/task2-fix1-4a61d7-<suffix> --tb=short

Additional completeness red command:

    /bin/sh ./Test.command tests/test_task2_evidence_boundaries.py -k missing_attempt_identity --basetemp=/Users/jestin/.hermes/profiles/tessa/cache/scratch/task2-fix1-4a61d7-red-02 --tb=short

Final covering file list and exact child command:

    /bin/sh ./Test.command tests/test_task2_evidence_boundaries.py tests/test_specialist_integration.py tests/test_local_llm.py tests/test_specialists.py tests/test_plan_stage.py tests/test_approval.py tests/test_coordinator_safety.py tests/test_motif_budget.py tests/test_plan_review_claims.py tests/test_listening.py tests/test_english_controls.py --basetemp=/Users/jestin/.hermes/profiles/tessa/cache/scratch/task2-fix1-4a61d7-covering-02 --tb=short

The earlier covering-01 used the identical file list with basetemp ending covering-01. Final unchanged reviewer probe command:

    /opt/anaconda3/bin/python3 -B -m pytest -p no:cacheprovider -o addopts= -q /Users/jestin/.hermes/profiles/tessa/cache/scratch/task2-independent-review-2e07326/test_review_gaps.py --basetemp=/Users/jestin/.hermes/profiles/tessa/cache/scratch/task2-fix1-4a61d7-reviewer-02 --tb=short

The earlier reviewer-01 used that unchanged source and basetemp ending reviewer-01. Final full/static child commands:

    /bin/sh ./Test.command --basetemp=/Users/jestin/.hermes/profiles/tessa/cache/scratch/task2-fix1-4a61d7-full-01 --tb=short
    /Users/jestin/Desktop/OutPut/Music-Work/Tests/GitHub-Setup-20261203/static-venv/bin/python -B scripts/check_quality.py --root .

Actual results, with every failed output retained (prefixes include `fix1-4a61d7-`):

- red-01: exit 1; `48 failed, 6 passed in 59.46s`. I1/I2/I3 failures were demonstrated with downstream network/engine/export barriers already installed; no native path was allowed through the failing cases. The M1 score/isolated harmony cases passed before behavioral changes, accurately confirming a missing-coverage rather than an accepted-score-corruption bug.
- green-01: exit 0; `54 passed in 57.89s`.
- reviewer-01: exit 0; `2 passed in 2.34s`, unchanged independent probes on an intermediate fixed candidate.
- covering-01: exit 0; `269 passed, 5 skipped, 52 subtests passed in 175.91s (0:02:55)`.
- static-01: exit 1; Ruff passed; mypy reported one missing type annotation for the new fixture's `ports` set. The failure was retained, then corrected with `set[int]`; no suppression/inventory narrowing was added.
- red-02: exit 1; `1 failed, 60 deselected in 1.62s`. The partial completed-attempt identity reached the export barrier before its correction.
- green-02: exit 0; `62 passed in 67.57s (0:01:07)`, exact final Python source bytes.
- static-02: exit 0; PASS, Ruff/mypy clean across 76 files, exact final Python source bytes before the commit.
- covering-02: exit 0; `271 passed, 5 skipped, 52 subtests passed in 180.19s (0:03:00)`.
- reviewer-02: exit 0; `2 passed in 2.36s`, unchanged independent probes on source commit 78368fbcf42c5159002f257bbd8c9da8cf1ba755.
- full-01: exit 0; `676 passed, 10 skipped, 139 subtests passed in 233.84s (0:03:53)`.
- static-qualified-01: exit 0; PASS; Ruff `All checks passed!`, mypy `Success: no issues found in 76 source files`, both child exits 0, no excluded files.
- identity-01: exit 0; PASS. Child command `/opt/anaconda3/bin/python3 /Users/jestin/.hermes/profiles/tessa/cache/scratch/task2_fix1_4a61d7_verify.py` independently checks raw hashes, exact-candidate inventories, committed/current source bytes, original report-prefix retention and unchanged guard/reviewer bytes.

For every prefix, the .json contains exact argv/cwd/exit/HEAD/diff/source-file identities and raw stdout/stderr hashes; .stdout/.stderr retain the original command output, not formatted read_file text. All recorded stderr files in this round are empty. Static failures are inside the retained JSON stdout, not hidden stderr.

Final source identity:

    source commit: 78368fbcf42c5159002f257bbd8c9da8cf1ba755
    canonical 76-file Python manifest SHA256: c31a366db715035cd45eb1bd44b767d6b28eecda38cc46a259bf2c543c361bb5

green-02, covering-02, full-01, static-qualified-01 and reviewer-02 have identical per-file Python inventories, verified against this commit and current files. The full/static/covering/reviewer final records identify that commit with an empty working diff. Static `source_unchanged` only asserts no edits during the check; equality to the final commit is established separately, not inferred from an older baseline or a pass label.

Selected raw stdout SHA256 identities:

    red-01: fc74789b681f34dc3b778df01df434289be9391abadb416f99f65f5074dc9f64
    red-02: 0fe99072ca23d54e1969b130d8891d0bdd33b69455088c218acf42afd5a3c238
    green-02: caddc4246592c3e29f75691c2b246599e943d5cc64c7bbffc62f3af7ef67cc51
    covering-02: d943e2655090529b418deab88245ee7caa4f02bc7a21e09ac1d976c57594e39a
    reviewer-02: 47c746dc2ec2840f5492f1a6bf2bdf2388a7f9ec643a534ebea410fda27cd36c
    full-01: e2821a3118e328d29bffe24d9454634e4490838e909cf842c9e618e57a20dc82
    static-qualified-01: 5c4238cedb2402bfd0a7e63bd63217b81414f3ff9392fd963845ed9b351bdd96

Unchanged reviewer probe source SHA256 remains 287111c238fd24774e1f7ed58c22650a74ec503c48afc5f478ab4752be054d83. Its ORIGINAL focused-probes-01 stdout remains d0082ad7a3c358df205e6eb381426c4a34ff44cf8713f2bb6a0fcff63fba84eb (two failures, pytest exit 1, not recorder success). Parent guard SHA256 remains f0f9a4b72b406e9e9e653d323048d26bee76dd3b1e77aa84334d48b4d9fe2b3a. These originals were read/hashed only, not altered or replaced by the new green receipts.

### Remaining limitations and unwaived concerns

No native model/audio/singing/rendering, real port 1234, service startup/status command, install/download, real pending-take approval, original/active-run/Versions change, provider/profile/global/credential/MCP edit or remote write was performed in this fix round. Full/static and covering scopes were not narrowed. Native/listening qualification and parent independent acceptance remain separate.

The earlier accidental render remains an unwaived process violation with the original recorded system-temporary location and external-retention risk above. This round neither reopened that incident tree nor retried/rerouted the approval-blocked archival copy. No policy change or replacement take was attempted. These focused corrections do not retroactively make the original execution compliant or establish durable incident archival retention.
