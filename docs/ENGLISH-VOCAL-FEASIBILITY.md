# English controlled-vocal feasibility

Scope: steps 1–4, English only. Tamil, Hindi and Malayalam remain deferred. No new singing candidate, application or voicebank was downloaded or run during this assessment. Existing failed-repair budgets remain exhausted.

## Independently checked candidate

OpenUtau-Chiaki v1.1.0, published November 30, 2026, has a macOS arm64 DMG of 613,836,938 bytes (about 614 MB). GitHub publishes SHA-256 `ccb905b313660db8dfe0e019ac243cb2400aa076ff42bb01ab9b1f906853c458`. Its source tag resolves to commit `da510b97210e7f13de0abb3dc73e925c319f091d`.

The publisher documents a bundled standalone `OpenUtau.Cli`; it does not require activating MCP. Its reference exposes note/lyric input, phonemization with per-note timings, seeded rendering and explicit CPU inference. This is an ONNX route, not ONNX-free. Documented output is 44.1-kHz mono per track, or stereo mixdown, so final delivery needs independently verified conversion/mixing to the pipeline's 48-kHz stereo format. These are documented controls, not a local functional or pronunciation pass.

The build manifest bundles Chiaki v1.7 and its separately licensed vocoder. Its voicebank ZIP is 451,343,533 bytes; do not download it again when using the bundled app. The publisher permits research and commercial musical works with credit such as “Vocal: Chiaki”; full terms include restrictions on impersonation, model-weight extraction and standalone redistribution. The vocoder has separate Apache-2.0 terms. Read and retain the actual bundled terms before use. A published voicebank is not permission to impersonate its provider or clone another person.

Optional male candidate: TIGER v106, 555,302,285 bytes (about 555 MB). Its actual license limits the model package to non-commercial use without additional permission. That can fit this project's research purpose, but compatibility with the selected editor is untested. The release API does not publish a digest; the delegated draft's checksum claim is not established. No commercial license purchase is authorized.

## What still needs approval or execution

No matching editor/voicebank was found in the checked standard application locations, project-owned runtimes or the two relevant Hugging Face cache directories. This was a bounded inventory, not a whole-disk absence claim.

Before a pilot: obtain the requested vocal type and explicit subject/emotion, plus approval for the selected acquisition. Inspect the downloaded app's signature, provenance and terms before execution; do not alter unrelated preferences. Run the CLI's actual inventory/phonemizer checks, then at most two 30–60-second candidates with frozen English lyrics, explicit notes, a fixed seed and run-owned caches. Preserve all outputs and failure evidence. Do not use `--allow-errors`, substitute TTS or claim that a successful WAV proves correct lyrics. Require listening before a full 4–5-minute attempt.

Rendering speed, pronunciation, natural phrasing, actual voice matching, native macOS behavior and the final mix are UNTESTED. No measured-speed estimates or generic CoreML compatibility claims are accepted from the research draft.

## Primary sources

- App release/API: https://api.github.com/repos/chiakich/OpenUtau-chiaki/releases/tags/v1.1.0
- Pinned CLI reference: https://github.com/chiakich/OpenUtau-chiaki/blob/da510b97210e7f13de0abb3dc73e925c319f091d/OpenUtau.Cli/REFERENCE.md
- Pinned bundled assets: https://github.com/chiakich/OpenUtau-chiaki/blob/da510b97210e7f13de0abb3dc73e925c319f091d/scripts/voicebank.json
- Voicebank/version/terms summary: https://huggingface.co/chiakic/chiaki-diffsinger/blob/v1.7/README.md
- Full publisher terms, read in a real browser: https://chiaki.ch/en/character/chiaki#chiaki-terms
- TIGER release: https://github.com/spicytigermeat/tiger_diffsinger/releases/tag/v106
- TIGER license: https://github.com/spicytigermeat/tiger_diffsinger/blob/main/LICENSE.md

Raw publisher metadata/text is retained under `Tests/English-Controls-9252172594/voice-route-*-primary-*.json` and `voice-route-primary-metadata.json`. Downloads above are published sizes, not files acquired by this task.
