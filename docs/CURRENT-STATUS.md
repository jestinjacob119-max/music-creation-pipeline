# Current status

Local active version: `ready-local-20261210-v9`, promoted from working checkout `/Users/jestin/Desktop/OutPut/Music_Works/Music-Work/Music-Creation-Pipeline/.worktrees/ready-local` after workspace relocation to `/Users/jestin/Desktop/OutPut/Music_Works/Music-Work`. Prior `v5` (`measured-orchestration-20261203-v5`, digest `08d85f273c6fd8bebf737c95ea1d6f2f29f21c4b999ef72df5b7258ef47a7824`), `v6` (`ready-local-20261209-v6`), `v7` (`ready-local-20261209-v7`), and `v8` (`ready-local-20261210-v8`) remain retained in `Versions/` for rollback.

Current capabilities and fixes in `v9`:
- Sung-lyric intake, ACE-Step request building, and metadata generation support English (`en`), Hindi (`hi`), and Tamil (`ta`) via a single canonical language registry (`music_pipeline/contracts.py`), with non-English takes validated via Whisper ASR (`large-v3-turbo`) and Devanagari/Tamil combining marks preserved in Unicode listening adjudication.
- `deliver_song.py` (free-form `Description.md`, `{title}.wav`) validates the opened file descriptor and staged WAV checksum without path-vs-fd TOCTOU and is included in the versioned snapshot and `Quality.command` gate.
- `Test.command`, `Test-Fast.command`, and `Quality.command` run against the verified `ready-local-20261210-v9` snapshot; fresh gate receipts are recorded under `Tests/Remediation-v9-20261210/`. Historical `Runs/*/state.json` and `Tests/Qualification-90f4c3c778/*` remain frozen as pre-relocation archives.

All broader outcomes are NOT complete. Vocal fidelity/control (long-form English and non-English `hi`/`ta` singing quality), complete specialist-model chain, full-length/matched listening, expanded lawful reference/similarity study and attributable learning/automatic cleanup remain open. Unreleased regional repair code is archived under `research/`, outside operational module/test directories.

Free-only controls: repository private; GitHub Actions explicitly disabled. No Codespaces, packages, paid services or LFS uploads used. Historical `v5` GitHub Release attachments store selected historical final music examples and editable companions; they are not outputs of `v7`.
