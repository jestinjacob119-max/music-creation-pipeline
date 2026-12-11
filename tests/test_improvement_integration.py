"""End-to-end: real ffmpeg measurement drives the self-improvement engine.

Proves the wiring is driven by REAL takes (apply_mix -> real WAV -> measure_mix -> decide),
not by invented numbers.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from music_pipeline import analysis
from music_pipeline import improvement_session as IS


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


def _tone(ffmpeg, path, *, pan='stereo|c0=c0|c1=c0'):
    subprocess.run(
        [ffmpeg, '-hide_banner', '-nostdin', '-f', 'lavfi',
         '-i', 'sine=frequency=440:sample_rate=48000:duration=1',
         '-af', f'pan={pan}', '-c:a', 'pcm_s24le', str(path)],
        check=True, capture_output=True)
    return path


def test_mix_session_improves_real_audio(ffmpeg, tmp_path):
    src = _tone(ffmpeg, tmp_path / 's.wav', pan='stereo|c0=c0|c1=0*c0')  # one-sided
    baseline = {'target_lufs': -14.0, 'true_peak_db': -1.0, 'spectral_tilt': 0.0, 'stereo_width': 0.5}

    def measure(full):
        name = '-'.join(f'{full[k]:.4f}' for k in analysis.MIX_PARAM_KEYS)
        out = tmp_path / f'mix-{name}.wav'
        analysis.apply_mix(src, out, ffmpeg=ffmpeg, params=full)
        return analysis.measure_mix(out, ffmpeg=ffmpeg, target_lufs=-14.0, target_tilt=0.0)

    result = IS.run_mix_session(baseline, measure=measure, budget=2,
                                candidates=[{'stereo_width': 0.0}],
                                objective='stereo_balance_error', constraints=[])
    assert result['baseline_measures']['stereo_balance_error'] > 5.0
    assert result['improved'] is True
    assert result['accepted_parameters'] == {'stereo_width': 0.0}
    assert result['receipt']['model_retraining'] is False
    assert len(result['receipt']['digest']) == 64
