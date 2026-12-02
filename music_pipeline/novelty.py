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
