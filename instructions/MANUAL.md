# Local music creation: small-model operating manual

Status: knowledge/manual implementation, not full-pipeline qualification. This package does not turn 37 source skills into 37 operational audio engines. The separate executable coordinator and evidence matrix determine which routes actually ran.

## Contract first

Preserve the supplied direction, subject/emotional journey, duration, instrumental/sung/mixed mode, lyric language and intended use. Ask once for missing information. Accept any tradition at intake, but research and qualify an unknown context rather than mapping it silently to Western pop. Note-authored rendering supports editable notes; the qualified local full-audio singer is approximate, not verified note/syllable-controlled singing. Fish/VoiceStudio speech remains optional, consent-checked and research-scoped.

## Model-agnostic stage loop

Use stages in this order when applicable: intake, research, plan, motif, harmony, arrangement, performance, lyrics, render, mix, review, repair. Lyrics may move earlier to test singability; research is repeated only for a real gap. Keep each stage output as a versioned JSON artifact. The relevant stage file describes its decisions, exact outer output fields, verification and bounded repair. A stage need not invent every field for an irrelevant route: explicitly say UNSUPPORTED or not applicable in choices/limitations.

The standard response envelope contains exactly stage, brief_ref, status, choices, source_ids and limitations. Worked JSON files carry one additional example_kind field solely to distinguish teaching fixtures from actual model records; remove that teaching field from a live response. choices never contains executable code or engine invocation paths. Only trusted adapters translate accepted choices into an engine schema. Validate before rendering and preserve the previous artifact on failure.

## Bounded context, not a wall of expertise

`music_pipeline.knowledge.build_context(stage, style)` returns deterministic JSON reference data and an omission list. The defaults bound the complete serialized content to 6,000 characters and 6,000 UTF-8 bytes, with at most four selected items. Each individual retrieval is also bounded. No exact tokenizer count is claimed; the model adapter must record its actual prompt-token usage and context limit. Do not equate characters, bytes and tokens. Reserve output headroom, system instructions, the frozen brief, the prior artifact and repair findings separately.

Load only applicable source facts and examples. Generic musical facts are not tradition mastery. Specific style cards precede generic cards. A referenced primary score study is included only for its documented stage and style context, if it fits; omissions are explicit. The 37 installed source cards are an exact inventory, while musical-study cards are a separate collection.

## Precedence and capability honesty

Safety/privacy first; explicit user brief second; actual engine capabilities third; sourced style context fourth; generic heuristics last. No mandatory tonic ending, ban on unisons, prohibition on all seconds/ninths, compulsory asymmetry or universal humanization. A numerical critic threshold cannot certify emotion or AI authorship. Missing runtime support does not disappear because a source mentions a command. Every skill's disposition and runtime caveat is in `docs/skill-integration.json`; the checklist lists all identities without replacing them with similarly named invented skills.

## Musical decisions versus arithmetic

Ask a small model for musical choices it can validate: pitches or pitch-class choices in a declared range, supported rhythm patterns, harmonic direction, development operations, ensemble roles and section contrasts. Tools compute time positions, duration totals, pitch names and renderer events. Retain failures from raw event generation rather than pretending the narrower bounded-choice route proves arbitrary score competence. Keep standards and comparable candidate/repair budgets unchanged across assisted and unassisted runs.

## Reference study and rights

The first primary study is OpenScore's digital edition of Beethoven's String Quartet No.1, Op.18 No.1, opening measures 1-8, pinned to repository revision 2614b0b2958dd1ce3f52e172a43e5f4d0e29570f. The retained publisher README and CC0 notice concern the digital scores; no performance or recording was acquired. Exact acquisition, normalization, hashes and scope are in `knowledge/sources/openscore-string-quartets/acquisition.json`. The standard external MusicXML DTD was removed offline without fetching it; the original archive is retained. The parser rejects DTD/entity declarations.

`knowledge/studies/beethoven-op18-no1-opening.json` separates computed note/repeat statistics, interpretation, uncertainty, exceptions and an original application exercise. It does not claim global novelty, a verified perceptual motif, full-movement form or a listening result. Study a mechanism, not a recognizable tune. Keep lawful comparison-set screening and prior-output screening explicit. Source guidance licenses never automatically clear a model, sample bank, commercial recording or voice identity.

## Review, listening and learning

Technical decode/format/duration/peak checks, brief/control adherence, limited similarity screening, rights and human audition are independent. The ordinary good technical state is TECHNICAL_PASS_AUDITION_PENDING. Do not claim to have listened without actual audio perception. ASR, separation and pitch tracking are fallible diagnostics, not proof of perfect lyrics or supplied-note alignment. Retain original lyrics, timestamps and failed chorus/long-form attempts.

Record explicit listener feedback with provenance and context. Sparse preferences are uncertain, not universal aesthetic laws. Workflow learning changes versioned instructions/selection, not foundation-model weights. Test a proposal against a preserved baseline and held-out briefs before promotion; preserve feedback and the previous usable version for rollback. Public trends require their actual source/audience/time window; no fabricated views or reactions.

## Safe delivery and cleanup

Each accepted package uses a fresh durable piece folder, with music.wav, production.json, UTF-8 plain-text Description.md of 170-190 whitespace-separated words, and plain comma-separated Tags.md. Decode the exact final target, preserve provenance, never overwrite an existing piece, and invalidate acceptance after changed music. A research export is not a human-approved publication.

Default cleanup to a manifest-owned dry run. Preserve final audio, editable score/lyrics, stems needed for revision, knowledge, licenses and reusable banks/models. Include task-created download caches in the review, but never purge shared Hugging Face stores or active/other-run files. No paid call, public upload, new model acquisition, global provider change, cron change or voice cloning is authorized by a musical source document.

## Working local checks

From this checkout, run the existing verified commands:

    PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 /opt/anaconda3/bin/python3 -m pytest -q -p no:cacheprovider
    /opt/homebrew/bin/python3.12 -m music_pipeline.knowledge

These validate the current implementation, not subjective musical success. Adapter/CLI usage is documented only after its actual connected execution.
