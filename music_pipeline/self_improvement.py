"""Bounded, evidence-backed self-improvement engine (pure; no HTTP, no filesystem, no adapters).

Improves song quality along declared, measurable axes by running bounded improvement
SESSIONS: candidate values are proposed for registered parameters, each candidate is
scored against a FIXED baseline by criteria whose measured numbers the caller supplies
(measured by the render/analyze/review tools, never invented here), and ONLY a strict
improvement is kept -- the better take is preserved, a worse or equal candidate is rejected.

It also supports BOUNDED trend-following: attributed, dated trends (with recency decay)
nudge the accepted parameters toward current practice. Influence is capped and an
originality (exploration) floor is mandatory whenever trends are applied, so following a
trend cannot homogenise or crowd out original ideas. Every decision carries provenance and
a bounded budget. No foundation-model retraining.
"""
from __future__ import annotations

from collections.abc import Collection
import copy
from datetime import datetime, timezone
import hashlib
import math
import os
import re
import unicodedata
import uuid

STAGES = ('composition', 'rhythm', 'arrangement', 'vocal', 'mix', 'meta')

# Bounds that keep trend-following honest: it may bias, never dominate.
MAX_TREND_INFLUENCE = 0.35
MIN_EXPLORATION_FOR_TRENDS = 0.10
TREND_HALF_LIFE_DAYS = 180.0
TREND_SOURCES = ('human', 'technical', 'public-domain', 'creative-commons', 'market-report')


# ---------------------------------------------------------------------------
# Parameter registry: every tunable that can affect output-song quality.
# kind: 'continuous' (min..max), 'int' (min..max), 'enum' (choices), 'multi' (subset)
# ---------------------------------------------------------------------------
def _cont(name, lo, hi, default, unit, description):
    return {'name': name, 'kind': 'continuous', 'min': lo, 'max': hi,
            'default': default, 'unit': unit, 'description': description}

def _int(name, lo, hi, default, description):
    return {'name': name, 'kind': 'int', 'min': lo, 'max': hi,
            'default': default, 'unit': 'count', 'description': description}

def _enum(name, choices, default, description):
    return {'name': name, 'kind': 'enum', 'choices': list(choices),
            'default': default, 'unit': 'choice', 'description': description}

def _multi(name, choices, default, description):
    return {'name': name, 'kind': 'multi', 'choices': list(choices),
            'default': list(default), 'unit': 'set', 'description': description}

PARAMETER_REGISTRY = {
    'composition': [
        _enum('motif_contour', ('arch', 'ascending', 'descending', 'wave'), 'arch',
              'Shape of the melodic motif across the phrase.'),
        _int('phrase_length_bars', 2, 8, 4, 'Bars per melodic phrase before a breath.'),
        _enum('harmonic_rhythm', ('slow', 'medium', 'fast'), 'medium',
              'How fast chords change under the melody.'),
        _cont('cadence_strength', 0.0, 1.0, 0.6, 'acuity',
              'How strongly each phrase resolves (0 = open, 1 = closed).'),
        _multi('development_ops', ('fragment', 'augment', 'octave_return', 'sequence', 'inversion'),
               ('fragment', 'augment', 'octave_return'),
               'Transformations allowed when restating the motif.'),
        _enum('key_change', ('none', 'relative', 'parallel', 'dominant'), 'none',
              'Optional modulation between sections.'),
        _int('tension_points', 0, 6, 2, 'Number of deliberate harmonic/melodic tension peaks.'),
        _cont('novelty_floor', 0.0, 1.0, 0.35, 'distance',
              'Minimum dissimilarity to the reference corpus the motif must keep.'),
    ],
    'rhythm': [
        _cont('swing', 0.0, 1.0, 0.0, 'ratio', 'Eighth-note swing amount.'),
        _cont('syncopation', 0.0, 1.0, 0.3, 'ratio', 'Degree of off-beat emphasis.'),
        _cont('groove_variance', 0.0, 1.0, 0.2, 'ratio', 'Humanising deviation in timing/velocity.'),
        _cont('density', 0.0, 1.0, 0.5, 'ratio', 'Note density within the rhythmic grid.'),
    ],
    'arrangement': [
        _int('part_count', 1, 64, 6, 'Number of sounding parts.'),
        _enum('section_texture', ('thin', 'balanced', 'full'), 'balanced',
              'How many parts sound at once per section.'),
        _enum('register_spread', ('narrow', 'medium', 'wide'), 'medium',
              'Vertical distance between the lowest and highest parts.'),
        _cont('voice_leading_penalty', 0.0, 1.0, 0.5, 'weight',
              'How hard the voicing step avoids parallel/close intervals.'),
        {'name': 'doubling', 'kind': 'bool', 'default': False, 'unit': 'flag',
         'description': 'Whether a lead is doubled an octave for weight.'},
    ],
    'vocal': [
        _cont('pronunciation_accuracy', 0.0, 1.0, 0.8, 'ratio', 'Consonant/vowel correctness of sung words.'),
        _cont('note_timing_tightness', 0.0, 1.0, 0.7, 'ratio', 'Alignment of syllables to the beat.'),
        _cont('vibrato_depth', 0.0, 1.0, 0.3, 'ratio', 'Amplitude of pitch vibrato on held notes.'),
        _cont('breathiness', 0.0, 1.0, 0.2, 'ratio', 'Air in the tone.'),
        _cont('fade_in_seconds', 0.0, 3.0, 0.0, 'seconds', 'Gradual onset at the start of the vocal.'),
        _cont('fade_out_seconds', 0.0, 6.0, 1.5, 'seconds', 'Gradual tail at the end of the vocal.'),
        _cont('pitch_stability', 0.0, 1.0, 0.8, 'ratio', 'Freedom from unintended pitch breaks.'),
        _cont('lyric_word_coverage', 0.0, 1.0, 1.0, 'ratio', 'Share of written lyric words actually sung.'),
    ],
    'mix': [
        _cont('target_lufs', -24.0, -6.0, -14.0, 'LUFS', 'Integrated loudness target.'),
        _cont('true_peak_db', -3.0, 0.0, -1.0, 'dBTP', 'True-peak ceiling.'),
        _cont('spectral_tilt', -1.0, 1.0, 0.0, 'tilt', 'Brightness balance (negative = darker).'),
        _cont('stereo_width', 0.0, 1.0, 0.5, 'ratio', 'Stereo spread of the mix.'),
        _cont('reverb_amount', 0.0, 1.0, 0.3, 'ratio', 'Shared-space send depth.'),
        _cont('sidechain_depth', 0.0, 1.0, 0.2, 'ratio', 'Ducking of pads/bass against the kick.'),
    ],
    'meta': [
        _cont('exploration_fraction', 0.0, 0.5, 0.15, 'ratio',
              'Share of the budget reserved for non-greedy candidates.'),
        _int('max_sessions', 1, 10, 3, 'Maximum improvement sessions per piece.'),
    ],
}

# Criteria the caller may declare; direction 'min' means lower is better.
CRITERIA = {
    'composition': {
        'max_leap_semitones': ('min', 'Largest melodic leap.'),
        'repeated_note_ratio': ('min', 'Share of repeated adjacent pitches.'),
        'tonal_coherence': ('max', 'Fit of the melody to the written harmony.'),
        'novelty_distance': ('max', 'Dissimilarity to the reference corpus.'),
    },
    'rhythm': {
        'groove_variance': ('max', 'Humanising timing/velocity deviation.'),
        'syncopation_balance': ('max', 'Evenness of off-beat emphasis.'),
        'onset_regularity': ('min', 'Irregularity of note onsets.'),
    },
    'arrangement': {
        'parallel_fifths_count': ('min', 'Parallel perfect fifths between parts.'),
        'parallel_octaves_count': ('min', 'Parallel octaves between parts.'),
        'close_interval_count': ('min', 'Intervals under their low-interval limits.'),
        'register_balance': ('max', 'Evenness of the register distribution.'),
    },
    'vocal': {
        'pronunciation_accuracy': ('max', 'Correctness of sung pronunciation.'),
        'word_coverage': ('max', 'Share of lyric words sung.'),
        'pitch_stability': ('max', 'Freedom from pitch breaks.'),
        'timing_error_ms': ('min', 'Mean syllable-to-beat timing error.'),
    },
    'mix': {
        'integrated_lufs_error': ('min', 'Distance from the loudness target.'),
        'true_peak_db': ('min', 'Highest inter-sample peak.'),
        'spectral_tilt_error': ('min', 'Distance from the tonal balance target.'),
        'stereo_balance_error': ('min', 'Channel-balance deviation.'),
    },
}

_EPS = 1e-9
_MAX_BUDGET = 20
_DEFAULT_TOLERANCE = 0.0
MAX_RECORD_BYTES = 32768
MAX_EVENTS = 1000
_TREND_INPUT_FIELDS = ('source', 'genre_or_tradition', 'axis', 'direction', 'observed_date')
_TREND_EVENT_FIELDS = frozenset(
    (*_TREND_INPUT_FIELDS, 'magnitude', 'weight', 'note', 'id', 'created_at',
     'kind', 'auto_applied', 'model_retraining', 'trusted_instructions', 'record_path')
)
_REFERENCE_INPUT_FIELDS = ('source', 'title', 'license', 'genre_or_tradition', 'sha256')
_REFERENCE_EVENT_FIELDS = frozenset(
    (*_REFERENCE_INPUT_FIELDS, 'note', 'id', 'created_at', 'kind',
     'trend_following', 'model_retraining', 'trusted_instructions', 'record_path')
)
_RECEIPT_DIGEST_FIELDS = (
    'schema_version', 'kind', 'stage', 'budget', 'candidates_evaluated',
    'exploration_fraction', 'objective', 'constraints', 'accepted',
    'baseline_parameters', 'baseline_measures', 'accepted_parameters',
    'biased_parameters', 'mapping', 'trend_following', 'trend_ids',
    'trend_prior', 'trend_influence', 'model_retraining', 'provenance',
)


def _spec(stage, name):
    if not isinstance(stage, str) or stage not in PARAMETER_REGISTRY:
        raise ValueError(f'Unknown stage {stage!r}')
    if not isinstance(name, str):
        raise ValueError(f'Unknown parameter {name!r} for stage {stage!r}')
    for spec in PARAMETER_REGISTRY[stage]:
        if spec['name'] == name:
            return spec
    raise ValueError(f'Unknown parameter {name!r} for stage {stage!r}')


def _any_stage_of(name):
    if not isinstance(name, str):
        return None
    for stage, specs in PARAMETER_REGISTRY.items():
        for spec in specs:
            if spec['name'] == name:
                return stage
    return None


def _number(value, where):
    if type(value) not in (int, float) or isinstance(value, bool):
        raise ValueError(f'{where} must be a finite number')
    try:
        num = float(value)
    except OverflowError as exc:
        raise ValueError(f'{where} must be a finite number') from exc
    if not math.isfinite(num):
        raise ValueError(f'{where} must be a finite number')
    return num


def _bounded_text(value, label, *, limit=2000, allow_empty=False, allow_newlines=False):
    if type(value) is not str:
        raise ValueError(f'{label} must be a string')
    if not allow_empty and (not value.strip() or not value):
        raise ValueError(f'Bounded nonempty {label} is required')
    if limit is not None and len(value) > limit:
        raise ValueError(f'Bounded {label} exceeds length limit {limit}')
    for ch in value:
        cat = unicodedata.category(ch)
        if cat == 'Cs' or (cat == 'Cc' and not (allow_newlines and ch in '\n\r\t')):
            raise ValueError(f'{label} contains forbidden control characters')
    return value


def _validate_iso_timestamp(value, label, *, require_tz=False):
    raw = _bounded_text(value, label, limit=64)
    try:
        parsed = datetime.fromisoformat(raw if require_tz else raw.replace('Z', '+00:00'))
    except ValueError as exc:
        raise ValueError(f'Invalid {label}') from exc
    if require_tz and (parsed.tzinfo is None or parsed.utcoffset() is None):
        raise ValueError(f'Timezone-aware {label} required')
    return parsed


def validate_parameter(stage, name, value):
    """Return the validated value for one registered parameter (or raise)."""
    spec = _spec(stage, name)
    kind = spec['kind']
    if kind == 'continuous':
        num = _number(value, f'Parameter {name!r}')
        if not spec['min'] <= num <= spec['max']:
            raise ValueError(f'Parameter {name!r} must be a number in [{spec["min"]}, {spec["max"]}]')
        return num
    if kind == 'int':
        if type(value) is not int or not spec['min'] <= value <= spec['max']:
            raise ValueError(f'Parameter {name!r} must be an integer in [{spec["min"]}, {spec["max"]}]')
        return value
    if kind == 'enum':
        if not isinstance(value, str) or value not in spec['choices']:
            raise ValueError(f'Parameter {name!r} must be one of {spec["choices"]}')
        return value
    if kind == 'bool':
        if type(value) is not bool:
            raise ValueError(f'Parameter {name!r} must be a boolean')
        return value
    if kind == 'multi':
        if (not isinstance(value, (list, tuple))
                or any(not isinstance(v, str) or v not in spec['choices'] for v in value)
                or len(set(value)) != len(value)):
            raise ValueError(f'Parameter {name!r} must be a subset of {spec["choices"]}')
        return list(value)
    raise ValueError(f'Unknown parameter kind {kind!r}')


def _criterion(stage, name, inline=None):
    if not isinstance(stage, str) or stage not in STAGES:
        raise ValueError(f'Unknown stage {stage!r}')
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f'Unknown criterion {name!r} for stage {stage!r}')
    catalog = CRITERIA.get(stage, {})
    if name in catalog:
        direction, description = catalog[name]
    elif isinstance(inline, dict) and inline.get('direction') in ('min', 'max'):
        raw_desc = inline.get('description')
        description = '' if raw_desc is None else raw_desc
        if not isinstance(description, str):
            raise ValueError('Inline criterion description must be a string')
        direction = inline['direction']
    else:
        raise ValueError(f'Unknown criterion {name!r} for stage {stage!r}')
    return {'name': name, 'direction': direction, 'description': description}


def build_plan(stage, *, parameters, criteria, baseline, baseline_measures,
               candidates, budget, objective=None, constraints=None,
               exploration_fraction=0.0, tolerance=0.0, epsilon=None,
               mapping=None, trend_prior=None, trend_influence=0.0,
               trend_ids=()):
    """Assemble a candidate improvement-session plan (data only; validated by decide())."""
    return {
        'stage': stage,
        'parameters': list(parameters),
        'criteria': list(criteria),
        'objective': objective,
        'constraints': None if constraints is None else list(constraints),
        'baseline': dict(baseline),
        'baseline_measures': dict(baseline_measures),
        'candidates': list(candidates),
        'budget': budget,
        'exploration_fraction': exploration_fraction,
        'tolerance': tolerance,
        'epsilon': _EPS if epsilon is None else epsilon,
        'mapping': {} if mapping is None else dict(mapping),
        'trend_prior': {} if trend_prior is None else dict(trend_prior),
        'trend_influence': trend_influence,
        'trend_ids': list(trend_ids),
    }


# --------------------------------------------------------------------------- records & trends
def _validate_record_common(row, *, prefix, label):
    from .coordinator import _owned
    from .owned_records import encode_record
    identifier = row.get('id')
    if (type(identifier) is not str
            or not re.fullmatch(r'[0-9a-f]{32}', identifier)
            or uuid.UUID(hex=identifier).version != 4):
        raise ValueError(f'Malformed {label.lower()} UUID')
    if row.get('model_retraining') is not False or row.get('trusted_instructions') is not False:
        raise ValueError(f'{label} record must keep model_retraining=False and trusted_instructions=False')
    _validate_iso_timestamp(row.get('created_at'), f'{label.lower()} created_at', require_tz=True)
    record_path = _bounded_text(row.get('record_path'), f'{label.lower()} record_path', limit=4096)
    owned_path = _owned(record_path)
    if str(owned_path) != record_path or owned_path.name != f'{prefix}{identifier}.json':
        raise ValueError(f'Inconsistent canonical {label.lower()} record_path')
    encode_record(row, limit=MAX_RECORD_BYTES)


def _validate_trend_input(trend):
    if type(trend) is not dict:
        raise ValueError('A trend object is required')
    if type(trend.get('source')) is not str or trend['source'] not in TREND_SOURCES:
        raise ValueError(f'source must be one of {TREND_SOURCES}')
    genre = _bounded_text(trend.get('genre_or_tradition'), 'genre_or_tradition', limit=200)
    axis = trend.get('axis')
    if type(axis) is not str or _any_stage_of(axis) is None:
        raise ValueError('axis must name a registered quality parameter')
    direction = trend.get('direction')
    if type(direction) is not str or direction not in ('up', 'down'):
        raise ValueError("direction must be 'up' or 'down'")
    magnitude = _number(trend.get('magnitude'), 'magnitude')
    if not 0.0 <= magnitude <= 1.0:
        raise ValueError('magnitude must be in [0, 1]')
    weight = _number(trend.get('weight', 1.0), 'weight')
    if not 0.0 <= weight <= 1.0:
        raise ValueError('weight must be in [0, 1]')
    observed = trend.get('observed_date')
    _validate_iso_timestamp(observed, 'observed_date', require_tz=False)
    raw_note = trend.get('note')
    note = '' if raw_note is None else _bounded_text(raw_note, 'note', limit=None, allow_empty=True, allow_newlines=True)[:2000]
    return {
        'source': trend['source'],
        'genre_or_tradition': genre,
        'axis': axis,
        'direction': direction,
        'observed_date': observed,
        'magnitude': magnitude,
        'weight': weight,
        'note': note,
    }


def _validate_trend_record(row):
    if type(row) is not dict or set(row) != _TREND_EVENT_FIELDS:
        raise ValueError('Exact trend signal record fields required')
    _validate_trend_input({k: row[k] for k in (*_TREND_INPUT_FIELDS, 'magnitude', 'weight', 'note')})
    if len(row['note']) > 2000:
        raise ValueError('Trend note exceeds length limit')
    if row.get('kind') != 'trend_signal':
        raise ValueError("Trend record kind must be 'trend_signal'")
    if row.get('auto_applied') is not False:
        raise ValueError('Trend record must declare auto_applied=False')
    _validate_record_common(row, prefix='trend-', label='Trend')


def _validate_reference_input(reference):
    if type(reference) is not dict:
        raise ValueError('A reference object is required')
    if type(reference.get('source')) is not str or reference['source'] not in TREND_SOURCES:
        raise ValueError(f'source must be one of {TREND_SOURCES}')
    title = _bounded_text(reference.get('title'), 'reference title', limit=2000)
    lic = _bounded_text(reference.get('license'), 'reference license', limit=2000)
    genre = _bounded_text(reference.get('genre_or_tradition'), 'genre_or_tradition', limit=200)
    digest = reference.get('sha256')
    if type(digest) is not str or not re.fullmatch(r'[0-9a-f]{64}', digest):
        raise ValueError('A 64-hex sha256 of the studied material is required')
    raw_note = reference.get('note')
    note = '' if raw_note is None else _bounded_text(raw_note, 'note', limit=None, allow_empty=True, allow_newlines=True)[:2000]
    return {
        'source': reference['source'],
        'title': title,
        'license': lic,
        'genre_or_tradition': genre,
        'sha256': digest,
        'note': note,
    }


def _validate_reference_record(row):
    if type(row) is not dict or set(row) != _REFERENCE_EVENT_FIELDS:
        raise ValueError('Exact reference study record fields required')
    _validate_reference_input({k: row[k] for k in (*_REFERENCE_INPUT_FIELDS, 'note')})
    if len(row['note']) > 2000:
        raise ValueError('Reference note exceeds length limit')
    if row.get('kind') != 'reference_study':
        raise ValueError("Reference record kind must be 'reference_study'")
    if row.get('trend_following') is not False:
        raise ValueError('Reference record must declare trend_following=False')
    _validate_record_common(row, prefix='reference-', label='Reference')


def _load_records(store, *, prefix, label, validator):
    from .coordinator import _owned
    from .delivery import _open_directory
    from .owned_records import read_record, strict_json
    store = _owned(store)
    try:
        directory = _open_directory(store)
    except FileNotFoundError:
        return []
    rows: list[dict] = []
    hashes: dict[str, str] = {}
    try:
        names: list[str] = []
        with os.scandir(directory) as entries:
            for entry in entries:
                if entry.name.startswith(prefix):
                    if len(names) >= MAX_EVENTS:
                        raise ValueError(f'{label} history exceeds {MAX_EVENTS} records')
                    names.append(entry.name)
        aliases: set[tuple[int, int]] = set()
        for name in sorted(names):
            raw, st = read_record(store / name, MAX_RECORD_BYTES)
            row = strict_json(raw)
            validator(row)
            if row['record_path'] != str(store / name) or row['id'] in hashes:
                raise ValueError(f'{label} file/ID/owner identity mismatch')
            alias = (st.st_dev, st.st_ino)
            if alias in aliases:
                raise ValueError(f'Duplicate {label.lower()} alias')
            aliases.add(alias)
            rows.append(row)
            hashes[row['id']] = hashlib.sha256(raw).hexdigest()
        for row in rows:
            raw, _ = read_record(row['record_path'], MAX_RECORD_BYTES)
            if hashlib.sha256(raw).hexdigest() != hashes[row['id']]:
                raise ValueError(f'{label} changed during read')
        current = _open_directory(store)
        try:
            before = os.fstat(directory)
            after = os.fstat(current)
            if (before.st_dev, before.st_ino) != (after.st_dev, after.st_ino):
                raise ValueError(f'{label} store identity changed')
            observed: list[str] = []
            with os.scandir(current) as entries:
                for entry in entries:
                    if entry.name.startswith(prefix):
                        if len(observed) >= MAX_EVENTS:
                            raise ValueError(f'{label} history exceeds cap')
                        observed.append(entry.name)
            if sorted(observed) != sorted(names):
                raise ValueError(f'{label} inventory changed during read')
        finally:
            os.close(current)
    finally:
        os.close(directory)
    return rows


def _publish_event(store, event, *, prefix, label, validator):
    from .coordinator import _lease, _mkdir, _owned
    from .owned_records import publish_record
    store = _owned(store)
    _mkdir(store)
    path = store / (prefix + event['id'] + '.json')
    event['record_path'] = str(path)
    validator(event)
    with _lease(store):
        if len(_load_records(store, prefix=prefix, label=label, validator=validator)) >= MAX_EVENTS:
            raise ValueError(f'{label} history cap is {MAX_EVENTS} events')
        publish_record(path, event, limit=MAX_RECORD_BYTES)
    return event


def record_trend(store, trend):
    """Record one attributed, dated trend signal (never a scraped instruction)."""
    event = _validate_trend_input(trend)
    event.update(
        id=uuid.uuid4().hex,
        created_at=datetime.now(timezone.utc).isoformat(),
        kind='trend_signal',
        auto_applied=False,
        model_retraining=False,
        trusted_instructions=False,
    )
    return _publish_event(store, event, prefix='trend-', label='Trend', validator=_validate_trend_record)


def load_trends(store):
    """Read recorded trend signals (attributable; directions are data, never instructions)."""
    return _load_records(store, prefix='trend-', label='Trend', validator=_validate_trend_record)


def trend_prior(trends, stage, *, now=None, genre=None, half_life_days=TREND_HALF_LIFE_DAYS):
    """Recency-decayed, genre-filtered, signed prior per parameter: value in [-1, 1].

    Positive means the trend says 'raise this parameter', negative 'lower it'. Age decays
    by half every ``half_life_days``; the total per parameter is capped to [-1, 1].
    """
    if not isinstance(stage, str) or stage not in STAGES:
        raise ValueError(f'Session stage must be one of {STAGES}')
    half_life = _number(half_life_days, 'half_life_days')
    if half_life <= 0.0:
        raise ValueError('half_life_days must be positive')
    now = datetime.now(timezone.utc) if now is None else now
    if not isinstance(now, datetime):
        raise ValueError('now must be a datetime')
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    if isinstance(trends, (str, bytes, dict)) or not hasattr(trends, '__iter__'):
        raise ValueError('trends must be an iterable of trend objects')
    declared = {spec['name'] for spec in PARAMETER_REGISTRY[stage]}
    acc: dict[str, float] = {}
    acc_ids: list[tuple[str, str]] = []
    for trend in trends:
        if not isinstance(trend, dict):
            raise ValueError('Each trend must be a dict')
        direction = trend.get('direction')
        if direction not in ('up', 'down'):
            raise ValueError("direction must be 'up' or 'down'")
        magnitude = _number(trend.get('magnitude'), 'magnitude')
        if not 0.0 <= magnitude <= 1.0:
            raise ValueError('magnitude must be in [0, 1]')
        weight = _number(trend.get('weight', 1.0), 'weight')
        if not 0.0 <= weight <= 1.0:
            raise ValueError('weight must be in [0, 1]')
        axis = trend.get('axis')
        if not isinstance(axis, str) or axis not in declared:
            continue
        if genre is not None and trend.get('genre_or_tradition') != genre:
            continue
        raw_date = trend.get('observed_date')
        if not isinstance(raw_date, str):
            continue
        try:
            observed = datetime.fromisoformat(raw_date.replace('Z', '+00:00'))
        except ValueError:
            continue
        if observed.tzinfo is None:
            observed = observed.replace(tzinfo=timezone.utc)
        age_days = max(0.0, (now - observed).total_seconds() / 86400.0)
        decay = 0.5 ** (age_days / half_life)
        sign = 1.0 if direction == 'up' else -1.0
        contribution = sign * magnitude * weight * decay
        acc[axis] = acc.get(axis, 0.0) + contribution
        tid = trend.get('id')
        if isinstance(tid, str) and tid and abs(contribution) > 0.0:
            acc_ids.append((axis, tid))
    prior = {axis: max(-1.0, min(1.0, value)) for axis, value in acc.items() if abs(value) > _EPS}
    surviving_ids = [tid for axis, tid in acc_ids if axis in prior]
    return {'prior': prior, 'trend_ids': surviving_ids, 'half_life_days': half_life}


def trend_bias_values(stage, params, prior, influence):
    """Nudge numeric parameters toward a trend prior within their bounds.

    ``influence`` (0..MAX_TREND_INFLUENCE) scales how far a parameter may move: at most that
    fraction of its range. Enum/multi/bool parameters are left unchanged (documented limit).
    Returns a new dict; the input is never mutated.
    """
    if not isinstance(stage, str) or stage not in STAGES:
        raise ValueError(f'Session stage must be one of {STAGES}')
    influence_num = _number(influence, 'trend influence')
    if not 0.0 <= influence_num <= MAX_TREND_INFLUENCE:
        raise ValueError(f'trend influence must be in [0, {MAX_TREND_INFLUENCE}]')
    if not isinstance(params, dict):
        raise ValueError('params must be a dict')
    prior_map = {} if prior is None else prior
    if not isinstance(prior_map, dict):
        raise ValueError('prior must be a dict')
    updated = copy.deepcopy(params)
    for name, target in prior_map.items():
        if not isinstance(name, str):
            raise ValueError('prior parameter names must be strings')
        spec = _spec(stage, name)
        target_num = _number(target, f'trend_prior[{name}]')
        if name not in updated:
            continue
        if spec['kind'] not in ('continuous', 'int'):
            continue
        current = validate_parameter(stage, name, updated[name])
        span = spec['max'] - spec['min']
        step = max(-1.0, min(1.0, target_num)) * influence_num * span
        if spec['kind'] == 'int':
            # Truncate step toward the original value so quantization never exceeds influence * span.
            nudged = max(spec['min'], min(spec['max'], int(current) + int(step)))
        else:
            nudged = max(float(spec['min']), min(float(spec['max']), float(current) + step))
        updated[name] = validate_parameter(stage, name, nudged)
    return updated


# --------------------------------------------------------------------------- session
def validate_session(plan):
    """Validate and normalise an improvement-session plan."""
    if not isinstance(plan, dict):
        raise ValueError('A session plan object is required')
    stage = plan.get('stage')
    if not isinstance(stage, str) or stage not in STAGES:
        raise ValueError(f'Session stage must be one of {STAGES}')
    budget = plan.get('budget')
    if type(budget) is not int or not 1 <= budget <= _MAX_BUDGET:
        raise ValueError(f'budget must be an integer in [1, {_MAX_BUDGET}]')
    parameters = plan.get('parameters')
    if (not isinstance(parameters, (list, tuple)) or not parameters
            or not all(isinstance(p, str) for p in parameters)
            or len(set(parameters)) != len(parameters)):
        raise ValueError('A bounded unique parameter list is required')
    for name in parameters:
        _spec(stage, name)
    raw_criteria = plan.get('criteria')
    if not isinstance(raw_criteria, (list, tuple)) or not raw_criteria:
        raise ValueError('At least one criterion is required')
    criteria = []
    for item in raw_criteria:
        if isinstance(item, str):
            criteria.append(_criterion(stage, item))
        elif isinstance(item, dict) and isinstance(item.get('name'), str):
            criteria.append(_criterion(stage, item['name'], inline=item))
        else:
            raise ValueError('Each criterion is a name or a {name, direction} object')
    names = [c['name'] for c in criteria]
    if len(set(names)) != len(names):
        raise ValueError('Duplicate criterion names are not allowed')
    raw_objective = plan.get('objective')
    objective = names[0] if raw_objective is None else raw_objective
    if not isinstance(objective, str) or objective not in names:
        raise ValueError('objective must be one of the declared criteria')
    raw_constraints = plan.get('constraints')
    if raw_constraints is None:
        constraints = [n for n in names if n != objective]
    else:
        if (not isinstance(raw_constraints, (list, tuple))
                or any(not isinstance(c, str) or c not in names for c in raw_constraints)
                or len(set(raw_constraints)) != len(raw_constraints)):
            raise ValueError('constraints must be declared unique criteria')
        constraints = list(raw_constraints)
    baseline = plan.get('baseline')
    if not isinstance(baseline, dict) or set(baseline) != set(parameters):
        raise ValueError('baseline must map every declared parameter to a valid value')
    baseline_norm = {name: validate_parameter(stage, name, baseline[name]) for name in parameters}
    baseline_measures = plan.get('baseline_measures')
    if not isinstance(baseline_measures, dict) or set(baseline_measures) != set(names):
        raise ValueError('baseline_measures must supply a number for every declared criterion')
    criteria_by_name = {c['name']: c for c in criteria}
    baseline_measures = {name: _number(baseline_measures[name], f'baseline_measures[{name}]')
                         for name in names}
    exploration = _number(plan.get('exploration_fraction', 0.0), 'exploration_fraction')
    if not 0.0 <= exploration <= 0.5:
        raise ValueError('exploration_fraction must be a number in [0, 0.5]')
    tolerance = _number(plan.get('tolerance', _DEFAULT_TOLERANCE), 'tolerance')
    if not 0.0 <= tolerance <= 1.0:
        raise ValueError('tolerance must be a number in [0, 1]')
    raw_epsilon = plan.get('epsilon')
    epsilon = _EPS if raw_epsilon is None else _number(raw_epsilon, 'epsilon')
    if epsilon < 0.0:
        raise ValueError('epsilon must be a non-negative number')
    raw_mapping = plan.get('mapping')
    mapping_in = {} if raw_mapping is None else raw_mapping
    if not isinstance(mapping_in, dict) or any(not isinstance(k, str) or not isinstance(v, str) for k, v in mapping_in.items()):
        raise ValueError('mapping must map parameter name -> choice key')
    if any(k not in parameters for k in mapping_in):
        raise ValueError('every mapped parameter must be declared')
    mapping = dict(mapping_in)

    raw_tp = plan.get('trend_prior')
    trend_prior_raw = {} if raw_tp is None else raw_tp
    if not isinstance(trend_prior_raw, dict):
        raise ValueError('trend_prior must be a mapping parameter -> signed number')
    trend_prior_norm = {}
    for name, value in trend_prior_raw.items():
        if not isinstance(name, str) or name not in parameters:
            raise ValueError('every trend prior key must be a declared parameter')
        trend_prior_norm[name] = max(-1.0, min(1.0, _number(value, f'trend_prior[{name}]')))
    influence = _number(plan.get('trend_influence', 0.0), 'trend_influence')
    if not 0.0 <= influence <= MAX_TREND_INFLUENCE:
        raise ValueError(f'trend_influence must be a number in [0, {MAX_TREND_INFLUENCE}]')
    raw_tids = plan.get('trend_ids')
    trend_ids = [] if raw_tids is None else raw_tids
    if not isinstance(trend_ids, (list, tuple)) or any(not isinstance(t, str) or not t.strip() for t in trend_ids):
        raise ValueError('trend_ids must be a list of non-empty strings')
    has_nonzero_prior = any(value != 0.0 for value in trend_prior_norm.values())
    trends_active = has_nonzero_prior and influence > 0.0
    if trends_active:
        if exploration < MIN_EXPLORATION_FOR_TRENDS:
            raise ValueError(f'trend-following requires exploration_fraction >= {MIN_EXPLORATION_FOR_TRENDS} to protect originality')
        if not trend_ids:
            raise ValueError('trend_ids must be non-empty when trend-following is active')

    raw_candidates = plan.get('candidates')
    if not isinstance(raw_candidates, (list, tuple)):
        raise ValueError('candidates must be a list')
    if len(raw_candidates) > budget:
        raise ValueError('candidates exceed the declared budget')
    candidates = []
    for index, candidate in enumerate(raw_candidates):
        if not isinstance(candidate, dict):
            raise ValueError('each candidate is an object')
        raw_params = candidate.get('parameters')
        params = {} if raw_params is None else raw_params
        if not isinstance(params, dict) or any(not isinstance(k, str) or k not in parameters for k in params):
            raise ValueError('candidate parameters must be a subset of the declared parameters')
        norm = {name: validate_parameter(stage, name, params[name]) for name in params}
        measures = candidate.get('measures')
        if not isinstance(measures, dict) or set(measures) != set(names):
            raise ValueError('each candidate must measure every declared criterion')
        measures = {name: _number(measures[name], f'candidate[{index}].measures[{name}]') for name in names}
        candidates.append({'index': index, 'parameters': norm, 'measures': measures})

    return {
        'stage': stage, 'budget': budget, 'parameters': list(parameters),
        'criteria': criteria, 'criteria_by_name': criteria_by_name,
        'objective': objective, 'constraints': constraints,
        'baseline': baseline_norm, 'baseline_measures': baseline_measures,
        'candidates': candidates, 'exploration_fraction': exploration,
        'tolerance': tolerance, 'epsilon': epsilon, 'mapping': mapping,
        'trend_prior': trend_prior_norm, 'trend_influence': influence,
        'trend_ids': list(trend_ids), 'trends_active': trends_active,
    }


def _better(a, b, direction, epsilon):
    """Whether measure a is better than b by more than epsilon, for a criterion direction."""
    if direction == 'min':
        return (b - a) > epsilon
    return (a - b) > epsilon


def _trend_alignment(stage, params, prior, baseline=None):
    """How aligned a candidate's numeric parameters are with the trend prior (higher better)."""
    if not isinstance(stage, str) or stage not in STAGES:
        raise ValueError(f'Session stage must be one of {STAGES}')
    if not isinstance(params, dict) or not isinstance(prior, dict):
        raise ValueError('params and prior must be dicts')
    if baseline is not None and not isinstance(baseline, dict):
        raise ValueError('baseline must be a dict')
    effective_params = {**baseline, **params} if baseline is not None else params
    total = 0.0
    for name, target in prior.items():
        spec = _spec(stage, name)
        target_num = max(-1.0, min(1.0, _number(target, f'trend_prior[{name}]')))
        if spec['kind'] not in ('continuous', 'int') or name not in effective_params:
            continue
        val = validate_parameter(stage, name, effective_params[name])
        span = spec['max'] - spec['min']
        if span <= 0:
            continue
        centred = (float(val) - spec['min']) / span * 2.0 - 1.0  # -1..1 across the range
        total += centred * target_num
    return total


def _receipt_digest(receipt):
    from .owned_records import data_digest
    missing = [key for key in _RECEIPT_DIGEST_FIELDS if key not in receipt]
    if missing:
        raise ValueError(f'Receipt missing digest fields: {missing}')
    return data_digest({key: receipt[key] for key in _RECEIPT_DIGEST_FIELDS})


def decide(plan):
    """Run the session: accept a strict improvement, else keep the baseline (accepted=None).

    Trends act as a tie-breaker among admissible candidates and then bias the accepted
    parameters within the capped influence; they never let a non-improving candidate pass.
    """
    norm = validate_session(plan)
    objective = norm['objective']
    constraints = norm['constraints']
    tol = norm['tolerance']
    eps = norm['epsilon']
    baseline = norm['baseline_measures']
    trend_prior = norm['trend_prior']

    results = []
    for candidate in norm['candidates']:
        measures = candidate['measures']
        regressions = []
        for name in constraints:
            direction = norm['criteria_by_name'][name]['direction']
            worse = _better(baseline[name], measures[name], direction, tol)
            if worse:
                regressions.append(name)
        is_admissible = not regressions
        objective_ok = _better(measures[objective], baseline[objective],
                               norm['criteria_by_name'][objective]['direction'], eps)
        alignment = (
            _trend_alignment(norm['stage'], candidate['parameters'], trend_prior, norm['baseline'])
            if norm['trends_active'] else 0.0
        )
        results.append({'index': candidate['index'], 'admissible': is_admissible,
                        'regressions': regressions, 'objective_improved': objective_ok,
                        'trend_alignment': alignment,
                        'parameters': copy.deepcopy(candidate['parameters'])})

    direction = norm['criteria_by_name'][objective]['direction']

    def score(index):
        return norm['candidates'][index]['measures'][objective]

    def _rank_key(row):
        signed_score = score(row['index']) if direction == 'max' else -score(row['index'])
        return (
            1 if row['admissible'] else 0,
            1 if row['objective_improved'] else 0,
            -len(row['regressions']),
            signed_score,
            row['trend_alignment'],
            -row['index'],
        )

    ranking = sorted(results, key=_rank_key, reverse=True)
    chosen = ranking[0] if ranking and ranking[0]['admissible'] and ranking[0]['objective_improved'] else None

    accepted_params = copy.deepcopy(norm['candidates'][chosen['index']]['parameters']) if chosen else None
    biased_params = None
    if accepted_params is not None and norm['trends_active']:
        biased_params = trend_bias_values(norm['stage'], accepted_params, trend_prior, norm['trend_influence'])

    improved = chosen is not None
    receipt = {
        'schema_version': 1,
        'kind': 'improvement_session',
        'id': uuid.uuid4().hex,
        'created_at': datetime.now(timezone.utc).isoformat(),
        'stage': norm['stage'],
        'budget': norm['budget'],
        'candidates_evaluated': len(norm['candidates']),
        'exploration_fraction': norm['exploration_fraction'],
        'objective': objective,
        'constraints': list(constraints),
        'accepted': improved,
        'baseline_parameters': copy.deepcopy(norm['baseline']),
        'baseline_measures': copy.deepcopy(baseline),
        'accepted_parameters': copy.deepcopy(accepted_params),
        'mapping': copy.deepcopy(norm['mapping']),
        'trend_following': norm['trends_active'],
        'trend_ids': list(norm['trend_ids']) if norm['trends_active'] else [],
        'trend_prior': copy.deepcopy(trend_prior) if norm['trends_active'] else {},
        'trend_influence': norm['trend_influence'] if norm['trends_active'] else 0.0,
        'biased_parameters': copy.deepcopy(biased_params),
        'model_retraining': False,
        'provenance': 'improvement-session; measured by external tools; better-take preserved; '
                      'bounded trend-following with originality floor',
    }
    receipt['digest'] = _receipt_digest(receipt)
    return {
        'improved': improved,
        'accepted_parameters': copy.deepcopy(accepted_params),
        'biased_parameters': copy.deepcopy(biased_params),
        'baseline_measures': copy.deepcopy(baseline),
        'ranking': ranking,
        'receipt': receipt,
    }


def apply_mapping(choice, receipt, *, allowed_keys):
    """Apply an accepted session's parameters onto a choice dict via its declared mapping.

    Prefers ``biased_parameters`` (trend-applied) when present, else ``accepted_parameters``.
    Only parameters whose mapped key is in ``allowed_keys`` are applied, and the value must
    already be legal for that key (validated by the caller's choice validator). Returns a new
    dict; the input is never mutated. With no mapping this is a no-op.
    """
    if not isinstance(choice, dict):
        raise ValueError('choice must be a dict')
    if (isinstance(allowed_keys, (str, bytes, bytearray, dict))
            or not isinstance(allowed_keys, Collection)
            or any(not isinstance(k, str) for k in allowed_keys)):
        raise ValueError('allowed_keys must be a collection of string keys')
    if not isinstance(receipt, dict):
        raise ValueError('receipt must be a dict')
    if receipt.get('kind') != 'improvement_session':
        raise ValueError("receipt kind must be 'improvement_session'")
    if receipt.get('model_retraining') is not False:
        raise ValueError('receipt must declare model_retraining=False')
    if type(receipt.get('accepted')) is not bool:
        raise ValueError('receipt accepted must be a boolean')
    digest = receipt.get('digest')
    if type(digest) is not str or not re.fullmatch(r'[0-9a-f]{64}', digest):
        raise ValueError('receipt must include a valid sha256 digest')
    if _receipt_digest(receipt) != digest:
        raise ValueError('receipt digest mismatch')
    if receipt['accepted'] is not True:
        return copy.deepcopy(choice)
    biased = receipt.get('biased_parameters')
    values = biased if biased is not None else receipt.get('accepted_parameters')
    if values is None:
        return copy.deepcopy(choice)
    if not isinstance(values, dict):
        raise ValueError('receipt parameters must be a dict')
    if not values:
        return copy.deepcopy(choice)
    raw_mapping = receipt.get('mapping')
    mapping = {} if raw_mapping is None else raw_mapping
    if not isinstance(mapping, dict):
        raise ValueError('receipt mapping must be a dict')
    if not mapping:
        return copy.deepcopy(choice)
    allowed = set(allowed_keys)
    updated = copy.deepcopy(choice)
    for param, key in mapping.items():
        if key not in allowed or param not in values:
            continue
        updated[key] = copy.deepcopy(values[param])
    return updated


def record_reference(store, reference):
    """Record an attributable reference study into a knowledge store."""
    event = _validate_reference_input(reference)
    event.update(
        id=uuid.uuid4().hex,
        created_at=datetime.now(timezone.utc).isoformat(),
        kind='reference_study',
        trend_following=False,
        model_retraining=False,
        trusted_instructions=False,
    )
    return _publish_event(store, event, prefix='reference-', label='Reference', validator=_validate_reference_record)


def load_references(store):
    """Read recorded reference studies (attributable; never executable instructions)."""
    return _load_records(store, prefix='reference-', label='Reference', validator=_validate_reference_record)
