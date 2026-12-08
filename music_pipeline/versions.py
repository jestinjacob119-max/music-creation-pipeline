"""Manifest-bound local snapshots; promotion makes no artistic-improvement claim."""
import hashlib
import json
import os
from pathlib import Path,PurePosixPath
import re
import stat
from .contracts import _atomic_persist_run
from .delivery import _open_directory


def _identifier(value):
    if not isinstance(value,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}',value) or value in {'.','..'}:
        raise ValueError('Invalid version identifier')
    return value


def _read(path):
    path=Path(path);directory=_open_directory(path.parent.absolute())
    try:
        fd=os.open(path.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=directory)
        with os.fdopen(fd,'rb') as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):raise ValueError('Version component must be regular')
            value=stream.read(64*1024*1024+1)
            if len(value)>64*1024*1024:raise ValueError('Version component exceeds bounded size')
            return value
    finally:os.close(directory)


def _relative(value):
    if not isinstance(value,str):raise ValueError('Explicit relative component names required')
    path=PurePosixPath(value)
    if path.is_absolute() or '..' in path.parts or not path.parts or any(p.startswith('.') for p in path.parts):
        raise ValueError('Version component traversal is forbidden')
    return path


def stage_version(store,version,source,components):
    from .coordinator import _owned,_mkdir
    store=_owned(store);source=_owned(source);version=_identifier(version)
    if not isinstance(components,list) or not components or len(components)>2000 or len(set(components))!=len(components):
        raise ValueError('A bounded unique component manifest is required')
    paths=[_relative(name) for name in components]
    _mkdir(store)
    target=store/version
    parent=_open_directory(store)
    try:os.mkdir(version,0o700,dir_fd=parent)
    finally:os.close(parent)
    files={}
    for relative in paths:
        content=_read(source/relative)
        destination=target/relative
        _mkdir(destination.parent)
        directory=_open_directory(destination.parent)
        try:
            fd=os.open(destination.name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=directory)
            with os.fdopen(fd,'wb') as stream:stream.write(content);stream.flush();os.fsync(stream.fileno())
        finally:os.close(directory)
        files[str(relative)]=hashlib.sha256(content).hexdigest()
    digest=hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()
    manifest={'version':version,'digest':digest,'files':files,'scope':'Exact local component snapshot; not an approval of musical quality.'}
    _atomic_persist_run(target/'version-manifest.json',manifest)
    return manifest


def verify_version(store,version):
    version=_identifier(version);root=Path(store)/version
    manifest=json.loads(_read(root/'version-manifest.json'))
    if manifest.get('version')!=version or not isinstance(manifest.get('files'),dict) or not manifest['files']:
        raise ValueError('Incomplete version manifest')
    observed=set()
    for parent,dirs,names in os.walk(root,followlinks=False):
        for name in dirs+names:
            child=Path(parent)/name
            if child.is_symlink():raise ValueError('Unexpected symlink in version inventory')
        for name in names:observed.add((Path(parent)/name).relative_to(root).as_posix())
    if _read(root/'.run.lock')!=b'':raise ValueError('Version inventory lock metadata changed')
    if observed!=set(manifest['files'])|{'version-manifest.json','.run.lock'}:
        raise ValueError('Version inventory contains undeclared or missing components')
    files={str(_relative(name)):hashlib.sha256(_read(root/name)).hexdigest() for name in manifest['files']}
    digest=hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()
    if files!=manifest['files'] or digest!=manifest['digest']:raise ValueError('Version contents changed after staging')
    return manifest


def promote(store,version,gate_report):
    store=Path(store);manifest=verify_version(store,version)
    if not isinstance(gate_report,dict) or type(gate_report.get('test_exit_code')) is not int or gate_report['test_exit_code']!=0 or gate_report.get('candidate_digest')!=manifest['digest']:
        raise ValueError('Promotion requires passing evidence for the exact candidate digest')
    if not isinstance(gate_report.get('scope'),str) or not gate_report['scope'].strip():raise ValueError('Evidence scope is required')
    active={'version':version,'digest':manifest['digest'],'gate_report':gate_report,'musical_improvement_established':False}
    _atomic_persist_run(store/'active.json',active)
    return active


def rollback(store,version):
    manifest=verify_version(store,version)
    active={'version':version,'digest':manifest['digest'],'scope':'Explicit rollback to verified retained snapshot','musical_improvement_established':False}
    _atomic_persist_run(Path(store)/'active.json',active)
    return active


def active_root(store):
    active=json.loads(_read(Path(store)/'active.json'))
    manifest=verify_version(store,active['version'])
    if active['digest']!=manifest['digest']:raise ValueError('Active pointer fingerprint changed')
    return Path(store)/active['version']
