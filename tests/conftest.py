"""Task3 side-effect barriers: protocol fixtures are not native qualification."""
import os
from pathlib import Path

import sys

import pytest

ROOT = Path(__file__).parent.absolute()
SCRATCH = Path('/Users/jestin/.hermes/profiles/tessa/cache/scratch')


def _owned_fixture(value):
    path = Path(value).absolute()
    return (path.is_relative_to(ROOT) and path != ROOT) or path.is_relative_to(SCRATCH)


def _audit(event, arguments):
    if event == 'subprocess.Popen':
        executable, command, _cwd, environment = arguments
        words = [os.fsdecode(v) for v in command] if isinstance(command, (list, tuple)) else [os.fsdecode(command)]
        names = {Path(v).name for v in words}
        if names.intersection({'lms', 'curl', 'wget', 'ace_step.py', 'generate_music.py', 'probe_singing.py'}):
            raise PermissionError('TASK3_GUARD: native/service/download forbidden')
        if 'studio.py' in names and any(v in {'render', 'round', 'audition', 'video', 'selfcheck'} for v in words):
            raise PermissionError('TASK3_GUARD: native render forbidden')
        if Path(os.fsdecode(executable)).name.startswith('python') and environment is not None:
            for key in ('TMPDIR', 'PYTHONPATH', 'MUSIC_REAL_AUDIO', 'MUSIC_REAL_MODEL', 'MUSIC_REAL_SINGING', 'PYTHONDONTWRITEBYTECODE'):
                if environment.get(key) != os.environ.get(key):
                    raise PermissionError('TASK3_GUARD: child lost explicit barrier environment: '+key)
    elif event == 'socket.connect':
        address = arguments[1]
        if isinstance(address, tuple) and (address[0] not in {'localhost', '127.0.0.1', '::1'} or address[1] == 1234):
            raise PermissionError('TASK3_GUARD: nonfixture network forbidden')


sys.addaudithook(_audit)


@pytest.fixture(autouse=True)
def task3_side_effect_barriers(monkeypatch):
    from music_pipeline import coordinator, delivery

    approve = coordinator.approve_run
    export = delivery.export_piece

    def guarded_approve(path, approval):
        if not _owned_fixture(path):
            raise PermissionError('TASK3_GUARD: real take approval forbidden')
        return approve(path, approval)

    def guarded_export(source, destination, *args, **kwargs):
        if not _owned_fixture(source) or not _owned_fixture(destination):
            raise PermissionError('TASK3_GUARD: export requires owned synthetic fixture')
        return export(source, destination, *args, **kwargs)

    monkeypatch.setattr(coordinator, 'approve_run', guarded_approve)
    monkeypatch.setattr(delivery, 'export_piece', guarded_export)
    monkeypatch.setattr(coordinator, 'export_piece', guarded_export)
