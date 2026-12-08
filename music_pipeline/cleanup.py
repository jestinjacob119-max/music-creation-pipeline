"""Bounded creation ownership and journaled cleanup after independently verified delivery.

Lock order: coordinator lease -> state CAS lock. apply_cleanup takes its OWN lease;
approval/resume release theirs before calling finish_delivery. Never nest leases.
Legacy standalone explicit/manual manifests remain supported, not an automatic route.
"""
import hashlib
import os
from pathlib import Path, PurePosixPath
import re
import stat
import unicodedata
import uuid

from .contracts import _atomic_persist_run
from .delivery import _open_directory, _publish_exclusive, _write_at
from .owned_records import encode_record, publish_record, read_record, strict_json

MAX_FILES = 1000
MAX_TARGET_BYTES = 64*1024*1024
MAX_TOTAL_BYTES = 256*1024*1024
MAX_METADATA_BYTES = 8*1024*1024
MAX_OWNERSHIP_BYTES = 32768
MAX_FILE_ID = (1<<64)-1  # Conservative inode/device serialization reserve, never a guessed actual identity.
PROTECTED = {'models','checkpoints','knowledge','stems','inputs','input','licenses','licences','.runtime','evidence','preview','final','config','configs','banks','libraries'}
PROTECTED_NAMES = {'music.wav','description.md','tags.md','production.json','state.json','brief.json','score.json','lyrics.txt','receipt.json'}
PROTECTED_EXTENSIONS = {'.safetensors','.gguf','.sf2','.sf3','.pth','.bin','.mid','.midi','.musicxml','.mxl','.json','.txt','.md','.wav','.flac','.mp3','.log','.yaml','.toml','.py','.ckpt','.pt'}
BASE_ROW = {'path','sha256','kind','disposable','references'}
OWNED_ROW = BASE_ROW | {'owner','producer','bytes','inode','device'}
PLAN_KEYS = {'root','manifest_sha256','eligible','protected','default'}


def _relative(value):
    if type(value) is not str or not 1 <= len(value) <= 1024 or any(unicodedata.category(c) in {'Cc','Cs'} for c in value):
        raise ValueError('Bounded explicit cleanup path required')
    path = PurePosixPath(value)
    if (path.is_absolute() or not path.parts or '..' in path.parts or str(path) != value or
            '\\' in value or unicodedata.normalize('NFC',value) != value or any(p.startswith('.') for p in path.parts)):
        raise ValueError('Noncanonical cleanup path or traversal forbidden')
    return path


def _digest(value):
    if type(value) is not str or not re.fullmatch('[0-9a-f]{64}',value):
        raise ValueError('Explicit SHA256 required')


def _blocked(relative):
    return (relative.parts[0] not in {'cache','tmp'} or
            any(p.casefold() in PROTECTED for p in relative.parts) or
            relative.name.casefold() in PROTECTED_NAMES or relative.suffix.casefold() in PROTECTED_EXTENSIONS)


def _retained_path(name, retained):
    """Exact-name overlap is intentional protection; a conflicting alias is not."""
    canonical=retained.get(name.casefold())
    if canonical is not None and canonical!=name:
        raise ValueError('Cleanup target contradicts a retained path alias')
    return canonical is not None


def _retained_lookup(root,manifest):
    retained={name.casefold():name for name in manifest['final_files']}
    identities=set()
    for name in retained.values():
        path=root/_relative(name);directory=_open_directory(path.parent)
        try:
            fd=os.open(path.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=directory)
            try:
                st=os.fstat(fd)
                if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1:
                    raise ValueError('Retained file must be an unshared regular file')
                identities.add((st.st_dev,st.st_ino))
            finally:os.close(fd)
        finally:os.close(directory)
    for row in manifest['files']:
        _retained_path(row['path'],retained)
    return retained,identities


def _rows(rows, *, owned=False):
    if type(rows) is not list or len(rows) > MAX_FILES:
        raise ValueError('Bounded cleanup inventory required')
    seen = set(); total = 0
    for row in rows:
        if type(row) is not dict or set(row) != (OWNED_ROW if owned else BASE_ROW):
            raise ValueError('Exact cleanup ownership row fields required')
        relative = _relative(row['path']); alias = str(relative).casefold()
        if alias in seen:
            raise ValueError('Duplicate/case-insensitive cleanup alias')
        seen.add(alias); _digest(row['sha256'])
        if type(row['kind']) is not str or row['kind'] not in {'cache','temporary'} or type(row['disposable']) is not bool:
            raise ValueError('Explicit cleanup kind/disposability required')
        refs = row['references']
        if type(refs) is not list or len(refs) > MAX_FILES or any(type(r) is not str or not 1 <= len(r) <= 1024 or any(ord(c)<32 or ord(c)==127 for c in r) for r in refs) or len(set(refs)) != len(refs):
            raise ValueError('Bounded unique reference identities required')
        if owned:
            if type(row['owner']) is not str or type(row['producer']) is not str or not 1 <= len(row['producer']) <= 200 or any(ord(c)<32 or ord(c)==127 for c in row['producer']):
                raise ValueError('Explicit creation owner/producer required')
            for key in ('bytes','inode','device'):
                if type(row[key]) is not int or row[key] < 0:
                    raise ValueError('Exact nonnegative ownership integers required')
            if row['inode']>MAX_FILE_ID or row['device']>MAX_FILE_ID:
                raise ValueError('Creation identity exceeds reserved integer bound')
            if row['bytes'] > MAX_TARGET_BYTES:
                raise ValueError('Disposable exceeds byte limit')
            total += row['bytes']
    if total > MAX_TOTAL_BYTES:
        raise ValueError('Disposable inventory exceeds total byte limit')


def _delivery_manifest(root,rows,finals):
    return {'schema_version':1,'owner':root.name,'active':False,'delivery_verified':True,
            'final_files':finals,'files':rows}


def _preflight_ownership(root,rows):
    for row in rows:
        encode_record(row,limit=MAX_OWNERSHIP_BYTES)
    # Exact fixed-width delivery UUID/hash overhead, before a disposable is visible.
    finals={'delivery-'+'0'*32+'/'+name:'0'*64 for name in ('music.wav','Description.md','Tags.md','production.json')}
    encode_record(_delivery_manifest(root,rows,finals),limit=MAX_METADATA_BYTES)


def _registration(run):
    pending=run['evidence'].get('disposable_registration')
    if pending is None:return None
    root=Path(run['_path'])
    if (type(pending) is not dict or set(pending)!={'schema_version','record_path','stage_path','row','staged'} or
            pending['schema_version']!=1 or type(pending['staged']) is not bool or
            type(pending['record_path']) is not str or type(pending['stage_path']) is not str):
        raise ValueError('Malformed disposable registration reservation')
    receipt=Path(pending['record_path'])
    if receipt.parent!=root/'evidence' or not re.fullmatch(r'disposable-[0-9a-f]{32}\.json',receipt.name):
        raise ValueError('Disposable registration owner differs')
    token=receipt.stem.removeprefix('disposable-')
    if pending['stage_path']!=str(root/'evidence'/('.disposable-stage-'+token+'.tmp')):
        raise ValueError('Disposable registration stage owner differs')
    _rows([pending['row']],owned=True)
    if pending['row']['owner']!=str(root) or _blocked(_relative(pending['row']['path'])):
        raise ValueError('Disposable registration target differs')
    return pending


def create_disposable(run_path, relative, content, *, producer, kind='temporary', references=None):
    """Produce AND register a small run-owned disposable, never adopt a directory scan.

    Native adapters currently have no qualifying output here: their useful caches,
    stems and evidence remain retained. Synthetic callers must name their producer.
    """
    from .coordinator import _owned, _lease, _mkdir
    from .learning import validate_snapshot
    from .state import load_run, save_run
    root = _owned(run_path); relative = _relative(relative)
    if _blocked(relative) or type(content) is not bytes or len(content) > MAX_TARGET_BYTES:
        raise ValueError('Only explicitly disposable bounded tmp/cache output may be created')
    with _lease(root):
        run = load_run(root); validate_snapshot(run)
        if run['evidence'].get('cleanup_lifecycle_version') != 1 or run['state'] in {'DELIVERED','CLEANED','BLOCKED'}:
            raise ValueError('Creation requires an active versioned run')
        rows = ownership_inventory(run)
        row = {'path':str(relative),'sha256':hashlib.sha256(content).hexdigest(),'kind':kind,
               'disposable':True,'references':[] if references is None else references,
               'owner':str(root),'producer':producer,'bytes':len(content),'inode':0,'device':0}
        pending=_registration(run)
        fields=set(row)-{'inode','device'}
        if pending is None:
            for prior,ref in zip(rows,run['evidence'].get('cleanup_inventory',[])):
                if prior['path']==str(relative):
                    if any(prior[k]!=row[k] for k in fields):raise ValueError('Registered disposable request changed')
                    _check_target(root/relative,prior)
                    return {**prior,'record_path':ref['path'],'record_sha256':ref['sha256']}
        _rows([*rows,row],owned=True)  # Validate every field and aggregate BEFORE publication.
        _preflight_ownership(root,[*rows,{**row,'inode':MAX_FILE_ID,'device':MAX_FILE_ID}])
        target = root/relative; _mkdir(target.parent)
        if pending is None:
            if target.exists() or target.is_symlink():raise FileExistsError('Unregistered disposable target already exists')
            token=uuid.uuid4().hex
            pending={'schema_version':1,'row':row,'staged':False,
                     'record_path':str(root/'evidence'/('disposable-'+token+'.json')),
                     'stage_path':str(root/'evidence'/('.disposable-stage-'+token+'.tmp'))}
            run['evidence']['disposable_registration']=pending;save_run(run)
            pending=run['evidence']['disposable_registration']
        elif any(pending['row'][k]!=row[k] for k in fields):
            raise ValueError('Pending disposable registration request changed')
        row=pending['row'];stage=Path(pending['stage_path']);receipt=Path(pending['record_path'])
        if not pending['staged']:
            try:raw,st=read_record(stage,MAX_TARGET_BYTES)
            except FileNotFoundError:
                fd=_open_directory(stage.parent)
                try:_write_at(fd,stage.name,content);os.fsync(fd)
                finally:os.close(fd)
                raw,st=read_record(stage,MAX_TARGET_BYTES)
            if raw!=content:raise ValueError('Reserved disposable stage changed')
            row.update(inode=st.st_ino,device=st.st_dev)
            pending['staged']=True;save_run(run)  # Record the original inode BEFORE publication.
        if target.exists() or target.is_symlink():
            _check_target(target,row)
            if stage.exists() or stage.is_symlink():raise ValueError('Duplicate staged/published disposable')
        else:
            _check_target(stage,row)
            source=_open_directory(stage.parent);destination=_open_directory(target.parent)
            try:
                _publish_exclusive(source,stage.name,destination,target.name)
                os.fsync(source);os.fsync(destination)
            finally:os.close(source);os.close(destination)
        _check_target(target,row)
        try:checksum=publish_record(receipt,row,limit=MAX_OWNERSHIP_BYTES)
        except FileExistsError:
            raw,_=read_record(receipt,MAX_OWNERSHIP_BYTES)
            if raw!=encode_record(row,limit=MAX_OWNERSHIP_BYTES):raise ValueError('Reserved disposable receipt changed') from None
            checksum=hashlib.sha256(raw).hexdigest()
        run['evidence'].setdefault('cleanup_inventory',[]).append({'path':str(receipt),'sha256':checksum})
        run['evidence'].pop('disposable_registration')
        save_run(run)
        return {**row,'record_path':str(receipt),'record_sha256':checksum}


def ownership_inventory(run):
    refs = run['evidence'].get('cleanup_inventory',[])
    if type(refs) is not list or len(refs)>MAX_FILES:
        raise ValueError('Bounded creation inventory required')
    root = Path(run['_path']); rows = []; seen = set()
    for ref in refs:
        if type(ref) is not dict or set(ref) != {'path','sha256'} or type(ref['path']) is not str:
            raise ValueError('Exact ownership receipt reference required')
        target = Path(ref['path'])
        if target.parent != root/'evidence' or not re.fullmatch(r'disposable-[0-9a-f]{32}\.json',target.name) or str(target) in seen:
            raise ValueError('Creation receipt owner/alias mismatch')
        seen.add(str(target)); _digest(ref['sha256'])
        raw, _ = read_record(target,MAX_OWNERSHIP_BYTES)
        if hashlib.sha256(raw).hexdigest() != ref['sha256']:
            raise ValueError('Creation receipt changed')
        row = strict_json(raw); _rows([row],owned=True)
        if row['owner'] != str(root):
            raise ValueError('Disposable owner differs from run')
        rows.append(row)
    _rows(rows,owned=True)
    pending=_registration(run)
    if pending is not None:
        target=Path(pending['record_path'])
        if target.exists() or target.is_symlink():
            raw,_=read_record(target,MAX_OWNERSHIP_BYTES)
            if str(target) in seen or raw!=encode_record(pending['row'],limit=MAX_OWNERSHIP_BYTES):
                raise ValueError('Pending disposable registration receipt differs')
            seen.add(str(target))
    actual: set[str]=set()
    directory=_open_directory(root/'evidence')
    try:
        with os.scandir(directory) as entries:
            for entry in entries:
                if entry.name.startswith('disposable-'):
                    if len(actual)>=MAX_FILES:raise ValueError('Creation inventory exceeds cap')
                    actual.add(str(root/'evidence'/entry.name))
    finally:os.close(directory)
    if seen!=actual:raise ValueError('Missing/orphan creation ownership receipt')
    return rows


def _manifest(root):
    raw, _ = read_record(root/'cleanup-manifest.json',MAX_METADATA_BYTES)
    value = strict_json(raw)
    base = {'owner','active','delivery_verified','final_files','files'}
    if type(value) is not dict or set(value) not in (base,base|{'schema_version'}):
        raise ValueError('Exact cleanup manifest fields required')
    owned = 'schema_version' in value
    if owned and (type(value['schema_version']) is not int or value['schema_version'] != 1):
        raise ValueError('Unsupported cleanup manifest version')
    if value['owner'] != root.name or value['active'] is not False or value['delivery_verified'] is not True:
        raise ValueError('Cleanup requires inactive ownership and verified delivery')
    _rows(value['files'],owned=owned)
    finals = value['final_files']
    if type(finals) is not dict or not 1 <= len(finals) <= 1000:
        raise ValueError('Bounded retained finals required')
    aliases = set()
    for name, checksum in finals.items():
        relative = _relative(name); _digest(checksum)
        if name.casefold() in aliases:
            raise ValueError('Duplicate retained final alias')
        aliases.add(name.casefold())
        # Stream hashes (including long delivery WAVs); never allocate an unbounded read.
        from .coordinator import _preview_hashes
        if owned:
            if len(relative.parts) != 2:
                raise ValueError('Canonical delivery final path required')
        else:
            content, _ = read_record(root/relative,MAX_TARGET_BYTES)
            if hashlib.sha256(content).hexdigest() != checksum:
                raise ValueError('Retained final changed after verification')
    if owned:
        packages = {str(_relative(n).parent) for n in finals}
        if len(packages)!=1:
            raise ValueError('Exactly one final package required')
        package = next(iter(packages))
        if {package+'/'+n:h for n,h in _preview_hashes(root/package).items()} != finals:
            raise ValueError('Retained final package changed')
    return raw,value


def _plan_shape(plan):
    from .coordinator import _owned
    if type(plan) is not dict or set(plan) != PLAN_KEYS or plan['default'] != 'DRY_RUN' or type(plan['root']) is not str:
        raise ValueError('Exact cleanup plan required')
    if str(_owned(plan['root'])) != plan['root']:
        raise ValueError('Noncanonical cleanup root')
    _digest(plan['manifest_sha256'])
    if type(plan['eligible']) is not list or len(plan['eligible'])>MAX_FILES or type(plan['protected']) is not list or len(plan['protected'])>MAX_FILES:
        raise ValueError('Bounded cleanup plan required')
    seen = set(); total = 0
    for row in plan['eligible']:
        if type(row) is not dict or set(row) != {'path','sha256','inode','device','bytes'}:
            raise ValueError('Exact cleanup target identity required')
        relative = _relative(row['path']); _digest(row['sha256'])
        if _blocked(relative) or row['path'].casefold() in seen:
            raise ValueError('Protected or aliased cleanup target')
        seen.add(row['path'].casefold())
        for key in ('inode','device','bytes'):
            if type(row[key]) is not int or row[key]<0:
                raise ValueError('Cleanup identity must use exact integers')
        if row['bytes']>MAX_TARGET_BYTES:
            raise ValueError('Cleanup target byte limit exceeded')
        total+=row['bytes']
    for row in plan['protected']:
        if type(row) is not dict or set(row) != {'path','reason'} or type(row['reason']) is not str or not 1<=len(row['reason'])<=200:
            raise ValueError('Exact protected target required')
        _relative(row['path'])
        if row['path'].casefold() in seen:
            raise ValueError('Duplicate cleanup plan alias')
        seen.add(row['path'].casefold())
    if total>MAX_TOTAL_BYTES:
        raise ValueError('Cleanup total byte limit exceeded')


def _check_target(path,row):
    raw, st = read_record(path,MAX_TARGET_BYTES)
    if (hashlib.sha256(raw).hexdigest()!=row['sha256'] or len(raw)!=row['bytes'] or
            st.st_ino!=row['inode'] or st.st_dev!=row['device']):
        raise ValueError('Disposable hash/inode/device changed')


def _load_journal(root):
    try:
        raw, _ = read_record(root/'cleanup-journal.json',MAX_METADATA_BYTES)
    except FileNotFoundError:
        return None
    value = strict_json(raw)
    from .coordinator import _data_digest
    if (type(value) is not dict or set(value) != {'schema_version','root','plan','plan_sha256','quarantine','targets','status'} or
            type(value['schema_version']) is not int or value['schema_version']!=1 or value['root']!=str(root) or
            type(value['quarantine']) is not str or not re.fullmatch(r'\.cleanup-[0-9a-f]{32}',value['quarantine']) or
            type(value['status']) is not str or value['status'] not in {'PREPARING','INCOMPLETE','COMPLETE'}):
        raise ValueError('Malformed cleanup journal')
    _plan_shape(value['plan'])
    if value['plan']['root']!=str(root) or _data_digest(value['plan'])!=value['plan_sha256']:
        raise ValueError('Cleanup journal plan identity changed')
    targets=value['targets']
    if type(targets) is not list or len(targets)!=len(value['plan']['eligible']):
        raise ValueError('Incomplete journal target inventory')
    for index,(target,row) in enumerate(zip(targets,value['plan']['eligible'])):
        if (type(target) is not dict or set(target)!={'path','name','disposition'} or target['path']!=row['path'] or
                target['name']!='item-'+str(index) or type(target['disposition']) is not str or
                target['disposition'] not in {'pending','quarantined','restoring','unlinking','removed'}):
            raise ValueError('Malformed cleanup target disposition')
    return value


def cleanup_plan(run_path):
    from .coordinator import _owned, verify_delivered
    from .state import load_run
    root = _owned(run_path)
    raw,manifest = _manifest(root)
    retained,retained_identities=_retained_lookup(root,manifest)
    # A run state, unlike a standalone manual fixture, must prove actual delivery.
    directory=_open_directory(root)
    try:
        try:os.stat('state.json',dir_fd=directory,follow_symlinks=False)
        except FileNotFoundError:
            try:os.stat('lifecycle-policy.json',dir_fd=directory,follow_symlinks=False)
            except FileNotFoundError:run=None
            else:raise ValueError('Versioned run state missing; never downgrade to manual cleanup') from None
        else:run=load_run(root)  # Missing/corrupt brief or state is NOT a standalone manual fixture.
    finally:os.close(directory)
    if run is not None:
        verify_delivered(run)
        final=Path(run['evidence']['final_package']).name
        if (run['evidence'].get('cleanup_lifecycle_version')!=1 or
                run['evidence'].get('cleanup_manifest_sha256')!=hashlib.sha256(raw).hexdigest() or
                manifest['final_files']!={final+'/'+n:h for n,h in run['evidence']['final_files'].items()} or
                manifest['files']!=ownership_inventory(run)):
            raise ValueError('Actual run cleanup lacks bound creation/delivery ownership')
    elif 'schema_version' in manifest:
        raise ValueError('Automatic manifest requires actual persisted run proof')
    journal = _load_journal(root)
    if journal is not None:
        plan = journal['plan']
        if plan['manifest_sha256']!=hashlib.sha256(raw).hexdigest():
            raise ValueError('Stale cleanup journal/manifest')
        expected_eligible=[]; expected_protected=[]
        recorded={row['path']:row for row in plan['eligible']}
        for row in manifest['files']:
            relative=_relative(row['path'])
            if _blocked(relative) or _retained_path(row['path'],retained) or row['disposable'] is not True or row['references']:
                expected_protected.append({'path':row['path'],'reason':'retained, referenced, shared or not an explicit disposable cache'})
            else:
                prior=recorded.get(row['path'])
                if prior is None or prior['sha256']!=row['sha256']:
                    raise ValueError('Journal targets differ from ownership manifest')
                if (prior['device'],prior['inode']) in retained_identities:
                    raise ValueError('Journal target aliases a retained file identity')
                if 'schema_version' in manifest and any(prior[k]!=row[k] for k in prior):
                    raise ValueError('Journal inode/device/bytes differ from creation ownership')
                expected_eligible.append(prior)
        if expected_eligible!=plan['eligible'] or expected_protected!=plan['protected']:
            raise ValueError('Journal target inventory differs from manifest')
        return plan
    eligible=[]; protected=[]; total=0
    for row in manifest['files']:
        relative = _relative(row['path'])
        if _blocked(relative) or _retained_path(row['path'],retained) or row['disposable'] is not True or row['references']:
            protected.append({'path':row['path'],'reason':'retained, referenced, shared or not an explicit disposable cache'})
            continue
        content,st=read_record(root/relative,MAX_TARGET_BYTES)
        if (st.st_dev,st.st_ino) in retained_identities:
            raise ValueError('Disposable aliases a retained file identity')
        if hashlib.sha256(content).hexdigest()!=row['sha256']:
            raise ValueError('Disposable changed since creation')
        target={'path':row['path'],'sha256':row['sha256'],'inode':st.st_ino,'device':st.st_dev,'bytes':len(content)}
        if 'schema_version' in manifest and any(target[k]!=row[k] for k in target):
            raise ValueError('Creation ownership inode/device/hash changed')
        total+=len(content)
        if total>MAX_TOTAL_BYTES:
            raise ValueError('Cleanup total byte limit exceeded')
        eligible.append(target)
    plan={'root':str(root),'manifest_sha256':hashlib.sha256(raw).hexdigest(),'eligible':eligible,'protected':protected,'default':'DRY_RUN'}
    _plan_shape(plan)
    return plan


def _persist_journal(root,journal):
    _atomic_persist_run(root/'cleanup-journal.json',journal)


def apply_cleanup(plan, *, dry_run=True):
    from .coordinator import _owned, _lease, _data_digest
    _plan_shape(plan)
    if type(dry_run) is not bool:
        raise ValueError('Explicit cleanup mode required')
    root=_owned(plan['root'])
    with _lease(root):
        if cleanup_plan(root)!=plan:
            raise ValueError('Stale cleanup plan or ownership manifest')
        if dry_run:
            return {'status':'DRY_RUN','removed':[],'already_absent':[],'eligible':plan['eligible'],'protected':plan['protected']}
        journal=_load_journal(root)
        if journal is not None and journal['status']=='COMPLETE':
            if any(t['disposition']!='removed' for t in journal['targets']):
                raise ValueError('Contradictory completed cleanup journal')
            for row,target in zip(plan['eligible'],journal['targets']):
                original=root/_relative(row['path']); quarantined=root/journal['quarantine']/target['name']
                if original.exists() or original.is_symlink() or quarantined.exists() or quarantined.is_symlink():
                    raise ValueError('Previously removed target reappeared')
            return {'status':'REMOVED_MANIFEST_OWNED_DISPOSABLES','removed':[],
                    'already_absent':[r['path'] for r in plan['eligible']],'incomplete':[],'protected':plan['protected']}
        if journal is None:
            journal={'schema_version':1,'root':str(root),'plan':plan,'plan_sha256':_data_digest(plan),
                     'quarantine':'.cleanup-'+uuid.uuid4().hex,'status':'PREPARING',
                     'targets':[{'path':r['path'],'name':'item-'+str(i),'disposition':'pending'} for i,r in enumerate(plan['eligible'])]}
            _persist_journal(root,journal)
        # Complete recovery preflight before moving any target. No missing target
        # is silently counted as removed, even after an interrupted attempt.
        for row,target in zip(plan['eligible'],journal['targets']):
            original=root/_relative(row['path']); quarantined=root/journal['quarantine']/target['name']
            disposition=target['disposition']
            if disposition=='restoring':
                try:_check_target(quarantined,row)
                except FileNotFoundError:
                    _check_target(original,row);target['disposition']='pending'
                else:
                    if original.exists() or original.is_symlink():
                        raise ValueError('Duplicate original/quarantine target during restore')
                    target['disposition']='quarantined'
                _persist_journal(root,journal)
                disposition=target['disposition']
            if disposition=='unlinking':raise ValueError('Uncertain unlink disposition; explicit operator recovery required')
            if disposition=='removed':
                if original.exists() or original.is_symlink() or quarantined.exists() or quarantined.is_symlink():
                    raise ValueError('Previously removed target reappeared')
            elif disposition=='quarantined':_check_target(quarantined,row)
            else:
                try:_check_target(quarantined,row)
                except FileNotFoundError:_check_target(original,row)
                else:
                    if original.exists() or original.is_symlink():raise ValueError('Duplicate original/quarantine target')
        removed=[]; absent=[]
        directory=_open_directory(root); qfd=None
        try:
            try:os.mkdir(journal['quarantine'],0o700,dir_fd=directory)
            except FileExistsError:pass
            qfd=os.open(journal['quarantine'],os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=directory)
            for row,target in zip(plan['eligible'],journal['targets']):
                original=root/_relative(row['path']); quarantined=root/journal['quarantine']/target['name']
                disposition=target['disposition']
                if disposition=='unlinking':
                    raise ValueError('Uncertain unlink disposition; explicit operator recovery required')
                if disposition=='removed':
                    if original.exists() or original.is_symlink() or quarantined.exists() or quarantined.is_symlink():
                        raise ValueError('Previously removed target reappeared')
                    absent.append(row['path']);continue
                if disposition=='pending':
                    try:_check_target(quarantined,row)
                    except FileNotFoundError:
                        _check_target(original,row)
                        parent=_open_directory(original.parent)
                        try:
                            _publish_exclusive(parent,original.name,qfd,target['name'])
                            os.fsync(parent);os.fsync(qfd)
                        finally:os.close(parent)
                    else:
                        if original.exists() or original.is_symlink():
                            raise ValueError('Cleanup target exists in both original and quarantine')
                    target['disposition']='quarantined';_persist_journal(root,journal)
                _check_target(quarantined,row)
            for row,target in zip(plan['eligible'],journal['targets']):
                if target['disposition']=='removed':continue
                _check_target(root/journal['quarantine']/target['name'],row)
            for row,target in zip(plan['eligible'],journal['targets']):
                if target['disposition']=='removed':continue
                _check_target(root/journal['quarantine']/target['name'],row)
                target['disposition']='unlinking';_persist_journal(root,journal)
                _check_target(root/journal['quarantine']/target['name'],row)
                current=_open_directory(root/journal['quarantine'])
                try:
                    if (os.fstat(current).st_dev,os.fstat(current).st_ino)!=(os.fstat(qfd).st_dev,os.fstat(qfd).st_ino):
                        raise ValueError('Quarantine directory identity changed')
                finally:os.close(current)
                os.unlink(target['name'],dir_fd=qfd);os.fsync(qfd)
                target['disposition']='removed'
                _persist_journal(root,journal)
                removed.append(row['path'])
            journal['status']='COMPLETE';_persist_journal(root,journal)
            return {'status':'REMOVED_MANIFEST_OWNED_DISPOSABLES','removed':removed,'already_absent':absent,'incomplete':[], 'protected':plan['protected']}
        except BaseException:
            # Restore ONLY bytes not destroyed; reload durable state after persistence failure.
            durable=_load_journal(root)
            if durable is not None and qfd is not None:
                for row,target in reversed(list(zip(plan['eligible'],durable['targets']))):
                    if target['disposition'] not in {'pending','quarantined','unlinking'}:continue
                    quarantined=root/durable['quarantine']/target['name']
                    try:_check_target(quarantined,row)
                    except FileNotFoundError:continue
                    original=root/_relative(row['path']);parent=_open_directory(original.parent)
                    try:
                        target['disposition']='restoring';_persist_journal(root,durable)
                        _publish_exclusive(qfd,target['name'],parent,original.name)
                        os.fsync(parent);os.fsync(qfd)
                    finally:os.close(parent)
                    target['disposition']='pending'
                    _persist_journal(root,durable)
                durable['status']='INCOMPLETE';_persist_journal(root,durable)
            raise
        finally:
            if qfd is not None:os.close(qfd)
            try:os.rmdir(journal['quarantine'],dir_fd=directory)
            except OSError:pass
            os.close(directory)


def finish_delivery(run_path, *, return_on_recorded_failure=False):
    """Return a failed delivery only after this error's status is saved and confirmed.

    Resume keeps the default original-exception contract. Approval opts into a
    returned delivery; unrecordable failures always propagate with both causes.
    """
    from .coordinator import _owned,_lease
    from .state import load_run,save_run
    if type(return_on_recorded_failure) is not bool:
        raise ValueError('Explicit recorded-cleanup-failure return policy required')
    root=_owned(run_path)
    try:return _finish_delivery(root)
    except Exception as exc:
        # Reload under a fresh lease and use save_run's CAS. Never downgrade a
        # newer completed state, including a successful CAS followed by an error.
        confirmed=None
        try:
            with _lease(root):
                current=load_run(root)
                if current['state']=='DELIVERED' and current['evidence'].get('cleanup_lifecycle_version')==1:
                    prior_revision=current['revision']
                    current['evidence']['cleanup_status']='INCOMPLETE'
                    current['evidence']['cleanup_error']={'type':type(exc).__name__,'message':str(exc)}
                    save_run(current)
                    observed=load_run(root)
                    if (current['revision']<=prior_revision or
                            any(observed.get(k)!=current.get(k) for k in ('_path','state','revision','evidence'))):
                        raise RuntimeError('Cleanup failure status write could not be confirmed')
                    confirmed=observed
                elif current['state']=='CLEANED':
                    confirmed=_confirmed_cleaned(root,current)
        except Exception as recording_error:
            raise recording_error from exc
        if return_on_recorded_failure and confirmed is not None:
            return confirmed
        raise


def _confirmed_cleaned(root,run):
    """Read-only completed-state proof; never rerun export, inference or deletion."""
    plan=cleanup_plan(root);journal=_load_journal(root)
    if (run['state']!='CLEANED' or journal is None or journal['status']!='COMPLETE' or
            any(t['disposition']!='removed' for t in journal['targets']) or
            run['evidence'].get('cleanup_status')!='COMPLETE' or 'cleanup_result' not in run['evidence']):
        raise ValueError('Completed cleanup journal/state evidence missing or contradictory')
    _verify_completion(root,plan,run['evidence']['cleanup_result'])
    return run


def _verify_completion(root,plan,result):
    """Recheck the final lease handoff and its complete outcome partition."""
    journal=_load_journal(root)
    if (journal is None or journal['plan']!=plan or journal['status']!='COMPLETE' or
            any(t['disposition']!='removed' for t in journal['targets'])):
        raise ValueError('Completed cleanup journal is missing or incomplete')
    if (type(result) is not dict or set(result)!={'status','removed','already_absent','incomplete','protected'} or
            result['status']!='REMOVED_MANIFEST_OWNED_DISPOSABLES' or result['incomplete']!=[] or
            result['protected']!=plan['protected'] or
            any(type(result[k]) is not list or any(type(p) is not str for p in result[k])
                for k in ('removed','already_absent'))):
        raise ValueError('Completed cleanup result is missing or contradictory')
    paths=result['removed']+result['already_absent']
    if len(paths)!=len(set(paths)) or set(paths)!={r['path'] for r in plan['eligible']}:
        raise ValueError('Completed cleanup result differs from journal targets')
    for row,target in zip(plan['eligible'],journal['targets']):
        original=root/_relative(row['path']);quarantined=root/journal['quarantine']/target['name']
        if original.exists() or original.is_symlink() or quarantined.exists() or quarantined.is_symlink():
            raise ValueError('Completed cleanup target reappeared')
def _finish_delivery(run_path):
    """Release/reacquire protocol; export has already committed, never republish on error."""
    from .coordinator import _owned, _lease, verify_delivered
    from .contracts import RunState, transition
    from .state import load_run, save_run
    root=_owned(run_path)
    with _lease(root):
        run=load_run(root)
        if run['evidence'].get('cleanup_lifecycle_version') is None:
            return run
        verify_delivered(run)
        if run['state']=='CLEANED':
            return _confirmed_cleaned(root,run)
        files=ownership_inventory(run)
        final=Path(run['evidence']['final_package']).name
        manifest=_delivery_manifest(root,files,{final+'/'+n:h for n,h in run['evidence']['final_files'].items()})
        canonical=encode_record(manifest,limit=MAX_METADATA_BYTES)
        expected=run['evidence'].get('cleanup_manifest_sha256')
        if expected is None:
            try:checksum=publish_record(root/'cleanup-manifest.json',manifest,limit=MAX_METADATA_BYTES)
            except FileExistsError:
                # Receipt-only interruption: reverify before adopting exact expected bytes.
                raw,_=read_record(root/'cleanup-manifest.json',MAX_METADATA_BYTES)
                if raw!=canonical:raise ValueError('Orphan cleanup manifest differs from actual delivery/ownership') from None
                checksum=hashlib.sha256(raw).hexdigest()
            run['evidence']['cleanup_manifest_sha256']=checksum
            run['evidence']['cleanup_status']='PENDING';save_run(run)
        plan=cleanup_plan(root)
        # Prove the largest outcome partition fits before any target is moved/deleted.
        from copy import deepcopy
        from .contracts import _encode_run_state
        projected=deepcopy({k:v for k,v in run.items() if k not in {'_path','_loaded_state','_loaded_revision'}})
        projected['state']='CLEANED';projected['revision']+=1
        worst={'status':'REMOVED_MANIFEST_OWNED_DISPOSABLES','removed':[r['path'] for r in plan['eligible']],
               'already_absent':[],'incomplete':[],'protected':plan['protected']}
        projected['evidence'].update(cleanup_status='COMPLETE',cleanup_result=worst)
        if len(_encode_run_state(projected).decode('utf-8'))+128>1048576:
            raise ValueError('Completed cleanup state exceeds its reader size bound')
    result=apply_cleanup(plan,dry_run=False)
    with _lease(root):
        run=load_run(root);verify_delivered(run)
        if cleanup_plan(root)!=plan:
            raise ValueError('Cleanup proof changed before state commit')
        _verify_completion(root,plan,result)
        if run['state']=='CLEANED':return run
        return transition(run,RunState.DELIVERED,RunState.CLEANED,
                          {'cleanup_status':'COMPLETE','cleanup_result':result})
