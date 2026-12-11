"""Coordinator wiring: a real mix-improvement session recorded on a live run."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from music_pipeline import coordinator
from music_pipeline.contracts import create_run, transition, RunState
from music_pipeline.state import load_run, save_run


def _ffmpeg():
    try:
        from music_pipeline.runtime import get_runtime
        cfg = json.loads(Path(get_runtime().renderer_config).read_text())
        p = cfg['ffmpeg']['path']
        if Path(p).exists():
            return p
    except Exception:
        pass
    return shutil.which('ffmpeg')


@pytest.fixture
def ffmpeg():
    p = _ffmpeg()
    if not p:
        pytest.skip('ffmpeg unavailable')
    return p


@pytest.fixture(autouse=True)
def _owned_root(tmp_path, monkeypatch):
    monkeypatch.setattr(coordinator, '_output_root_override', tmp_path, raising=False)


def _brief():
    from test_cli import BRIEF
    return BRIEF


def _take_run(tmp_path, ffmpeg, *, one_sided=True):
    path = create_run(tmp_path, _brief())
    run = load_run(path)
    for state in (RunState.CAPABILITY_CHECK, RunState.RESEARCH, RunState.PLAN,
                  RunState.CANDIDATES, RunState.ARRANGE, RunState.RENDER, RunState.TECHNICAL_REVIEW):
        run = transition(run, RunState[run['state']], state, {})
    preview = path / 'preview'
    preview.mkdir()
    pan = 'stereo|c0=c0|c1=0*c0' if one_sided else 'stereo|c0=c0|c1=c0'
    subprocess.run([ffmpeg, '-hide_banner', '-nostdin', '-f', 'lavfi',
                    '-i', 'sine=frequency=440:sample_rate=48000:duration=1',
                    '-af', f'pan={pan}', '-c:a', 'pcm_s24le', str(preview / 'music.wav')],
                   check=True, capture_output=True)
    run['evidence']['preview'] = str(preview)
    save_run(run)
    return path


def test_improve_run_records_a_real_mix_session(tmp_path, ffmpeg):
    path = _take_run(tmp_path, ffmpeg)
    out = coordinator.improve_run(path, baseline={'stereo_width': 0.5}, budget=4,
                                  exploration_fraction=0.0, objective='stereo_balance_error',
                                  constraints=[])
    assert out['kind'] == 'mix_improvement'
    assert out['improved'] is True
    assert out['accepted_parameters']
    assert out['receipt']['model_retraining'] is False
    assert out['baseline_measures']['stereo_balance_error'] > 5.0
    # The decision is recorded on the run itself.
    recorded = load_run(path)['evidence']['mix_improvement']
    assert recorded['receipt']['digest'] == out['receipt']['digest']


def test_improve_run_needs_a_take(tmp_path):
    path = create_run(tmp_path, _brief())
    with pytest.raises(ValueError):
        coordinator.improve_run(path)


def test_cli_improve_run_returns_json(tmp_path, ffmpeg, capsys):
    from music_pipeline.cli import main
    path = _take_run(tmp_path, ffmpeg)
    code = main(['improve-run', '--run', str(path), '--budget', '4',
                 '--exploration-fraction', '0.0', '--objective', 'stereo_balance_error'])
    out = json.loads(capsys.readouterr().out)
    assert code == 0
    assert out['kind'] == 'mix_improvement'
    assert 'receipt' in out and len(out['receipt']['digest']) == 64
