# Portable operator configuration and test tiers

The pipeline core and fast tier use the Python standard library on POSIX. This is not a claim of portable native rendering, singing, or exclusive delivery publication. macOS is exercised; Linux is NOT EXERCISED. The original Docker daemon discovery failed; a later generic process inventory showed Docker processes, without daemon/image qualification. No Docker query/start/pull is part of this task. Windows is not claimed. Exclusive delivery publication remains macOS-only.

## Trusted process configuration

Absent MUSIC_PIPELINE_CONFIG, exact legacy defaults remain:

- output_root: /Users/jestin/Desktop/OutPut/Music_Works/Music-Work
- runtime_python: /opt/anaconda3/bin/python3
- studio_script: /Users/jestin/.hermes/profiles/tessa/skills/music-production/scripts/studio.py
- renderer_config: /Users/jestin/.music-skill/local-config.json

An explicit MUSIC_PIPELINE_CONFIG names an operator-owned local JSON file. It is never discovered from a project, brief, model response, stored run, or snapshot payload. All five keys are required, with no extras or duplicates:

    {"schema_version":1,"output_root":"/absolute/existing/owned/output","runtime_python":"/absolute/trusted/python","studio_script":"/absolute/trusted/studio.py","renderer_config":"/absolute/trusted/renderer.json"}

Strict UTF-8 JSON is bounded to 16384 bytes. Path strings must be absolute, at most 4096 UTF-8 bytes, without lexical parent traversal or control characters. Spaces and Unicode are supported. The configuration and its directory chain must not permit untrusted replacement: no symlinks, hardlinked config, group/world-write or untrusted owners; a bounded read compares file identities and reopens the named parent. The existing output directory must be owned by the operator, not shared-write, filesystem root or home. No output directory is implicitly created or migrated by selection. A system whose temporary directory has shared-write ancestors must use a private operator-owned scratch chain for explicit configuration fixtures.

Runtime executable/studio/renderer paths may be unavailable during pure imports. Executable symlink spelling is intentionally retained (platform interpreters often use legitimate executable symlinks); this exception does not apply to configuration/output aliases. Selection does not certify native availability. Native execution retains its existing config/source/SoundFont hashes and receipt checks.

Settings are frozen per process. A later environment value is not adopted; changed selected configuration bytes cause refusal, not reload. New coordinator runs record a version-1 trusted_runtime identity before dependent work. Resume compares it with the CURRENT trusted process selection before workflow mutation/reservation and at subsequent state checkpoints. Stored identity paths are comparison-only, never execution/root authority. Marked runs cannot change settings; historical unmarked runs refuse any explicit operator override rather than migrate or acquire new calls. Legacy no-override historical semantics and budgets remain unchanged. These checks do not promise protection against every same-user hostile concurrent directory operation.

The selected root feeds coordinator, delivery defaults, CLI defaults, and launcher/version-store ownership. Instrumental and sounds configuration share the selected renderer path. Portable native singing is unqualified and explicitly refused before asset/backend access, rather than adopting unrelated legacy vocal paths.

## Interpreter selection and snapshots

Start.command, Test.command and Test-Fast.command accept MUSIC_PIPELINE_PYTHON as one executable path, not a shell expression or argument fragment. It must name an executable regular file (an executable symlink is permitted). An explicit invalid/empty/missing selection fails; no fallback occurs. With no override Start retains the Homebrew interpreter when available, Test/Fast retain Anaconda when available, otherwise PATH python3 is selected as one quoted executable. No eval is used.

Start verifies the active local snapshot as before, removes PYTHONPATH, and execs the selected interpreter with -I/-B. MUSIC_PIPELINE_CONFIG survives isolation. With an explicit configuration, an older snapshot lacking the bootstrap is refused before main; a compatible snapshot must independently load and match the launcher's trusted identity before main. A snapshot is still trusted local code whose complete manifest must verify; this is not authority for a model to supply code/configuration. Print-only fixture snapshots test this without touching the operational Versions store.

## Distinct test tiers

Run the executable Test-Fast.command with the six barrier variables from the canonical Task5 brief explicitly set, optionally selecting a clean interpreter using MUSIC_PIPELINE_PYTHON. It always uses -I/-B. The runner itself installs barriers before collection, so it does not depend on PYTHONPATH surviving -I. It requires all native flags to equal zero, denies subprocess/network effects and writes outside scratch, and denies third-party/unselected module imports. Native lane/options and arbitrary positional test paths are rejected.

The closed unittest subset is test_contract_safety, test_study, test_novelty and test_task5_fast_contracts. It exercises bounded data decisions, MusicXML/DTD validation, exact/transposed/retimed finite comparisons, verified registered corpus provenance, real pure score-clock/event compilation, strict owned configuration/freeze, and pre-exec incompatible-snapshot refusal. It does NOT replace broader pytest, native sound banks, renderer integration, human listening or static checks. Fixtures are mechanical data, not fabricated bank/model output. No dependency manifest or install is needed.

A genuine clean proof uses a NEW venv --without-pip without system-site-packages, verifies pip/pytest/numpy/torch are absent and invokes the same Test-Fast.command through that interpreter. Task5 recovery retains its interpreter, raw argv/environment/results and source inventories under its task-owned evidence/scratch names; no cache/venv cleanup is implied.

The complete synthetic Test.command suite is a separate required gate, not hidden by the fast subset. On this relocated host, the local renderer (`studio.py`) and `~/.music-skill/local-config.json` (pointing to `/Users/jestin/Desktop/OutPut/Music_Works/Music-Work/.runtime/MS Basic.sf3`) are present; portable `MUSIC_PIPELINE_CONFIG` runs remain isolated from host defaults and do not claim portable native rendering or singing. Do not create dummy shared files, weaken hash checks, deselect assertions, or treat a fast pass as a full pass.
