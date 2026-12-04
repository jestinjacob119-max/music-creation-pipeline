"""Task4 round1: pure notation and owned synthetic new-run boundaries, not audio."""
import copy
import json
from pathlib import Path
import shutil

import pytest

from music_pipeline import study
from music_pipeline import coordinator as c,finite_comparison as fc,specialist_workflow as wf
from music_pipeline.state import load_run
from test_cli import BRIEF,CHOICE

ROOT=Path(__file__).resolve().parents[1]


def note(step='C', *, voice='1'):
    return f'<note><pitch><step>{step}</step><octave>4</octave></pitch><duration>1</duration><voice>{voice}</voice></note>'


def divisions(value):
    return f'<attributes><divisions>{value}</divisions></attributes>'


def score(*measures):
    return ('<score-partwise><part id="P1">'+''.join(
        f'<measure number="{i}">{content}</measure>' for i,content in enumerate(measures,1)
    )+'</part></score-partwise>').encode()


def test_divisions_change_within_measure_qualified_durations_are_not_stale():
    raw=score(divisions(1)+note()+divisions(2)+note('D')+divisions(4)+note('E'))
    result=study.finite_observation(raw,measures=1)
    assert result['phrases'][0]['durations']==[1.0,.5,.25]
    # Deliberate legacy scalar interpretation stays separate and unchanged.
    assert [n['duration_quarters'] for n in study.read_musicxml(raw)['parts'][0]['notes']]==[1.0]*3


def test_divisions_after_first_note_does_not_apply_backwards():
    raw=score(note()+divisions(2)+note('D'))
    assert study.finite_observation(raw,measures=1)['phrases'][0]['durations']==[1.0,.5]
    assert [n['duration_quarters'] for n in study.read_musicxml(raw)['parts'][0]['notes']]==[.5,.5]


def test_divisions_last_change_is_inherited_by_following_measure():
    raw=score(divisions(1)+note()+divisions(2)+note('D'),note('E')+note('F'))
    phrase=study.finite_observation(raw,measures=2)['phrases'][0]
    assert phrase['measures']==['1','1','2','2']
    assert phrase['durations']==[1.0,.5,.5,.5]


@pytest.mark.parametrize('excluded_note',[note(voice='2'),note().replace('<pitch>','<chord/><pitch>'),note().replace('<pitch>','<grace/><pitch>')])
def test_divisions_inheritance_after_excluded_measure(excluded_note):
    raw=score(divisions(1)+excluded_note+divisions(2)+note('D'),note('E')+note('F'))
    phrases=study.finite_observation(raw,measures=2)['phrases']
    assert len(phrases)==1
    assert phrases[0]['measures']==['2','2']
    assert phrases[0]['durations']==[.5,.5]


@pytest.mark.parametrize('cursor',['backup','forward'])
def test_divisions_ambiguous_cursor_inheritance_waits_for_safe_reset(cursor):
    raw=score(divisions(1)+note()+f'<{cursor}><duration>1</duration></{cursor}>'+divisions(2)+note('D'),
              note('E')+note('F'),divisions(4)+note('G')+note('A'))
    phrases=study.finite_observation(raw,measures=3)['phrases']
    assert len(phrases)==1 and phrases[0]['measures']==['3','3']
    assert phrases[0]['durations']==[.25,.25]


@pytest.fixture
def corpus_fixture(tmp_path,monkeypatch):
    root=tmp_path/'project'
    shutil.copytree(ROOT/'knowledge',root/'knowledge')
    monkeypatch.setattr(fc,'ROOT',root)
    monkeypatch.setattr(c,'OUTPUT_ROOT',tmp_path)
    def forbidden(*args,**kwargs):raise AssertionError('No dependent inference before typed scope validation')
    monkeypatch.setattr(c,'request_choice',forbidden)
    monkeypatch.setattr(wf,'invoke',forbidden)
    path=root/'knowledge/novelty-corpus-v2.json'
    return path,json.loads(path.read_bytes())


BAD_SCOPES: list[object]=[False,None,{},[],7,'',' \t\n','é'*129,
            'First qualified contiguous voice2/staff1 run of at least 8 events; at most 64 events; exclusions in linked study.',
            'First qualified contiguous voice1/staff1 run of at least 2 events; at most 64 events; exclusions in linked study.']


@pytest.mark.parametrize('scope',BAD_SCOPES)
def test_scope_invalid_real_loader_and_candidates_before_publication(corpus_fixture,tmp_path,scope):
    path,rows=corpus_fixture
    rows[0]['scope']=scope
    path.write_text(json.dumps(rows))
    with pytest.raises(ValueError):fc.load_corpus()
    with pytest.raises(ValueError):c.new_run(BRIEF,tmp_path/'runs',stop_after='render',assisted=False)
    run_path=next((tmp_path/'runs').glob('request-*/run-*'))
    evidence=load_run(run_path)['evidence']
    assert 'comparison_snapshot' not in evidence and not evidence.get('specialist_jobs')
    assert not (run_path/'evidence/comparison-v1.json').exists()
    assert not list((run_path/'evidence').glob('*-reservation.json'))


@pytest.mark.parametrize('kind',['later','short'])
def test_scope_machine_checkable_first_minimum_selection_is_bound(corpus_fixture,tmp_path,kind):
    path,rows=corpus_fixture
    row=rows[0]
    card=json.loads((path.parent/'studies'/(row['study_id']+'.json')).read_bytes())
    phrases=card['observation']['phrases']
    index=next(i for i,p in enumerate(phrases) if
               (i>row['phrase_index'] and len(p['pitches'])>=8 if kind=='later' else len(p['pitches'])<8))
    row.update(phrase_index=index,pitches=phrases[index]['pitches'],durations=phrases[index]['durations'])
    path.write_text(json.dumps(rows))
    with pytest.raises(ValueError):fc.load_corpus()
    with pytest.raises(ValueError):c.new_run(BRIEF,tmp_path/'runs',stop_after='render',assisted=False)
    run_path=next((tmp_path/'runs').glob('request-*/run-*'))
    assert not (run_path/'evidence/comparison-v1.json').exists()
    assert not load_run(run_path)['evidence'].get('specialist_jobs')


def test_scope_valid_retained_rows_and_frozen_resume(corpus_fixture,tmp_path):
    path,original=corpus_fixture
    rows,receipts=fc.load_corpus()
    assert len(rows)==7 and sum(len(row['pitches']) for row in rows)==136
    assert [row['scope'] for row in rows[-2:]]==[row['scope'] for row in original]
    assert 'knowledge/novelty-corpus-v2.json' in receipts
    run=c.new_run(BRIEF,tmp_path/'runs',choices=CHOICE,stop_after='render',assisted=False)
    result=copy.deepcopy(run['evidence']['novelty'])
    original[0]['scope']=False
    path.write_text(json.dumps(original))
    assert c.resume(run['_path'],stop_after='render')['evidence']['novelty']==result
