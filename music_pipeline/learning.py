"""Traceable workflow preference events. Test fixtures are excluded by default."""
from datetime import datetime,timezone
import json
from pathlib import Path
import uuid
from .contracts import _atomic_persist_run
from .engines.instrumental import RHYTHMS


def record_feedback(store,feedback):
    from .coordinator import _owned,_mkdir
    if not isinstance(feedback,dict) or feedback.get('source') not in {'human','technical','test'}:
        raise ValueError('An explicit attributable feedback source is required')
    for key in ('by','genre_or_tradition','reason'):
        if not isinstance(feedback.get(key),str) or not 1<=len(feedback[key])<=2000:
            raise ValueError('Bounded feedback attribution/scope/reason required')
    allowed={'rhythm_id':set(RHYTHMS),'development':{'fragment','augment','octave_return'}}
    if feedback.get('decision') not in allowed or feedback.get('value') not in allowed[feedback['decision']]:
        raise ValueError('Feedback may suggest only qualified musical values, never programs')
    if type(feedback.get('approved')) is not bool:raise ValueError('Explicit approval flag required')
    event={key:feedback[key] for key in ('source','by','genre_or_tradition','decision','value','approved','reason')}
    event.update(id=uuid.uuid4().hex,created_at=datetime.now(timezone.utc).isoformat(),model_retraining=False)
    store=_owned(store);_mkdir(store)
    path=store/('feedback-'+event['id']+'.json')
    event['record_path']=str(path)
    _atomic_persist_run(path,event)
    return event


def choose_preferences(brief,history,*,allow_test_events=False):
    if not isinstance(history,list) or len(history)>1000:raise ValueError('Bounded feedback history required')
    values={};ids=[]
    for event in sorted(history,key=lambda row:row['created_at']):
        if event.get('source')=='test' and not allow_test_events:continue
        if event.get('approved') is not True or event.get('genre_or_tradition')!=brief.get('genre_or_tradition'):continue
        key=event['decision']
        if '_user_locked_'+key in brief:continue
        values[key]=event['value'];ids.append(event['id'])
    return {'values':values,'event_ids':ids,'model_retraining':False,'scope':brief.get('genre_or_tradition')}


def load_history(store):
    store=Path(store)
    if not store.exists():return []
    from .delivery import _open_directory
    import os
    fd=_open_directory(store.absolute());os.close(fd)
    rows=[]
    for path in sorted(store.glob('feedback-*.json')):
        if path.is_symlink():raise ValueError('Feedback records cannot be symlinks')
        rows.append(json.loads(path.read_text()))
    return rows

def apply_preferences(choice,selection):
    from .engines.instrumental import validate_choice
    frozen=validate_choice(choice)
    return validate_choice({**frozen,**selection['values']})
