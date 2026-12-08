"""Execute a verified active local snapshot, or this checkout before first staging."""
from pathlib import Path
import argparse
import os
import sys

PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))
from music_pipeline.coordinator import _owned
from music_pipeline.versions import active_root
from music_pipeline.runtime import get_runtime

def main():
    parser=argparse.ArgumentParser(add_help=False)
    parser.add_argument('--version-store',type=Path,default=None)
    options,forward=parser.parse_known_args()
    runtime=get_runtime()
    store=_owned(options.version_store if options.version_store is not None else runtime.output_root/'Versions')
    root=active_root(store) if (store/'active.json').exists() else PROJECT
    if forward[:1]==['--']:forward=forward[1:]
    forward=forward or ['--help']
    env=dict(os.environ);env.pop('PYTHONPATH',None);env['PYTHONDONTWRITEBYTECODE']='1'
    env['MUSIC_PIPELINE_SELECTED_ROOT']=str(root)
    code="import runpy,sys;root=sys.argv.pop(1);sys.path.insert(0,root);sys.argv[0]='music_pipeline';runpy.run_module('music_pipeline',run_name='__main__')"
    if runtime.configured:
        # Import only the verified snapshot's bootstrap before its command surface.
        # Older snapshots cannot silently ignore a portable operator selection.
        if not (root/'music_pipeline/runtime.py').is_file():
            raise ValueError('Selected snapshot lacks trusted runtime compatibility')
        import json
        expected=repr(json.dumps(runtime.identity(),sort_keys=True))
        code=("import json,runpy,sys;root=sys.argv.pop(1);sys.path.insert(0,root);"
              "from music_pipeline.runtime import get_runtime\n"
              f"if json.dumps(get_runtime().identity(),sort_keys=True)!={expected}:\n"
              "    raise ValueError('Snapshot trusted runtime mismatch')\n"
              "sys.argv[0]='music_pipeline';runpy.run_module('music_pipeline',run_name='__main__')")
    os.execve(sys.executable,[sys.executable,'-I','-B','-c',code,str(root),*forward],env)

if __name__=='__main__':
    try:main()
    except (ValueError,OSError,KeyError) as error:
        print('Launch refused: '+str(error),file=sys.stderr);raise SystemExit(2)
