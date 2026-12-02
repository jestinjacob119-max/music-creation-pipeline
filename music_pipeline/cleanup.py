"""Manifest-owned cleanup. Shared models, inputs and unverified runs fail closed."""
import hashlib
import json
import os
from pathlib import Path,PurePosixPath
import stat
import uuid
from .delivery import _open_directory,_publish_exclusive
from .versions import _read

PROTECTED={'models','checkpoints','knowledge','stems','inputs','input','licenses','.runtime'}
PROTECTED_NAMES={'music.wav','Description.md','Tags.md','production.json','state.json','brief.json','score.json','lyrics.txt','receipt.json'}


def _relative(value):
    if not isinstance(value,str):raise ValueError('Cleanup paths must be explicit relative names')
    path=PurePosixPath(value)
    if path.is_absolute() or '..' in path.parts or not path.parts:raise ValueError('Cleanup traversal forbidden')
    return path


def cleanup_plan(run_path):
    from .coordinator import _owned
    root=_owned(run_path)
    raw=_read(root/'cleanup-manifest.json');manifest=json.loads(raw)
    if manifest.get('owner')!=root.name or manifest.get('active') is not False or manifest.get('delivery_verified') is not True:
        raise ValueError('Cleanup requires inactive exclusive ownership and verified delivery')
    finals=manifest.get('final_files')
    if not isinstance(finals,dict) or not finals:raise ValueError('Verified retained final files are required')
    for name,digest in finals.items():
        if hashlib.sha256(_read(root/_relative(name))).hexdigest()!=digest:
            raise ValueError('Retained final changed after verification')
    eligible=[];protected=[]
    rows=manifest.get('files')
    if not isinstance(rows,list) or len(rows)>1000:raise ValueError('Bounded cleanup manifest required')
    seen=set()
    for row in rows:
        name=row.get('path');relative=_relative(name)
        if name in seen:raise ValueError('Duplicate cleanup target')
        seen.add(name)
        blocked=(relative.parts[0] not in {'cache','tmp'} or any(part in PROTECTED for part in relative.parts)
            or relative.name in PROTECTED_NAMES or relative.suffix in {'.safetensors','.gguf','.sf2','.sf3','.pth','.bin','.mid','.musicxml','.mxl'}
            or name in finals or row.get('kind') not in {'cache','temporary'} or row.get('disposable') is not True or row.get('references')!=[])
        if blocked:protected.append({'path':name,'reason':'retained, referenced, shared or not an explicit disposable cache'});continue
        content=_read(root/relative)
        if hashlib.sha256(content).hexdigest()!=row.get('sha256'):raise ValueError('Disposable changed since ownership was recorded')
        st=(root/relative).lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1:raise ValueError('Cleanup target must be an unshared regular file')
        eligible.append({'path':name,'sha256':row['sha256'],'inode':st.st_ino,'device':st.st_dev})
    return {'root':str(root),'manifest_sha256':hashlib.sha256(raw).hexdigest(),'eligible':eligible,'protected':protected,'default':'DRY_RUN'}


def apply_cleanup(plan,*,dry_run=True):
    from .coordinator import _lease,_owned
    if type(dry_run) is not bool:raise ValueError('Explicit cleanup mode required')
    root=_owned(plan['root'])
    with _lease(root):
        current=cleanup_plan(root)
        if current!=plan:raise ValueError('Stale cleanup plan or ownership manifest')
        if dry_run:return {'status':'DRY_RUN','removed':[],'eligible':current['eligible'],'protected':current['protected']}
        directory=_open_directory(root)
        quarantine='.cleanup-'+uuid.uuid4().hex
        moved=[];handles=[]
        try:
            os.mkdir(quarantine,0o700,dir_fd=directory)
            qfd=os.open(quarantine,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=directory)
            try:
                # Validate and quarantine all targets before destroying any bytes.
                for index,row in enumerate(current['eligible']):
                    relative=_relative(row['path']);parent=_open_directory((root/relative).parent)
                    handles.append(parent);name='item-'+str(index)
                    _publish_exclusive(parent,relative.name,qfd,name)
                    moved.append((parent,relative.name,name,row))
                    fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=qfd)
                    with os.fdopen(fd,'rb') as stream:
                        st=os.fstat(stream.fileno());digest=hashlib.file_digest(stream,'sha256').hexdigest()
                    if (st.st_dev,st.st_ino)!=(row['device'],row['inode']) or digest!=row['sha256']:
                        raise ValueError('Cleanup target changed at quarantine boundary')
                os.fsync(qfd)
                removed=[]
                for parent,original,name,row in moved:
                    os.unlink(name,dir_fd=qfd);removed.append(row['path'])
                os.fsync(qfd)
                return {'status':'REMOVED_MANIFEST_OWNED_DISPOSABLES','removed':removed,'protected':current['protected']}
            except BaseException:
                # Preserve recoverable originals if preparation or deletion is interrupted.
                for parent,original,name,row in reversed(moved):
                    try:_publish_exclusive(qfd,name,parent,original)
                    except (FileNotFoundError,FileExistsError):pass
                raise
            finally:os.close(qfd)
        finally:
            for handle in handles:os.close(handle)
            try:os.rmdir(quarantine,dir_fd=directory)
            except OSError:pass
            os.close(directory)
