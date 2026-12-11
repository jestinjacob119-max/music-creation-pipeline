"""Tests for real ffmpeg-backed mix measurement and mix application (analysis.py).

These exercise REAL ffmpeg on synthetic tones generated locally, so they prove the
measurements come from decoded audio, not from invented numbers.
"""
import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest

from music_pipeline import analysis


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


def _tone(ffmpeg, path, *, freq=440, duration=1.0, pan='stereo|c0=c0|c1=c0'):
    subprocess.run(
        [ffmpeg, '-hide_banner', '-nostdin', '-f', 'lavfi',
         '-i', f'sine=frequency={freq}:sample_rate=48000:duration={duration}',
         '-af', f'pan={pan}', '-c:a', 'pcm_s24le', str(path)],
        check=True, capture_output=True)
    return path


def test_measure_mix_returns_all_mix_criteria(ffmpeg, tmp_path):
    wav = _tone(ffmpeg, tmp_path / 't.wav')
    out = analysis.measure_mix(wav, ffmpeg=ffmpeg, target_lufs=-14.0)
    assert set(out) == set(analysis.MIX_CRITERIA)
    for value in out.values():
        assert isinstance(value, float) and math.isfinite(value)


def test_measure_mix_loudness_error_tracks_target(ffmpeg, tmp_path):
    wav = _tone(ffmpeg, tmp_path / 't.wav')
    near = analysis.measure_mix(wav, ffmpeg=ffmpeg, target_lufs=-21.0)
    far = analysis.measure_mix(wav, ffmpeg=ffmpeg, target_lufs=0.0)
    assert near['integrated_lufs_error'] < far['integrated_lufs_error']


def test_measure_mix_stereo_balance_flagged(ffmpeg, tmp_path):
    balanced = _tone(ffmpeg, tmp_path / 'bal.wav')
    onesided = _tone(ffmpeg, tmp_path / 'one.wav', pan='stereo|c0=c0|c1=0*c0')
    err_bal = analysis.measure_mix(balanced, ffmpeg=ffmpeg, target_lufs=-14.0)['stereo_balance_error']
    err_one = analysis.measure_mix(onesided, ffmpeg=ffmpeg, target_lufs=-14.0)['stereo_balance_error']
    assert err_one > err_bal


def test_measure_mix_tilt_error_tracks_target(ffmpeg, tmp_path):
    wav = _tone(ffmpeg, tmp_path / 't.wav', freq=8000)
    # An 8 kHz tone is bright; its measured tilt should sit above a dark target
    # and below a very bright target.
    dark = analysis.measure_mix(wav, ffmpeg=ffmpeg, target_lufs=-14.0, target_tilt=-1.0)
    bright = analysis.measure_mix(wav, ffmpeg=ffmpeg, target_lufs=-14.0, target_tilt=1.0)
    assert bright['spectral_tilt_error'] < dark['spectral_tilt_error']


def test_measure_mix_missing_file_raises(ffmpeg, tmp_path):
    with pytest.raises((ValueError, OSError)):
        analysis.measure_mix(tmp_path / 'nope.wav', ffmpeg=ffmpeg, target_lufs=-14.0)


def test_measure_mix_requires_ffmpeg(tmp_path):
    with pytest.raises(ValueError):
        analysis.measure_mix(tmp_path / 'x.wav', ffmpeg='', target_lufs=-14.0)


def test_measure_mix_requires_numeric_target(ffmpeg, tmp_path):
    wav = _tone(ffmpeg, tmp_path / 't.wav')
    with pytest.raises(ValueError):
        analysis.measure_mix(wav, ffmpeg=ffmpeg, target_lufs=float('nan'))


# --------------------------------------------------------------------------- apply_mix
def test_apply_mix_hits_loudness_target(ffmpeg, tmp_path):
    src = _tone(ffmpeg, tmp_path / 's.wav')
    dst = tmp_path / 'm.wav'
    analysis.apply_mix(src, dst, ffmpeg=ffmpeg, params={'target_lufs': -14.0})
    assert dst.is_file()
    error = analysis.measure_mix(dst, ffmpeg=ffmpeg, target_lufs=-14.0)['integrated_lufs_error']
    assert error < 0.5


def test_apply_mix_width_zero_collapses_stereo(ffmpeg, tmp_path):
    src = _tone(ffmpeg, tmp_path / 's.wav', pan='stereo|c0=c0|c1=0*c0')
    dst = tmp_path / 'm.wav'
    analysis.apply_mix(src, dst, ffmpeg=ffmpeg, params={'stereo_width': 0.0})
    error = analysis.measure_mix(dst, ffmpeg=ffmpeg, target_lufs=-14.0)['stereo_balance_error']
    assert error < 1.0


def test_apply_mix_output_format_contract(ffmpeg, tmp_path):
    src = _tone(ffmpeg, tmp_path / 's.wav')
    dst = tmp_path / 'm.wav'
    analysis.apply_mix(src, dst, ffmpeg=ffmpeg, params={'target_lufs': -18.0, 'true_peak_db': -1.0})
    ffprobe = str(Path(ffmpeg).with_name('ffprobe'))
    details = json.loads(subprocess.run(
        [ffprobe, '-v', 'error', '-show_streams', '-of', 'json', str(dst)],
        check=True, capture_output=True, text=True).stdout)
    stream = next(s for s in details['streams'] if s['codec_type'] == 'audio')
    assert stream['sample_rate'] == '48000'
    assert stream['channels'] == 2
    assert stream['codec_name'] == 'pcm_s24le'


def test_apply_mix_rejects_unknown_parameter(ffmpeg, tmp_path):
    src = _tone(ffmpeg, tmp_path / 's.wav')
    with pytest.raises(ValueError):
        analysis.apply_mix(src, tmp_path / 'm.wav', ffmpeg=ffmpeg, params={'reverb_amount': 0.3})


def test_apply_mix_rejects_out_of_range(ffmpeg, tmp_path):
    src = _tone(ffmpeg, tmp_path / 's.wav')
    with pytest.raises(ValueError):
        analysis.apply_mix(src, tmp_path / 'm.wav', ffmpeg=ffmpeg, params={'target_lufs': 5.0})


def test_apply_mix_missing_source(ffmpeg, tmp_path):
    with pytest.raises(OSError):
        analysis.apply_mix(tmp_path / 'nope.wav', tmp_path / 'm.wav', ffmpeg=ffmpeg, params={'target_lufs': -14.0})
