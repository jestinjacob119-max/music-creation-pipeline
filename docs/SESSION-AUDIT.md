# Whole-session audit, December 3, 2026

Status: working local research build. Software verification is not full musical acceptance or proof of model perfection.

The retained history audit covers 43 deduplicated genuine human messages, IDs 76881 through 81808. Replayed turns, compaction messages and process notifications are not additional approvals. Exact evidence, independent-review adjudication and final release measurements live outside immutable snapshots in `Tests/Session-Audit-20261203-fa18837a/` below Music-Work. The verified `Versions/active.json` pointer determines the current release; older FINAL-REPORT/final-manifest files describe their named historical checkpoints.

## Additional adapter defects reproduced and repaired

1. Valid maximum-length schema-v2 subject/emotion text exceeded the fixed prompt cap before inference. The wire prompt now avoids duplicating the exactly derived legacy subject/emotion field. Whole reference cards are budgeted after the unchanged user fields, with omissions recorded. ASCII and four-byte UTF-8 fixtures preserve all independent brief fields and stay within 7000 content bytes. The frozen stored brief is unchanged.
2. A large invalid reply could consume the following repair prompt, preventing an otherwise available retry. Repairs now start from the immutable original messages, retain only the latest feedback and include the previous answer only when it fits. Complete failed replies remain in receipts. The 7000-byte cap and maximum two repairs are unchanged.
3. Malformed JSON response shapes could raise an uncaught exception, sometimes inside error handling, and omit the final failure receipt. Response object/choices/message shapes are validated before access; error handling does not traverse an unvalidated response. Four malformed-shape HTTP fixtures now leave explicit bounded failure receipts.

Each change has a retained failing-then-passing regression in `tests/test_local_model_reliability.py`. HTTP fixtures are labeled synthetic protocol tests, not actual model output, human listening or musical evidence. Existing strict choice validation, loopback-only endpoints, explicit budget failures and bounded retries remain intentional protections.

## Original requirements still not completed

| Human request | Actual current scope | Remaining work or qualification |
|---|---|---|
| Detailed small-model instructions and all music expertise, 77284/77299/77312/79812 | A manual, stage examples and 37 pinned source cards exist. The live adapter uses its fixed bounded-choice prompt and retrieved motif facts. The coordinator records planning/research states. | It does not execute the entire detailed stage-instruction/example chain as independent model stages. Do not equate reference inventory with full operational integration. |
| Full orchestral ambition from 77036 and later complexity request 77284 | The current compiler emits three tracks: lead, harmony and bass. Historical conversation describes an earlier 18-part Voyage of the Comet. | That richer arrangement is not integrated into the compiler. The earlier reported generic Others/master.wav and preview.mp3 targets are not present at audit time; their recovery/location is not established. Do not claim they were retained or regenerate them silently. |
| All instrumental sounds and tones, 77284 | The exercised configuration has one MS Basic soundfont and supported built-in synth presets; the compiler selects a small fixed ensemble per route. | No exhaustive timbre/articulation registry, full-library orchestration or proof of all sounds is complete. A soundfont program is not every articulation or tonal variant. |
| Self-education, audience-interest improvement and safe autonomous upgrades, 77284/77312 | Pinned reference study, explicit feedback/selection primitives and tested version/rollback exist. | Automatic lawful source acquisition, audience/trend ingestion and demonstrated artistic improvement are not established. Owned free/local upgrades remain permitted within the agreed safety boundary; unrelated changes or paid acquisition do not. |
| Famous-music study and never-before-seen combinations, 77284 | One rights-documented primary-score passage and a small identified comparison corpus are implemented. | Broad repertoire study, mixed-vocal screening and worldwide novelty are not established. Absolute worldwide uniqueness cannot be guaranteed. |
| Automatic removal of useless caches after processing, 77312 | Manifest-owned dry-run/apply cleanup is tested. | Automatic manifest issuance and an automatic post-delivery cleanup cycle are not established. Preserve useful libraries, final outputs, active runs and shared caches. |
| Sung English words, subject/emotion/voice and 4–5 minutes, 77318/81319/81328/81371 | Separate intake and interval clocks are implemented. The original 240-second song and rejected attempts are retained. Male/female is caption-only. | Full lyric fidelity, pronunciation, musical alignment and verified voice/phrasing/ending remain unqualified. The existing opening-repair budget stays exhausted. No new singing candidate or controlled voicebank is authorized by this audit. |
| Full-piece listening and same-model assisted comparison, 79812/81795 | Technical full-length audio and a bounded assisted/unassisted experiment exist; exact-take listening/adjudication commands are implemented. | Genuine human acceptance, reliable emotional effect and perceptual superiority of assistance are not established. ASR or declared test listeners are not substitutes. |
| Every genre/language/tuning, clarified by 81371 | Four instrumental routes in 12TET/4/4 and approximate English research singing were exercised. | Tamil, Hindi and Malayalam are explicitly deferred, not newly required by this audit. Wider traditions and tuning systems require their own qualification. |

## What the independent reviews did not prove

The reviewers' summaries were checked against source and retained tests, not accepted as authoritative. The adapter already records `status: FAILED` and an explicit reason on prompt-cap rejection. `parse_choice` invokes the exact bounded musical-choice validator, independently of the generic stage-envelope validator. The endpoint validator enforces numeric loopback HTTP, rejects credentials/query/fragment and is tested against spoofed domains. Maximum two repairs is a safety budget, not a defect to remove. Source-ID membership is validated; it does not prove semantic dependence or artistic benefit.

Historical process failures do not establish present unfixed run-state defects. Deferred languages must not be relabeled current failures, and a review mechanism already exists even though no real listener has approved the retained song.

## Static and musical limits

The current released-source inventory passes `./Quality.command` (Ruff F checks and `mypy` across all released Python files); this audit does not claim a globally clean optional-rule lint or full strict type-check report across JSON boundaries. Exact release test counts, skipped native-singing gate, post-test digest, ordinary CLI evidence and rollback readback belong to the final external verification receipt, not predicted numbers in this document.

No paid call, public upload, voice cloning, model-weight download, new singing generation, fake listener judgment or repair-budget reset is part of this audit.
