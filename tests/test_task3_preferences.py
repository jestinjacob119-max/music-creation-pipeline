"""Frozen preference protocol fixtures; never native or listener qualification."""
import copy
import hashlib
import json
from pathlib import Path

import pytest

from music_pipeline import coordinator as c, learning
from music_pipeline.contracts import create_run
from music_pipeline.state import load_run, save_run
from test_cli import BRIEF, CHOICE
from test_local_model_reliability import local_http_fixture
from test_specialist_integration import replies
from test_task3_learning import feedback


@pytest.fixture(autouse=True)
def owned(tmp_path, monkeypatch):
    monkeypatch.setattr(c, 'OUTPUT_ROOT', tmp_path)


def test_frozen_selection_before_first_reservation_and_actual_plan_input(tmp_path, monkeypatch):
    from music_pipeline import specialist_workflow as wf
    event = learning.record_feedback(tmp_path/'Feedback', feedback())
    raw = Path(event['record_path']).read_bytes()
    invoke = wf.invoke

    def checked(stage, run, target, settings, inputs):
        saved = load_run(Path(run['_path']))
        snapshot = saved['evidence']['preference_snapshot']
        frozen = json.loads(Path(snapshot['path']).read_bytes())
        assert frozen['selection']['event_sha256'] == {event['id']:hashlib.sha256(raw).hexdigest()}
        assert frozen['owner'] == run['_path']
        assert saved['evidence']['specialist_jobs'][stage]['reservation']['dependencies']['preference_snapshot_sha256'] == snapshot['sha256']
        return invoke(stage, run, target, settings, inputs)

    monkeypatch.setattr(wf, 'invoke', checked)
    with local_http_fixture(replies()) as (endpoint, sent):
        run = c.new_run(BRIEF,tmp_path/'runs',stop_after='render',endpoint=endpoint,assisted=False)
        e = run['evidence']
        assert e['preference_snapshot_version'] == 1
        assert e['motif_original_choice'] == CHOICE
        assert e['choice']['rhythm_id'] == 'spacious_quarters'
        assert json.loads(sent[1]['messages'][1]['content'])['prior_choice'] == e['choice']
        assert e['choice_origin']['base_choice_sha256'] == c._data_digest(CHOICE)
        assert e['choice_origin']['effective_choice_sha256'] == c._data_digest(e['choice'])
        path = Path(run['_path'])
        before = {p:(p.read_bytes(),p.stat().st_mtime_ns) for p in path.rglob('*') if p.is_file()}
        Path(event['record_path']).unlink()
        learning.record_feedback(tmp_path/'Feedback',{**feedback(),'value':'syncopated'})
        again = c.resume(path,stop_after='render')
        assert again['evidence']['choice'] == e['choice'] and len(sent) == 5
        assert all((p.read_bytes(),p.stat().st_mtime_ns)==v for p,v in before.items())


def test_empty_selection_frozen_across_later_events(tmp_path):
    with local_http_fixture(replies()) as (endpoint, sent):
        run = c.new_run(BRIEF,tmp_path/'runs',stop_after='render',endpoint=endpoint,assisted=False)
        frozen = json.loads(Path(run['evidence']['preference_snapshot']['path']).read_bytes())
        assert frozen['selection']['event_ids'] == []
        learning.record_feedback(tmp_path/'Feedback',feedback())
        assert c.resume(run['_path'],stop_after='render')['evidence']['choice'] == CHOICE
        assert len(sent) == 5


@pytest.mark.parametrize('kind', ['bytes','missing','marker','bool-marker','owner','dependency','choice','linkage'])
def test_tampered_snapshot_stops_before_calls(tmp_path,kind):
    with local_http_fixture(replies()) as (endpoint,sent):
        run = c.new_run(BRIEF,tmp_path/'runs',stop_after='render',endpoint=endpoint,assisted=False)
        path = Path(run['_path']); e = run['evidence']; snapshot = Path(e['preference_snapshot']['path'])
        if kind == 'bytes':snapshot.write_bytes(snapshot.read_bytes()+b'\n')
        elif kind == 'missing':snapshot.unlink()
        elif kind == 'marker':del e['preference_snapshot_version']
        elif kind == 'bool-marker':e['preference_snapshot_version'] = True
        elif kind == 'owner':e['preference_snapshot']['path'] = str(tmp_path/'other.json')
        elif kind == 'dependency':e['specialist_jobs']['motif']['reservation']['dependencies']['preference_snapshot_sha256'] = '0'*64
        elif kind == 'choice':e['choice']['development'] = 'augment'
        else:del e['preference_snapshot']
        save_run(run)
        before = (path/'state.json').read_bytes()
        with pytest.raises((ValueError,OSError)):
            c.resume(path,stop_after='render')
        assert len(sent) == 5
        assert (path/'state.json').read_bytes() == before


def test_supplied_and_legacy_do_not_read_or_apply_feedback(tmp_path,monkeypatch):
    def forbidden(*args,**kwargs):raise AssertionError('No live history selection on disabled/legacy path')
    monkeypatch.setattr(learning, 'load_history', forbidden)
    supplied = c.new_run(BRIEF,tmp_path/'supplied',choices=CHOICE,stop_after='render')
    assert supplied['evidence']['choice'] == CHOICE
    assert supplied['evidence']['choice_origin']['preference_application'] == 'disabled_explicit_choice'
    root = tmp_path/'legacy';root.mkdir();path = create_run(root,BRIEF)
    with local_http_fixture(replies()[:1]) as (endpoint,sent):
        # Unmarked historical path has no specialist or plan semantics added here.
        legacy = c.resume(path,stop_after='render',endpoint=endpoint,assisted=False)
        assert len(sent) == 1 and legacy['evidence']['choice'] == CHOICE
        assert 'preference_snapshot_version' not in legacy['evidence']


def test_snapshot_validation_is_no_inference_at_approval(tmp_path,monkeypatch):
    run = c.new_run(BRIEF,tmp_path/'runs',choices=CHOICE,stop_after='render')
    assert 'preference_snapshot' in run['evidence']
    # All raw model text stays separate: snapshot contains only identities/typed values.
    frozen = Path(run['evidence']['preference_snapshot']['path']).read_text()
    assert 'reason' not in frozen and 'approved_by' not in frozen
    original = copy.deepcopy(run['evidence']['preference_snapshot'])
    assert original['sha256'] == hashlib.sha256(frozen.encode()).hexdigest()


def test_checkpoint_survives_interrupt_before_motif_without_reselection(tmp_path,monkeypatch):
    from music_pipeline import specialist_workflow as wf
    event=learning.record_feedback(tmp_path/'Feedback',feedback())
    original=wf.ensure
    def interrupt(*args,**kwargs):raise KeyboardInterrupt('synthetic checkpoint interruption before reservation')
    with monkeypatch.context() as scoped:
        scoped.setattr(wf,'ensure',interrupt)
        with pytest.raises(KeyboardInterrupt):c.new_run(BRIEF,tmp_path/'runs',stop_after='render',assisted=False)
    path=next((tmp_path/'runs').glob('request-*/run-*'))
    snapshot=load_run(path)['evidence']['preference_snapshot']
    Path(event['record_path']).unlink()
    learning.record_feedback(tmp_path/'Feedback',{**feedback(),'value':'syncopated'})
    with local_http_fixture(replies()) as (endpoint,sent):
        result=c.resume(path,stop_after='render',endpoint=endpoint)
        assert len(sent)==5 and result['evidence']['choice']['rhythm_id']=='spacious_quarters'
        assert result['evidence']['preference_snapshot']==snapshot
    assert callable(original)


def test_explicit_choices_cannot_change_frozen_native_checkpoint_mode(tmp_path,monkeypatch):
    from music_pipeline import specialist_workflow as wf
    def interrupt(*args,**kwargs):raise KeyboardInterrupt('synthetic checkpoint interruption')
    with monkeypatch.context() as scoped:
        scoped.setattr(wf,'ensure',interrupt)
        with pytest.raises(KeyboardInterrupt):c.new_run(BRIEF,tmp_path/'runs',stop_after='render',assisted=False)
    path=next((tmp_path/'runs').glob('request-*/run-*'));before=(path/'state.json').read_bytes()
    with pytest.raises(ValueError):c.resume(path,choices=CHOICE,stop_after='render')
    assert (path/'state.json').read_bytes()==before
