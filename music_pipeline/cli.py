"""Local command surface; JSON inputs are data, never executable instructions."""
import argparse
import json
import os
from pathlib import Path
import sys
from .coordinator import new_run, resume
from .owned_records import read_record, strict_json
from .runtime import get_runtime
from .state import load_run


def __getattr__(name: str) -> Path:
    if name == 'OUTPUT_ROOT':
        return get_runtime().output_root
    raise AttributeError(f'module {__name__!r} has no attribute {name!r}')


def _read_json_input(path: Path) -> object:
    raw, _ = read_record(path, 1_048_576)
    return strict_json(raw)


def _read_text_input(path: Path, limit: int = 65_536) -> str:
    raw, _ = read_record(path, limit)
    try:
        return raw.decode('utf-8', errors='strict')
    except UnicodeError as exc:
        raise ValueError('Invalid UTF-8 text input') from exc


def main(argv=None):
    parser=argparse.ArgumentParser(description='Offline music research pipeline')
    sub=parser.add_subparsers(dest='command',required=True)
    listening=sub.add_parser('listening-pack');listening.add_argument('--run',type=Path,required=True);listening.add_argument('--output',type=Path,required=True)
    adjudicate=sub.add_parser('adjudicate');adjudicate.add_argument('--run',type=Path,required=True);adjudicate.add_argument('--event',type=Path,required=True)
    intake=sub.add_parser('brief');intake.add_argument('--output',type=Path,required=True)
    new=sub.add_parser('new');new.add_argument('--brief',type=Path,required=True)
    new.add_argument('--root',type=Path,default=None)
    new.add_argument('--stop-after',choices=['plan','render','audition'],default='audition')
    for name in ('resume','status'):
        cmd=sub.add_parser(name);cmd.add_argument('--run',type=Path,required=True)
        if name=='resume':cmd.add_argument('--stop-after',choices=['plan','render','audition'],default='audition')
    for cmd in (new,sub.choices['resume']):
        cmd.add_argument('--choices',type=Path)
        cmd.add_argument('--lyrics',type=Path)
        cmd.add_argument('--endpoint',default=None)
        cmd.add_argument('--model',default=None)
        condition=cmd.add_mutually_exclusive_group()
        condition.add_argument('--assisted',dest='assisted',action='store_true',default=None)
        condition.add_argument('--unassisted',dest='assisted',action='store_false')
        cmd.add_argument('--seed',type=int,default=None)
        cmd.add_argument('--max-repairs',type=int,choices=range(3),default=None)
    feedback=sub.add_parser('feedback');feedback.add_argument('--event',type=Path,required=True)
    feedback.add_argument('--store',type=Path,default=None)
    improve=sub.add_parser('improve');improve.add_argument('--plan',type=Path,required=True)
    improve.add_argument('--output',type=Path,default=None)
    reference=sub.add_parser('reference');reference.add_argument('--event',type=Path,required=True)
    reference.add_argument('--store',type=Path,default=None)
    improverun=sub.add_parser('improve-run');improverun.add_argument('--run',type=Path,required=True)
    improverun.add_argument('--budget',type=int,default=4)
    improverun.add_argument('--seed',type=int,default=0)
    improverun.add_argument('--exploration-fraction',dest='exploration_fraction',type=float,default=0.15)
    improverun.add_argument('--objective',default=None)
    improverun.add_argument('--target-lufs',dest='target_lufs',type=float,default=-14.0)
    cleanup=sub.add_parser('cleanup');cleanup.add_argument('--run',type=Path,required=True);cleanup.add_argument('--apply',action='store_true')
    revised=sub.add_parser('revise');revised.add_argument('--run',type=Path,required=True)
    revised.add_argument('--choices',type=Path);revised.add_argument('--lyrics',type=Path);revised.add_argument('--reason',required=True)
    revised.add_argument('--vocal-authorization',type=Path,default=None);revised.add_argument('--seed',type=int,default=None)
    approved=sub.add_parser('approve');approved.add_argument('--run',type=Path,required=True);approved.add_argument('--evidence',type=Path,required=True)
    args=parser.parse_args(argv)
    try:
        if args.command=='listening-pack':
            from .listening import prepare_review
            print(json.dumps(prepare_review(args.run,args.output),indent=2));return 0
        if args.command=='adjudicate':
            from .listening import record_review
            print(json.dumps(record_review(args.run,_read_json_input(args.event)),indent=2));return 0
        if args.command=='brief':
            from .intake import collect_brief
            from .coordinator import _owned
            from .delivery import _open_directory, _write_at
            output=_owned(args.output)
            directory=_open_directory(output.parent)
            try:
                try:
                    os.stat(output.name,dir_fd=directory,follow_symlinks=False)
                except FileNotFoundError:
                    pass
                else:
                    raise FileExistsError(f'Brief output already exists: {output}')
                def ask(prompt):
                    print(prompt,file=sys.stderr,end='',flush=True)
                    return input()
                result=collect_brief(ask)
                _write_at(directory,output.name,(json.dumps(result,indent=2,ensure_ascii=False)+'\n').encode('utf-8'))
                os.fsync(directory)
            finally:os.close(directory)
            print(json.dumps({'status':'BRIEF_CONFIRMED_NO_GENERATION','brief_path':str(output),'brief':result},indent=2))
            return 0
        if args.command=='approve':
            from .coordinator import approve_run
            result=approve_run(args.run,_read_json_input(args.evidence))
            print(json.dumps(result,indent=2));return 0
        if args.command=='revise':
            from .coordinator import revise_run
            result=revise_run(args.run,reason=args.reason,choices=_read_json_input(args.choices) if args.choices else None,
                              lyrics=_read_text_input(args.lyrics) if args.lyrics else None,
                              vocal_authorization=_read_json_input(args.vocal_authorization) if args.vocal_authorization else None,
                              seed=args.seed)
            print(json.dumps(result,indent=2));return 0
        if args.command=='feedback':
            from .learning import record_feedback
            store=args.store if args.store is not None else get_runtime().output_root/'Feedback'
            result=record_feedback(store,_read_json_input(args.event))
            print(json.dumps(result,indent=2));return 0
        if args.command=='improve':
            from .self_improvement import decide
            result=decide(_read_json_input(args.plan))
            if args.output is not None:
                from .coordinator import _owned,_mkdir
                from .contracts import _atomic_persist_run
                output=_owned(args.output);_mkdir(output)
                _atomic_persist_run(output/('improvement-'+result['receipt']['id']+'.json'),result['receipt'])
            print(json.dumps(result,indent=2));return 0
        if args.command=='reference':
            from .self_improvement import record_reference
            store=args.store if args.store is not None else get_runtime().output_root/'Knowledge'/'references'
            result=record_reference(store,_read_json_input(args.event))
            print(json.dumps(result,indent=2));return 0
        if args.command=='improve-run':
            from .coordinator import improve_run
            result=improve_run(args.run,budget=args.budget,seed=args.seed,
                               exploration_fraction=args.exploration_fraction,
                               objective=args.objective,target_lufs=args.target_lufs)
            print(json.dumps(result,indent=2,ensure_ascii=False));return 0
        if args.command=='cleanup':
            from .cleanup import cleanup_plan,apply_cleanup
            result=apply_cleanup(cleanup_plan(args.run),dry_run=not args.apply)
            print(json.dumps(result,indent=2));return 0
        options={} if args.command=='status' else {
            'choices':_read_json_input(args.choices) if args.choices else None,
            'lyrics':_read_text_input(args.lyrics) if args.lyrics else None,
            'endpoint':args.endpoint,'model':args.model,'assisted':args.assisted,
            'seed':args.seed,'max_repairs':args.max_repairs}
        if args.command=='new':
            root=args.root if args.root is not None else get_runtime().output_root/'Runs'
            result=new_run(_read_json_input(args.brief),root,stop_after=args.stop_after,**options)
        elif args.command=='resume':result=resume(args.run,stop_after=args.stop_after,**options)
        else:result=load_run(args.run)
        print(json.dumps(result,indent=2,ensure_ascii=False));return 0
    except (ValueError,OSError,RuntimeError) as error:
        print(json.dumps({'status':'FAILED','error':str(error)}),file=sys.stderr);return 2
