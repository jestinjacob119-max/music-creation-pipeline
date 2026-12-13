"""Offline, one-shot feasibility experiment. Not a qualified production adapter."""
import dataclasses
import datetime
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time
import traceback

ROOT = Path('/Users/jestin/Desktop/OutPut/Music_Works/Music-Work')
RUNTIME = ROOT / '.runtime/ace-step'
PROJECT = Path(__file__).resolve().parents[2]
REQUEST = PROJECT / 'examples/singing-smoke/request.json'
OUT = PROJECT / 'examples/singing-smoke/attempt-01'

# Never permit a transparent new model download or remote generation.
os.environ.update({
    'HF_HUB_OFFLINE': '1', 'TRANSFORMERS_OFFLINE': '1',
    'HF_HUB_DISABLE_TELEMETRY': '1',
    'ACESTEP_CHECKPOINTS_DIR': str(RUNTIME / 'checkpoints'),
    'ACESTEP_PROJECT_ROOT': str(RUNTIME),
    'HF_HOME': str(RUNTIME / 'hf-runtime-cache'),
    'MPLCONFIGDIR': str(RUNTIME / 'matplotlib-cache'),
    'TOKENIZERS_PARALLELISM': 'false',
})

def record(report):
    (OUT / 'result.json').write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n')


def main():
    OUT.mkdir(exist_ok=False, parents=True)
    request = json.loads(REQUEST.read_text())
    proof_path = Path('runtime-verification.json')
    if not proof_path.is_file():
        proof_path = RUNTIME / 'singing-acquisition-verification-20261202.json'
    proof = json.loads(proof_path.read_text())
    if not proof.get('all_verified') or proof.get('verified_count') != 27:
        raise RuntimeError('Acquisition verification gate is not satisfied')
    if 'checkpoint_dir' in proof and Path(proof['checkpoint_dir']) != RUNTIME / 'checkpoints':
        raise RuntimeError('Acquisition verification checkpoint_dir mismatch')
    started = time.monotonic()
    report = {'status': 'STARTED', 'started_at': datetime.datetime.now().astimezone().isoformat(),
              'request': request, 'offline': True, 'voice_cloning': False,
              'python': sys.version, 'platform': platform.platform(),
              'audition_status': 'PENDING', 'lyric_alignment_status': 'UNVERIFIED'}
    record(report)
    try:
        from loguru import logger
        logger.remove()
        logger.add(sys.stderr, level='INFO')
        import torch
        import mlx.core as mx
        from acestep.handler import AceStepHandler
        from acestep.llm_inference import LLMHandler
        from acestep.inference import GenerationParams, GenerationConfig, generate_music
        report['versions'] = {name: importlib.metadata.version(name) for name in
                              ['ace-step', 'torch', 'mlx', 'mlx-lm', 'transformers', 'diffusers']}
        report['torch_mps_available'] = torch.backends.mps.is_available()
        report['stage'] = 'DIT_INITIALIZATION'; record(report)
        dit = AceStepHandler()
        status, ok = dit.initialize_service(
            project_root=str(RUNTIME), config_path='acestep-v15-turbo', device='mps',
            use_flash_attention=False, compile_model=False, offload_to_cpu=False,
            offload_dit_to_cpu=False, quantization=None, use_mlx_dit=True,
            vae_checkpoint='official')
        print('DIT_INITIALIZED', ok, status, flush=True)
        report['dit_init'] = {'success': ok, 'message': status, 'use_mlx_dit': getattr(dit, 'use_mlx_dit', None),
                              'use_mlx_vae': getattr(dit, 'use_mlx_vae', None)}
        record(report)
        if not ok:
            raise RuntimeError(status)
        report['stage'] = 'LM_INITIALIZATION'; record(report)
        lm = LLMHandler()
        status, ok = lm.initialize(checkpoint_dir=str(RUNTIME / 'checkpoints'),
                                   lm_model_path='acestep-5Hz-lm-1.7B', backend='mlx',
                                   device='mps', offload_to_cpu=False)
        print('LM_INITIALIZED', ok, status, flush=True)
        report['lm_init'] = {'success': ok, 'message': status, 'backend': getattr(lm, 'llm_backend', None)}
        record(report)
        if not ok:
            raise RuntimeError(status)
        fields = {field.name for field in dataclasses.fields(GenerationParams)}
        kwargs = {k: v for k, v in request.items() if k in fields}
        kwargs.update(instrumental=False, reference_audio=None, src_audio=None)
        params = GenerationParams(**kwargs)
        config = GenerationConfig(batch_size=1, allow_lm_batch=False,
                                  use_random_seed=False, seeds=[request['seed']], audio_format='wav')
        report['generation_params'] = dataclasses.asdict(params)
        report['generation_config'] = dataclasses.asdict(config)
        report['stage'] = 'GENERATION'; record(report)
        result = generate_music(dit, lm, params, config, save_dir=str(OUT / 'audio'))
        report['engine_success'] = result.success
        report['engine_message'] = result.status_message
        report['engine_error'] = result.error
        report['audio'] = []
        for audio in result.audios:
            path = Path(audio['path'])
            report['audio'].append({'path': str(path), 'sample_rate': audio.get('sample_rate'),
                                    'key': audio.get('key'), 'params': audio.get('params'),
                                    'bytes': path.stat().st_size if path.is_file() else None,
                                    'sha256': hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None})
        report['extra_keys'] = list(result.extra_outputs)
        report['status'] = 'ENGINE_OUTPUT_REQUIRES_INDEPENDENT_VALIDATION' if result.success else 'FAILED'
        if not result.success or not report['audio']:
            raise RuntimeError(result.error or result.status_message or 'Engine returned no audio')
        print('OUTPUT', json.dumps(report['audio'], ensure_ascii=False), flush=True)
    except Exception as exc:
        report['status'] = 'FAILED'
        report['error'] = str(exc)
        report['traceback'] = traceback.format_exc()
        traceback.print_exc()
    finally:
        report['elapsed_seconds'] = time.monotonic() - started
        report['peak_process_rss_bytes'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        report['finished_at'] = datetime.datetime.now().astimezone().isoformat()
        record(report)
        print('RESULT', report['status'], report['elapsed_seconds'], flush=True)
    return 0 if report['status'] != 'FAILED' else 1

if __name__ == '__main__':
    raise SystemExit(main())
