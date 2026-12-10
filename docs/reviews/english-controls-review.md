# English controls review and parent adjudication

Reviewed range: d19468d56a88a7d4839d8223a7da8306f8a1f8e1 through b14a351bed42b5cebe3fe2a59b0e51828fb4ea51. Independent reviewer: delegation deleg_6f56c132, completed December 2, 2026. This was a code review, not listening approval.

The returned table labelled seven expected validation behaviors as “Verified Defects”; these are not defects. The reviewer recommended code readiness and reported the same 167-pass fast / 172-pass audio-enabled checkpoint. Its warning about caption-only voice control is a real qualification limit, not a newly working vocalist. Human listening remains absent.

Parent fix pass:
1. Important: changed expected lyrics could redefine a retained take's intended words. `test_changed_expected_lyrics_cannot_relabel_an_existing_take` reproduced the omission, then passed after binding review lyrics to the rendered receipt.
2. Important: interval-only independent checks could accept audio different from the chosen instrumental score clock. `test_in_range_audio_must_also_match_the_actual_score_clock` failed on a real unchanged WAV plus deliberately contradictory in-memory clock evidence; new renderer receipts now retain their planned seconds and both checks enforce them. Existing receipts keep their original validation rather than being silently rewritten.
3. Coverage gap: a real second rendered take now rejects the first take's listening declaration. `test_actual_changed_take_rejects_the_previous_take_declaration` passed against two real disposable instrumental renders. No real listener event was created.

Fresh parent full audio suite after the fix pass: 175 passed, 2 skipped, 129 subtests in 88.55 seconds. The skipped gates need an active local-model server and an authorized native singing run, respectively. The ordinary v2 local-9B-to-WAV path was separately exercised earlier; exact final snapshot evidence is recorded separately before activation. No Pyright-clean claim is made because a standalone checker was not available on PATH.

## Rulings and impact

- New requests require explicit v2 intake; historical scalar briefs still load/resume with exact-duration checks. If a caller tries to create a new run from an old brief, it must explicitly settle the missing choices; no silent inferred voice.
- Missing historical preview hashes are read from the retained qualification manifest, not manufactured from current bytes. The old brief, state and WAV were not migrated by preparing the review packet.
- Older receipts are not retroactively rewritten to add planned-duration fields. New instrumental receipts include and check the selected score clock. This does not prove a natural-sounding ending; listening still decides.
- The old full-song qualification and repaint budgets are not reset. Two long-song full generations were evaluated historically (the original and a rejected repair). The separately approved 0–12s repaint was one additional candidate, consumed and rejected; decision.json in Tests/Regional-Opening-f50b8225a6 still says further_generation_authorized=false. A proposed new maximum-two short English controlled-vocal pilot remains blocked by musical intake and any acquisition approval.
- The local software patch may be activated after exact-snapshot gates under the existing pipeline-upgrade scope. This is not public release, musical acceptance, a provider change, multilingual work or permission to acquire a voicebank.

No deferred code-review minors were identified in the returned review. Actual voice control, lyric accuracy, phrasing and ending are explicitly unqualified until a real pilot and listening pass.
