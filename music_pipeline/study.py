"""Bounded MusicXML score observations. No audio or musical-quality inference."""
from fractions import Fraction
import xml.etree.ElementTree as ET


def read_musicxml(raw, *, measures=8):
    """Read a bounded opening per part; never load a DTD or run score code."""
    if not isinstance(raw, bytes) or len(raw) > 10_000_000:
        raise ValueError('Expected at most 10 MB of MusicXML bytes')
    if type(measures) is not int or not 1 <= measures <= 64:
        raise ValueError('Study requires 1..64 measures per part')
    try:
        text = raw.decode('utf-8')
    except UnicodeError as error:
        raise ValueError('Only normalized UTF-8 MusicXML is accepted') from error
    if '\x00' in text:
        raise ValueError('NUL/alternate-encoding input is not accepted')
    if '<!DOCTYPE' in text.upper() or '<!ENTITY' in text.upper():
        raise ValueError('DTD/entity declarations are not accepted')
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as error:
        raise ValueError('Invalid MusicXML') from error
    if root.tag != 'score-partwise':
        raise ValueError('Only score-partwise MusicXML is currently qualified')
    parts = []
    for part in root.findall('part'):
        divisions = 1
        events = []
        selected = part.findall('measure')[:measures]
        for measure in selected:
            found = measure.findtext('attributes/divisions')
            if found is not None:
                divisions = int(found)
            if divisions <= 0:
                raise ValueError('Divisions must be positive')
            for note in measure.findall('note'):
                pitch = note.find('pitch')
                duration = note.findtext('duration')
                if pitch is None or duration is None:
                    continue
                step = pitch.findtext('step')
                if not isinstance(step, str) or len(step) != 1 or step not in 'CDEFGAB':
                    raise ValueError('Unknown pitch step')
                alter = Fraction(pitch.findtext('alter') or '0')
                if alter.denominator != 1:
                    raise ValueError('Fractional pitch study is not yet qualified')
                octave = pitch.findtext('octave')
                if octave is None:
                    raise ValueError('Missing pitch octave')
                midi = (int(octave) + 1)*12 + {'C':0,'D':2,'E':4,'F':5,'G':7,'A':9,'B':11}[step] + int(alter)
                beats = Fraction(duration)/divisions
                if not 0 <= midi <= 127 or beats <= 0 or beats > 1024:
                    raise ValueError('Pitch or duration outside study bounds')
                events.append({'pitch':midi, 'duration_quarters':float(beats),
                               'measure':measure.get('number'),
                               'voice':note.findtext('voice') or '1',
                               'chord':note.find('chord') is not None})
        parts.append({'id':part.get('id'), 'measures':[m.get('number') for m in selected], 'notes':events})
    if not parts or len(parts) > 32:
        raise ValueError('Expected 1..32 actual score parts')
    return {'title':root.findtext('work/work-title') or root.findtext('movement-title') or '',
            'composers':[node.text or '' for node in root.findall("identification/creator[@type='composer']")],
            'parts':parts, 'evidence_kind':'SCORE_DERIVED_NOT_AUDIO',
            'limitations':['Opening measures only; no audio or tempo-performance inference.',
                           'Document order is not onset order across multiple voices; chord flags retained.']}
