# Persistent model-job budgets

The motif/choice coordinator now reserves one canonical run-owned model job and its settings before any inference request. Its initial attempt and at most two validation repairs share that job. A later resume does not create a fresh budget.

## Verified cases

- Exhausted invalid motif output: three requests, then zero additional requests on resume, with the failed receipt retained.
- Interruption before transport or before a complete receipt: the reservation remains and resume fails closed without inference.
- Interruption after a validated receipt but before choice acceptance: the same receipt is validated and reused; only the next separately budgeted PLAN stage may run.
- Accepted receipt modification or symlink substitution: detected before the early pre-render resume return.
- Recovered receipt with another brief identity: rejected without another call.
- Changed model, endpoint or assistance settings on interrupted resume: rejected rather than silently changing the job.
- Legacy runs with unreserved model-job directories and no accepted choice: require explicit operator review. They do not automatically gain another budget.

Receipt identity uses the validated frozen brief, exact job settings and original model choice. The accepted raw receipt is hash-bound. Existing approved preference overrides and explicit targeted choice revisions retain the original model-choice provenance instead of pretending that a new inference occurred.

Completed historical runs without the new marker are not silently migrated. Explicit supplied-choice paths remain explicitly labelled as a model bypass and do not demonstrate model generation. There is no automatic reset flag. A stopped legacy or interrupted job needs a deliberate operator decision; neither a different technique nor an internal notification renews a consumed budget.

Eight protocol/state regressions were observed failing before implementation, then passing. They use a real local HTTP fixture and real persisted coordinator state, with narrow crash injection at the transport boundary. They are not actual-model or listening evidence. At the source checkpoint, the relevant adapter/PLAN suites passed 42 tests and 5 subtests; full fast suite passed 214 tests, skipped 9 explicit integrations and passed 134 subtests. Real Ruff/mypy checks passed over 63 Python files.

This closes the reproduced motif three-plus-three retry loophole in source. A release claim additionally requires exact-snapshot integration gates, an ordinary actual local-model CLI-to-WAV run, verified resume and launcher rollback. Those receipts are recorded outside immutable version directories. Software promotion does not approve English lyric repairs, musical quality, a new singer or extra vocal generations.
