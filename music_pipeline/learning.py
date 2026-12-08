"""Attributable bounded preference adaptation, never foundation-model retraining."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import unicodedata
import uuid

from .delivery import _open_directory
from .engines.instrumental import RHYTHMS
from .owned_records import publish_record, read_record, strict_json

MAX_RECORD_BYTES = 32768
MAX_EVENTS = 1000
INPUT_FIELDS = {'source','by','genre_or_tradition','decision','value','approved','reason'}
EVENT_FIELDS = INPUT_FIELDS | {'id','created_at','model_retraining','record_path'}
ALLOWED = {'rhythm_id':set(RHYTHMS), 'development':{'fragment','augment','octave_return'}}
POLICY = 'approved-matching-genre-nontest-qualified-unlocked-v1; technical-is-not-human-acceptance'


class History(list):
    """List-compatible API with raw identities, not additional persisted event keys."""
    def __init__(self):
        super().__init__()
        self.raw_sha256 = {}


def _text(value, limit=2000):
    if (type(value) is not str or not 1 <= len(value) <= limit or not value.strip() or
            any(unicodedata.category(c) in {'Cc','Cs'} for c in value)):
        raise ValueError('Bounded nonempty feedback text without controls required')
    return value


def _validate_input(row):
    if type(row) is not dict or set(row) != INPUT_FIELDS:
        raise ValueError('Exact feedback input fields required')
    if type(row['source']) is not str or row['source'] not in {'human','technical','test'}:
        raise ValueError('An explicit attributable feedback source is required')
    for key in ('by','genre_or_tradition','reason'):
        _text(row[key])
    if (type(row['decision']) is not str or row['decision'] not in ALLOWED or
            type(row['value']) is not str or row['value'] not in ALLOWED[row['decision']]):
        raise ValueError('Only qualified musical preference values are permitted')
    if type(row['approved']) is not bool:
        raise ValueError('Explicit approval flag required')


def _validate_event(row):
    from .coordinator import _owned
    if type(row) is not dict or set(row) != EVENT_FIELDS:
        raise ValueError('Exact historical feedback fields required')
    _validate_input({k:row[k] for k in INPUT_FIELDS})
    if type(row['id']) is not str or not re.fullmatch('[0-9a-f]{32}', row['id']) or uuid.UUID(hex=row['id']).version != 4:
        raise ValueError('Malformed feedback UUID')
    if row['model_retraining'] is not False:
        raise ValueError('Feedback is not model retraining')
    timestamp = _text(row['created_at'], 64)
    try:
        parsed = datetime.fromisoformat(timestamp)
    except ValueError as exc:
        raise ValueError('Invalid feedback timestamp') from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError('Timezone-aware feedback timestamp required')
    value = _text(row['record_path'], 4096)
    path = _owned(value)
    if str(path) != value or path.name != 'feedback-'+row['id']+'.json':
        raise ValueError('Inconsistent canonical feedback record_path')
    if len((json.dumps(row,ensure_ascii=False,allow_nan=False,sort_keys=True,indent=2)+'\n').encode()) > MAX_RECORD_BYTES:
        raise ValueError('Feedback record exceeds byte limit')
    return parsed


def record_feedback(store, feedback):
    from .coordinator import _owned, _mkdir, _lease
    _validate_input(feedback)
    store = _owned(store)
    _mkdir(store)
    event = dict(feedback, id=uuid.uuid4().hex, created_at=datetime.now(timezone.utc).isoformat(), model_retraining=False)
    path = store/('feedback-'+event['id']+'.json')
    event['record_path'] = str(path)
    _validate_event(event)
    with _lease(store):
        if len(load_history(store))>=MAX_EVENTS:
            raise ValueError('Feedback history cap is 1000 events')
        publish_record(path, event,limit=MAX_RECORD_BYTES)  # O_EXCL: never replace evidence.
    return event


def choose_preferences(brief, history, *, allow_test_events=False):
    if not isinstance(history, list) or len(history) > MAX_EVENTS or type(allow_test_events) is not bool:
        raise ValueError('Bounded feedback history and explicit selection policy required')
    if type(brief) is not dict:
        raise ValueError('Explicit preference scope required')
    dated = []; seen = set()
    for row in history:  # Validate ALL rows before sorting, filtering, or looking up values.
        timestamp = _validate_event(row)
        if row['id'] in seen:
            raise ValueError('Duplicate feedback ID')
        seen.add(row['id']); dated.append((timestamp,row['id'],row))
    values = {}; ids = []; sources = {}; hashes = {}
    for _, identifier, row in sorted(dated, key=lambda item:(item[0],item[1])):
        if row['source'] == 'test' and not allow_test_events:
            continue
        if row['approved'] is not True or row['genre_or_tradition'] != brief.get('genre_or_tradition'):
            continue
        key = row['decision']
        if '_user_locked_'+key in brief:
            continue
        values[key] = row['value']; ids.append(identifier); sources[identifier] = row['source']
        if isinstance(history, History):
            hashes[identifier] = history.raw_sha256[identifier]
    return {'values':values, 'event_ids':ids, 'event_sha256':hashes, 'event_sources':sources,
            'model_retraining':False, 'scope':brief.get('genre_or_tradition'), 'policy':POLICY}


def load_history(store):
    from .coordinator import _owned
    store = _owned(store)
    try:
        directory = _open_directory(store)
    except FileNotFoundError:
        return History()
    rows = History()
    try:
        names: list[str] = []
        with os.scandir(directory) as entries:
            for entry in entries:
                if entry.name.startswith('feedback-'):
                    if len(names) >= MAX_EVENTS:
                        raise ValueError('Feedback history exceeds 1000 records')
                    names.append(entry.name)
        aliases = set()
        for name in sorted(names):
            raw, st = read_record(store/name, MAX_RECORD_BYTES)
            row = strict_json(raw)
            _validate_event(row)
            if row['record_path'] != str(store/name) or row['id'] in rows.raw_sha256:
                raise ValueError('Feedback file/ID/owner identity mismatch')
            alias = (st.st_dev,st.st_ino)
            if alias in aliases:
                raise ValueError('Duplicate feedback alias')
            aliases.add(alias)
            rows.append(row); rows.raw_sha256[row['id']] = hashlib.sha256(raw).hexdigest()
        # Revalidate exact bytes after the complete bounded inventory read.
        for row in rows:
            raw, _ = read_record(row['record_path'], MAX_RECORD_BYTES)
            if hashlib.sha256(raw).hexdigest() != rows.raw_sha256[row['id']]:
                raise ValueError('Feedback changed during history read')
        current = _open_directory(store)
        try:
            before=os.fstat(directory); after=os.fstat(current)
            if (before.st_dev,before.st_ino)!=(after.st_dev,after.st_ino):
                raise ValueError('Feedback store identity changed')
            observed: list[str]=[]
            with os.scandir(current) as entries:
                for entry in entries:
                    if entry.name.startswith('feedback-'):
                        if len(observed)>=MAX_EVENTS:raise ValueError('Feedback history exceeds cap')
                        observed.append(entry.name)
            if sorted(observed)!=sorted(names):raise ValueError('Feedback inventory changed during read')
        finally:os.close(current)
    finally:
        os.close(directory)
    return rows


def apply_preferences(choice, selection):
    from .engines.instrumental import validate_choice
    frozen = validate_choice(choice)
    if type(selection) is not dict or type(selection.get('values')) is not dict:
        raise ValueError('Qualified preference selection required')
    for key, value in selection['values'].items():
        if key not in ALLOWED or type(value) is not str or value not in ALLOWED[key]:
            raise ValueError('Unqualified preference override')
    return validate_choice({**frozen, **selection['values']})


def freeze_preferences(run, *, explicit=False):
    """CANDIDATES checkpoint, under coordinator lease, before ANY motif reservation."""
    from .coordinator import _data_digest, _output_root
    from .state import save_run
    if run['evidence'].get('preference_snapshot_version') != 1:
        return None
    if 'preference_snapshot' in run['evidence']:
        return validate_snapshot(run)
    path = Path(run['_path'])/'evidence/preferences-v1.json'
    # An orphan snapshot is evidence of an interrupted checkpoint, not authority to reselect.
    try:
        read_record(path, 1048576)
    except FileNotFoundError:
        pass
    else:
        raise ValueError('Orphan preference snapshot; explicit recovery required')
    history = History() if explicit else load_history(_output_root()/'Feedback')
    selection = choose_preferences(run['brief'], history)
    value = {'schema_version':1, 'owner':run['_path'], 'brief_sha256':_data_digest(run['brief']),
             'mode':'disabled_explicit_choice' if explicit else 'selected', 'selection':selection}
    checksum = publish_record(path, value,limit=1048576)
    run['evidence']['preference_snapshot'] = {'path':str(path),'sha256':checksum,'mode':value['mode']}
    save_run(run)
    return validate_snapshot(run)


def validate_snapshot(run):
    from .coordinator import _data_digest
    from .run_policy import validate
    validate(run)
    e = run['evidence']; path = Path(run['_path'])/'evidence/preferences-v1.json'
    reference = e.get('preference_snapshot')
    if e.get('preference_snapshot_version') is None:
        if reference is not None or path.exists():
            raise ValueError('Preference snapshot marker missing')
        return None
    if reference is None:
        if (run['state'] not in {'NEEDS_BRIEF','CAPABILITY_CHECK','RESEARCH','PLAN','CANDIDATES'} or
                e.get('specialist_jobs') or e.get('motif_job') or path.exists()):
            raise ValueError('Missing frozen preference snapshot before dependent work')
        return None
    if (type(reference) is not dict or set(reference) != {'path','sha256','mode'} or
            reference['path'] != str(path)):
        raise ValueError('Invalid preference snapshot owner/reference')
    raw, _ = read_record(path, 1048576)
    value = strict_json(raw)
    if (type(value) is not dict or set(value) != {'schema_version','owner','brief_sha256','mode','selection'} or
            type(value['schema_version']) is not int or value['schema_version'] != 1 or
            value['owner'] != run['_path'] or value['brief_sha256'] != _data_digest(run['brief']) or
            type(value['mode']) is not str or value['mode'] not in {'selected','disabled_explicit_choice'} or value['mode'] != reference['mode'] or
            hashlib.sha256(raw).hexdigest() != reference['sha256']):
        raise ValueError('Preference snapshot bytes/owner/policy mismatch')
    selection = value['selection']
    keys = {'values','event_ids','event_sha256','event_sources','model_retraining','scope','policy'}
    if (type(selection) is not dict or set(selection) != keys or selection['policy'] != POLICY or
            selection['scope'] != run['brief']['genre_or_tradition'] or selection['model_retraining'] is not False or
            type(selection['event_ids']) is not list or len(selection['event_ids']) > MAX_EVENTS or
            type(selection['event_sha256']) is not dict or type(selection['event_sources']) is not dict):
        raise ValueError('Malformed frozen preference selection')
    ids = selection['event_ids']
    if any(type(i) is not str or not re.fullmatch('[0-9a-f]{32}', i) for i in ids) or len(set(ids)) != len(ids):
        raise ValueError('Malformed frozen event identities')
    if set(ids) != set(selection['event_sha256']) or set(ids) != set(selection['event_sources']):
        raise ValueError('Frozen raw hash/source inventory mismatch')
    for i in ids:
        h = selection['event_sha256'][i]; source = selection['event_sources'][i]
        if type(h) is not str or not re.fullmatch('[0-9a-f]{64}', h) or type(source) is not str or source not in {'human','technical'}:
            raise ValueError('Invalid frozen feedback hash/source')
    values = selection['values']
    if type(values) is not dict or any(type(k) is not str or k not in ALLOWED or type(v) is not str or v not in ALLOWED[k] or '_user_locked_'+k in run['brief'] for k,v in values.items()):
        raise ValueError('Frozen preferences override an unqualified or locked value')
    if (not ids and values) or (value['mode'] == 'disabled_explicit_choice' and (ids or values)):
        raise ValueError('Contradictory disabled/empty preference snapshot')
    if 'choice' in e:
        origin = e.get('choice_origin', {})
        if origin.get('preference_snapshot_sha256') != reference['sha256']:
            raise ValueError('Choice preference linkage changed')
        application = origin.get('preference_application')
        if application == 'applied':
            original = e.get('motif_original_choice')
            if (value['mode'] != 'selected' or original is None or
                    e['choice'] != apply_preferences(original, selection) or
                    origin.get('base_choice_sha256') != _data_digest(original) or
                    origin.get('effective_choice_sha256') != _data_digest(e['choice'])):
                raise ValueError('Effective choice contradicts frozen preferences/model origin')
        elif application == 'disabled_explicit_revision':
            if not e.get('prior_takes') or not origin.get('revision_source') or origin.get('effective_choice_sha256') != _data_digest(e['choice']):
                raise ValueError('Explicit revision preference attribution missing')
        elif application != 'disabled_explicit_choice' or value['mode'] != application:
            raise ValueError('Invalid preference application attribution')
    return value


def preference_provenance(run):
    value = validate_snapshot(run)
    if value is None:
        return {}
    from copy import deepcopy
    return {'preference_evidence':deepcopy({'snapshot':run['evidence']['preference_snapshot'],
            'selection':value['selection'], 'application':run['evidence'].get('choice_origin',{}).get('preference_application')})}
