# Released-source quality gate

Run `./Quality.command` from the working checkout, or the wrapper with the same name in the Music-Work root. `./Test.command` includes a test of this public gate, so ordinary full-suite regressions also run both installed static tools. No model, audio generation, service startup, network access or installation is performed by the gate.

## Actual scope

- Discover every `.py` file under `music_pipeline`, `scripts` and `tests`, including newly added files. The current verified inventory contains 118 released-source files.
- Explicitly exclude the two retained, unreleased experiments: `music_pipeline/engines/regional.py` and `tests/test_regional.py`. They are not silently certified or included in an immutable release by this command.
- Fail on an empty source inventory or a symlinked source/configuration. Report the exact included and excluded names and source/configuration SHA-256 identities.
- Run real Ruff F checks with isolated configuration and explicit file arguments. Run real mypy with the project-local `mypy.ini`, explicit namespace-package bases, test-helper import roots, untyped-body checking, incomplete-signature checks and unused-ignore checks.
- Check inventory, source hashes and configuration identity again after the tools. A detected change prevents a PASS even if both tools returned zero.
- Keep caches disabled and never use auto-install, auto-fix, global configuration edits or blanket missing-import/error suppression.

The currently exercised local versions are Ruff 0.15.1 and mypy 1.20.2, selected via `MUSIC_PIPELINE_PYTHON`, `/opt/anaconda3/bin/python3`, or `python3` on `PATH`. The configured source-language target is Python 3.12. Missing tools fail rather than being acquired automatically.

## Tests of the gate

Disposable source fixtures exercise both actual installed tools. Deliberate unused imports, invalid typed returns, incorrect list elements inside an otherwise unannotated function, incomplete annotated signatures and unresolved dependencies must fail. A fixture `.gitignore` cannot hide these explicitly selected files. Empty scope must fail closed.

A separate mutation regression schedules a controlled fixture edit between the two actual subprocess checks. It does not fabricate subprocess results. Both tools may pass different valid file contents, but the gate must still reject the changed source identity.

The source audit also reproduced a real MusicXML defect: a missing pitch octave raised an incidental TypeError. Its RED-to-GREEN regression now requires a domain ValueError. The missing-host endpoint test already passed and is a preserved-behavior guard, not a newly discovered runtime defect. Documented `state.create_run`, `state.TransitionError` and `state.transition` re-exports retain object identity.

## Limits and release boundary

This is comprehensive coverage of the declared released-source scope, not full strict typing. Heterogeneous, runtime-validated JSON boundaries explicitly retain `Any`, and wholly unannotated parameter types are not magically inferred. Ruff F coverage is not a claim that every optional style rule has been enabled.

Static success is not a rendering, actual-model, singing, listening or artistic-quality pass. Real integrations remain separately gated in the README. These changes belong to the working candidate until an exact immutable snapshot passes its release checks and is explicitly activated. The active v5 selection is not changed by running this command.

Primary configuration references: official mypy configuration documentation and official Ruff configuration documentation. Installed-tool execution and retained canary receipts, not documentation alone, establish the behavior on this machine.
