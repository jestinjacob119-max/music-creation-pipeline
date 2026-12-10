# Bounded PLAN review adjudication

The independent review's nine findings were checked against current source and real local regression behavior. No claimed production defect was reproduced. Six additional preserved-behavior tests now cover the disputed paths. This is a scoped review result, not a claim that the software has no defects.

| Finding | Adjudication |
|---|---|
| 1. Canonical identity drift | Not reproduced. `request_plan` and `coordinator._data_digest` use the same canonical serialization of validated dictionaries. Reordered keys and save/load retain the digest. |
| 2. Existing receipt skips choice check | Incorrect control-flow description. The input-identity check follows both branches. A recovered, not-yet-accepted receipt rejects a changed choice without another inference call. |
| 3. Old weights bypass allocation validation | Not reproduced. `section_lengths` calls `validate_plan` itself; allocator and compiler reject zero, negative, oversized and boolean weights. |
| 4. Duration tolerance is too tight | Not reproduced. The renderer allows .01 seconds; the retained actual rounding difference is about 0.000000333333333 seconds. The separate exact-equality verification-harness defect was already corrected. No production tolerance was loosened. |
| 5. PLAN retained on targeted revision | Documented bounded behavior, not new inference. Fresh supplied choices bypass the stage. An explicit targeted revision reuses relative form controls and their original-choice provenance; tools recalculate its clock. Whether that plan still fits musically remains a listening limitation. |
| 6. stop-after plan fails to reset budget | Incorrect checkpoint description and unsafe proposed change. That checkpoint returns before inference or PLAN-job reservation. It does not grant another budget. |
| 7. Symlink escape | Not reproduced. Protected parent traversal and final-file opens use `O_NOFOLLOW`. Substituted job-directory and receipt-file symlinks both fail; outside bytes remain unchanged. |
| 8. Raw-choice formatting hash mismatch | Duplicate false premise from finding 1. The PLAN hash is not calculated from raw model-response formatting; the referenced `planning._data_digest` does not exist. |
| 9. Failed jobs cannot restart automatically | Intentional safety gate. Existing tests prove failure/interruption cannot silently renew inference. No automatic reset or reset flag was added. |

Evidence: `Tests/Nine-Fixes-20261203-668e5ede/plan-review-adjudication.json` under the Music-Work root retains all nine dispositions, exact raw-byte source hashes, line locations, test names and actual duration figures. The original independent findings are retained separately rather than rewritten.

Fresh verification after adding the adjudication tests: Ruff F and mypy PASS over 62 Python files, source identity unchanged; full fast suite 206 passed, 9 skipped, 134 subtests in 18.44 seconds. These six tests protect existing behavior; they are not presented as newly fixed defects. The earlier actual audio/model checkpoint remains 208 passed, 1 skipped, 134 subtests, and the separate ordinary CLI-to-WAV proof remains retained. Those expensive gates were not rerun merely to answer inaccurate review claims.

Rulings: retain canonical dictionary hashes, protected file readers, documented old-run/revision compatibility and fixed retry budgets. Their limitations remain explicit. The PLAN tracer bullet is source work only; the active immutable v3, vocal-generation budget and human approval state remain unchanged. The complete specialist chain and the remaining nine-fix requirements are still open.
