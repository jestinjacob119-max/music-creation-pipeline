"""Synthetic contract fixtures; these records are not listener evidence."""
import hashlib
import json
import os
from pathlib import Path
from unittest.mock import patch
from typing import Any

import pytest

from music_pipeline import learning

LABEL = 'SYNTHETIC CONTRACT FIXTURE - NOT A LISTENER'


def feedback(**updates: Any) -> dict:
    return dict(source='technical', by=LABEL, genre_or_tradition='folk', decision='rhythm_id',
                value='spacious_quarters', approved=True, reason=LABEL, **updates)


@pytest.fixture
def store(tmp_path, monkeypatch):
    from music_pipeline import coordinator
    monkeypatch.setattr(coordinator, 'OUTPUT_ROOT', tmp_path)
    return tmp_path/'feedback'


def test_input_strict_schema_and_scalar_boundaries(store):
    cases: list[dict[str, Any]] = [{'source':[]}, {'decision':[]}, {'value':{}}, {'approved':1}, {'by':'bad\n'},
                    {'reason':'x'*2001}, {'extra':'command'}, {'by':'\x85'}, {'value':float('nan')}]
    for changes in cases:
        row = {**feedback(), **changes}
        with pytest.raises(ValueError):
            learning.record_feedback(store, row)
    event = learning.record_feedback(store, {**feedback(), 'by':'தமிழ் இசை'})
    assert event['by'] == 'தமிழ் இசை'


def test_all_history_is_validated_before_sort_or_filter(store):
    event = learning.record_feedback(store, feedback())
    rows: list[Any] = [None, [], {}, {**event,'source':'model'}, {**event,'created_at':'2026-01-01'},
                {**event,'created_at':'NaN'}, {**event,'id':'not-a-uuid'},
                {**event,'record_path':'/wrong/feedback-'+event['id']+'.json'},
                {**event,'model_retraining':0}, {**event,'decision':[]}, {**event,'approved':1}]
    for row in rows:
        with pytest.raises(ValueError):
            learning.choose_preferences({'genre_or_tradition':'unmatched'}, [row, event])
    with pytest.raises(ValueError):
        learning.choose_preferences({'genre_or_tradition':'folk'}, [event,event])
    with pytest.raises(ValueError):
        learning.choose_preferences({}, [event]*1001)


def test_policy_scope_approval_test_and_lock(store):
    rows = [learning.record_feedback(store, {**feedback(), **changes}) for changes in (
        {}, {'approved':False,'value':'syncopated'}, {'genre_or_tradition':'jazz','value':'syncopated'},
        {'source':'test','value':'syncopated'})]
    selection = learning.choose_preferences({'genre_or_tradition':'folk'}, rows)
    assert selection['values'] == {'rhythm_id':'spacious_quarters'}
    assert selection['event_ids'] == [rows[0]['id']]
    assert learning.choose_preferences({'genre_or_tradition':'folk','_user_locked_rhythm_id':'syncopated'}, rows)['values'] == {}
    assert learning.choose_preferences({'genre_or_tradition':'folk'}, rows, allow_test_events=True)['values']['rhythm_id'] == 'syncopated'


def test_exclusive_collision_never_overwrites(store):
    event = learning.record_feedback(store, feedback())
    path = Path(event['record_path']); before = path.read_bytes()
    with patch.object(learning.uuid, 'uuid4', return_value=type('UUID', (), {'hex':event['id']})()):
        with pytest.raises(FileExistsError):
            learning.record_feedback(store, {**feedback(),'reason':'collision'})
    assert path.read_bytes() == before


@pytest.mark.parametrize('case', ['duplicate-key','oversize','hardlink','symlink','parent-link','bad-path','bad-name'])
def test_loaded_record_boundaries(store, case):
    event = learning.record_feedback(store, feedback())
    path = Path(event['record_path'])
    if case == 'duplicate-key':path.write_text(path.read_text().replace('"source":', '"source":"human", "source":'))
    elif case == 'oversize':path.write_bytes(b' '*32769)
    elif case == 'hardlink':os.link(path, store/'feedback-alias.json')
    elif case == 'symlink':path.rename(store/'original');path.symlink_to(store/'original')
    elif case == 'parent-link':
        alias = store.parent/'alias';alias.symlink_to(store, target_is_directory=True);store = alias
    elif case == 'bad-path':
        event['record_path'] = str(store/'other.json');path.write_text(json.dumps(event))
    else:path.rename(store/'feedback-invalid.json')
    with pytest.raises((ValueError,OSError)):
        learning.load_history(store)


def test_raw_identities_are_actual_bytes(store):
    event = learning.record_feedback(store, feedback())
    path = Path(event['record_path'])
    path.write_text(json.dumps(event, ensure_ascii=False, separators=(',',':')))
    history = learning.load_history(store)
    selected = learning.choose_preferences({'genre_or_tradition':'folk'}, history)
    assert selected['event_sha256'] == {event['id']:hashlib.sha256(path.read_bytes()).hexdigest()}
