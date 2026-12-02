# Music Creation Pipeline: agreed requirements and design boundaries

Status: design approved on December 2, 2026 at 01:01:35 IST; implementation and qualification are in progress. This is not a completed-pipeline claim.
Owner: Jestin. Active Hermes profile: tessa.
Captured: December 2, 2026, IST.

## User-confirmed requirements

1. Deliver actual music as a `.wav` file, not just a prompt, a score, MIDI, or an explanation.
2. Include both instrumental music and songs with sung vocals and lyrics.
3. Do not restrict the system to orchestral music. Ask which musical tradition, genre, or blend the user wants before creating a piece, unless already specified.
4. Support subjects and emotional development, original tunes, inventive instrumentation and meaningful musical complexity.
5. Integrate the existing music-related skills into one coherent process. Do not ignore previous work or create a competing isolated prompt.
6. Provide detailed, model-agnostic instructions that help a smaller model, including a roughly 9B model, obtain the best result it can. Do not silently lower the output standard for a smaller model.
7. Learn from sourced musical study, lawful reference analysis, audience interests and explicit listener feedback. Allow substantial pipeline changes in pursuit of better output.
8. Run free/local by default. No paid additions, paid model calls, subscriptions, cloud generation or purchases without approval.
9. Storage is not a primary constraint. Retain useful libraries but delete useless cache files and disposable intermediates after successful processing.
10. The existing local Fish Audio setup may assist when appropriate. The user clarified that this pipeline is for their research, so its research/non-commercial route is permitted within the applicable license. This does not authorize cloning a particular person's voice or later commercial use.

## Proposed engineering interpretation, not a claimed guarantee

- Build a reusable instructions/knowledge package plus a runnable coordinator and verified local rendering routes. A standalone app is not required by the user's stated deliverable.
- Treat all genres as a supported intake and an extensible knowledge/engine interface, not a claim that every tradition, language, instrument or articulation is already mastered or installed.
- Keep output acceptance separate from model size. Permit bounded candidate generation and repair, but report an unmet quality or capability requirement rather than declare a weak fallback successful.
- Treat self-education as a sourced knowledge store and self-improvement as versioned workflow/selection changes with testing and rollback. Foundation-model fine-tuning is outside this initial scope and never implied.
- Permit researched/deliberate musical exceptions. Do not turn Western tonal practice, non-quantized timing, a tonic ending, melody ownership or asymmetric section lengths into universal laws.
- Novelty screening is relative to an explicitly identified lawful comparison corpus and previous outputs. It cannot establish that a melody or timbral combination has never occurred anywhere.
- Emotional intent must be documented and assessed through listening feedback. Technical measurements and automated commentary cannot prove listeners feel the intended emotion.
- Treat Fish Audio as an optional speech/voice source until its specific role, capabilities and license are validated. Do not equate text-to-speech with score-controlled singing.
- Default release safety excludes assets with unresolved usage restrictions; do not assume non-commercial model weights are cleared for revenue-generating publication.

## Default safety and privacy boundaries

- No public uploads or automatic YouTube publishing.
- No voice cloning without explicit permission for that voice.
- No credentials in prompts, reports, examples or source control.
- No automatic paid fallback, changes to global Hermes providers/models, other profiles, or existing cron jobs.
- No installation, model-weight download, service startup or recurring schedule merely to produce the design.
- Local generation may use opt-in online research, but never send private audio, unpublished lyrics or reference voices to a remote service by default.
- Autonomous upgrades are restricted to the pipeline and its explicitly owned integrations. Preserve backups, tests, evidence and rollback.
- Cleanup removes only manifest-owned disposable files after final output checks. Never recursively purge a shared Hugging Face cache, installed model, active run, or another user's/project's files.

## Design-approval checkpoint

Produce a reviewed design showing routes, detailed-instruction deliverables, learning and evaluation, concrete hardware/license limits, acquisition manifests and acceptance tests. Obtain approval before implementing or installing. The user has answered the scope questions; do not ask them to repeat their answers.
## Approval and exact delivery contract

Approved at 01:01:35 IST on December 2, 2026. All new outputs: `/Users/jestin/Desktop/OutPut/Music-Work`. Completed music: `music.wav`; UTF-8 plain-text description: exact name `Description.md`, 170–190 whitespace-delimited words; UTF-8 plain-text descriptive comma-separated tags: exact name `Tags.md`. Both metadata files retain `.md` extensions as requested, with no Markdown headings or rich formatting. Do not infer another destination or append `.txt`.
