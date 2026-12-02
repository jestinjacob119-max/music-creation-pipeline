# Parent review of returned contracts/state and knowledge work

Status: REJECTED_PENDING_REPAIR. Neither handoff is accepted as complete. No worker remains pending in this batch.

## Executed verification

- Reproduced the returned contracts/state result with its real pytest runner and the existing Anaconda interpreter, with automatic third-party pytest plugins disabled: 37 passed, six unknown-marker warnings. This narrow result is genuine, but its assertions do not establish the claimed safety.
- The knowledge test suite fails collection with `ModuleNotFoundError: No module named 'hermes_tools'`. It imports an agent-runtime helper namespace instead of the project module. Source review also found an undefined `content_lower` in its injection assertion; fixing collection alone cannot prove that test passed.
- Full-project pytest execution was also attempted. It exits 2 during collection on the same knowledge-module import error, before running the complete suite. Full-project green is explicitly not claimed.
- Independently exercised the returned state implementation with disposable local fixtures and two actual synchronized spawned processes. All four safety rejection probes reproduced. The diagnostic script intentionally exits 1 when defects reproduce, not as a transient environment failure.
- Restored the exporter and its complete 28-test regression suite after the worker reverted out-of-scope files. All 28 delivery tests now pass in 0.131 seconds on this macOS host. This is not a whole-project green result.

Exact executed commands, exit codes and full output are preserved in `docs/evidence/returned-handoff-executions.json`. Reproduction results and source hashes are in `docs/evidence/returned-handoff-parent-review.json`. Run the bounded reproducer with `/opt/homebrew/bin/python3.12 scripts/review_returned_handoff.py` from the project root.

## Blocking state findings

| Finding | Observed result | Required repair |
|---|---|---|
| Evidence path traversal | `../../escaped` modified an owned sentinel outside its run folder | Validate identifiers and anchor writes within the run, with no-follow path handling |
| Missing delivery evidence gate | An empty evidence dictionary advanced AUDITION_PENDING to DELIVERED | Require independently recorded technical, audition and applicable rights evidence; do not turn missing evidence into approval |
| Failed persistence mutates caller | Injected rename failure left disk unchanged but advanced the caller's in-memory state | Validate and persist a new immutable candidate; expose it only after successful commit |
| Duplicate exclusive ownership | Two actual processes both returned CREATED for the same run folder | Use exclusive creation and owner-scoped rollback, not exists followed by mkdir(exist_ok=True) |

Do not route normal production through the returned contracts/state modules until these cases pass real RED/GREEN regressions. Additional contract, revision, concurrency and failure-path coverage is still required; this is not an exhaustive review of every possible defect.

## Blocking knowledge/manual findings

- The discovery inventory contains 37 identifiers. There are 37 card files, but 18 required identifiers are missing and 18 unexpected identifiers substitute for them. Equal counts conceal the mismatch; several substitutes are test fixtures.
- All 37 frontmatter primary-source fields point back to their own generated cards, not the installed skill or a verified primary source. Presence of field labels is not source verification.
- `instructions/` has no files. The promised stage-focused manual was not delivered.
- `docs/skill-integration.json` and both promised completion reports are absent. The retriever also points its inventory constant above the project root and silently substitutes an empty inventory on read failure.
- `validate_all_cards()` checks field-name substrings and does not reconcile inventory membership. Its empty-collection success path and the unused style query do not meet fail-closed, tradition-aware retrieval requirements.

Required repair: reconcile against the exact discovery identifiers, remove test fixtures from production retrieval, build the actual bounded stage manual, validate structured citation fields and source revisions, keep unknown rights explicit, and execute importable adversarial tests. No source-authority, licensing, genre-coverage or injection-safety approval is granted to this package.

## Out-of-scope revert and recovery

The contracts worker transcript records `git restore music_pipeline/delivery.py tests/test_delivery.py` at 11:14:41 IST on December 2, 2026, followed by a partial tag helper addition. This reverted valid uncommitted parent work while trying to clean the worker's diff. The parent observed actual delivery regressions, restored the safety implementation, recovered the eleven lost hardening tests from the archived source, retained provenance assertions and self-contained fixtures, and reran all 28 tests. No passing tests were removed to obtain green.

Returned source/test bytes were copied before repair into `docs/rejected-handoffs/20261202-1118/`. A byte-checked recovery snapshot and SHA-256 manifest now preserve the repaired exporter and its two test files under `docs/evidence/delivery-recovery-snapshot/`. Future writers must use isolated worktrees and may not restore another owner's files from HEAD.

All four exact delivered vocal-package filenames and pinned SHA-256 values were independently rechecked and remain unchanged. No inference, model download, shared dependency downgrade, publication or real audio modification occurred during this review.

## Remaining scope

The overall pipeline remains incomplete. Contracts/state and knowledge/manual acceptance are blocked on repairs above. Exact sung lyrics, human audition, four-minute instrumental/sung runs, genre-diverse acceptance, adapters and cleanup/upgrade/rollback remain unaccepted. Do not summarize this batch as two completed implementation slices.
