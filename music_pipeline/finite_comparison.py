"""Versioned new-run finite comparison checkpoint; legacy runs remain unmarked."""
from pathlib import Path
import re

from .source_data import decode, digest, identifier, json_bytes, stable_read
from .novelty import _phrase, near_motif_similarity, NEAR_VERSION
from .owned_records import publish_record
from .registered_study import verify_study,registry_cards

ROOT=Path(__file__).resolve().parents[1]
POLICY={'comparison_version':1,'algorithm_version':NEAR_VERSION,'max_omitted_events':1,
        'candidate_cap':64,'phrase_cap':4096,'item_cap':128,'event_cap':32768,'work_cap':5000000,
        'threshold':.9,'edit_multiplier':.95,'window_delta':1}


def load_corpus():
    """Read only registry-owned paths. Legacy source_path is DECLARATION, never opened."""
    rows=[]
    receipts={}
    cards=None
    for name,new in [('novelty-corpus.json',False),('novelty-corpus-v2.json',True)]:
        path=ROOT/'knowledge'/name
        raw=stable_read(path,1048576)
        receipts['knowledge/'+name]=digest(raw)
        collection=decode(raw)
        if type(collection) is not list or len(collection)>128:raise ValueError('Invalid bounded corpus registry')
        for item in collection:
            if type(item) is not dict:raise ValueError('Corpus row must be an object')
            identifier(item.get('id'))
            _phrase(item)
            if new:
                fields={'id','pitches','durations','study_id','phrase_index','source_sha256','observation_sha256','evidence_kind','scope'}
                if set(item)!=fields or item['evidence_kind']!='HASH_VERIFIED_QUALIFIED_SCORE_LINE':
                    raise ValueError('Invalid derived corpus provenance shape')
                FIXED_SCOPE = 'First qualified contiguous voice1/staff1 run of at least 8 events; at most 64 events; exclusions in linked study.'
                if not isinstance(item.get('scope'), str) or item['scope'] != FIXED_SCOPE:
                    raise ValueError('Scope must be a nonempty string')
                ident=identifier(item['study_id'])
                card_path=ROOT/'knowledge/studies'/(ident+'.json')
                if cards is None:
                    registry=ROOT/'knowledge/study-registry.json'
                    cards=registry_cards(ROOT/'knowledge/studies',registry)
                    receipts['knowledge/study-registry.json']=digest(stable_read(registry,65536))
                if ident not in cards:raise ValueError('Unregistered corpus study')
                card_raw=cards[ident]
                data=verify_study(decode(card_raw),ident,ROOT)
                if data['schema_version']!=2:raise ValueError('New phrases require qualified V2 study')
                observation=data['observation']
                index=item['phrase_index']
                if type(index) is not int or not 0<=index<len(observation['phrases']):raise ValueError('Invalid extraction scope')
                # Enforce: selected phrase must have >=8 events (first qualified contiguous voice1/staff1 run)
                expected_index = next((i for i, p in enumerate(observation['phrases']) if len(p['pitches']) >= 8), None)
                if index != expected_index:
                    raise ValueError('First qualified contiguous voice1/staff1 run requires >=8 events; selected index does not point to qualifying phrase')
                phrase=observation['phrases'][index]
                if (item['pitches']!=phrase['pitches'] or item['durations']!=phrase['durations'] or
                        item['source_sha256']!=data['source']['sha256'] or item['observation_sha256']!=digest(json_bytes(observation))):
                    raise ValueError('Derived phrase contradicts verified source/study')
                receipts[card_path.relative_to(ROOT).as_posix()]=digest(card_raw)
                source=data['source']
                receipts[source['local_path']]=source['sha256']
                receipts[str(Path(source['local_path']).with_suffix('.json'))]=source['lineage_sha256']
                lineage=decode(stable_read((ROOT/source['local_path']).with_suffix('.json'),65536))
                for notice in lineage['notices']:
                    receipts[(Path(source['local_path']).parent/notice['file']).as_posix()]=notice['sha256']
                row={**item,'rights':data['rights'],'source':data['source'],
                     'extraction':{k:phrase[k] for k in ('part','voice','staff','measures')}}
            else:
                if set(item)!={'id','pitches','durations','source_path','rights','scope'} or any(type(item[k]) is not str or not item[k] for k in ('source_path','rights','scope')):
                    raise ValueError('Malformed legacy declared-vector corpus row')
                row={**item,'evidence_kind':'LEGACY_DECLARED_VECTOR_NOT_REVERIFIED_FROM_ORIGINAL',
                     'provenance_limitation':'Original path text retained as a declaration only; not followed or relabelled hash-verified.'}
            rows.append(row)
    validate_collection(rows)
    return rows,receipts


def validate_collection(rows):
    if type(rows) is not list or len(rows)>128:raise ValueError('Corpus item budget exceeded')
    ids=[]
    events=0
    for row in rows:
        ids.append(identifier(row.get('id')))
        pitches,_=_phrase(row)
        events+=len(pitches)
    if len(set(ids))!=len(ids) or len({i.casefold() for i in ids})!=len(ids):raise ValueError('Duplicate corpus identity')
    if events>32768:raise ValueError('Corpus event budget exceeded')


def _base(run):
    e=run['evidence']
    return {'owner':run['_path'],'brief_sha256':digest(json_bytes(run['brief'])),
            'policy':POLICY,'lifecycle_policy_sha256':e.get('lifecycle_policy_sha256')}


def initialize(run):
    e=run['evidence']
    e['comparison_version']=1
    e['comparison_policy_sha256']=publish_record(Path(run['_path'])/'comparison-policy-v1.json',_base(run),limit=8192)


def validate_snapshot(run):
    e=run['evidence'];root=Path(run['_path'])
    policy_path=root/'comparison-policy-v1.json'
    snapshot_path=root/'evidence/comparison-v1.json'
    marked=any(k in e for k in ('comparison_version','comparison_policy_sha256','comparison_snapshot'))
    try:policy_raw=stable_read(policy_path,8192)
    except FileNotFoundError:
        if marked or snapshot_path.exists():raise ValueError('Missing comparison policy/marker') from None
        return None
    if (type(e.get('comparison_version')) is not int or e['comparison_version']!=1 or
            digest(policy_raw)!=e.get('comparison_policy_sha256') or json_bytes(decode(policy_raw))!=json_bytes(_base(run))):
        raise ValueError('Comparison owner/version/policy contradiction')
    reference=e.get('comparison_snapshot')
    if reference is None:
        if (snapshot_path.exists() or 'choice' in e or e.get('specialist_jobs') or e.get('motif_job') or
                run['state'] not in {'NEEDS_BRIEF','CAPABILITY_CHECK','RESEARCH','PLAN','CANDIDATES','BLOCKED'}):
            raise ValueError('Missing frozen comparison evidence before dependent work')
        return None
    if type(reference) is not dict or set(reference)!={'path','sha256'} or reference['path']!=str(snapshot_path):
        raise ValueError('Invalid comparison snapshot owner/reference')
    raw=stable_read(snapshot_path,1048576)
    value=decode(raw)
    if (digest(raw)!=reference['sha256'] or type(value) is not dict or
            set(value)!=set(_base(run))|{'preference_snapshot_sha256','collection','receipts'} or
            any(json_bytes(value.get(k))!=json_bytes(v) for k,v in _base(run).items()) or
            value['preference_snapshot_sha256']!=e.get('preference_snapshot',{}).get('sha256')):
        raise ValueError('Frozen comparison bytes/owner/dependency contradiction')
    validate_collection(value['collection'])
    receipts=value['receipts']
    if type(receipts) is not dict or len(receipts)>128 or any(type(k) is not str or not k.startswith('knowledge/') or type(v) is not str or not re.fullmatch('[a-f0-9]{64}',v) for k,v in receipts.items()):
        raise ValueError('Invalid frozen source receipt inventory')
    if 'choice' in e:
        expected=_result(run,e['choice'],value)
        if json_bytes(e.get('novelty'))!=json_bytes(expected):raise ValueError('Saved finite result/candidate contradicts snapshot')
    elif 'novelty' in e:raise ValueError('Comparison result missing effective candidate')
    return value


def freeze(run):
    if run['evidence'].get('comparison_version') is None:return None
    existing=validate_snapshot(run)
    if existing is not None:return existing
    collection,receipts=load_corpus()
    value={**_base(run),'preference_snapshot_sha256':run['evidence'].get('preference_snapshot',{}).get('sha256'),
           'collection':collection,'receipts':receipts}
    path=Path(run['_path'])/'evidence/comparison-v1.json'
    checksum=publish_record(path,value,limit=1048576)
    run['evidence']['comparison_snapshot']={'path':str(path),'sha256':checksum}
    from .state import save_run
    save_run(run)
    return value


def _result(run,choice,snapshot):
    from .engines.instrumental import RHYTHMS
    phrase={'pitches':choice['motif'],'durations':[n for _,n in RHYTHMS[choice['rhythm_id']][1]]}
    return {**near_motif_similarity(phrase,snapshot['collection']),
            'snapshot_sha256':run['evidence']['comparison_snapshot']['sha256'],
            'effective_choice_sha256':digest(json_bytes(choice))}


def evaluate(run,choice):
    snapshot=freeze(run)
    if snapshot is None:raise ValueError('New-run comparison snapshot required')
    return _result(run,choice,snapshot)


def provenance(run):
    if run['evidence'].get('comparison_version') is None:
        validate_snapshot(run)
        return {}
    validate_snapshot(run)
    return {'finite_comparison':{'snapshot':run['evidence']['comparison_snapshot'],'result':run['evidence']['novelty']}}
