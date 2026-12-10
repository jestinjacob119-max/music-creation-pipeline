"""Deterministic MIDI resolutions of separately validated specialist controls."""
from __future__ import annotations

import copy

from .specialists import validate_specialist

SECTIONS = ('opening', 'contrast', 'return', 'ending')


def validate_controls(controls, genre):
    if controls is None:
        return None
    if type(controls) is not dict or set(controls) != {'harmony', 'arrangement', 'performance'}:
        raise ValueError('Exactly harmony, arrangement and performance controls required')
    return {stage: validate_specialist(stage, value, genre=genre) for stage, value in controls.items()}


def apply_controls(score, controls):
    """After orchestration, preserve explicit melodic owners while shaping support."""
    result = copy.deepcopy(score)
    textures = controls['arrangement']['section_texture']
    bars = result['clock']['bars']
    has_release_bar = any('Reserve the final written bar' in d for d in result.get('decisions', []))
    max_performance_end = bars * 4 - 4 if has_release_bar else bars * 4
    resolutions = []
    for track in result['tracks']:
        # Specialist timing is the effective decision, not additive hidden swing.
        track['performance'].pop('swing',None)
        kept = []
        for note in track['notes']:
            texture = textures[SECTIONS.index(note['phrase'])]
            # Independent of temporary track role: a viola may carry the tune.
            if note.get('melodic_owner'):
                kept.append(note)
                continue
            beat = note['on'] % 4
            if texture == 'thin' and (track['id'] not in ('bass', 'harmony') or beat >= 1):
                continue
            kept.append(note)
            if texture == 'full':
                extra = copy.deepcopy(note)
                extra['id'] += '_support'
                extra['on'] += .5
                extra['duration'] = min(extra['duration'], .4)
                end = min(next((s['start_bar']+s['bars'])*4 for s in result['sections'] if s['id']==note['phrase']), max_performance_end)
                if extra['on'] + extra['duration'] <= end:
                    kept.append(extra)
                    track['performance']['notes'][extra['id']] = copy.deepcopy(track['performance']['notes'][note['id']])
        track['notes'] = kept
        track['performance']['notes'] = {n['id']:track['performance']['notes'][n['id']] for n in kept}
    catalogue = None
    if any(t['engine']=='soundfont' for t in result['tracks']):
        from .sounds import load_catalogue
        catalogue = load_catalogue()
    bpm = result['clock']['tempo'][0][1]
    control = controls['performance']
    for track in result['tracks']:
        for note in track['notes']:
            p = track['performance']['notes'][note['id']]
            requested = max(1, min(127, p['velocity'] + control['section_velocity'][SECTIONS.index(note['phrase'])]))
            velocity = requested
            if catalogue is not None and track['engine']=='soundfont':
                from .sounds import note_supported
                admissible = [v for v in range(1,128) if note_supported(catalogue,track['bank'],track['program'],note['pitch'],v)]
                if not admissible:
                    raise ValueError('Final note has no exact paired key/velocity zone')
                velocity = min(admissible,key=lambda v:(abs(v-requested),v))
                if velocity != requested:
                    resolutions.append({'track':track['id'],'note':note['id'],'requested_velocity':requested,'resolved_velocity':velocity})
                if not note_supported(catalogue,track['bank'],track['program'],note['pitch'],velocity):
                    raise ValueError('Final paired-zone containment failed')
            # Positive <=18ms phrase breathing; no negative onset or clock drift.
            timing = 18 if control['timing']=='phrase_breathe' and note['on']%4 != 0 else 0
            gate = .98 if control['gate']=='connected' else .62
            end = min(next((s['start_bar']+s['bars'])*4 for s in result['sections'] if s['id']==note['phrase']), max_performance_end)
            room = max(0, end - note['on'] - note['duration']*gate)
            timing = min(timing, room*60000/bpm)
            p.update(velocity=velocity, timing_ms=timing, gate=gate)
    result['tracks'] = [t for t in result['tracks'] if t['notes']]
    result['specialist_controls'] = copy.deepcopy(controls)
    result['specialist_resolutions'] = {'paired_zone_velocity':resolutions,
        'timing':'0 or positive <=18ms, section-contained; replaces legacy style swing',
        'gate':'connected=.98; detached=.62; MIDI lengths only',
        'textures':'thin: downbeat bass/harmony; balanced: written support; full: extra half-beat support',
        'range':'Handoff pitches use conservative octave-equivalent writing ranges.'}
    result['decisions'].append('Specialist controls are MIDI decisions, not acoustic legato, sampled articulation, humanization or listening approval.')
    return result
