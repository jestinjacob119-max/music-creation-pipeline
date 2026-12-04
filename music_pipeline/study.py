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
    nodes = list(root.iter())
    if len(nodes)>300000 or any(len(n.attrib)>32 or len(n.text or '')>16384 for n in nodes):
        raise ValueError('MusicXML structural budget exceeded')
    stack = [(root,0)]
    while stack:
        node,depth=stack.pop()
        if depth>32:raise ValueError('MusicXML nesting budget exceeded')
        stack.extend((child,depth+1) for child in node)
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
                if len(events)>32768:raise ValueError('Study event budget exceeded')
        parts.append({'id':part.get('id'), 'measures':[m.get('number') for m in selected], 'notes':events})
    if not parts or len(parts) > 32:
        raise ValueError('Expected 1..32 actual score parts')
    return {'title':root.findtext('work/work-title') or root.findtext('movement-title') or '',
            'composers':[node.text or '' for node in root.findall("identification/creator[@type='composer']")],
            'parts':parts, 'evidence_kind':'SCORE_DERIVED_NOT_AUDIO',
            'limitations':['Opening measures only; no audio or tempo-performance inference.',
                           'Document order is not onset order across multiple voices; chord flags retained.']}


def finite_observation(raw, *, measures=16):
    """V1 scalar document-order study plus conservative uninterrupted voice-1 runs.

    No onset reconstruction. A measure with cursor motion, multiple voices,
    non-first staff, chords, ties, grace/cue/unpitched/unsupported note elements
    is wholly unqualified for phrases. Rests break runs. Runs are split at 64
    pitched events, never bridged across exclusions. Scalar counts retain the
    legacy reader's document-order interpretation, including chord/tied events.
    Qualified durations track attributes in document order, even in excluded
    measures. Cursor motion with a later divisions declaration makes inherited
    divisions unqualified until an explicit reset; no onset reconstruction.
    """
    from collections import Counter
    from .source_data import digest, validate_tree
    observation = read_musicxml(raw,measures=measures)
    ids=[p['id'] for p in observation['parts']]
    if any(type(v) is not str or not v or len(v)>64 for v in ids) or len(set(ids))!=len(ids):
        raise ValueError('Unique bounded part identities required')
    for part in observation['parts']:
        labels=part['measures']
        if any(type(v) is not str or not v or len(v)>32 for v in labels) or len(set(labels))!=len(labels):
            raise ValueError('Unique bounded measure identities required')
    root = ET.fromstring(raw)
    parts=[]
    phrases=[]
    total=0
    for xmlpart,part in zip(root.findall('part'),observation['parts']):
        notes=part['notes']
        total+=len(notes)
        if total>32768:raise ValueError('Finite observation event budget exceeded')
        pitches=[n['pitch'] for n in notes]
        voices=Counter(n['voice'] for n in notes)
        parts.append({'id':part['id'],'measures':part['measures'],
                      'voices':dict(sorted(voices.items())), 'pitched_events':len(notes),
                      'pitch_span':[min(pitches),max(pitches)] if pitches else [],
                      'duration_distribution':dict(sorted(Counter(str(n['duration_quarters']) for n in notes).items())),
                      'document_order_intervals':dict(sorted(Counter(str(b-a) for a,b in zip(pitches,pitches[1:])).items()))})
        divisions: int | None=1
        run: list[tuple[int,float,str | None]]=[]
        def flush():
            if len(run)>=2:
                phrases.append({'part':part['id'],'voice':'1','staff':'1',
                                'measures':[r[2] for r in run],
                                'pitches':[r[0] for r in run],'durations':[r[1] for r in run]})
                if len(phrases)>512:raise ValueError('Finite phrase budget exceeded')
            run.clear()
        allowed={'pitch','duration','voice','type','dot','accidental','time-modification','stem','beam','notations','lyric','staff','rest'}
        for measure in xmlpart.findall('measure')[:measures]:
            ns=measure.findall('note')
            cursor_motion=measure.find('backup') is not None or measure.find('forward') is not None
            unsafe=(not ns or cursor_motion or
                    any((n.findtext('voice') or '1')!='1' or (n.findtext('staff') or '1')!='1' or
                        any(c.tag not in allowed for c in n) or n.find('notations/tied') is not None for n in ns))
            if unsafe:
                flush()
            seen_note=False
            ambiguous_divisions=False
            for note in measure:
                if note.tag=='attributes':
                    declarations=note.findall('divisions')
                    if len(declarations)>1:raise ValueError('Ambiguous divisions declarations')
                    if declarations:
                        divisions=int(declarations[0].text or '')
                        if divisions<=0:raise ValueError('Divisions must be positive')
                        if cursor_motion and seen_note:ambiguous_divisions=True
                    continue
                if note.tag!='note':continue
                seen_note=True
                if unsafe:continue
                if divisions is None:
                    flush()
                    continue
                if note.find('rest') is not None or note.find('pitch') is None or note.find('duration') is None:
                    flush()
                    continue
                # Delegate pitch parsing to the legacy reader, with the current
                # divisions made explicit; never invent/sort temporal positions.
                wrapper=ET.Element('score-partwise')
                p=ET.SubElement(wrapper,'part',id='single')
                m=ET.SubElement(p,'measure',number='1')
                a=ET.SubElement(m,'attributes')
                ET.SubElement(a,'divisions').text=str(divisions)
                m.append(note)
                event=read_musicxml(ET.tostring(wrapper),measures=1)['parts'][0]['notes'][0]
                run.append((event['pitch'],event['duration_quarters'],measure.get('number')))
                if len(run)==64:flush()
            if ambiguous_divisions:divisions=None
        flush()
    result={'algorithm_version':'finite-opening-study-v1', 'measures_per_part':measures,
            'source_sha256':digest(raw),'title':observation['title'],'composers':observation['composers'],
            'pitched_events_per_part':[p['pitched_events'] for p in parts], 'parts':parts,'phrases':phrases,
            'limitations':['Scalar intervals/counts are document order, not polyphonic onset or perceptual melody.',
                           'Phrases exclude whole measures with backup/forward/chord/tie/grace/cue/non-voice1/non-staff1/unsupported notes; rests split runs; 64-event chunks.',
                           'Finite opening only; no performance, recording, authenticity or worldwide clearance.']}
    validate_tree(result)
    return result
