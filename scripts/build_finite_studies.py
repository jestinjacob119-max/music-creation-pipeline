"""Offline bounded data derivation from already acquired pinned files. No converter."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import json
import xml.etree.ElementTree as ET

from music_pipeline.registered_study import PINS, REVISION, study_facts
from music_pipeline.source_data import digest, read_json, stable_read
from music_pipeline.study import finite_observation, read_musicxml

ROOT=Path(__file__).resolve().parents[1]
ACQUIRED=ROOT/'.superpowers/sdd/task_plan/reference-acquisition'
DEST=ROOT/'knowledge/sources/openscore-string-quartets'


def products():
    acquisition=read_json(ACQUIRED/'source-data/ACQUISITION.json')
    conversion=read_json(ACQUIRED/'conversions-b32d383e5a56/CONVERSION.json')
    preflight=read_json(ACQUIRED/'conversions-b32d383e5a56/normalized-study-f9c2e14b5c/STUDY-PREFLIGHT.json')
    if acquisition['source_commit']!=REVISION or conversion['source_commit']!=REVISION or preflight['source_commit']!=REVISION:
        raise ValueError('Prerequisite revision changed')
    notices=[]
    for name in ('README.md','LICENSE.txt'):
        raw=stable_read(ACQUIRED/'source-data'/name,16384)
        record=next(r for r in acquisition['records'] if r['file']==name)
        if len(raw)!=record['bytes'] or digest(raw)!=record['sha256'] or raw!=stable_read(DEST/name,16384):
            raise ValueError('Complete source notice mismatch')
        notices.append({'file':name,'sha256':digest(raw)})
    outputs={}
    corpus=[]
    for key,name,stages in [('sq7577795','hensel',['motif','plan']),('sq7648382','schubert',['motif','harmony','arrangement'])]:
        record=next(r for r in acquisition['records'] if r['file']==key+'.mscx')
        source=stable_read(ACQUIRED/'source-data'/record['file'],10_000_000)
        raw=stable_read(ACQUIRED/'conversions-b32d383e5a56/normalized-study-f9c2e14b5c'/(key+'.musicxml'),10_000_000)
        original=stable_read(ACQUIRED/'conversions-b32d383e5a56'/(key+'.musicxml'),10_000_000)
        converted=next(r for r in conversion['results'] if r['source']['file']==record['file'])
        if digest(source)!=PINS[key][0] or len(source)!=record['bytes'] or digest(raw)!=PINS[key][1] or digest(original)!=converted['sha256']:
            raise ValueError('Acquired exact source bytes changed')
        read_musicxml(raw,measures=16)
        root=ET.fromstring(raw)
        for part in root.findall('part'):
            for measure in part.findall('measure')[16:]:part.remove(measure)
        excerpt=ET.tostring(root,encoding='utf-8',xml_declaration=True)
        if len(excerpt)>500000:raise ValueError('Finite excerpt exceeds 500 KB')
        observation=finite_observation(excerpt,measures=16)
        ident=name+'-'+key+'-opening'
        material=DEST/(name+'-'+key+'-opening.musicxml')
        lineage={'source':record,'raw_musicxml_sha256':digest(original),'normalized_sha256':digest(raw),
                 'excerpt_sha256':digest(excerpt),'measures_per_part':16,
                 'transformation':'Exact standard external MusicXML4 DOCTYPE removed in prerequisite; here retain header/part-list and first 16 measure elements per part, serialize with stdlib ElementTree. No onset reconstruction.',
                 'notices':notices}
        linebytes=(json.dumps(lineage,indent=2,ensure_ascii=False)+'\n').encode()
        score_root=ET.fromstring(raw)
        credit='; '.join(n.text or '' for n in score_root.findall('identification/creator'))
        card={'schema_version':2,'id':ident,'stage':stages,'styles':['orchestral','cinematic'],
              'source':{'title':observation['title'],'composer':'; '.join(observation['composers']),
                        'url':record['url'],'revision':REVISION,'local_path':material.relative_to(ROOT).as_posix(),
                        'sha256':digest(excerpt),'passage':'First 16 measures per part; scalar document order; qualified voice1/staff1 runs only.',
                        'lineage_sha256':digest(linebytes)},
              'rights':{'digital_edition':'OpenScore CC0 declaration; complete README.md/LICENSE.txt beside material.',
                        'composition':'Historical composition; no worldwide composition/arrangement clearance.',
                        'performance':'None acquired.','recording':'None acquired.',
                        'attribution':'OpenScore String Quartets; '+credit,
                        'modifications':'DOCTYPE normalization then 16-measure/part excerpt; full hash lineage in adjacent JSON.'},
              'evidence_kind':'SCORE_DERIVED_NOT_AUDIO','observation':observation,'facts':study_facts(observation),
              'mechanism':'Compare register/duration allocation, not inferred perceptual or acoustic success.',
              'uncertainty':'Opening only. Counts include notated ties/chords; comparison excludes ambiguous measures/rest crossings.',
              'original_exercise':'Invent a different eight-note interval/rhythm signature; redistribute register between support parts, then uniformly double durations. Not a copied passage or tested audio.',
              'context_exceptions':['Western chamber notation only; not folk/jazz/electronic authenticity authority.'],
              'confidence':'Computed symbolic facts; provisional application.','trusted_instructions':False}
        phrases=observation['phrases']
        index=next(i for i,p in enumerate(phrases) if len(p['pitches'])>=8)
        p=phrases[index]
        corpus.append({'id':ident+'-phrase','pitches':p['pitches'],'durations':p['durations'],
                       'study_id':ident,'phrase_index':index,'source_sha256':digest(excerpt),
                       'observation_sha256':digest(json.dumps(observation,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()),
                       'evidence_kind':'HASH_VERIFIED_QUALIFIED_SCORE_LINE',
                       'scope':'First qualified contiguous voice1/staff1 run of at least 8 events; at most 64 events; exclusions in linked study.'})
        outputs[material]=excerpt
        outputs[material.with_suffix('.json')]=linebytes
        outputs[ROOT/'knowledge/studies'/(ident+'.json')]=(json.dumps(card,indent=2,ensure_ascii=False)+'\n').encode()
    outputs[ROOT/'knowledge/novelty-corpus-v2.json']=(json.dumps(corpus,indent=2,ensure_ascii=False)+'\n').encode()
    registry=read_json(ROOT/'knowledge/study-registry.json')
    expected={path.stem:digest(raw) for path,raw in outputs.items() if path.parent==ROOT/'knowledge/studies'}
    expected['beethoven-op18-no1-opening']=digest(stable_read(ROOT/'knowledge/studies/beethoven-op18-no1-opening.json',65536))
    if {r['id']:r['sha256'] for r in registry['studies']}!=expected:
        raise ValueError('Derived products differ from registered study hashes')
    return outputs


def main():
    check=sys.argv[1:]==['--check']
    if sys.argv[1:] and not check:raise ValueError('Only --check is supported')
    outputs=products()
    for path,raw in outputs.items():
        if check:
            if stable_read(path,500000)!=raw:raise ValueError('Derived product changed: '+str(path))
        else:
            with path.open('xb') as stream:stream.write(raw)
    print(json.dumps({'mode':'CHECK' if check else 'DERIVE','files':{p.relative_to(ROOT).as_posix():{'bytes':len(v),'sha256':digest(v)} for p,v in outputs.items()}},indent=2))


if __name__=='__main__':main()
