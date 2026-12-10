---
name: music-composer
description: Use when composing MIDI. Develop and audition music.
version: 1.7.0
author: lostviolinist
license: MIT-0
platforms: [macos, linux, windows]
metadata:
  hermes:
    tags: [music, midi, composition, creative]
    category: creative
  openclaw:
    requires:
      bins: [python3]
    homepage: https://github.com/lostviolinist/music-composer-skill
    tags: [music, midi, composition, creative]
    emoji: "🎵"
---

# Music Composer

## Overview

Create original score/MIDI candidates from a brief, preserving its musical direction, duration, form, harmony, instrumentation and foreground role. The bundled title-based generator is a miniature-composition tool, not proof of support for every genre or performance technique.

Use deterministic critic scores to shortlist and diagnose candidates, then revise against the brief and listener feedback. A high manifest score does not establish emotional impact or musical quality. Use blind audition mode when comparing versions or calibrating taste.

This skill produces `.mid` and manifest artifacts. For ordinary music requests, complete production through `music-production` and deliver a verified WAV; MIDI alone is sufficient only when explicitly requested. For sung songs, include songwriting and a separately validated singing route rather than substituting spoken TTS or an instrumental.

## When to Use

- The user asks Hermes to compose, generate, make, or write a song and appears to want an actual generated music file.
- The user wants MIDI music, website music, game music, short instrumental cues, ambient loops, or title-based compositions.
- The user provides a title or subject and wants an original score; settle musical direction before choosing its remaining details.
- The user says "write me a song" and then clarifies they want a MIDI/instrumental composition rather than lyrics.

Do not use this skill for full audio model generation, lyric writing, playlist curation, or music theory explanation unless the user also wants a generated MIDI composition.

If the request leaves musical direction open, ask for the genre/tradition or blend before composing; also settle duration, subject/emotion, and instrumental versus sung vocals if missing. Reuse answers already supplied. An explicit `/music-composer` invocation can establish MIDI-only scope, but does not establish a genre or duration.

## Core Protocol

When making a song from scratch:

1. Settle missing musical direction and output requirements; derive a working title from the subject unless the user wants to name it.
2. Establish motif, harmonic approach, rhythm/meter, tempo, tuning/key or mode and development within that brief. Do not infer a genre from the title alone.
3. Choose available instruments and articulations that serve the subject; use `music-production` for sound, range and capability probes.
4. Use the requested duration. Offer a miniature only when duration remains open; do not stretch a loop or pad silence to meet a longer request.
5. Choose a resolved, open, fading or looping ending according to the brief. A tonic cadence belongs to the closed miniature template, not every genre.
6. Keep a clear foreground intention. Where the manifest requires `main_melody_owner`, name its primary owner; describe intentional doubling or handoffs in composition notes without inventing unsupported fields.
7. Give supporting parts independent roles; permit deliberate unison/octave doubling, call-and-response and counterpoint when the style and balance support them.
8. Choose a form that develops the material; intro/A/B/return/coda is one option, not a universal structure.
9. Verify and deliver the requested artifact, then ask for feedback and record what the listener actually expressed. Follow the free/local, cleanup, quality and adaptive-learning contract in `music-production`.

## Default Workflow

1. Turn the subject into a concrete emotional/development brief.
2. Preserve the selected genre/tradition, duration and vocal requirement; choose only details the user left open.
3. Explore motif and harmony together. Borrowed chords, secondary dominants, pedals, passing diminished and modal mixture are options, not mandatory complexity in every tradition.
4. Identify the foreground role and intentional doubling/handoffs.
5. Develop recognizable material through repetition, variation, contrast and return where appropriate.
6. Add idiomatic support with appropriate voicing, range, articulation and rhythmic roles.
7. Use `scripts/generate_song.py` for compatible miniature candidates; use authored composition through `music-production` when the brief exceeds that generator's verified control.
8. Run `scripts/critique_song.py` on compatible manifests and inspect the actual composition.
9. Check duration, form, harmonic language, foreground clarity, ending and repetition against this brief. Explain deliberate template exceptions rather than rewrite valid music merely to increase a critic score.
10. Render and deliver a verified WAV unless score-only output was requested. Include MIDI/manifest and a compact summary of harmonic strategy, foreground, selection evidence and limitations.
11. Ask one feedback question:

```text
What did you think: 1-5? And should the next one be stranger, simpler, more emotional, or more rhythmic?
```

12. Record explicit feedback for this piece in the active profile. Keep specific observations separate from broad genre preferences; a liked passage does not establish liking everything in the piece.
13. Revise the responsible musical or production layer, comparing actual renders rather than treating manifest scores as listening.

## Blind Audition Workflow

Use blind audition mode when the user wants to compare versions, rate candidates, calibrate the critic, or make the skill learn their taste.

1. Generate 4 blind candidates:

```bash
python3 "${HERMES_SKILL_DIR}/scripts/generate_audition.py" "Title Goes Here" --out ./out --candidates 4 --preferences "$MUSIC_PREFERENCES" --render-audio
```

2. Show only the label and playable files. Do not reveal score, genre, harmony, or critic metadata before the user rates them.

```text
I made 4 blind versions of <title>. Listen in any order and rate each 1-5.

A: <midi path or audio path>
B: <midi path or audio path>
C: <midi path or audio path>
D: <midi path or audio path>

Send ratings like: A=4, B=2, C=5, D=3
```

3. When the user responds, record the audition:

```bash
python3 "${HERMES_SKILL_DIR}/scripts/record_audition.py" "<audition_json_path>" --ratings "A=4,B=2,C=5,D=3" --opinion "<optional user notes>"
```

4. Tell the user the winner, whether the critic agreed, and one thing the skill learned. Future generations should include the preference memory.

## Tool Use

Resolve the active profile before preference writes and set one shared path for generation and feedback:

```bash
export MUSIC_PREFERENCES="${HERMES_HOME:?resolve the active profile first}/music-composer-preferences.json"
```

Pass `--preferences "$MUSIC_PREFERENCES"` when generating and `--memory "$MUSIC_PREFERENCES"` to `record_preference.py`; its implicit default is not profile-aware. An audition should carry the same explicit preference path from generation.

Generate and select the best of three candidates:

```bash
python3 "${HERMES_SKILL_DIR}/scripts/generate_song.py" "Title Goes Here" --out ./out --candidates 3
```

Resolve the skill directory from `skill_view` and keep preference data in the active profile. Verify documented entry points and arguments before execution; do not switch to another profile's installation or write its preferences to work around a path problem.

The script writes:

- a `.mid` file
- a `.json` manifest describing title, genre, time signature, key, form, chords, instruments, duration, and melody ownership
- a `.composition.json` intermediate composition plan
- candidate score metadata, harmonic strategies, and chord progressions when `--candidates` is greater than 1

Critique the result:

```bash
python3 "${HERMES_SKILL_DIR}/scripts/critique_song.py" ./out/title-goes-here.json
```

Render the required WAV with a verified local renderer; use `music-production` for the complete production pass. A missing prerequisite is a setup decision or blocker, not permission to mark MIDI-only output as completed music:

```bash
python3 "${HERMES_SKILL_DIR}/scripts/render_audio.py" ./out/title-goes-here.mid
```

Record user feedback as preference memory:

```bash
python3 "${HERMES_SKILL_DIR}/scripts/record_preference.py" ./out/title-goes-here.json --memory "$MUSIC_PREFERENCES" --opinion "4/5, liked the coda but the chords felt flat"
```

Generate a blind audition set:

```bash
python3 "${HERMES_SKILL_DIR}/scripts/generate_audition.py" "Title Goes Here" --out ./out --candidates 4 --preferences "$MUSIC_PREFERENCES" --render-audio
```

Record blind audition ratings:

```bash
python3 "${HERMES_SKILL_DIR}/scripts/record_audition.py" ./out/title-goes-here-audition-*/audition.json --ratings "A=4,B=2,C=5,D=3" --opinion "C had the best ending and stranger chords"
```

Use preference memory in future generation:

```bash
python3 "${HERMES_SKILL_DIR}/scripts/generate_song.py" "New Title" --out ./out --candidates 5 --preferences "$MUSIC_PREFERENCES"
```

For deeper composing guidance, read `references/composer-protocol.md`. For compact examples of good title-to-genre mappings, read `references/song-recipes.json`.

## Research Mode

Use the repo-level research harness for improvement experiments only after verifying its entry point and protocol exist in the resolved installation. If a distribution omits that harness, establish and test a project-owned fixed evaluation instead of issuing an assumed relative command or reporting a nonexistent benchmark. The commands below apply only to an installation that supplies that harness.

Run a fixed evaluation:

```bash
python3 research/run_experiment.py --candidates 6 --label "experiment-name"
```

Create or refresh the current baseline:

```bash
python3 research/run_experiment.py --candidates 6 --label "baseline" --write-baseline
```

The harness writes:

- `research/runs/<run-id>/report.json`
- `research/experiments.jsonl`
- optional `research/baselines/current.json`

For a verified harness, change one factor at a time and compare the same briefs and candidate budget against baseline and held-out cases. Keep technical validity, template compliance, similarity risk and listener response separate; higher manifest scores alone do not establish better music. Read `research/program.md` where the installed harness supplies it before editing generator or critic behavior.

## Common Pitfalls

1. Keep foreground roles clear; a primary manifest owner is not a ban on intentional orchestral unisons or octaves.
2. Match the ending to the brief; tonic resolution is not universal to every tradition, loop or dramatic cue.
3. Document purposeful genre blends and harmonic changes so contrast supports the piece rather than occurring accidentally.
4. Deliver verified WAV audio for ordinary music requests, with MIDI and manifest as companions.
5. Treat critic findings as questions, not proof of what the audio sounds like.
6. Collect explicit feedback and record it yourself; never interpret absent or ambiguous feedback as a positive rating.
7. Explore richer harmony when requested without confusing note density with emotional effectiveness.
8. Verify the evaluation entry point, preserve a baseline and test changes before claiming improvement.
9. Hide scores and metadata during blind auditions and level-match rendered candidates.
10. Avoid duplicate strikes in `musiclib.builder.Song`: inspect notes/chords sharing a part, onset and pitch. Revoice, correct the written duration or allocate a separate intended part rather than apply arbitrary timing nudges merely to silence validation.
11. Deliver into a durable piece/version-specific folder and verify its exact files. If direct Desktop copying is denied, use an approved Finder-mediated copy and verify the destination; do not turn one session's permission state into a permanent tool limitation.

## Feedback Loop

After every delivered song, keep track of the manifest path. Before invoking the legacy recorder, inspect what it will infer: its overall rating also tags the genre and lead instrument. If the listener commented only on a passage or one musical dimension, retain that observation as scoped production feedback rather than invent broader likes or dislikes. Do not record a rating for silence or a timed-out question. Ask one brief opinion:

```text
What did you think: 1-5? And should the next one be stranger, simpler, more emotional, or more rhythmic?
```

When the user responds, call:

```bash
python3 "${HERMES_SKILL_DIR}/scripts/record_preference.py" "<last_manifest_path>" --memory "$MUSIC_PREFERENCES" --opinion "<user feedback>"
```

Then acknowledge what was learned in one sentence. Future generations should include:

```bash
--preferences "$MUSIC_PREFERENCES"
```

For blind auditions, keep track of the `audition.json` path. After the user gives ratings, call `record_audition.py`. If the critic disagreed with the user's winner, say so plainly and treat that as calibration data rather than an error.

## Response Style

When delivering a generated song, use this compact shape:

```text
Made it: <title>

WAV: <verified final path, unless MIDI-only was requested>
MIDI: <path>
Manifest: <path>
Composition plan: <path>

Selected candidate <n>/<count>: <genre>, <time signature>, <key>, <tempo> BPM
Harmony: <harmonic_strategy> using <chords>
Lead: <main_melody_owner>
Why this one: <one short reason from score/critic/candidate table>

What did you think: 1-5? And should the next one be stranger, simpler, more emotional, or more rhythmic?
```

Do not dump the full manifest unless the user asks. Do not ask multiple follow-up questions after delivery; keep feedback collection easy.

## Verification Checklist

- [ ] Title and genre/tradition or blend are settled.
- [ ] Measured audio duration matches the brief rather than a universal miniature target.
- [ ] Form, development and harmonic complexity serve the subject.
- [ ] Ending implements the requested resolved, open, fading or looping intention.
- [ ] Critic findings are resolved or explained without presenting technical scores as musical quality.
- [ ] Candidate-selection evidence and listener feedback are distinguished.
- [ ] Delivered WAV exists and decodes, unless score-only output was requested.
- [ ] Foreground roles, deliberate doubling and handoffs are documented.
- [ ] Useful sources/assets remain and only verified run-owned disposable work is cleaned.
