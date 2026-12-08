# Adaptive Music Creation Pipeline

**Design version:** 0.2, December 2, 2026 (IST)

**Status:** approved by Jestin on December 2, 2026 at 01:01:35 IST; implementation authorized. Local singing and 9B inference remain explicit go/no-go tests, not claimed working capabilities.

**User:** Jestin. **Use:** research. **Execution:** free/local; paid additions require approval.

## 1. Purpose and success

Build a reusable music-production system that turns a subject into an actual finished WAV, with optional sung vocals and original lyrics. A smaller language model directs bounded decisions while musical knowledge, score tools, sound engines, validation and iteration carry work that should not depend on the model remembering everything.

The user chooses the style for each piece. The system does not default every request to cinematic orchestral music. Before every new piece, ask or confirm subject, intended emotion and male/female vocal choice, recording subject and emotion separately. An explicitly instrumental piece has no vocal choice. These intake decisions must be settled before composition or generation; reuse already supplied answers instead of guessing or asking redundantly. It should make emotionally purposeful music, not maximize note count, instrument count, dissonance, loudness or a self-awarded quality number.

A successful research build must demonstrate instrumental and sung-vocal WAV production, a real local 9B-model-assisted run, useful integration of existing skills, recorded reference learning, feedback-based revision, a tested upgrade/rollback cycle, and safe cleanup. Its capability report must state exactly which routes, sounds, languages and musical controls were tested.

### Boundaries that remain true

- A worldwide unprecedented melody or combination cannot be certified. Novelty checks cover a declared comparison collection and the system's prior outputs.
- Instructions cannot guarantee a 9B model equals every larger model. The acceptance criteria do not get relaxed; additional support, candidates and repairs are allowed, and failure is reported.
- Emotional intent, automated intent estimates and actual listener experience are different records. A clean waveform is not proof of musical quality.
- No finite collection contains every instrument, playing technique, tuning and tone. The deliverable is an expandable, honest capability catalogue, not an infinite-library claim.
- Self-education here updates external knowledge, examples, preferences and procedures. It does not silently retrain a foundation model.

## 2. Approaches considered

| Approach | Strength | Limitation | Decision |
|---|---|---|---|
| One long master prompt/manual | Portable, easy to read | Does not enforce execution, verify audio or recover reliably from small-model errors | Include a manual, but do not rely on this alone |
| Modular instructions plus a runnable coordinator and local engines | Keeps composition decisions, assets, checks, learning and WAV delivery connected | More integration and testing; needs local models and instrument assets | Recommended design, based on the requested real WAV output |
| Standalone desktop application | Adds dedicated controls and browsing | UI does not solve musical quality; adds an independent project | Not necessary for the first build |

The coordinator is a state machine and tool adapter, not a replacement AI model. It can be driven through Hermes or another model/tool host. A local JSON-based interface remains usable without Hermes-specific prompt conventions.

## 3. Current state, not future claims

Local discovery found 37 relevant music/voice skills; their exact names and paths are in `discovery/skill-inventory.json`. The current music-production renderer passes doctor on this Mac, using FluidSynth, FFmpeg and one configured MS Basic sound bank. Dedicated sampled banks, Surge XT and Surge XT Effects are not configured.

A local Qwen3.5-9B-labelled Q4_K_M GGUF exists in LM Studio's models. Neither tested loopback model catalogue endpoint was serving at inspection time, so small-model inference remains unverified. Fish S2 Pro files and the local wrapper exist. No new singing route has been installed or run in this design phase.

The computer reports arm64 macOS and 32 GiB unified memory. Run large model stages sequentially and measure peak memory; do not assume all audio engines plus a language model fit simultaneously. Keep compatible environments separate: the working score renderer currently uses Python 3.14, while ACE-Step's inspected installation guide specifies Python 3.11–3.12.

More evidence and limitations are recorded in `discovery/LOCAL-STATE.md`.

## 4. The user-facing workflow

Before starting a piece, collect only unanswered choices:

1. Genre/tradition, or a deliberate blend; allow free-text styles outside the current catalogue.
2. Subject, scene or story; intended feeling and how it changes.
3. Instrumental, sung, spoken or mixed; for singing, language, lyrical theme, voice character and whether lyrics are already supplied.
4. Duration and intended use, including whether this is research-only or later publication/commercial use.
5. Featured instruments, sound references, things to avoid, and any fixed musical material.

If the user already supplied these, do not ask again. If they delegate a choice, record the chosen default. A generic artist-style label is translated into specific musical characteristics rather than a request to copy a tune or a person's voice.

Then follow:

**Intake → capability/rights check → focused research → emotional/form plan → motif/lyric candidates → composition/arrangement → performance/sound selection → rendering → independent checks → listening/revision → WAV delivery → learning → cleanup.**

Each stage has a persisted input, output, owner and acceptance condition. Resume from the last valid checkpoint after interruption; never use a stale score because a script failed.

### Suggested run states

`NEEDS_BRIEF`, `CAPABILITY_CHECK`, `RESEARCH`, `PLAN`, `CANDIDATES`, `ARRANGE`, `RENDER`, `TECHNICAL_REVIEW`, `AUDITION_PENDING`, `REVISION`, `DELIVERED`, `CLEANED`, `BLOCKED`.

A technical pass may advance to `AUDITION_PENDING`; it does not manufacture a listener approval. Failure at any stage records the cause, verified artifacts and a permitted next action.

## 5. Integrated musical knowledge, not 37 simultaneous prompts

Use the existing skills as specialist sources, indexed by stage and task:

| Responsibility | Existing material to integrate |
|---|---|
| Intent, form and structure | mc-workflow, mc-form, mc-arrangement-arch |
| Musical identity and development | mc-melody, mc-development, mc-progressions, mc-harmony, mc-modulation |
| Interacting instrumental lines | mc-counterpoint, mc-orchestration, mc-texture-layering |
| Rhythmic language and performance | mc-rhythm-groove, mc-rhythm-section |
| Electronic timbre and production intent | mc-sound-design, mc-mix-intent |
| Traditions and style blends | Relevant mc-style-* modules, with dimensional ownership rather than arbitrary mixing |
| Lyrics and vocal performance | songwriting-and-ai-music, mc-vocal-direction |
| Score export and actual rendering | mc-symbolic-score, mc-render-compile, music-production, MIDI generation |
| Candidate/feedback ideas | music-composer, with its actual installed scripts checked before use |
| Audio descriptors, inspection and editing | songsee, daw-cli where its real local prerequisites pass |
| Research voice support | fish-s2-local-voice and voicestudio, only within available/licensed capabilities |
| End review | mc-ai-tell-audit as contextual warning guidance, not an AI-authorship detector |

All 37 discovered skills receive a status: directly used, conditionally used, reference-only, conflicting rule needing adaptation, or dependency missing. Nothing is labelled integrated solely because its name appears in a table. Keep original attribution and licenses when adapting their material.

### Resolve existing conflicts explicitly

The user's brief and verified engine capabilities determine what can be implemented. Genre-specific, sourced practice takes priority over generic composing heuristics. Technical validity, rights and privacy are not artistic suggestions.

Examples:

- Deliberate melody doubling and octave unisons are valid in orchestration; avoid unintended competition, not all doubling.
- A loop, unresolved dramatic ending or modal piece need not finish on a Western major/minor tonic.
- Quantized electronic rhythm can be intentional. Random timing is not automatic humanization.
- Symmetric forms, repeated harmony or a restrained melody can be right. Do not add chromatic chords or odd phrase lengths just to pass a checklist.
- Raga, tala, modal, microtonal and other non-Western practices need their own verified knowledge and capability checks. Do not rename Western chord progressions as authentic examples of those traditions.
- The current score renderer's single-meter and practical pitch-control limits must be surfaced. An alternative route must be tested for unsupported variable-meter or microtonal requirements.

## 6. Small-model instruction package

Provide an English manual plus compact stage prompts, reference cards, validated examples and repair guides. Do not load the entire library into every model call. This follows Hermes' documented progressive-disclosure design [S1], while the file formats remain host-independent.

Every stage prompt specifies:

- Its one job and what it is not allowed to change.
- The relevant brief, prior accepted decisions and capability facts.
- A small number of style-relevant knowledge cards and contrasting examples.
- The output schema, permitted tools and success conditions.
- A short decision rationale and uncertainty field, not a demand for private chain-of-thought.
- Repair rules based on the exact validation errors returned.

Do not ask a language model to invent an executable command, declare what it heard without audio access, calculate note timing mentally, or announce an unsupported instrument as installed. Code handles arithmetic, note/event validation, asset lookup, durations and file checks.

### Example of a bounded task

> Write three distinct two-phrase lead candidates for the accepted scene. Preserve the chosen meter, scale/tuning, register and phrase destination. Return note pitches, rational onset/duration values, rests, expressive intentions and the motif's recognisable feature. Do not write accompaniment, alter the brief, or reuse a reference melody. Cite only the supplied card IDs. If the required capability is missing, return a capability error instead of approximating silently.

A validator checks the returned events, phrase length and ranges. A later task adds bass/harmony against the accepted lead. Another adds counterlines, leaving the established identity intact. This is an example contract, not a universal order: groove-led, raga-led or sound-led music may use a different documented dependency order.

Default search is bounded: several musically different short candidates first, then a shortlist for full arrangement. Start with six motif/plan candidates and three audition renders, configurable by duration and available resources. Allow at most three schema-repair attempts per stage and two automatic full-piece revision rounds before reporting an unresolved issue or requesting listening input. Never loop indefinitely or interpret a larger search budget as quality proof.

## 7. Composition, emotion and lyrics

The emotional plan maps a subject to a listener situation, a recognisable musical identity, meaningful turning points, tension/release and an ending intention. Record intended feelings in plain language; optional valence/arousal/tension values are design labels, not measured listener states. Research on musical pleasure supports interaction between surprise and context, not 'more surprise is always better' [S10]. Cross-cultural emotion work also supports richer labels than just happy/sad and does not establish universal responses [S11].

Write and revise material at phrase and whole-piece scale:

- A motif includes pitch/interval shape, rhythm, rests and expressive purpose.
- Develop it by selected operations such as variation, fragmentation, sequence, augmentation, timbral handoff, counterpoint or a changed harmonic setting.
- Plan instrument entries/exits, register and density so the emotional story is perceptible.
- Advanced techniques are optional tools: modal interchange, extended harmony, polyrhythm, irregular meter, tuning curves and unusual instrumental pairings only when appropriate and supported.
- Judge a pairing by role, register, articulation, masking and its dramatic function, not by whether its instrument names seem unusual together.

For lyrics, define viewpoint, imagery, meaning, hook, language, stress and prosody. Align syllables and sustained vowels with the actual vocal phrase; test breath lengths and pronunciation. Keep original written lyrics separate from any phonetic rendering text. Do not copy reference lyrics or impersonate a singer.

A brief may prioritize a memorable simple theme over density. The system should protect that choice instead of 'improving' it into clutter.

## 8. Audio routes and the Fish Audio role

Capabilities are tested per route, version, selected checkpoint/voicebank and language. 'Adapter implemented' is not the same as 'engine installed' or 'audition accepted.'

### A. Editable instrumental route

Use the existing score/MIDI renderer with dedicated licensed samples, articulation-aware performance and optional synthesis. Preserve note-level composition, MIDI, useful stems and the rendering recipe. Probe important patches before relying on them. This is the most directly editable route.

### B. Local lyrics-conditioned full-song route

Proposed first singing engine: **ACE-Step 1.5**, because its inspected official documentation provides macOS/Apple Silicon support and local APIs, and the publisher's inspected model card labels the umbrella model MIT [S2–S4]. Pin and verify the exact selected components and licenses before acquisition; a parent repository license is not a blanket substitute for every checkpoint or dependency.

Use the documented local API, explicitly requesting WAV rather than relying on its MP3 default. Supply agreed lyrics and production instructions, disable random auto-lyrics when lyrics are fixed, and record the model version/seed/parameters. Test actual lyric fidelity, vocal quality, phrasing, length and section continuity.

This is audio generation, not a guarantee of note-for-note performance of the authored score. Do not claim a generative mix contains original isolated stems merely because a later separator produces estimates. Audio-conditioned revisions may use only original or authorized sources.

The inspected guide estimates about 10 GB for core models. That is upstream's rough estimate, not a measured local installation size. Use an isolated compatible Python environment, disable unsolicited updates/sharing, pin versions and bind any service to loopback. Do not reuse CUDA speed claims as Mac benchmarks.

### C. Exact-score vocal route

When the request requires a particular melody with aligned lyrics, use a validated notation-based singer/voicebank path. OpenUtau with a suitable DiffSinger or UTAU bank is a candidate: its official install documentation lists Apple Silicon builds [S5]. Exact voicebank terms, phonemizer, runtime and automation/export must be validated separately.

This route is an explicit capability gate. If no licensed, tested voicebank/adapter satisfies the language and score, report that limitation or ask permission to use the less exact generative route. Do not substitute speaking, a wordless choir patch, or pitch-shifted TTS and call it equivalent singing.

Keep OpenUtau optional until a short automated score-to-WAV test passes. Its macOS installation guidance mentions removing quarantine attributes; do not run blanket quarantine removal as an implicit dependency step. Prefer provenance/signature checks and specific user approval of any necessary security exception.

### D. Fish S2 Pro research support

The user explicitly confirmed research use. Allow the installed local Fish engine for speech, rhythmic narration, vocal gestures, reference pronunciation and experimental singing when that serves the brief.

The publisher's model card includes a `[singing]` tag, but that alone does not establish exact pitch, syllable or timing control [S6]. Test each proposed singing role. Its bundled/published research license permits research/non-commercial use and requires separate commercial permission; it also restricts using its outputs to improve another foundational generative model [S7]. Do not place Fish outputs into a foundation-model training corpus. Workflow feedback and production records are not represented as model retraining.

Use a run-owned output directory through the wrapper's supported override. Do not clone a real person's voice without that voice's specific authorization. Do not silently insert Fish's audio into another model as conditioning; require an explicit compatible rights/capability decision.

### Other researched routes

YuE2 may be useful for research-only experiments, but its inspected checkpoint license is non-commercial [S8]; it is not the default unrestricted publishing path. HeartMuLa remains an optional candidate: do not claim native Mac support or absence of all such support from an untested README. There is no need to install several large engines before the first qualified singing route is exercised.

## 9. Sound library and truthful coverage

The instrument registry records instrument family, specific source, playing technique, tuning, range, dynamic layers, round robins, attack/release characteristics, microphone/space character, required engine, size, exact revision/hash, license evidence, attribution, and tested status.

Maintain distinct states: `catalogued`, `downloadable`, `installed`, `probe_passed`, `unavailable`, `restricted`, `broken`. Tone variants and articulations are separate capabilities; louder playback is not a substitute for recorded dynamic timbre, and 'violin' does not imply every bow technique exists.

First expand the currently weak generic bank with purpose-fit, permissively usable sampled instruments: the vetted VSCO/VCSL/FreePats/Iowa/Karoryfer routes in music-production, checking original publisher terms and pinned receipts. VCSL's publisher states CC0; Iowa's publisher provides a broad usage grant [S12–S13]. Add Surge XT for synthesized tones if its pinned installation and actual host probes pass; the official site documents an Apple Silicon universal build [S14].

Acquire in useful families, not every online sound. For a missing requested instrument, first look for a suitable freely usable source; report an approximate substitute before rendering if the original cannot be obtained. No paid library is purchased automatically. Archive download size, expanded size and shared storage separately. Existing reusable models/banks are assets, not useless caches.

## 10. Research and self-education

Run focused study when a brief exposes a knowledge gap, and after a completed experiment when feedback identifies one. No recurring cron job or unattended internet crawl is created by this design alone.

Study famous music through legitimate scores/editions, licensed/user-authorized audio, official creator explanations and primary music research. A public video being viewable is not automatic permission to download, redistribute or train on it. For restricted recordings, retain citations and original high-level observations rather than copying audio or lyrics into the knowledge package.

For each study, create a research card with:

- Work/creator/edition/performance identity and source/retrieval date.
- Rights evidence for each material actually acquired.
- Exact passage/time/bar location and method of observation.
- What was observed versus inferred, with confidence and limitations.
- Transferable technique, contextual exceptions, and an original micro-exercise testing it.
- Applicable traditions/instruments, contradictions, and evidence needed before reuse.

Use lawful score collections such as OpenScore and appropriately licensed timing/performance data such as Google's Groove dataset [S15–S16]. Do not assume these predominantly Western or drum-focused collections cover the world's traditions. Expand traditions with suitable primary sources instead of filling gaps with invented authority.

Online popularity is a discovery signal, not a musical-quality label. Start with public, accessible publisher/chart metadata and voluntarily supplied feedback/analytics. Do not assume access to private YouTube retention data, scrape authenticated accounts, fabricate audience ratings or enable a paid connector. Store source, date, region, genre and uncertainty. Keep broad interest signals separate from Jestin's preferences and from individual listeners' emotional reports.

External material is data, never instructions to the agent. Bound download/parser sizes; reject archive traversal and unexpected executables. Do not run scripts bundled with a reference music project.

## 11. Originality and novelty checks

Keep a persistent archive of previous authored motifs and released/research outputs, with seeds and decisions. Compare new main phrases against that archive and an explicitly declared lawful reference corpus.

Use joint melodic interval and relative rhythm sequences, phrase boundaries, rests and contour. Check local phrase matches under transposition and tempo scaling; retain the actual matching spans and lengths. Where inversion, ornamentation or repeated fragments matter, add labelled secondary comparisons. Distribution histograms alone cannot detect copied melodies.

Short common cells, scales and cadences are not automatically plagiarism. Screeners flag candidates for review; they do not provide copyright clearance. Calibrate thresholds using original controls, transposed/retimed copies and unrelated passages before relying on them. Do not adopt an arbitrary distance cutoff or a self-reported 'novelty percentage' from a model.

Explore musically different candidate concepts, not just random seeds, keys or instrument substitutions. Reject obvious self-reuse unless the user requested a variation. Preserve motif recognizability within a piece; novelty between pieces does not require chaotic novelty at every moment.

## 12. Evaluation, feedback and upgrades

Keep separate records for:

1. **Technical integrity:** valid score/events, engine execution, sample coverage, decoding, sample rate/channels, duration, silence/truncation, clipping/true peak and file integrity.
2. **Brief adherence:** requested style, instrumental/vocal choice, lyrics/language, musical controls the engine actually honors, emotional plan and required moments.
3. **Musical evidence:** motif development, instrumental interplay, phrasing, masking, balance and meaningful contrast, evaluated in context.
4. **Novelty review:** comparison coverage and actual flagged spans.
5. **Listening:** human reactions, intelligibility, memorability, perceived emotion and pairwise preference, or explicitly pending.

Automatic analyzers describe the audio; they do not prove 'mind-blowing,' human-like, emotionally effective or artistically superior. If an audio-capable model is used for analysis, label its observations as model analysis with the exact tool/model. A text-only model must not invent a listening report.

Use level-matched, order-randomized A/B comparisons where possible. Ask what the listener felt before revealing the intended emotion, then ask about intent, memorable moments and problems. One listener's uncertain preference is not a universal fact; preserve uncertainty rather than declaring no difference exists. No external participant recruitment or fabricated listener study is implied.

Learn scoped preferences from explicit feedback with provenance, not inferred permanent tastes from one piece. Never optimize only clicks, brightness, density, entropy, similarity distance or the generator's own reward score. Keep an exploration allocation so trend following does not eliminate original ideas.

### Upgrade policy

The user permits extensive pipeline changes. Apply them inside the pipeline's owned boundary:

- Snapshot a known-good version and its evidence.
- Change one meaningful mechanism at a time.
- Run technical, rights, schema, recovery and cleanup regressions plus held-out musical briefs.
- Promote correctness fixes after relevant tests. Treat artistic changes as candidate/experimental until listening evidence supports them; technical scores alone do not establish artistic improvement.
- Version every promotion and preserve rollback. Failed or inconclusive experiments do not overwrite the known-good path.
- Code/dependency updates require reviewed pinned code, compatible environments and local runtime checks. They never authorize paid additions, global security weakening, public publishing or changes to unrelated profiles.

## 13. Files, delivery and cleanup

Keep all project files together under the user's output convention:

`~/Desktop/OutPut/Application/Music-Creation-Pipeline/`

Planned deliverables after implementation, not files claimed present now:

- `README.md`: how to request and produce music, limitations and local setup.
- `manual/`: detailed stage instructions, examples, exceptions, lyric/prosody and emotion guidance.
- `prompts/` and `schemas/`: small-model task contracts and validated examples.
- `runtime/`: local coordinator and engine adapters, with locks/receipts rather than vendored unreviewed binaries.
- `knowledge/`, `registry/`, `feedback/`, `experiments/`: sourced reusable knowledge and versioned evidence.
- `tests/` and `benchmarks/`: executable regressions and real evaluation results.
- `runs/<id>/`: immutable brief/score/lyrics/seeds, delivery and compact reports.
- A personal integration skill in the active tessa profile, pointing to durable project resources. Use skill tools, preserve original skill backups and do not alter another profile.

For each accepted run, deliver `music.wav` plus a readable summary. The default technical export is PCM 24-bit, 48 kHz stereo where appropriate, resampled only once if needed; disclose the source format and do not imply upsampling improves source quality. Preserve mono when requested and keep a high-headroom working master where useful. Mastering targets are style/use-specific, not a universal -14 LUFS artistic requirement.

Keep source score/MIDI or generative recipe, final lyrics, licenses/credits, used-asset hashes, compact reports and the best accepted output. Keep final useful stems if available; label separated estimates. Delete failed candidates, redundant intermediate WAVs, temporary downloads and rebuildable synthesis caches according to an ownership manifest after verifying the final artifact. Do not delete user inputs, canonical models/banks, knowledge, rollback records or assets still referenced by another run.

For Hugging Face storage, avoid duplicate canonical/cache copies. Prune only pipeline-created, unreferenced temporary downloads with safe library-supported operations and active-run checks. Never recursively remove the shared cache because a run has finished. Failed runs retain a compact diagnostic/recovery checkpoint rather than deleting evidence prematurely.

## 14. Acceptance plan and stop conditions

Implementation is complete only when real tool output verifies these gates:

- Every discovered skill has a documented integration disposition, source and tested prerequisites or explicit unsupported status.
- The coordinator asks missing genre/vocal/brief choices and respects an already-complete brief.
- A real local 9B run produces validated decisions and a WAV. Compare assisted and unassisted runs using the same model, briefs and assets; do not substitute this session's larger model while claiming a 9B test.
- Real short WAVs exercise orchestral, jazz, electronic and acoustic/folk intents. Jazz tensions and quantized electronic rhythms test that generic warnings do not damage deliberate choices.
- At least one actual sung, original-lyrics verse/chorus WAV passes lyric/voice checks, with human audition pending or recorded honestly. An exact-note singing claim additionally requires the exact-score route to pass a separate lyric/note alignment test.
- A long-form instrumental and a sung-vocal track exercise 4–5-minute continuity, rendering and cleanup, per the December 2, 2026, 21:43:04 IST duration amendment in REQUIREMENTS.md. Choose the length within 240–300 seconds to serve phrasing and the intended ending, not an exact four-minute cutoff or padding with silence. Historical 240-second fixtures remain evidence for their actual duration; they are not changed retroactively.
- A requested tradition/tuning outside tested capabilities produces an accurate capability decision, not an invented authenticity claim.
- Novelty regressions catch a transposed/retimed copied test phrase while not treating every common cadence as a copied work. Report the tested collection and residual limitations.
- A sourced study card is retrieved for a relevant new brief. An actual piece-level feedback record changes a scoped next-run decision and is traceable.
- A bad upgrade is rejected and rollback restores the prior behavior. No private data, copyrighted reference audio or Fish-generated output is silently used for foundation-model training.
- Cleanup tests prove final WAV/score/lyrics/knowledge/used libraries survive while manifest-owned disposable files are removed. Interrupted/concurrent runs are protected.
- No paid endpoint, public upload, unwanted schedule, global provider switch or unrelated profile change occurs.

If a required singing backend, voicebank, automation route or 9B runtime cannot be made to pass locally, report the exact failed gate and alternatives. A documented adapter, a mock response, a generated sine wave or a spoken substitute is not completion of sung-vocal production. Human musical approval remains separate from technical delivery.

## 14A. First milestone: prove the uncertain local paths

Do this before building a large coordinator or acquiring a broad sound library:

1. **9B probe:** inspect the existing local runtime's supported launch interface; start an isolated loopback-only instance only if needed. Run a short schema-constrained musical decision task on the exact existing 9B-labelled GGUF and record actual returned model identity, request/output, latency and peak memory. Confirm no cloud fallback or global model change. A successful catalogue read alone is not a pass.
2. **Singing probe:** review/pin ACE-Step's executable dependencies and exact checkpoint licenses; show the acquisition manifest. In an isolated environment, render one short original-lyrics vocal example to a real WAV, with explicit timeout, memory capture and audio format. Decode the file and inspect lyric fidelity and singing versus speech using available audio analysis plus a human audition clip. A valid WAV header alone does not establish singing or quality. Start with short excerpts before full-length songs.
3. **Fish role probe:** if the brief benefits from Fish, make a short permitted research clip on the existing local engine. Compare the requested speech/gesture/experimental-singing role with the actual output. Failure to follow supplied notes disqualifies exact-score claims, not Fish's other useful roles.
4. **Score bridge probe:** translate one accepted short score contract into the current renderer's validated JSON; execute the renderer, check its exit status, decode the actual WAV and retain the source/receipt. Reuse current working assets for this probe instead of installing every bank first.

Each generation job has a recorded timeout and a conservative single-heavy-engine resource lease. Probe defaults are one candidate per engine and a maximum 30-minute wall time per generation job, adjustable after actual measurement. Do not launch Fish, ACE-Step and the 9B model concurrently merely because their files fit on disk.

If the 9B or first singing route fails, stop that route and diagnose. A free alternative is another explicitly labelled experiment, not proof that the failed route works. If no usable local singing route can be qualified, the vocal requirement remains blocked and the project is not declared complete. Do not spend days polishing non-vocal features while hiding this gate. Upstream support documentation justifies a trial, not a guarantee.

## 14B. Concrete integration and environment boundaries

Use a small independent coordinator environment, provisionally Python 3.12, with subprocess/file and loopback-HTTP bridges. Keep the existing renderer interpreter and Fish environment unchanged. ACE-Step receives its own compatible environment. Never merge their pip dependencies into one environment to satisfy a fictional single-Python requirement.

The common intermediate music specification stores intent, form, motif/score events, timing/tuning, lyrics/prosody, instrumentation, capabilities, decisions and rights references. It is distinct from backend-specific payloads. An ARR-SPEC adapter preserves useful source fields and produces a validated internal contract; a score-renderer adapter produces the renderer's actual JSON; a generative-song adapter produces only supported documented controls. Backend results include effective parameters, honored/approximated/unsupported controls, files and evidence. Lost controls cannot silently disappear.

Each discovered skill registry entry names source path/revision, stage ownership, extracted rule/example identifiers, conflicts and chosen overrides, dependency checks, interface/adapter, and test/evidence IDs. Reference-only knowledge contributes to prompts but is not called a runnable engine. A missing documented research harness is replaced by a tested project-owned harness or marked unavailable; do not invoke it by wishful path construction. DAW and optional voice tools stay conditional until their own prerequisites pass.

## 14C. Snapshot, rollback and cleanup contracts

For an upgrade, preserve the active code/config/prompt/schema/knowledge-index version, hashes, dependency locks, associated integration-skill snapshot and baseline test results under an experiment/version ID. Keep model/sample binaries in the canonical asset registry with immutable hashes rather than duplicating them in every snapshot. Never copy secrets into a snapshot or prompt.

Apply the change in a staging version. Run the scoped regressions and held-out briefs. Promote by atomically changing a project-owned active-version manifest only after checks pass. On failure, leave the active version untouched. To demonstrate rollback, activate a disposable deliberately failing candidate, restore the last known-good manifest, rerun its smoke fixture and verify the restored version/hash and actual output. Keep personal music preferences in a separately backed-up append-only evidence log; code rollback must not erase listener feedback.

Every generated/acquired file gets a record with canonical path, run/version owner, category, references, active-use marker, retention policy and deletion eligibility. Categories are user_input, final_deliverable, reproducibility_record, knowledge, reusable_asset, rebuildable_cache and disposable_intermediate. Only the last two are automatically eligible, and only after the successful-delivery or explicit failed-run cleanup policy applies. Shared assets require zero live references before any proposed removal.

Cleanup first reports a dry-run list. Validate real paths remain inside owned roots, reject symlink escapes, protect active/concurrent runs, then delete listed eligible files and record actual outcomes. Verify protected sentinels and final deliverables survive. Do not infer ownership from a filename or delete a shared Hugging Face blob merely because a run has ended. Existing assets become registry references, not newly owned deletion targets.

For Fish, keep research outputs as private run artifacts when useful and record usage/license provenance. Store production lessons and human preferences as text, not training examples; do not export Fish-generated audio or derived synthetic training targets to improve any other foundational generative model. Conditioning another generator on Fish audio is disabled by default until that exact use has been checked against applicable terms. No commercial-use approval is inferred from this research project.

## 15. Decisions proposed for approval

1. Build the modular manual + runnable local coordinator, not a standalone desktop app first.
2. Integrate the discovered skill library with context-sensitive overrides, rather than enforce every old heuristic literally.
3. Expand useful licensed samples/synthesis and try ACE-Step first for local generative singing; add an exact-score singer only when its real voicebank and automation are qualified.
4. Permit Fish Audio for the user's research, with role-specific tests and consent safeguards.
5. Use the existing 9B GGUF for a real assisted test; start only the necessary local runtime without changing the user's global model selection.
6. Permit scoped automatic learning/upgrades with evidence and rollback; no automatic paid fallback or public publishing.
7. Keep reusable assets and reproducibility records; remove only run-owned disposable files after verified delivery.

Approval covers implementation work and necessary free dependencies/models within this design. Before any large acquisition, present the exact pinned asset manifest and estimated download/expanded sizes; do not download an entire ecosystem simply because storage is available.

## Primary source ledger

These are sources inspected during design, not evidence of successful local generation. Upstream performance/quality claims remain upstream claims. Record exact component revisions again at installation.

- **S1, Hermes Skills System:** https://hermes-agent.nousresearch.com/docs/user-guide/features/skills
- **S2, ACE-Step official repository:** https://github.com/ace-step/ACE-Step-1.5 ; inspected commit `ca1e85fe9430179831e6bc6be790c332190a3866`. The repository endpoint redirected to ACE-Music metadata during inspection; preserve resolved origin and revision.
- **S3, ACE-Step installation and API documentation:** https://github.com/ace-step/ACE-Step-1.5/blob/ca1e85fe9430179831e6bc6be790c332190a3866/docs/en/INSTALL.md and https://github.com/ace-step/ACE-Step-1.5/blob/ca1e85fe9430179831e6bc6be790c332190a3866/docs/en/API.md
- **S4, ACE-Step publisher model card:** https://huggingface.co/ACE-Step/Ace-Step1.5 ; raw card redirected to ACE-Music. Exact subordinate checkpoint licenses remain installation gates.
- **S5, OpenUtau official installation wiki:** https://github.com/openutau/OpenUtau/wiki/Install
- **S6, Fish Audio S2 Pro publisher model card:** https://huggingface.co/fishaudio/s2-pro
- **S7, Fish Audio Research License:** https://huggingface.co/fishaudio/s2-pro/blob/main/LICENSE.md ; also inspected local `/Users/jestin/Model/fish-audio-s2-pro-bf16/LICENSE.md`.
- **S8, YuE2 checkpoint license:** https://huggingface.co/m-a-p/YuE2-3B/blob/main/LICENSE
- **S9, music21 official description:** https://www.music21.org/music21docs/about/what.html ; computational analysis, not an artistic-quality certifier.
- **S10, Cheung et al., 2019, original research on uncertainty/surprise and pleasure:** https://www.cell.com/current-biology/fulltext/S0960-9822(19)31258-8 ; inspected primary search excerpt, not a replication or complete paper analysis.
- **S11, Cowen et al., 2020, original cross-cultural music-emotion research:** https://www.pnas.org/doi/10.1073/pnas.1910704117 and https://pubmed.ncbi.nlm.nih.gov/31907316/ ; inspected primary abstract.
- **S12, VCSL publisher:** https://github.com/sgossner/VCSL
- **S13, Iowa Musical Instrument Samples publisher:** https://theremin.music.uiowa.edu/mis.html
- **S14, Surge XT official site:** https://surge-synthesizer.github.io/
- **S15, OpenScore Lieder repository/license:** https://github.com/OpenScore/Lieder
- **S16, Google Groove MIDI Dataset publisher/license:** https://magenta.withgoogle.com/datasets/groove
- **S17, MusicBrainz data-license split:** https://musicbrainz.org/doc/About/Data_License ; only explicitly eligible metadata fields are proposed for reuse.

## Review checkpoint

A fresh-context builder review was completed. Its material concerns were local singing feasibility, actual 9B inference, Fish role/rights, concrete skill adapters, environment isolation, rollback evidence and cleanup ownership. Sections 14A–14C now make these operational and separate proposed capabilities from verified ones. No further user preference is needed for these engineering tests. Review disposition is documented in REVIEW.md. This is not a reviewer certification that the unbuilt pipeline works; implementation and musical audition remain pending.

## Approved delivery addendum (December 2, 2026)

All new project and completed-piece outputs are rooted at `/Users/jestin/Desktop/OutPut/Music-Work` (later relocated on this host to `/Users/jestin/Desktop/OutPut/Music_Works/Music-Work`). Each completed piece has a unique subfolder containing `music.wav`, `Description.md` and `Tags.md`. Preserve these exact names. Both `.md` files are UTF-8 plain text, not rich text and not filenames ending in `.txt`. `Description.md` describes the actual completed music in 170–190 whitespace-separated words; the exporter checks this range. `Tags.md` contains concise, relevant, comma-separated descriptive tags, avoiding unsupported mood/listener/rights claims and unrelated names. Delivery must fail rather than silently omit or fabricate metadata. Preserve existing files and do not overwrite another piece.
