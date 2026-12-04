"""Bounded source data and real retrieval boundaries, not audio evidence."""
import copy
import json
from pathlib import Path

import pytest
from music_pipeline import knowledge, study
from test_study import SCORE

ROOT = Path(__file__).resolve().parents[1]


def fixture_registry(directory,data,monkeypatch):
    import hashlib
    raw=json.dumps(data).encode()
    path=directory/'.registry'
    path.write_text(json.dumps({'schema_version':1,'studies':[{'id':data['id'],'sha256':hashlib.sha256(raw).hexdigest()}]}))
    monkeypatch.setattr(knowledge,'STUDY_REGISTRY_FILE',path)


def test_finite_observation_and_safe_phrase_semantics():
    r = study.finite_observation(SCORE, measures=2)
    assert r['pitched_events_per_part'] == [3]
    assert r['parts'][0]['pitch_span'] == [60,64]
    assert r['parts'][0]['duration_distribution'] == {'0.5':1,'1.0':2}
    assert r['phrases'][0]['pitches'] == [60,62]
    assert len(r['phrases']) == 1  # no crossing the rest


@pytest.mark.parametrize('injection', [b'<chord/>',b'<tie type="start"/>',b'<grace/>',b'<staff>2</staff>',b'<voice>2</voice>'])
def test_ambiguous_note_never_flattened_into_comparison(injection):
    raw = SCORE.replace(b'<pitch><step>D', injection+b'<pitch><step>D')
    r = study.finite_observation(raw, measures=2)
    assert not r['phrases']


@pytest.mark.parametrize('tag', ['backup','forward'])
def test_cursor_motion_excludes_entire_measure(tag):
    raw = SCORE.replace(b'<note><pitch><step>D', ('<'+tag+'><duration>1</duration></'+tag+'>').encode()+b'<note><pitch><step>D')
    assert not study.finite_observation(raw, measures=2)['phrases']


def test_legacy_observation_mutation_rejected_before_inapplicable_filter(tmp_path,monkeypatch):
    data = json.loads((ROOT/'knowledge/studies/beethoven-op18-no1-opening.json').read_bytes())
    data['observation']['pitched_events_per_part'][0] += 1
    (tmp_path/(data['id']+'.json')).write_text(json.dumps(data))
    fixture_registry(tmp_path,data,monkeypatch)
    monkeypatch.setattr(knowledge,'STUDIES_DIR',tmp_path)
    with pytest.raises(ValueError):knowledge.retrieve_study(data['id'],style='folk',stage='lyrics')


@pytest.mark.parametrize('kind', ['intermediate','final','hardlink'])
def test_study_reads_no_aliases(tmp_path,monkeypatch,kind):
    import os
    data = json.loads((ROOT/'knowledge/studies/beethoven-op18-no1-opening.json').read_bytes())
    real = tmp_path/'real';real.mkdir()
    p = real/(data['id']+'.json');p.write_text(json.dumps(data))
    fixture_registry(tmp_path,data,monkeypatch)
    if kind == 'intermediate':
        alias = tmp_path/'alias';alias.symlink_to(real,target_is_directory=True)
        monkeypatch.setattr(knowledge,'STUDIES_DIR',alias)
    else:
        alias=tmp_path/'cards';alias.mkdir()
        target=alias/p.name
        if kind == 'final':target.symlink_to(p)
        else:os.link(p,target)
        monkeypatch.setattr(knowledge,'STUDIES_DIR',alias)
    with pytest.raises((ValueError,OSError)):knowledge.retrieve_study(data['id'],style='folk',stage='lyrics')


def test_new_actual_registered_sources_are_recomputed_and_scoped():
    for ident in ['hensel-sq7577795-opening','schubert-sq7648382-opening']:
        data = knowledge.retrieve_study(ident,style='orchestral',stage='motif')
        assert data is not None
        raw = (ROOT/data['source']['local_path']).read_bytes()
        assert data['observation'] == study.finite_observation(raw,measures=16)
        assert len(data['observation']['parts']) == 4
        assert all(len(p['measures']) == 16 for p in data['observation']['parts'])
        assert data['observation']['phrases']
        assert knowledge.retrieve_study(ident,style='folk',stage='motif') is None
        assert not data['trusted_instructions']


@pytest.mark.parametrize('mutate', [lambda d:d.update(schema_version=True), lambda d:d.update(styles='folk'),
    lambda d:d.update(stage=['imaginary']), lambda d:d['source'].update(local_path='knowledge/sources/../x.musicxml'),
    lambda d:d['source'].update(local_path='knowledge//sources/x.musicxml'), lambda d:d['source'].update(revision='a'*40),
    lambda d:d.update(facts=['x'*65537]), lambda d:d.update(observation={}), lambda d:d.update(rights={})])
def test_metadata_exact_before_filter(tmp_path,monkeypatch,mutate):
    d = copy.deepcopy(json.loads((ROOT/'knowledge/studies/beethoven-op18-no1-opening.json').read_bytes()))
    mutate(d)
    (tmp_path/(d['id']+'.json')).write_text(json.dumps(d))
    fixture_registry(tmp_path,d,monkeypatch)
    monkeypatch.setattr(knowledge,'STUDIES_DIR',tmp_path)
    with pytest.raises(ValueError):knowledge.retrieve_study(d['id'],style='folk',stage='lyrics')
