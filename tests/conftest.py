"""Task3 side-effect barriers: protocol fixtures are not native qualification."""
import os
from pathlib import Path

import sys

import pytest
from music_test_policy import audit_policy,select_lane

ROOT = Path(__file__).parent.absolute()
SCRATCH = Path('/Users/jestin/.hermes/profiles/tessa/cache/scratch')


def _owned_fixture(value, basetemp=None):
    path = Path(value).absolute()
    if (path.is_relative_to(ROOT) and path != ROOT) or path.is_relative_to(SCRATCH):
        return True
    return basetemp is not None and path.is_relative_to(Path(basetemp).absolute())


def pytest_addoption(parser):
    parser.addoption('--music-test-lane',choices=('synthetic','native'),default='synthetic',
                     help='Default protected synthetic lane; native additionally needs separate authorization/opt-in flags')


def pytest_configure(config):
    environment=dict(os.environ)
    try:lane=select_lane(config.getoption('music_test_lane'),environment)
    except ValueError as exc:raise pytest.UsageError(str(exc)) from exc
    if lane=='synthetic':
        # Capture the session's policy before collection; test env edits cannot disable it.
        def audit(event,arguments):
            audit_policy(event,arguments,lane='synthetic',environment=environment)
        sys.addaudithook(audit)


@pytest.fixture(autouse=True)
def task3_side_effect_barriers(monkeypatch,request,tmp_path_factory):
    if request.config.getoption('music_test_lane')!='synthetic':return
    basetemp = tmp_path_factory.getbasetemp()
    from music_pipeline import coordinator, delivery

    approve = coordinator.approve_run
    export = delivery.export_piece

    def guarded_approve(path, approval):
        if not _owned_fixture(path, basetemp):
            raise PermissionError('TASK3_GUARD: real take approval forbidden')
        return approve(path, approval)

    def guarded_export(source, destination, *args, **kwargs):
        if not _owned_fixture(source, basetemp) or not _owned_fixture(destination, basetemp):
            raise PermissionError('TASK3_GUARD: export requires owned synthetic fixture')
        return export(source, destination, *args, **kwargs)

    monkeypatch.setattr(coordinator, 'approve_run', guarded_approve)
    monkeypatch.setattr(delivery, 'export_piece', guarded_export)
    monkeypatch.setattr(coordinator, 'export_piece', guarded_export)
