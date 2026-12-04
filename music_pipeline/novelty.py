"""Bounded pitch-interval and relative-duration comparison, never legal clearance."""
import math


def _phrase(item):
    if not isinstance(item,dict):raise ValueError('Expected a declared score-derived phrase')
    pitches=item.get('pitches');durations=item.get('durations')
    if not isinstance(pitches,list) or not 2<=len(pitches)<=4096 or any(type(p) not in (int,float) or not math.isfinite(p) for p in pitches):
        raise ValueError('Expected bounded finite pitches')
    if not isinstance(durations,list) or len(durations)!=len(pitches) or any(type(d) not in (int,float) or not math.isfinite(d) or d<=0 for d in durations):
        raise ValueError('Expected matching positive finite durations')
    return pitches,durations


def _signature(pitches,durations):
    total=sum(durations)
    return [b-a for a,b in zip(pitches,pitches[1:])],[d/total for d in durations]


def motif_similarity(candidate,collection):
    pitches,durations=_phrase(candidate)
    if len(pitches)>64 or not isinstance(collection,list) or len(collection)>128:
        raise ValueError('Comparison exceeds its declared bounded budget')
    target=_signature(pitches,durations);size=len(pitches)
    matches=[];events=0
    for index,item in enumerate(collection):
        source,times=_phrase(item);events+=len(source)
        if events>32768:raise ValueError('Comparison event budget exceeded')
        best=0.0;offset=None
        for start in range(len(source)-size+1):
            interval,rhythm=_signature(source[start:start+size],times[start:start+size])
            pitch=sum(abs(a-b)<1e-8 for a,b in zip(interval,target[0]))/(size-1)
            timing=sum(abs(a-b)<1e-8 for a,b in zip(rhythm,target[1]))/size
            score=.7*pitch+.3*timing
            if score>best:best,offset=score,start
        matches.append({'id':item.get('id',str(index)),'similarity':best,'source_event_offset':offset})
    matches.sort(key=lambda item:item['similarity'],reverse=True)
    return {'status':'ASSESSED_LIMITED_CORPUS' if collection else 'UNASSESSED_EMPTY_CORPUS',
            'review_required':any(item['similarity']>=.9 for item in matches),
            'matches':matches,'compared_items':len(collection),'compared_events':events,
            'method':'Equal-length sliding pitch intervals plus normalized durations; invariant to uniform transposition/retiming.',
            'worldwide_uniqueness_established':False,
            'limitations':['Only the declared score comparison set was searched.','Common figures can match; similarity is not infringement.',
                           'Mixed-audio singing melody, expressive timing and near-length edit matching are not qualified.']}


NEAR_VERSION = 'finite-single-edit-v1'
NEAR_WORK_CAP = 5_000_000


def near_motif_similarity(candidate, collection):
    """All n-1/n/n+1 windows, optionally omit ONE event from the longer line.

    Omissions do not merge durations. Surviving interval/rhythm signatures use
    the legacy .7/.3 weights; an edit multiplies the score by .95. This is not
    arbitrary edit distance, onset matching, or expressive-rhythm recognition.
    Work units are signature event comparisons, charged before any screening.
    """
    pitches, durations = _phrase(candidate)
    n = len(pitches)
    if n > 64 or type(collection) is not list or len(collection) > 128:
        raise ValueError('Comparison exceeds its declared bounded budget')
    sources = [_phrase(item) for item in collection]
    for p,d in [(pitches,durations),*sources]:
        if any(abs(v)>1e9 for v in p) or any(not 1e-9<=v<=1e9 for v in d):
            raise ValueError('Near-length numeric work domain exceeded')
    events = sum(len(p) for p, _ in sources)
    if events > 32768:
        raise ValueError('Comparison event budget exceeded')
    windows = 0
    work = 0
    for p, _ in sources:
        for length in range(max(2, n-1), n+2):
            count = max(0, len(p)-length+1)
            windows += count
            variants = 1 if length == n else max(length, n)
            work += count * variants * (2*min(length, n)-1)
    if work > NEAR_WORK_CAP:
        raise ValueError('Near-length work budget exceeded; declared corpus is UNASSESSED')

    def score(a, b):
        ia, ra = _signature(*a)
        ib, rb = _signature(*b)
        return (.7*sum(abs(x-y)<1e-8 for x,y in zip(ia,ib))/len(ia) +
                .3*sum(abs(x-y)<1e-8 for x,y in zip(ra,rb))/len(ra))

    matches = []
    for index, (source, times) in enumerate(sources):
        best = 0.0
        location = None
        best_length = None
        omission = None
        for length in range(max(2, n-1), n+2):
            for start in range(max(0, len(source)-length+1)):
                a = (pitches, durations)
                b = (source[start:start+length], times[start:start+length])
                omission_indices: list[int | None] = list(range(max(n,length))) if n != length else [None]
                for skip in omission_indices:
                    aa, bb = a, b
                    if skip is not None:
                        longer = a if n > length else b
                        shortened = tuple(v[:skip]+v[skip+1:] for v in longer)
                        if n > length:aa = shortened
                        else:bb = shortened
                    value = score(aa,bb) * (1 if skip is None else .95)
                    if value > best:
                        best, location, best_length, omission = value, start, length, skip
        matches.append({'id':collection[index].get('id',str(index)), 'similarity':best,
                        'source_event_offset':location, 'window_events':best_length,
                        'omitted_event_in_longer':omission})
    matches.sort(key=lambda row:row['similarity'],reverse=True)
    status = ('UNASSESSED_EMPTY_CORPUS' if not collection else
              'ASSESSED_LIMITED_CORPUS' if windows else 'UNASSESSED_NO_QUALIFIED_WINDOWS')
    return {'status':status,
            'algorithm_version':NEAR_VERSION, 'coverage':'COMPLETE_DECLARED_WINDOWS',
            'review_required':any(row['similarity']>=.9 for row in matches),
            'matches':matches, 'compared_items':len(collection), 'compared_events':events,
            'compared_windows':windows, 'work_units':work, 'work_cap':NEAR_WORK_CAP,
            'window_lengths':[max(2,n-1),n+1], 'max_omitted_events':1, 'threshold':.9,
            'worldwide_uniqueness_established':False,
            'limitations':['Finite declared corpus only; not infringement, legality or musical acceptance.',
                           'Only one unmerged-duration insertion/deletion; multiple edits and split/merged rhythms unqualified.',
                           'Transposition and uniform retiming invariant; no audio/perceptual onset inference.']}
