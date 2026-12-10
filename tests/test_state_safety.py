"""Parent-owned regressions for the rejected state implementation."""
from copy import deepcopy
import json
import multiprocessing
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from music_pipeline import contracts, state

BRIEF = {'genre_or_tradition': 'folk', 'subject_emotional_journey': 'fixture',
         'duration': 30, 'instrumental_vs_sung': 'instrumental', 'use': 'research'}


def create_writer(root, barrier, queue):
    original_exists = Path.exists
    def exists(path):
        value = original_exists(path)
        if path.parent == Path(root) and path.name.startswith('run-'):
            barrier.wait(timeout=15)
        return value
    try:
        with mock.patch.object(Path, 'exists', exists):
            created = contracts.create_run(Path(root), BRIEF)
        queue.put(('created', str(created)))
    except BaseException as error:
        queue.put((type(error).__name__, str(error)))


def transition_writer(path, barrier, queue):
    run = state.load_run(Path(path))
    barrier.wait(timeout=15)
    try:
        contracts.transition(run, contracts.RunState.NEEDS_BRIEF,
                             contracts.RunState.CAPABILITY_CHECK, {'writer': 'fixture'})
        queue.put('committed')
    except contracts.TransitionError:
        queue.put('stale')
    except BaseException as error:
        queue.put(f'{type(error).__name__}: {error}; exists={Path(path).exists()}; files={list(Path(path).iterdir())}')


class StateSafetyTests(unittest.TestCase):
    maxDiff = None

    def test_revision_invalidates_previous_acceptance_evidence(self):
        run = {'state': 'AUDITION_PENDING', 'revision': 4, 'brief': BRIEF,
               'evidence': {'technical_pass': True, 'brief_adherence_pass': True,
                            'audition_approved': True, 'rights_status': 'RESEARCH_ALLOWED',
                            'approved_by': 'old listener', 'approval_source': 'human'}}
        revised = contracts.transition(run, contracts.RunState.AUDITION_PENDING,
                                       contracts.RunState.REVISION, {'needs_revision': True})
        self.assertNotIn('audition_approved', revised['evidence'])
        self.assertNotIn('technical_pass', revised['evidence'])
        self.assertNotIn('rights_status', revised['evidence'])

    def test_technical_failure_cannot_advance_to_audition(self):
        run = {'state': 'TECHNICAL_REVIEW', 'revision': 4, 'brief': BRIEF, 'evidence': {}}
        with self.assertRaises(contracts.TransitionError):
            contracts.transition(run, contracts.RunState.TECHNICAL_REVIEW,
                                 contracts.RunState.AUDITION_PENDING, {})

    def test_malformed_transition_inputs_are_domain_errors(self):
        base = {'state': 'NEEDS_BRIEF', 'revision': 1, 'brief': BRIEF, 'evidence': {}}
        cases = [{**base, 'state': 'unknown'}, {**base, 'state': None},
                 {**base, 'revision': True}, {**base, 'revision': -1},
                 {**base, 'evidence': []}]
        for run in cases:
            with self.subTest(run=run):
                try:
                    contracts.transition(run, contracts.RunState.NEEDS_BRIEF,
                                         contracts.RunState.CAPABILITY_CHECK, {})
                except Exception as error:
                    self.assertIsInstance(error, contracts.TransitionError)
                else:
                    self.fail('Malformed transition was accepted')

    def test_locked_brief_data_is_a_finite_detached_json_copy(self):
        locked_motif = {'pitches': [60, 64]}
        brief = {**BRIEF, '_user_locked_motif': locked_motif}
        validated = contracts.validate_brief(brief)
        validated['_user_locked_motif']['pitches'].append(67)
        self.assertEqual(locked_motif['pitches'], [60, 64])
        with self.assertRaises(ValueError):
            contracts.validate_brief({**BRIEF, '_user_locked_bad': float('nan')})

    def test_mixed_vocals_require_lyric_language(self):
        brief = {**BRIEF, 'instrumental_vs_sung': 'mixed'}
        with self.assertRaises(ValueError):
            contracts.validate_brief(brief)
    def test_evidence_stage_cannot_escape_run(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            base = Path(tmp)
            run = base / 'run'
            run.mkdir()
            sentinel = base / 'escaped.json'
            sentinel.write_bytes(b'preserve')
            with self.assertRaises(ValueError):
                state.write_evidence(run, '../../escaped', state.EvidenceEnvelope(stage='test'))
            self.assertEqual(sentinel.read_bytes(), b'preserve')

    def test_failed_save_preserves_memory_and_disk(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            path = Path(tmp)
            run = {'state': 'NEEDS_BRIEF', 'revision': 1, 'brief': BRIEF,
                   'evidence': {}, '_path': str(path)}
            (path / 'state.json').write_text(json.dumps(run))
            before = deepcopy(run)
            disk = (path / 'state.json').read_bytes()
            with mock.patch.object(contracts.os, 'rename', side_effect=OSError('injected')):
                with self.assertRaises(OSError):
                    contracts.transition(run, contracts.RunState.NEEDS_BRIEF,
                                         contracts.RunState.CAPABILITY_CHECK, {})
            self.assertEqual(run, before)
            self.assertEqual((path / 'state.json').read_bytes(), disk)

    def test_two_processes_cannot_own_the_same_run(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            root = Path(tmp) / 'runs'
            root.mkdir()
            context = multiprocessing.get_context('spawn')
            barrier, queue = context.Barrier(2), context.Queue()
            workers = [context.Process(target=create_writer, args=(str(root), barrier, queue))
                       for _ in range(2)]
            try:
                for worker in workers:
                    worker.start()
                results = [queue.get(timeout=25), queue.get(timeout=25)]
            finally:
                for worker in workers:
                    worker.join(timeout=5)
                    if worker.is_alive():
                        worker.terminate()
                        worker.join(timeout=5)
                queue.close()
                queue.join_thread()
            self.assertEqual([worker.exitcode for worker in workers], [0, 0])
            self.assertEqual(sorted(result[0] for result in results), ['FileExistsError', 'created'])
            run = next(root.glob('run-*'))
            self.assertEqual(json.loads((run/'state.json').read_text())['state'], 'NEEDS_BRIEF')

    def test_delivered_requires_separate_human_technical_brief_and_rights_evidence(self):
        run = {'state': 'AUDITION_PENDING', 'revision': 4, 'brief': BRIEF, 'evidence': {}}
        with self.assertRaises(contracts.TransitionError):
            contracts.transition(run, contracts.RunState.AUDITION_PENDING,
                                 contracts.RunState.DELIVERED, {})
        self.assertEqual(run['state'], 'AUDITION_PENDING')

    def test_two_loaded_snapshots_allow_only_one_commit(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            root = Path(tmp)
            path = contracts.create_run(root, BRIEF)
            context = multiprocessing.get_context('spawn')
            barrier, queue = context.Barrier(2), context.Queue()
            workers = [context.Process(target=transition_writer, args=(str(path), barrier, queue))
                       for _ in range(2)]
            try:
                for worker in workers:
                    worker.start()
                results = [queue.get(timeout=25), queue.get(timeout=25)]
            finally:
                for worker in workers:
                    worker.join(timeout=5)
                    if worker.is_alive():
                        worker.terminate()
                        worker.join(timeout=5)
                queue.close()
                queue.join_thread()
            self.assertEqual(sorted(results), ['committed', 'stale'])
            self.assertEqual(state.load_run(path)['revision'], 2)

    def test_evidence_directory_symlink_is_not_followed(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            base = Path(tmp)
            run, outside = base/'run', base/'outside'
            run.mkdir(); outside.mkdir()
            (run/'evidence').symlink_to(outside, target_is_directory=True)
            with self.assertRaises((ValueError, OSError)):
                state.write_evidence(run, 'render', state.EvidenceEnvelope(stage='render'))
            self.assertEqual(list(outside.iterdir()), [])

    def test_bad_evidence_serialization_preserves_prior_record(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            path = Path(tmp)
            state.write_evidence(path, 'render', state.EvidenceEnvelope(stage='render'))
            before = (path/'evidence/render.json').read_bytes()
            with self.assertRaises(TypeError):
                state.write_evidence(path, 'render', state.EvidenceEnvelope(
                    stage='render', observations={'bad': object()}))
            self.assertEqual((path/'evidence/render.json').read_bytes(), before)

    def test_loaded_path_is_pinned_to_the_actual_run(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            path = contracts.create_run(Path(tmp), BRIEF)
            manifest = json.loads((path/'state.json').read_text())
            manifest['_path'] = str(Path(tmp)/'outside')
            (path/'state.json').write_text(json.dumps(manifest))
            self.assertEqual(state.load_run(path)['_path'], str(path.absolute()))

    def test_stale_save_cannot_undo_a_committed_transition(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            path = contracts.create_run(Path(tmp), BRIEF)
            stale = state.load_run(path)
            contracts.transition(state.load_run(path), contracts.RunState.NEEDS_BRIEF,
                                 contracts.RunState.CAPABILITY_CHECK, {})
            before = (path/'state.json').read_bytes()
            with self.assertRaises(contracts.TransitionError):
                state.save_run(stale)
            self.assertEqual((path/'state.json').read_bytes(), before)

    def test_initialization_failure_publishes_no_run(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            root = Path(tmp)
            original = contracts.json.dumps
            def serialize(value, *args, **kwargs):
                if isinstance(value, dict) and value.get('state') == 'NEEDS_BRIEF':
                    raise TypeError('injected initialization failure')
                return original(value, *args, **kwargs)
            with mock.patch.object(contracts.json, 'dumps', serialize):
                with self.assertRaises(TypeError):
                    contracts.create_run(root, BRIEF)
            self.assertEqual(list(root.iterdir()), [])

    def test_loading_a_symlink_manifest_is_rejected(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            root = Path(tmp)
            run = root/'run'; run.mkdir()
            outside = root/'outside.json'
            outside.write_text(json.dumps({'state': 'NEEDS_BRIEF', 'revision': 1,
                                          'brief': BRIEF, 'evidence': {}}))
            (run/'state.json').symlink_to(outside)
            with self.assertRaises((ValueError, OSError)):
                state.load_run(run)

    def test_manifest_revision_must_be_positive_integer_not_boolean(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            path = Path(tmp)
            for revision in [True, False, 0, -1, 1.5]:
                with self.subTest(revision=revision):
                    (path/'state.json').write_text(json.dumps({
                        'state': 'NEEDS_BRIEF', 'revision': revision,
                        'brief': BRIEF, 'evidence': {}}))
                    with self.assertRaises(ValueError):
                        state.load_run(path)
