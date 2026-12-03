"""Finite orchestral projection onto measured local presets, not an arranging model."""
from __future__ import annotations

import copy
from typing import Any
from .sounds import load_catalogue, note_supported

# Conservative operator writing ranges, NOT ranges inferred from stretched samples.
PALETTE = {
    'lead': (0, 40, [55, 96], -22, -.35, 'melody'),
    'harmony': (0, 46, [36, 84], -32, -.15, 'harmony'),
    'bass': (0, 43, [28, 60], -29, .3, 'bass'),
    'viola': (30, 48, [48, 72], -33, .05, 'harmony'),
    'cello': (40, 48, [36, 60], -32, .2, 'harmony'),
    'flute': (0, 73, [60, 96], -24, -.05, 'melody'),
    'horn': (0, 60, [40, 72], -35, .15, 'harmony'),
    'timpani': (0, 47, [38, 53], -36, .1, 'bass'),
}


def _fit(pitch, limits):
    while pitch < limits[0]:
        pitch += 12
    while pitch > limits[1]:
        pitch -= 12
    if not limits[0] <= pitch <= limits[1]:
        raise ValueError('No octave-equivalent pitch fits the writing policy')
    return pitch


def orchestrate(score, *, high_point='return', lead_handoff=None):
    """Change actual roles/entry/exit while retaining the accepted clock and pitches' classes."""
    catalogue = load_catalogue()
    if lead_handoff not in (None,'none','flute_contrast','viola_return'):
        raise ValueError('Unknown melodic handoff')
    probed = {(r['patch']['bank'], r['patch']['program']) for r in catalogue['presets']
              if r['evidence_status'] == 'representative_raw_render_measured'}
    if high_point not in {s['id'] for s in score['sections']}:
        raise ValueError('Unknown orchestral high-point section')
    if any((v[0], v[1]) not in probed for v in PALETTE.values()):
        raise ValueError('Orchestral palette requires measured installed presets')
    result = copy.deepcopy(score)
    original = {t['id']: copy.deepcopy(t) for t in score['tracks']}
    for track in original.values():
        for note in track['notes']:
            note['phrase'] = next(s['id'] for s in score['sections']
                                  if s['start_bar'] * 4 <= note['on'] < (s['start_bar'] + s['bars']) * 4)
    tracks = {}
    for ident, (bank, program, limits, level, pan, role) in PALETTE.items():
        t = copy.deepcopy(original['lead'])
        t.update({'id': ident, 'name': ident, 'role': role, 'engine': 'soundfont',
                  'bank': bank, 'program': program, 'patch': {'bank': bank, 'program': program},
                  'range': limits, 'drums': False, 'notes': [], 'performance': {'notes': {}}})
        t['mix'].update({'level_dbfs': level, 'pan': pan, 'space': 'hall',
                         'highpass': 25 if role == 'bass' else 60})
        tracks[ident] = t
    section_ends = {s['id']: (s['start_bar'] + s['bars']) * 4 for s in score['sections']}
    written_end = max(n['on'] + n['duration'] for t in score['tracks'] for n in t['notes'])
    high_start = next(s['start_bar'] * 4 for s in score['sections'] if s['id'] == high_point)

    def add(ident, source, performance, *, pitch=None, delay=0., duration=None, velocity=None):
        t = tracks[ident]
        n = copy.deepcopy(source)
        n['on'] += delay
        end = min(section_ends[n['phrase']], written_end)
        if n['on'] >= end:
            return
        n['duration'] = min(n['duration'] if duration is None else duration, end - n['on'])
        n['pitch'] = _fit(n['pitch'] if pitch is None else pitch, t['range'])
        n['id'] = ident + '_' + str(len(t['notes']))
        p = copy.deepcopy(performance)
        p['velocity'] = max(1, min(127, p['velocity'] if velocity is None else velocity))
        if not note_supported(catalogue, t['bank'], t['program'], n['pitch'], p['velocity']):
            raise ValueError('An orchestral note has no exact key/velocity sample zone')
        t['notes'].append(n)
        t['performance']['notes'][n['id']] = p

    for n in original['lead']['notes']:
        p = original['lead']['performance']['notes'][n['id']]
        if n['phrase'] == 'contrast' and lead_handoff in (None,'flute_contrast'):
            add('flute', n, p)
        elif n['phrase'] == 'return' and lead_handoff == 'viola_return':
            add('viola', n, p)
        else:
            add('lead', n, p)
            if n['phrase'] == 'return' and int(n['on']) % 4 == 2:
                supporting=copy.deepcopy(n)
                supporting.pop('melodic_owner',None)
                add('flute', supporting, p, delay=.5, duration=min(1., n['duration']), velocity=p['velocity'] - 12)
    by_on: dict[float, list[dict[str, Any]]] = {}
    for n in original['harmony']['notes']:
        by_on.setdefault(n['on'], []).append(n)
        p = original['harmony']['performance']['notes'][n['id']]
        if n['phrase'] != 'contrast':
            index = len([v for v in tracks['harmony']['notes'] if int(v['on']) // 4 == int(n['on']) // 4])
            add('harmony', n, p, delay=index * .25, duration=min(1.4, n['duration']), velocity=p['velocity'] - 5)
    for notes in by_on.values():
        n = notes[0]
        p = original['harmony']['performance']['notes'][n['id']]
        if n['phrase'] == 'return':
            add('viola', n, p, pitch=notes[min(1, len(notes) - 1)]['pitch'], duration=3.2, velocity=p['velocity'] - 7)
        if n['phrase'] == high_point:
            add('horn', n, p, duration=2.8, velocity=p['velocity'] - 10)
    for n in original['bass']['notes']:
        p = original['bass']['performance']['notes'][n['id']]
        add('bass', n, p)
        if n['on'] % 4 == 0 and n['phrase'] != 'opening':
            add('cello', n, p, pitch=n['pitch'] + 12, duration=3.1, velocity=p['velocity'] - 10)
        if n['phrase'] == high_point and n['on'] == high_start:
            add('timpani', n, p, duration=.8, velocity=p['velocity'] - 7)
    result['tracks'] = [t for t in tracks.values() if t['notes']]
    for section in result['plan']['sections']:
        section['leads'] = ('flute' if section['section']=='contrast' and lead_handoff in (None,'flute_contrast') else
                            'viola' if section['section']=='return' and lead_handoff=='viola_return' else 'lead')
    result['plan']['high_point']['means'] = 'section velocity plus measured-palette support and accent roles'
    result['decisions'].extend([
        'Deterministic measured-palette orchestration v1, not independent arrangement-model inference.',
        'Melodic handoff: '+str(lead_handoff or 'legacy flute contrast')+'. Conservative octave/range resolution preserves pitch classes; high-point support: '+high_point+'.',
        'Writing ranges are conservative operator choices. Sampler key coverage and raw probes do not establish acoustic realism or articulation fidelity.',
        'All notes checked against exact paired sample key/velocity zones. No crossfade-legato or dynamic-layer claim.',
    ])
    return result
