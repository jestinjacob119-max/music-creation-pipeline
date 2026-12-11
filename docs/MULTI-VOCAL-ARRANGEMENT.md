# Multi-Vocal Arrangement (English & Hindi)

**Status:** proposed → in build · **Engine:** ACE-Step 1.5 Turbo (local, MPS) · **Policy:** zero-cost, local only, no voice cloning.

## 1. Purpose
Let a song carry **more than one vocal**: female, male, a **group of both**, and **combined / mix-match** — e.g. a lead with backing/support vocals, male & female trading sections (call-and-response), and group/stacked choruses.

## 2. What the engine can do (evidence)
ACE-Step 1.5 supports **multi-voice inside one generation** (no stems needed):
- **Singer attribution inside the section tag:** `[Verse 1 - Male]`, `[Verse 2 - Female]`, `[Chorus - Duet]`, `[Chorus - Both]`.
- **Backing / second voice** = parentheses in the lyric: `We rise together (together)`.
- **Delivery mods:** `harmonies`, `call and response`, `ad-lib`, `choir`, `layered vocals`.
- The **caption** describes the vocal characters ("duet ballad, male baritone verse 1, bright female verse 2, unified call-and-response choruses").

Rejected: multi-take assembly — ACE-Step outputs **one mixed WAV with no stems**, so summing takes doubles the instrumental and shifts the diffusion trajectory (phase/comb filtering, groove drift). Revisit only with local stem separation if listening shows total voice collapse.

## 3. Brief extension (optional, backward-compatible)
`vocal_arrangement` is an **optional** schema-v2 field. Absent → today's single-voice path is byte-for-byte unchanged.

```jsonc
"vocal_arrangement": {
  "allow_gender_mismatch": false,
  "sections": [
    {"section": "Verse 1", "role": "male"},
    {"section": "Verse 2", "role": "female"},
    {"section": "Chorus",  "role": "duet",  "mods": ["call and response"], "backing": ["together"]},
    {"section": "Final Chorus", "role": "group", "mods": ["harmonies"]}
  ]
}
```
- `role` ∈ {`male`,`female`,`duet`,`group`} (closed) — the **lead** voice of that section.
- `mods` ⊆ {`harmonies`,`call and response`,`ad-lib`,`choir`,`layered vocals`} (**max 2**, deduped, canonical order).
- `backing`: authored short phrases (**≤4 words each, ≤1 per line**) emitted as `( … )` — **never invented**.
- `vocal_type` must equal the section role of the **primary/lead** section and be the arrangement's fallback lead.

## 4. Planner contract (`music_pipeline/vocal_arrangement.py`)
`plan_vocal_arrangement(lyrics, arrangement, *, vocal_type, lyrics_language, base_caption) -> dict`
returns `{emitted_lyrics, emitted_caption, caption_token_count, warnings, limitations, gender_report}`.
- **Deterministic**; parses `[Section]` tags, re-emits each as `[Section - <Voice> - <mod>…]`.
- **No invention:** removing the emitted `( … )` backing and reducing `[S - Voice - mods]` → `[S]` reproduces the authored lyrics exactly (`strip_delivery_markup`).
- **Coverage:** when active, **every lyrical section** must have an arrangement entry (instrumental tags exempt) — no implicit carry-over → guards gender drift.

## 5. Guards (top failure modes)
| Failure | Guard |
|---|---|
| Voice bleed / timbre collapse | voice changes only at **section** boundaries; ≤2 lead timbres + 1 group texture; each named in the caption |
| Gender drift | **explicit voice tag on every lyrical section**; one canonical label per role |
| Lyric overload | ≤1 short parenthetical per line (≤4 words); density vs bpm budget |
| Tag-stack / caption overflow | exactly 1 voice tag + ≤2 whitelisted mods; caption token budget < 256 |
| Meter drift | deterministic syllable/matra counter; per-voice variants within ±2 |

## 6. Hindi grammatical gender (the deep trap)
Hindi is gender-inflected: verb/adjective endings follow the **speaker** (`मैं जाता हूँ` M vs `मैं जाती हूँ` F); ergative (`ne`) and addressee forms defeat rule-based rewriting. Therefore the planner **never auto-rewrites/auto-inflects**:
- A section may declare `gender_fit` ∈ {`male`,`female`,`neutral`,`addressed_other`}.
- **Hard fail** if a `male`/`female` section's declared `gender_fit` contradicts the role, **unless** `allow_gender_mismatch: true` → then record `gender_mismatch_override` in the receipt.
- No declaration → `gender_agreement: UNVERIFIED` warning (never a silent pass).
- Duet/group sections: gender-neutral phrasing recommended.
- Applies to Hindi only; English/Tamil have no such gate.

## 7. Provenance & limitations
Receipt records `vocal_arrangement`, `emitted_lyrics`, `emitted_caption`, `caption_token_count`, `warnings`, and always the limitation **"multi-voice distinctness is tag-conditioned and UNVERIFIED until human listening"** — never inferred from ASR or planner success. `model_retraining` stays `false`; no musical/rights acceptance.

## 8. Tests (no audio)
backward-compat golden · no-invention invariant · per-section voice tags · mod grammar (≤2, whitelist, dedup, order) · backing ≤1/line & word cap · caption budget <256 · Hindi gender matrix (fail / warn / override) · receipt-honesty.
