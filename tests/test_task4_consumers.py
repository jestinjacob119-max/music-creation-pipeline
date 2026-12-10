"""Actual coordinator and protocol consumers; all runs and HTTP are owned synthetic."""
import copy
import hashlib
import json
from pathlib import Path
import shutil

import pytest
from music_pipeline import coordinator as c
from music_pipeline import knowledge
from music_pipeline.state import load_run, save_run
from test_cli import BRIEF, CHOICE
from test_local_model_reliability import local_http_fixture
from test_specialist_integration import replies

ROOT=Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def owned(tmp_path,monkeypatch):
    monkeypatch.setattr(c,'OUTPUT_ROOT',tmp_path)


def test_actual_new_candidates_frozen_and_unmarked_legacy(tmp_path,monkeypatch):
    from music_pipeline import finite_comparison as fc
    run=c.new_run(BRIEF,tmp_path/'runs',choices=CHOICE,stop_after='render')
    e=run['evidence']
    assert e['comparison_version']==1
    assert e['novelty']['algorithm_version']=='finite-single-edit-v1'
    assert e['novelty']['compared_items']==7
    assert e['novelty']['compared_events']==136
    assert e['novelty']['snapshot_sha256']==e['comparison_snapshot']['sha256']
    path=Path(run['_path'])
    before=(path/'state.json').read_bytes()
    def forbidden(*args,**kwargs):raise AssertionError('No live corpus read or inference on retained resume')
    monkeypatch.setattr(fc,'load_corpus',forbidden)
    monkeypatch.setattr(c,'request_choice',forbidden)
    assert c.resume(path,stop_after='render')['evidence']['novelty']==e['novelty']
    assert (path/'state.json').read_bytes()==before
    from music_pipeline.contracts import create_run
    old=tmp_path/'old';old.mkdir()
    legacy=c.resume(create_run(old,BRIEF),choices=CHOICE,stop_after='render')
    assert 'comparison_version' not in legacy['evidence']
    assert 'algorithm_version' not in legacy['evidence']['novelty']


@pytest.mark.parametrize('kind',['bytes','owner','missing','marker','bool','result','candidate','reference','dependency'])
def test_frozen_contradictions_stop_before_calls(tmp_path,monkeypatch,kind):
    run=c.new_run(BRIEF,tmp_path/'runs',choices=CHOICE,stop_after='render')
    e=run['evidence'];path=Path(run['_path']);ref=e['comparison_snapshot']
    snapshot=Path(ref['path'])
    if kind=='bytes':snapshot.write_bytes(snapshot.read_bytes()+b'\n')
    elif kind=='owner':
        v=json.loads(snapshot.read_bytes());v['owner']='other';snapshot.write_text(json.dumps(v));ref['sha256']=hashlib.sha256(snapshot.read_bytes()).hexdigest()
    elif kind=='missing':snapshot.unlink()
    elif kind=='marker':del e['comparison_version']
    elif kind=='bool':e['comparison_version']=True
    elif kind=='result':e['novelty']['compared_items']=0
    elif kind=='candidate':e['choice']['motif'][0]+=1
    elif kind=='reference':ref['path']=str(tmp_path/'elsewhere.json')
    else:e['comparison_snapshot']['sha256']='0'*64
    save_run(run)
    before=(path/'state.json').read_bytes()
    def forbidden(*args,**kwargs):raise AssertionError('Must fail before inference')
    monkeypatch.setattr(c,'request_choice',forbidden)
    with pytest.raises((ValueError,OSError)):c.resume(path,stop_after='render')
    assert (path/'state.json').read_bytes()==before


def test_snapshot_exists_before_durable_motif_reservation_and_survives_interrupt(tmp_path,monkeypatch):
    from music_pipeline import specialist_workflow as wf, finite_comparison as fc
    original=wf.invoke
    def interrupt(stage,run,target,settings,inputs):
        saved=load_run(Path(run['_path']))
        assert saved['evidence']['comparison_snapshot']['sha256']
        assert saved['evidence']['specialist_jobs']['motif']['reservation']['dependencies']['comparison_snapshot_sha256']==saved['evidence']['comparison_snapshot']['sha256']
        raise KeyboardInterrupt('Owned synthetic reservation interrupted')
    monkeypatch.setattr(wf,'invoke',interrupt)
    with pytest.raises(KeyboardInterrupt):c.new_run(BRIEF,tmp_path/'runs',stop_after='render',assisted=False)
    path=next((tmp_path/'runs').glob('request-*/run-*'))
    def forbidden(*args,**kwargs):raise AssertionError('No reroll or corpus renewal')
    monkeypatch.setattr(fc,'load_corpus',forbidden)
    monkeypatch.setattr(wf,'invoke',forbidden)
    with pytest.raises(ValueError,match='interrupted'):c.resume(path,stop_after='render')
    assert callable(original)


def test_actual_assisted_packets_and_hash_receipts_consume_both_works(tmp_path):
    brief={**BRIEF,'genre_or_tradition':'orchestral'}
    with local_http_fixture(replies()) as (endpoint,sent):
        run=c.new_run(brief,tmp_path/'runs',stop_after='render',endpoint=endpoint)
        assert len(sent)==5
        for index,ident in [(1,'hensel-sq7577795-opening'),(2,'schubert-sq7648382-opening')]:
            wire=json.loads(sent[index]['messages'][1]['content'])
            studies=wire['reference_data']['studies']
            item=next(s for s in studies if s['id']==ident)
            data=knowledge.retrieve_study(ident,style='orchestral',stage='plan' if index==1 else 'harmony')
            assert item['source']==data['source'] and item['rights']==data['rights']
            stage='plan' if index==1 else 'harmony'
            job=run['evidence']['specialist_jobs'][stage]
            target=Path(run['_path'])/job['owner']/'model-receipt.json'
            receipt=json.loads(target.read_bytes())
            assert json.loads(receipt['packet']['content'])==wire['reference_data']
            from music_pipeline import specialist_workflow as wf
            sources=wf.source_identity(stage,True)
            assert sources[data['source']['local_path']]==item['source']['sha256']
            assert job['reservation']['source_identity_sha256']==wf.digest(sources)
            assert hashlib.sha256(target.read_bytes()).hexdigest()==job['receipt_sha256']
        assert c.resume(run['_path'],stop_after='render')['revision']==run['revision']
        assert len(sent)==5


@pytest.mark.parametrize('kind',['missing','corrupt','duplicate','vector','oversize','provenance'])
def test_corpus_is_not_silently_empty_or_dropped(tmp_path,monkeypatch,kind):
    from music_pipeline import finite_comparison as fc
    root=tmp_path/'project';shutil.copytree(ROOT/'knowledge',root/'knowledge')
    monkeypatch.setattr(fc,'ROOT',root)
    path=root/'knowledge/novelty-corpus-v2.json'
    if kind=='missing':path.unlink()
    elif kind=='corrupt':path.write_text('{')
    elif kind=='oversize':path.write_bytes(b' '*1048577)
    else:
        rows=json.loads(path.read_bytes())
        if kind=='duplicate':rows.append(copy.deepcopy(rows[0]))
        elif kind=='vector':rows[0]['pitches'][0]+=1
        else:rows[0]['source_sha256']='0'*64
        path.write_text(json.dumps(rows))
    with pytest.raises((ValueError,OSError)):fc.load_corpus()


def test_valid_empty_distinct_from_unavailable(tmp_path,monkeypatch):
    from music_pipeline import finite_comparison as fc
    (tmp_path/'knowledge').mkdir()
    for n in ['novelty-corpus.json','novelty-corpus-v2.json']:(tmp_path/'knowledge'/n).write_text('[]')
    monkeypatch.setattr(fc,'ROOT',tmp_path)
    rows,receipts=fc.load_corpus()
    assert rows==[] and len(receipts)==2
