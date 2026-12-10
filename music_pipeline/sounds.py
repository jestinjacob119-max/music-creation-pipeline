"""Pinned sampler metadata and measured-probe membership, never artistic approval."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

CATALOGUE = Path(__file__).resolve().parents[1] / 'knowledge/sounds/ms-basic.json'
from .runtime import get_runtime


def __getattr__(name: str) -> Path:
    if name == 'CONFIG':
        return get_runtime().renderer_config
    raise AttributeError(f'module {__name__!r} has no attribute {name!r}')


def _default_config() -> Path:
    override = globals().get('CONFIG')
    return override if isinstance(override, Path) else get_runtime().renderer_config


def _pair(value):
    return (isinstance(value, list) and len(value) == 2
            and all(type(v) is int for v in value) and 0 <= value[0] <= value[1] <= 127)


def validate_catalogue(value, *, config_sha256, soundfont_sha256):
    """Validate provenance and totals without treating zone presence as musical range."""
    if not isinstance(value, dict) or value.get('schema_version') != 1:
        raise ValueError('Unsupported sound catalogue schema')
    if not isinstance(value.get('config'), dict) or value['config'].get('sha256') != config_sha256:
        raise ValueError('Sound catalogue configuration identity changed')
    if not isinstance(value.get('soundfont'), dict) or value['soundfont'].get('sha256') != soundfont_sha256:
        raise ValueError('Sound catalogue SoundFont identity changed')
    rows = value.get('presets')
    if not isinstance(rows, list) or not 1 <= len(rows) <= 4096:
        raise ValueError('Invalid sound catalogue preset list')
    identities = set()
    measured = 0
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get('patch'), dict):
            raise ValueError('Invalid preset metadata')
        patch = row['patch']
        bank, program = patch.get('bank'), patch.get('program')
        if row.get('bank') != 'default' or type(bank) is not int or not 0 <= bank <= 16383 or type(program) is not int or not 0 <= program <= 127:
            raise ValueError('Invalid installed preset identity')
        identity = bank, program
        if identity in identities:
            raise ValueError('Sound catalogue has duplicate preset identities')
        identities.add(identity)
        if row.get('qualified_for_musical_use') is not False:
            raise ValueError('No blanket musical qualification may be inferred from probes')
        status = row.get('evidence_status')
        if status not in {'representative_raw_render_measured', 'enumerated_not_audio_probed'}:
            raise ValueError('Unknown sound evidence status')
        if status == 'representative_raw_render_measured':
            probe = row.get('probe')
            if not isinstance(probe, dict) or probe.get('zone_signal_agreement') is not True or type(probe.get('case_count')) is not int or probe['case_count'] < 1:
                raise ValueError('Measured preset lacks probe evidence')
            measured += 1
        zones = row.get('sample_zones')
        if not isinstance(zones, list) or not 1 <= len(zones) <= 10000:
            raise ValueError('Invalid sample-zone metadata')
        keys: set[int] = set()
        velocities: set[tuple[int, int]] = set()
        for zone in zones:
            if not isinstance(zone, dict) or not _pair(zone.get('keys')) or not _pair(zone.get('velocities')):
                raise ValueError('Invalid paired key/velocity range')
            keys.update(range(zone['keys'][0], zone['keys'][1] + 1))
            velocities.add(tuple(zone['velocities']))
        key_ranges = row.get('key_ranges')
        if not isinstance(key_ranges, list) or not key_ranges or not all(_pair(p) for p in key_ranges):
            raise ValueError('Invalid key coverage')
        listed_keys = {k for a, b in key_ranges for k in range(a, b + 1)}
        if keys != listed_keys or row.get('keys_midi') != [min(keys), max(keys)] or row.get('velocities') != [list(v) for v in sorted(velocities)]:
            raise ValueError('Sampler coverage differs from paired zones')
    counts = value.get('counts')
    if (not isinstance(counts, dict) or counts.get('enumerated_presets') != len(rows)
            or counts.get('raw_render_probed_presets') != measured
            or counts.get('enumerated_not_audio_probed') != len(rows) - measured
            or counts.get('qualified_articulations') != 0 or counts.get('listening_approvals') != 0):
        raise ValueError('Sound catalogue counts or approval claims are invalid')
    return copy.deepcopy(value)


def load_catalogue(*, config_path=None):
    """Bind the pinned catalogue to actual local configuration and SoundFont bytes."""
    get_runtime().assert_unchanged()
    if config_path is None:
        config_path = _default_config()
    from .versions import _read
    raw = _read(CATALOGUE)
    if len(raw) > 2_000_000:
        raise ValueError('Sound catalogue exceeds its bounded file size')
    config_raw = _read(Path(config_path).absolute())
    config = json.loads(config_raw)
    if not isinstance(config, dict) or not isinstance(config.get('soundfont'), dict):
        raise ValueError('Expected trusted configured SoundFont')
    font = config['soundfont']
    path = Path(font['path'])
    if not path.is_absolute():
        path = Path(config_path).absolute().parent / path
    actual_font_hash = hashlib.sha256(_read(path)).hexdigest()
    if actual_font_hash != font.get('sha256'):
        raise ValueError('Configured SoundFont integrity check failed')
    return validate_catalogue(json.loads(raw), config_sha256=hashlib.sha256(config_raw).hexdigest(),
                              soundfont_sha256=actual_font_hash)


def note_supported(catalogue, bank, program, pitch, velocity):
    """Report a sample zone for this exact note, not an acoustic/musical qualification."""
    if (any(type(v) is not int for v in (bank, program, pitch, velocity))
            or not 0 <= pitch <= 127 or not 1 <= velocity <= 127):
        return False
    for row in catalogue['presets']:
        if row['bank'] == 'default' and row['patch'] == {'bank': bank, 'program': program}:
            return any(z['keys'][0] <= pitch <= z['keys'][1]
                       and z['velocities'][0] <= velocity <= z['velocities'][1]
                       for z in row['sample_zones'])
    return False
