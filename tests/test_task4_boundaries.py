"""Adversarial finite data boundaries and owned synthetic packages."""
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil

import pytest
from music_pipeline import coordinator as c, finite_comparison as fc, knowledge
from music_pipeline.registered_study import verify_study, registry_cards
from music_pipeline.source_data import decode, stable_read
from music_pipeline.state import load_run
from test_cli import BRIEF, CHOICE
from test_specialist_integration import synthetic_engine

ROOT=Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def owned(tmp_path,monkeypatch):
    monkeypatch.setattr(c,'OUTPUT_ROOT',tmp_path)


@pytest.mark.parametrize('raw',[b'{"a":1,"a":2}',b'[NaN]',b'[Infinity]',b'"\\ud800"',
    b'['*18+b'0'+b']'*18,b'[true]'*2,b'"'+b'x'*16385+b'"',b'\xff',b'[10000000000001]'])
def test_bad_bounded_json(raw):
    with pytest.raises(ValueError):decode(raw)


@pytest.mark.parametrize('kind',['fifo','hardlink','symlink','intermediate','changed'])
def test_actual_stable_reader_refuses_shared_nonregular_and_changed(tmp_path,monkeypatch,kind):
    source=tmp_path/'source';source.write_bytes(b'owned fixture')
    target=tmp_path/'target'
    if kind=='fifo':os.mkfifo(target)
    elif kind=='hardlink':os.link(source,target)
    elif kind=='symlink':target.symlink_to(source)
    elif kind=='intermediate':
        d=tmp_path/'data';d.mkdir();(d/'file').write_bytes(b'fixture')
        alias=tmp_path/'alias';alias.symlink_to(d,target_is_directory=True);target=alias/'file'
    else:
        target.write_bytes(b'fixture')
        from music_pipeline import owned_records
        original=owned_records.identity
        count=[0]
        def changed(stat):
            count[0]+=1
            return original(stat)+(count[0],)
        monkeypatch.setattr(owned_records,'identity',changed)
    with pytest.raises((ValueError,OSError)):stable_read(target,65536)


@pytest.mark.parametrize('kind',['source','lineage','notice','facts','rights','identity'])
def test_actual_new_study_tampering_fails_even_with_card_registry_rehash(tmp_path,kind):
    shutil.copytree(ROOT/'knowledge',tmp_path/'knowledge')
    ident='hensel-sq7577795-opening'
    path=tmp_path/'knowledge/studies'/(ident+'.json')
    data=json.loads(path.read_bytes())
    material=tmp_path/data['source']['local_path']
    if kind=='source':material.write_bytes(material.read_bytes()+b'\n')
    elif kind=='lineage':material.with_suffix('.json').write_bytes(material.with_suffix('.json').read_bytes()+b'\n')
    elif kind=='notice':(material.parent/'LICENSE.txt').write_text('not the complete notice')
    elif kind=='facts':data['facts'][0]='invented numeric observation'
    elif kind=='rights':data['rights']['composition']='worldwide clearance'
    else:data['source']['title']='another work'
    with pytest.raises(ValueError):verify_study(data,ident,tmp_path)


@pytest.mark.parametrize('kind',['missing','duplicate','bool','extra','alias'])
def test_exact_registry_distinguishes_absent_and_aliases(tmp_path,kind):
    directory=tmp_path/'studies';directory.mkdir()
    path=directory/'fixture.json';path.write_bytes(b'{}')
    rows=[{'id':'fixture','sha256':hashlib.sha256(b'{}').hexdigest()}]
    if kind=='missing':path.unlink()
    elif kind=='duplicate':rows*=2
    elif kind=='extra':(directory/'extra.json').write_bytes(b'{}')
    elif kind=='alias':rows[0]['id']='Fixture'
    registry=tmp_path/'registry';registry.write_text(json.dumps({'schema_version':True if kind=='bool' else 1,'studies':rows}))
    with pytest.raises((ValueError,OSError)):registry_cards(directory,registry)


def test_unavailable_actual_candidates_stops_before_inference_reservation(tmp_path,monkeypatch):
    root=tmp_path/'project';(root/'knowledge').mkdir(parents=True)
    monkeypatch.setattr(fc,'ROOT',root)
    def forbidden(*args,**kwargs):raise AssertionError('No model calls for unavailable corpus')
    monkeypatch.setattr(c,'request_choice',forbidden)
    with pytest.raises(FileNotFoundError):c.new_run(BRIEF,tmp_path/'runs',stop_after='render',assisted=False)
    path=next((tmp_path/'runs').glob('request-*/run-*'))
    assert not load_run(path)['evidence'].get('specialist_jobs')
    assert not list((path/'evidence').glob('*-reservation.json'))


def test_owned_live_mutation_after_snapshot_does_not_retune_resume(tmp_path,monkeypatch):
    root=tmp_path/'project';shutil.copytree(ROOT/'knowledge',root/'knowledge')
    monkeypatch.setattr(fc,'ROOT',root)
    run=c.new_run(BRIEF,tmp_path/'runs',choices=CHOICE,stop_after='render',assisted=False)
    retained=copy.deepcopy(run['evidence']['novelty'])
    material=root/'knowledge/sources/openscore-string-quartets/hensel-sq7577795-opening.musicxml'
    material.write_bytes(material.read_bytes()+b'\n')
    assert c.resume(run['_path'],stop_after='render')['evidence']['novelty']==retained
    with pytest.raises(ValueError):c.new_run(BRIEF,tmp_path/'other',choices=CHOICE,stop_after='render',assisted=False)


def test_synthetic_package_exact_four_files_links_external_comparison(tmp_path,monkeypatch):
    synthetic_engine(monkeypatch)
    run=c.new_run(BRIEF,tmp_path/'runs',choices=CHOICE)
    package=Path(run['evidence']['preview'])
    assert {p.name for p in package.iterdir()}=={'music.wav','Description.md','Tags.md','production.json'}
    production=json.loads((package/'production.json').read_bytes())
    linked=production['provenance']['finite_comparison']
    assert linked['result']==run['evidence']['novelty']
    assert linked['snapshot']==run['evidence']['comparison_snapshot']
    assert not Path(linked['snapshot']['path']).is_relative_to(package)
    assert not run['evidence']['audition_approved']


def test_registered_inapplicable_card_corruption_not_omitted(tmp_path,monkeypatch):
    shutil.copytree(ROOT/'knowledge/studies',tmp_path/'studies')
    shutil.copyfile(ROOT/'knowledge/study-registry.json',tmp_path/'registry')
    monkeypatch.setattr(knowledge,'STUDIES_DIR',tmp_path/'studies')
    monkeypatch.setattr(knowledge,'STUDY_REGISTRY_FILE',tmp_path/'registry')
    (tmp_path/'studies/hensel-sq7577795-opening.json').write_text('{}')
    with pytest.raises(ValueError):knowledge.build_context('lyrics','folk')
