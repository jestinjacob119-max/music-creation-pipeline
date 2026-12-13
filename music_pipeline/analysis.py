"""Real, bounded audio measurements for improvement sessions (ffmpeg-backed).

The self-improvement engine never invents measurements. These functions decode the
actual rendered audio with the trusted ffmpeg binary and report objective numbers for
the declared ``mix`` criteria, so an improvement session is driven by real takes.

Definitions (documented so they are auditable, not tuned):
- ``integrated_lufs_error``: |EBU R128 integrated loudness - target_lufs| (LU).
- ``true_peak_db``: EBU R128 true peak (dBTP). Lower is better (a ceiling is sought).
- ``spectral_tilt_error``: |measured tilt - target tilt| where measured tilt is
  (high-band RMS dB) - (low-band RMS dB) across ``CROSSOVER_HZ`` and a target tilt in
  ``[-1, 1]`` maps linearly onto +/- ``TILT_DB_SCALE`` dB.
- ``stereo_balance_error``: |left RMS dB - right RMS dB|.
"""
from __future__ import annotations

import math
import re
import subprocess
from pathlib import Path

MIX_CRITERIA = ('integrated_lufs_error', 'true_peak_db', 'spectral_tilt_error', 'stereo_balance_error')

# A brightness proxy: tilt is (high-band RMS dB) - (low-band RMS dB) across the crossover;
# a target tilt in [-1, 1] maps linearly onto +/- TILT_DB_SCALE dB.
TILT_DB_SCALE = 18.0
CROSSOVER_HZ = 1200
_RMS_FLOOR_DB = -120.0

# Realizable mix parameters (the subset ffmpeg can actually apply) and their bounds,
# mirroring the self-improvement registry's 'mix' stage ranges.
MIX_PARAM_BOUNDS = {
    'target_lufs': (-24.0, -6.0),
    'true_peak_db': (-3.0, 0.0),
    'spectral_tilt': (-1.0, 1.0),
    'stereo_width': (0.0, 1.0),
}
MIX_PARAM_KEYS = tuple(MIX_PARAM_BOUNDS)

# Tilt in [-1, 1] maps to +/- this shelf gain; width in [0, 1] maps onto the stereotools
# side level between (near) mono and a fixed widening.
_TILT_GAIN_DB = 6.0
_WIDE_SIDE_LEVEL = 2.0
_MIN_SIDE_LEVEL = 0.015625
_CANONICAL_TAIL = ('-ar', '48000', '-ac', '2', '-c:a', 'pcm_s24le')


def _ffmpeg_path(ffmpeg):
    if not isinstance(ffmpeg, str) or not ffmpeg.strip():
        raise ValueError('A nonempty ffmpeg executable path is required')
    return ffmpeg


def _number(value, label):
    if type(value) not in (int, float) or isinstance(value, bool):
        raise ValueError(f'{label} must be a finite number')
    num = float(value)
    if not math.isfinite(num):
        raise ValueError(f'{label} must be a finite number')
    return num


def _db(value):
    """Parse an astats/ebur128 dB token, clamping digital silence to the floor."""
    token = str(value).strip().lower()
    if token.endswith('inf'):
        return _RMS_FLOOR_DB if token.startswith('-') else 0.0
    if token in ('nan', ''):
        return _RMS_FLOOR_DB
    try:
        return max(_RMS_FLOOR_DB, float(token))
    except ValueError as exc:
        raise ValueError('Malformed dB value from ffmpeg') from exc


def _run(command, timeout=300):
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError as exc:
        raise ValueError('ffmpeg executable not found') from exc
    except subprocess.TimeoutExpired as exc:
        raise ValueError('ffmpeg measurement timed out') from exc


_EBUR_I = re.compile(r'^\s*I:\s*(-?(?:\d+(?:\.\d+)?|inf))\s*LUFS', re.MULTILINE)
_EBUR_PEAK = re.compile(r'^\s*Peak:\s*(-?(?:\d+(?:\.\d+)?|inf))\s*dBFS', re.MULTILINE)


def _measure_loudness(ffmpeg, path):
    result = _run([ffmpeg, '-hide_banner', '-nostdin', '-i', str(path),
                   '-filter_complex', 'ebur128=peak=true', '-f', 'null', '-'])
    text = result.stderr or ''
    if result.returncode != 0 or 'Summary:' not in text:
        raise ValueError('ffmpeg ebur128 failed to decode the audio')
    summary = text.split('Summary:', 1)[1]
    integrated = _EBUR_I.search(summary)
    peak = _EBUR_PEAK.search(summary)
    if not integrated or not peak:
        raise ValueError('ffmpeg ebur128 produced no loudness/peak summary')
    return _db(integrated.group(1)), _db(peak.group(1))


def _astats(ffmpeg, path, *, band_filter=None):
    """Return (per-channel RMS dB map, overall RMS dB) from the real decoded audio."""
    filters = 'astats=metadata=1:reset=0'
    if band_filter:
        filters = f'{band_filter},{filters}'
    result = _run([ffmpeg, '-hide_banner', '-nostdin', '-i', str(path), '-af', filters, '-f', 'null', '-'])
    if result.returncode != 0:
        raise ValueError('ffmpeg astats failed to decode the audio')
    channels: dict[int, float] = {}
    overall: float | None = None
    channel: int | None = None
    in_overall = False
    for raw in (result.stderr or '').splitlines():
        line = raw.split('] ', 1)[1] if raw.startswith('[') and '] ' in raw else raw
        if line.startswith('Channel:'):
            channel = int(line.split(':', 1)[1].strip())
            in_overall = False
        elif line.strip() == 'Overall':
            channel = None
            in_overall = True
        elif line.startswith('RMS level dB:'):
            value = _db(line.split(':', 1)[1])
            if in_overall:
                overall = value
            elif channel is not None:
                channels[channel] = value
    return channels, overall


def measure_mix(wav, *, ffmpeg, target_lufs, target_tilt=0.0):
    """Measure one rendered WAV against mix targets; return the four mix criteria."""
    ffmpeg = _ffmpeg_path(ffmpeg)
    target_lufs = _number(target_lufs, 'target_lufs')
    target_tilt = _number(target_tilt, 'target_tilt')
    path = Path(wav)
    if not path.is_file():
        raise OSError(f'Audio file not found: {path}')
    integrated_lufs, true_peak = _measure_loudness(ffmpeg, path)
    channels, _ = _astats(ffmpeg, path)
    left = channels.get(1, _RMS_FLOOR_DB)
    right = channels.get(2, left)
    _, low_band = _astats(ffmpeg, path, band_filter=f'lowpass=f={CROSSOVER_HZ}')
    _, high_band = _astats(ffmpeg, path, band_filter=f'highpass=f={CROSSOVER_HZ}')
    tilt_db = (high_band if high_band is not None else _RMS_FLOOR_DB) - (low_band if low_band is not None else _RMS_FLOOR_DB)
    tilt_target_db = max(-1.0, min(1.0, target_tilt)) * TILT_DB_SCALE
    return {
        'integrated_lufs_error': abs(integrated_lufs - target_lufs),
        'true_peak_db': true_peak,
        'spectral_tilt_error': abs(tilt_db - tilt_target_db),
        'stereo_balance_error': abs(left - right),
    }


def _normalise_mix_params(params):
    if not isinstance(params, dict):
        raise ValueError('mix params must be a dict')
    values = {}
    for name, value in params.items():
        if name not in MIX_PARAM_BOUNDS:
            raise ValueError(f'Unknown realizable mix parameter {name!r}')
        num = _number(value, f'mix parameter {name!r}')
        low, high = MIX_PARAM_BOUNDS[name]
        if not low <= num <= high:
            raise ValueError(f'mix parameter {name!r} must be in [{low}, {high}]')
        values[name] = num
    return values


def apply_mix(src, dst, *, ffmpeg, params):
    """Realise mix parameters onto a rendered WAV with the trusted ffmpeg binary.

    In order: stereo width -> tonal tilt -> a static gain that lands integrated loudness
    on ``target_lufs`` -> a true-peak ceiling. Output is canonical 48 kHz stereo pcm_s24le.
    Always returns the destination path; the source is never modified.
    """
    ffmpeg = _ffmpeg_path(ffmpeg)
    values = _normalise_mix_params(params)
    src = Path(src)
    dst = Path(dst)
    if not src.is_file():
        raise OSError(f'Audio file not found: {src}')
    shaped = dst.with_name(dst.name + '.shaped.wav')
    chain = []
    if 'stereo_width' in values:
        level = _MIN_SIDE_LEVEL + values['stereo_width'] * (_WIDE_SIDE_LEVEL - _MIN_SIDE_LEVEL)
        chain.append(f'stereotools=slev={level:.6f}')
    if values.get('spectral_tilt'):
        gain = values['spectral_tilt'] * _TILT_GAIN_DB
        chain.append(f'bass=g={-gain:.4f}')
        chain.append(f'treble=g={gain:.4f}')
    try:
        shaped_run = _run([ffmpeg, '-hide_banner', '-nostdin', '-y', '-i', str(src),
                           '-af', ','.join(chain) if chain else 'anull', *_CANONICAL_TAIL, str(shaped)])
        if shaped_run.returncode != 0:
            raise ValueError('ffmpeg could not shape the mix')
        gain_db = 0.0
        if 'target_lufs' in values:
            measured, _ = _measure_loudness(ffmpeg, shaped)
            gain_db = values['target_lufs'] - measured
        ceiling = 10 ** (values.get('true_peak_db', -1.0) / 20.0)
        ceiling = max(0.0625, min(1.0, ceiling))
        finalise = _run([ffmpeg, '-hide_banner', '-nostdin', '-y', '-i', str(shaped),
                         '-af', f'volume={gain_db:.4f}dB,alimiter=limit={ceiling:.6f}:level=disabled',
                         *_CANONICAL_TAIL, str(dst)])
        if finalise.returncode != 0:
            raise ValueError('ffmpeg could not finalise the mix')
    finally:
        try:
            shaped.unlink()
        except OSError:
            pass
    return dst
