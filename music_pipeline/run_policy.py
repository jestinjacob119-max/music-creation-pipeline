"""Immutable opt-in policy for newly created runs; absent means historical semantics."""
import hashlib
from pathlib import Path

from .owned_records import publish_record, read_record, strict_json


def initialize(run, *, preferences):
    from .coordinator import _data_digest
    e = run['evidence']
    value = {'schema_version':1, 'owner':run['_path'], 'brief_sha256':_data_digest(run['brief']),
             'cleanup_lifecycle_version':1, 'preference_snapshot_version':1 if preferences else None}
    e['cleanup_lifecycle_version'] = 1
    e['cleanup_inventory'] = []
    if preferences:
        e['preference_snapshot_version'] = 1
    e['lifecycle_policy_sha256'] = publish_record(Path(run['_path'])/'lifecycle-policy.json', value,limit=4096)


def validate(run):
    from .coordinator import _data_digest
    e = run['evidence']; path = Path(run['_path'])/'lifecycle-policy.json'
    marked = any(k in e for k in ('lifecycle_policy_sha256','cleanup_lifecycle_version','preference_snapshot_version','preference_snapshot'))
    try:
        raw, _ = read_record(path, 4096)
    except FileNotFoundError:
        if marked:
            raise ValueError('Missing run lifecycle policy or marker') from None
        return
    value = strict_json(raw)
    expected = {'schema_version':1,'owner':run['_path'],'brief_sha256':_data_digest(run['brief']),
                'cleanup_lifecycle_version':1,'preference_snapshot_version':e.get('preference_snapshot_version')}
    if (value != expected or hashlib.sha256(raw).hexdigest() != e.get('lifecycle_policy_sha256') or
            type(e.get('cleanup_lifecycle_version')) is not int or e['cleanup_lifecycle_version'] != 1 or
            type(e.get('cleanup_inventory')) is not list):
        raise ValueError('Run lifecycle policy/owner/marker mismatch')
    if value['preference_snapshot_version'] is not None:
        if type(e.get('preference_snapshot_version')) is not int or e['preference_snapshot_version'] != 1 or run['brief']['instrumental_vs_sung'] != 'instrumental':
            raise ValueError('Invalid preference snapshot version/route')
