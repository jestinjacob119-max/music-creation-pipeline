# Single approved opening-repair experiment

User authorization: `approved`, December 2, 2026, 21:22:45 IST. Scope: one local candidate, original lyrics and four-minute duration retained, only 0–12 seconds incorporated. No full-song reroll, cloud audio call, new download, cloned voice, or automatic retry.

## Result: rejected by lyric diagnostics

| Check | Original | Regional candidate |
|---|---:|---:|
| Primary uncued small.en word edits | 10 | 13 |
| Secondary uncued medium.en edits after the same separation workflow | 12 | 17 |
| Duration | 240 seconds | 240 seconds |
| Human listening approval | None | None |

Both candidate recognizers start at the second lyric line. They do not recover the requested opening line. ASR is fallible, so this is a failure of the unchanged lyric-check criteria, not a claim that an agent listened or conclusively judged musical quality. Later transcript differences can occur despite unchanged audio because recognition is context-dependent.

## Preserved invariants

- Native execution succeeded using the existing, hash-verified assets and exactly one generation call. Generation took about 130 seconds including initialization.
- The result independently decoded as 48 kHz stereo PCM16, exactly 240 seconds, with finite samples and nonzero unclipped signal.
- The entire original lyric input is unchanged.
- Parent independently compared PCM bytes: every frame from 12 seconds onward matches the original exactly. The first twelve seconds differ, with the splice crossfade inside that window.
- Original WAV SHA-256 remains `f49f8036aa05faad7269c28598701cea1a276bb5f7ca584b0cf29652cf2aa54f`.
- Candidate WAV SHA-256 is `8f474a94555cc646e6ec64765ecd408278eb49a2169434ab5c26d60aa411b7ac`.
- No real output was marked listener-approved, and no active release or model/provider setting was promoted.

## Disposition

Keep the original selected take. Retain this rejected candidate and its logs for reproducibility. The new one-candidate repair budget is exhausted. No further generation is authorized by this experiment. Four-minute exact lyric fidelity and real musical acceptance remain unmet.

## Artifacts

Experiment root: `/Users/jestin/Desktop/OutPut/Music-Work/Tests/Regional-Opening-f50b8225a6`.

The `composite` folder contains `music.wav`, plain-text `Description.md` and `Tags.md`, `production.json`, and independent diagnostics. `decision.json`, `approval.json`, `runtime-verification.json`, `splice-verification.json`, `native/result.json`, generation logs, and the research script preserve the attempted path. The experimental helper module is not integrated into the released CLI and does not establish a reliable repair route.
