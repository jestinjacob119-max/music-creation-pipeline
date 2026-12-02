---
name: fish-s2-local-voice
description: "Use when asked to generate or clone speech locally."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [tts, voice-cloning, mlx, fish-audio, local-models, speech]
    related_skills: [voicestudio, ai-tool-installation]
---

# Fish Audio S2 Pro, local on this Mac

## When to Use

Use when the user asks to create voice/speech audio, clone a voice from a reference clip, or build advanced voice workflows (dialogue, multilingual narration, streaming). Trigger phrases: "make a voice", "say this", "clone my voice", "TTS", "voiceover".

Default local voice engine for this profile. Everything runs offline on Apple Silicon; no API keys, no cloud.

## Verified setup (do not reinstall)

- Model: `/Users/jestin/Model/fish-audio-s2-pro-bf16` (11.0 GB BF16, do not modify)
- Runtime root: `/Users/jestin/.local/share/hermes-fish-s2`
- Python env: `/Users/jestin/.local/share/hermes-fish-s2/venv` (Python 3.12.15, `mlx-audio[tts]==0.6.5`, `mlx==0.32.4`, `transformers==5.23.0`; lockfile at `requirements.lock.txt`)
- Wrapper: `/Users/jestin/.local/share/hermes-fish-s2/bin/fish-say` (same as `scripts/fish-say` here)
- Samples + logs: `/Users/jestin/.local/share/hermes-fish-s2/out` and `logs`
- Hardware: Apple M2 Max, 32 GB unified memory. Measured: ~16-17 GB peak unified memory during generation, RTF ~0.38-0.41x (faster than realtime), 44.1 kHz mono WAV output.

## Generate speech

```bash
/Users/jestin/.local/share/hermes-fish-s2/bin/fish-say "[calm professional voice] Hello there." my_clip
/Users/jestin/.local/share/hermes-fish-s2/bin/fish-say --lang ja "[calm] こんにちは。" ja_clip
/Users/jestin/.local/share/hermes-fish-s2/bin/fish-say --speed 1.2 "Faster delivery." fast_clip
```

Wrapper flags: `--ref REF.wav --ref-text "transcript"` (clone), `--lang CODE`, `--speed X`, `--stream`. Output lands in the out dir as `<name>_000.wav` and the wrapper prints the path.

Equivalent direct CLI:

```bash
/Users/jestin/.local/share/hermes-fish-s2/venv/bin/python -m mlx_audio.tts.generate \
  --model /Users/jestin/Model/fish-audio-s2-pro-bf16 \
  --text "Hello" --output_path /Users/jestin/.local/share/hermes-fish-s2/out \
  --file_prefix demo --audio_format wav
```

## Music and singing integration

- Use Fish as an optional local source for speech, breaths and expressive vocal gestures in a larger music workflow; the user's permission to use the installed engine is not permission to impersonate a singer.
- Distinguish advertised control from tested musical control. The publisher's S2 Pro model card includes `[singing]`, so do not categorically claim it cannot sing. That tag does not establish adherence to supplied MIDI notes, lyric syllables, note durations, tuning or an entire song's phrasing. Probe a short passage and audition before choosing it for a vocal role; use a separately validated singing route when exact scored vocals are required.
- Check the specific model license against the intended publication before generation. Free local execution is not evidence of commercial-use permission; keep restricted outputs out of a commercial release or training corpus unless separately authorized and permitted.
- Direct pipeline-generated voice files into run-owned storage with `FISH_OUT_DIR="<run>/voice" /Users/jestin/.local/share/hermes-fish-s2/bin/fish-say "<text>" "<unique-name>"`. The wrapper honors `FISH_OUT_DIR`; verify the printed WAV and track it in the run manifest. After final delivery checks, remove disposable probes without deleting the shared runtime, model weights or authorized reference assets.

## Clone a voice (reference-conditioned)

Requires a reference clip AND its transcript. Clone only voices the user is authorized to use; keep reference files private.

```bash
fish-say --ref /path/to/ref.wav --ref-text "exact transcript of ref.wav" "Text in that voice." clone_out
```

Verified: cloning from a 9.7s reference produced a 6.1s clip in 14.8s. Multiple references supported by repeating `--ref_audio`/`--ref_text` pairs.

## What the model can do (all verified on this machine 2026-11-16)

- Base TTS: 9.66s audio in 25.5s processing, RTF 0.38x
- Inline emotion/prosody tags, free-form, 15,000+ supported: `[whisper in small voice]`, `[professional broadcast tone]`, `[laughing]`, `[excited]`, `[sad]`, `[volume up]`, `[pause]`, etc. Place them inline at word/phrase level.
- Voice cloning via `--ref_audio` + `--ref_text` (see above)
- Multi-speaker dialogue with `<|speaker:0|>` / `<|speaker:1|>` tags (verified, 4.4s two-speaker clip)
- 80+ languages; Japanese verified (`--lang ja`, 6.5s clip). Tier 1: ja/en/zh; tier 2: ko, es, pt, ar, ru, fr, de.
- Long-form: internally chunked (`chunk_length` in the Python API); streaming with `--stream --streaming_interval 0.5 --play`
- Sampling controls: `--temperature`, `--top_p`, `--top_k`, `--max_tokens`, `--speed`

Python API (for advanced work: streaming, batching, per-segment results):

```python
from mlx_audio.tts.utils import load_model
model = load_model("/Users/jestin/Model/fish-audio-s2-pro-bf16")
for result in model.generate(text="Hello", ref_audio="ref.wav", ref_text="...", stream=True):
    ...  # result.audio (mx.array), result.sample_rate
```

## Serve it as an API (optional, not running by default)

`mlx_audio.server` (needs the `server` extra: `uv pip install --python .../venv/bin/python 'mlx-audio[server]==0.6.5'`) exposes OpenAI-compatible `POST /v1/audio/speech` with `ref_audio`/`ref_text` fields for cloning, plus `/v1/audio/transcriptions`, `/v1/realtime` WebSocket, model management at `/v1/models`, and TTS continuous batching (`--tts-max-batch-size`). Start with `--host 127.0.0.1 --port 8000`. Keep it on localhost; do not expose without the user asking.

Related ecosystem (mlx-audio also supports, not installed here): Whisper/Qwen3-ASR/VibeVoice-ASR transcription (`mlx_audio.stt`), speech enhancement/separation (DeepFilterNet, MossFormer2, SAM-Audio), full-duplex voice chat (Moshi, Nemotron VoiceChat, LFM2.5-Audio), music generation (MiniMax Music 3).

## License + consent rules

Fish Audio Research License: research and non-commercial use free; commercial use needs a separate license from business@fish.audio. Never use outputs to train/improve another foundational generative model. Voice cloning only with explicit authorization for that voice; never clone a real person without their clear consent.
