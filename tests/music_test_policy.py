"""Pure test-lane policy. Native selection is NOT authorization to run native tools."""
import os
from pathlib import Path

ENVIRONMENT_KEYS=('TMPDIR','PYTHONPATH','MUSIC_REAL_AUDIO','MUSIC_REAL_MODEL','MUSIC_REAL_SINGING','PYTHONDONTWRITEBYTECODE')


def select_lane(requested,environment):
    if requested not in ('synthetic','native'):
        raise ValueError('Explicit supported music test lane required')
    if requested=='native' and not any(environment.get(key)=='1' for key in ('MUSIC_REAL_AUDIO','MUSIC_REAL_MODEL','MUSIC_REAL_SINGING')):
        raise ValueError('Native test lane additionally requires separately authorized real-tool opt-in flags')
    return requested


def audit_policy(event,arguments,*,lane,environment):
    """Evaluate fabricated or real audit arguments; never execute a tool or mutate env."""
    if lane not in ('synthetic','native'):
        raise ValueError('Unknown music test lane')
    if lane=='native':
        return  # The synthetic plugin is not installed in this separately selected lane.
    if event=='subprocess.Popen':
        executable,command,_cwd,child_environment=arguments
        words=[os.fsdecode(v) for v in command] if isinstance(command,(list,tuple)) else [os.fsdecode(command)]
        names={Path(v).name for v in words}
        if names.intersection({'lms','curl','wget','ace_step.py','generate_music.py','probe_singing.py'}):
            raise PermissionError('TASK3_GUARD: native/service/download forbidden')
        if 'studio.py' in names and any(v in {'render','round','audition','video','selfcheck'} for v in words):
            raise PermissionError('TASK3_GUARD: native render forbidden')
        if Path(os.fsdecode(executable)).name.startswith('python') and child_environment is not None:
            for key in ENVIRONMENT_KEYS:
                if child_environment.get(key)!=environment.get(key):
                    raise PermissionError('TASK3_GUARD: child lost explicit barrier environment: '+key)
    elif event=='socket.connect':
        address=arguments[1]
        if isinstance(address,tuple) and (address[0] not in {'localhost','127.0.0.1','::1'} or address[1]==1234):
            raise PermissionError('TASK3_GUARD: nonfixture network forbidden')
