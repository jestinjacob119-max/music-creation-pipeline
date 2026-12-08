"""Parent-owned delivery safety regressions; tones are unit fixtures, not music."""
from pathlib import Path
import json
import os
import tempfile
import unittest
import wave
from unittest import mock

import music_pipeline.delivery as delivery

ROOT = Path(__file__).parent
DESCRIPTION = ' '.join(['fixture'] * 180)


def make_wav(path, channels=2):
    with wave.open(str(path), 'wb') as audio:
        audio.setparams((channels, 2, 8000, 0, 'NONE', 'not compressed'))
        audio.writeframes(b'\x01\x00' * channels * 8000)


def concurrent_writer(source, destination, root, barrier, queue, marker):
    original = delivery._publish_exclusive
    def synchronized_publish(*args):
        barrier.wait(timeout=15)
        return original(*args)
    try:
        with mock.patch.object(delivery, '_publish_exclusive', synchronized_publish):
            delivery.export_piece(source, destination, DESCRIPTION, ['instrumental'],
                                  {'writer': marker}, output_root=root)
        queue.put(('published', marker))
    except FileExistsError:
        queue.put(('exists', marker))
    except BaseException as exc:
        queue.put(('unexpected', repr(exc)))


class ParentDeliverySafetyTests(unittest.TestCase):
    def test_root_symlink_swap_during_copy_keeps_writes_anchored(self):
        with tempfile.TemporaryDirectory(dir=ROOT, prefix='parent-root-swap-') as tmp:
            base = Path(tmp).absolute()
            root, outside = base/'allowed', base/'outside'
            root.mkdir()
            outside.mkdir()
            src, dst = base/'source.wav', root/'target'
            make_wav(src)
            original = delivery.shutil.copyfileobj
            def swap_root(source, output, **kwargs):
                root.rename(base/'saved-root')
                root.symlink_to(outside, target_is_directory=True)
                return original(source, output, **kwargs)
            with mock.patch.object(delivery.shutil, 'copyfileobj', swap_root):
                with self.assertRaises((ValueError, OSError)):
                    delivery.export_piece(src, dst, DESCRIPTION, ['instrumental'], {}, output_root=root)
            self.assertEqual(list(outside.iterdir()), [])
            self.assertEqual(list((base/'saved-root').iterdir()), [])

    def test_two_real_processes_publish_exactly_one_complete_package(self):
        import multiprocessing
        context = multiprocessing.get_context('spawn')
        with tempfile.TemporaryDirectory(dir=ROOT, prefix='parent-two-writers-') as tmp:
            base = Path(tmp).absolute()
            src, dst = base/'source.wav', base/'target'
            make_wav(src)
            barrier, queue = context.Barrier(2), context.Queue()
            workers = [context.Process(target=concurrent_writer,
                        args=(str(src), str(dst), str(base), barrier, queue, marker))
                       for marker in ('one', 'two')]
            try:
                for worker in workers:
                    worker.start()
                results = [queue.get(timeout=25), queue.get(timeout=25)]
                for worker in workers:
                    worker.join(timeout=25)
                    self.assertEqual(worker.exitcode, 0)
                self.assertEqual(sorted(row[0] for row in results), ['exists', 'published'])
                winner = next(marker for status, marker in results if status == 'published')
                self.assertEqual(json.loads((dst/'production.json').read_text())['provenance']['writer'], winner)
                self.assertEqual((dst/'music.wav').read_bytes(), src.read_bytes())
                self.assertEqual({p.name for p in dst.iterdir()},
                                 {'music.wav','Description.md','Tags.md','production.json'})
                self.assertEqual(list(base.glob('.music-delivery-*')), [])
            finally:
                for worker in workers:
                    if worker.is_alive():
                        worker.terminate()
                    worker.join(timeout=5)
                queue.close()
                queue.join_thread()

    def test_failed_partial_copy_leaves_no_package_or_owned_stage(self):
        with tempfile.TemporaryDirectory(dir=ROOT, prefix='parent-copy-failure-') as tmp:
            base = Path(tmp)
            src, dst = base/'source.wav', base/'target'
            make_wav(src)
            before = src.read_bytes()
            def fail_copy(source, output, **kwargs):
                output.write(b'partial')
                raise OSError('injected filesystem copy failure')
            with mock.patch.object(delivery.shutil, 'copyfileobj', fail_copy):
                with self.assertRaisesRegex(OSError, 'injected'):
                    delivery.export_piece(src, dst, DESCRIPTION, ['instrumental'], {}, output_root=base)
            self.assertEqual(src.read_bytes(), before)
            self.assertFalse(dst.exists())
            self.assertEqual(list(base.glob('.music-delivery-*')), [])

    def test_keyboard_interrupt_during_copy_removes_only_owned_stage(self):
        with tempfile.TemporaryDirectory(dir=ROOT, prefix='parent-interrupted-copy-') as tmp:
            base = Path(tmp)
            src, dst = base/'source.wav', base/'target'
            make_wav(src)
            (base/'older-piece').mkdir()
            (base/'older-piece'/'sentinel').write_bytes(b'preserve old piece')
            with mock.patch.object(delivery.shutil, 'copyfileobj', side_effect=KeyboardInterrupt):
                with self.assertRaises(KeyboardInterrupt):
                    delivery.export_piece(src, dst, DESCRIPTION, ['instrumental'], {}, output_root=base)
            self.assertFalse(dst.exists())
            self.assertEqual((base/'older-piece'/'sentinel').read_bytes(), b'preserve old piece')
            self.assertEqual(list(base.glob('.music-delivery-*')), [])

    def test_serialization_failure_leaves_no_final_or_stage(self):
        with tempfile.TemporaryDirectory(dir=ROOT, prefix='parent-json-failure-') as tmp:
            base = Path(tmp)
            src, dst = base/'source.wav', base/'target'
            make_wav(src)
            with self.assertRaises(TypeError):
                delivery.export_piece(src, dst, DESCRIPTION, ['instrumental'],
                                      {'not_json': {1,2}}, output_root=base)
            self.assertFalse(dst.exists())
            self.assertEqual(list(base.glob('.music-delivery-*')), [])

    def test_staged_bytes_are_validated_after_copy(self):
        with tempfile.TemporaryDirectory(dir=ROOT, prefix='parent-stage-check-') as tmp:
            base = Path(tmp)
            src, dst = base/'source.wav', base/'target'
            make_wav(src)
            def incomplete_copy(source, output, **kwargs):
                output.write(source.read(20044))
            with mock.patch.object(delivery.shutil, 'copyfileobj', incomplete_copy):
                with self.assertRaisesRegex(ValueError, 'truncated'):
                    delivery.export_piece(src, dst, DESCRIPTION, ['instrumental'], {}, output_root=base)
            self.assertFalse(dst.exists())
            self.assertEqual(list(base.glob('.music-delivery-*')), [])

    def test_symlink_parent_and_final_target_are_rejected(self):
        with tempfile.TemporaryDirectory(dir=ROOT, prefix='parent-symlink-') as tmp:
            base = Path(tmp)
            src = base/'source.wav'
            make_wav(src)
            (base/'real').mkdir()
            (base/'linked').symlink_to((base/'real').absolute(), target_is_directory=True)
            (base/'dangling-target').symlink_to((base/'not-present').absolute())
            for dst in (base/'linked'/'target', base/'dangling-target'):
                with self.subTest(destination=dst), self.assertRaises((ValueError, OSError)):
                    delivery.export_piece(src, dst, DESCRIPTION, ['instrumental'], {}, output_root=base)
            self.assertEqual(list((base/'real').iterdir()), [])
            self.assertTrue((base/'dangling-target').is_symlink())

    def test_unavailable_native_publication_fails_closed(self):
        with tempfile.TemporaryDirectory(dir=ROOT, prefix='parent-native-missing-') as tmp:
            base = Path(tmp)
            src, dst = base/'source.wav', base/'target'
            make_wav(src)
            with mock.patch.object(delivery.sys, 'platform', 'unsupported-platform'):
                with self.assertRaises(NotImplementedError):
                    delivery.export_piece(src, dst, DESCRIPTION, ['instrumental'], {}, output_root=base)
            self.assertFalse(dst.exists())
            self.assertEqual(list(base.glob('.music-delivery-*')), [])

    def test_invalid_tag_shapes_and_unsupported_claims_are_rejected(self):
        with tempfile.TemporaryDirectory(dir=ROOT, prefix='parent-tag-shapes-') as tmp:
            base = Path(tmp)
            src = base/'source.wav'
            make_wav(src)
            for index, tags in enumerate([[''], ['   '], [' folk '], 'folk', [7], [[]],
                                          ['Folk', 'folk'], ['royalty-free'], ['human-made']]):
                with self.subTest(tags=tags):
                    dst = base/f'target-{index}'
                    with self.assertRaises(ValueError):
                        delivery.export_piece(src, dst, DESCRIPTION, tags, {}, output_root=base)
                    self.assertFalse(dst.exists())

    def test_intermediate_symlink_swap_after_validation_cannot_escape(self):
        with tempfile.TemporaryDirectory(dir=ROOT, prefix='parent-symlink-swap-') as tmp:
            base = Path(tmp).absolute()
            root, outside = base/'allowed', base/'outside'
            (root/'tree'/'parent').mkdir(parents=True)
            (outside/'parent').mkdir(parents=True)
            src, dst = base/'source.wav', root/'tree'/'parent'/'target'
            make_wav(src)
            original = delivery._validate_destination
            def swap_after_validation(*args):
                value = original(*args)
                (root/'tree').rename(root/'saved-tree')
                (root/'tree').symlink_to(outside, target_is_directory=True)
                return value
            with mock.patch.object(delivery, '_validate_destination', swap_after_validation):
                with self.assertRaises((ValueError, OSError)):
                    delivery.export_piece(src, dst, DESCRIPTION, ['instrumental'], {}, output_root=root)
            self.assertFalse((outside/'parent'/'target').exists())
            self.assertFalse((root/'saved-tree'/'parent'/'target').exists())
            self.assertEqual(list(root.glob('.music-delivery-*')), [])

    def test_export_target_created_at_publish_is_preserved(self):
        with tempfile.TemporaryDirectory(dir=ROOT, prefix='parent-late-target-') as tmp:
            base = Path(tmp)
            src, dst = base/'source.wav', base/'target'
            make_wav(src)
            original = delivery._publish_exclusive
            observed = []
            def create_other_target(*args):
                dst.mkdir()
                observed.append(dst.stat().st_ino)
                return original(*args)
            with mock.patch.object(delivery, '_publish_exclusive', create_other_target):
                with self.assertRaises(FileExistsError):
                    delivery.export_piece(src, dst, DESCRIPTION, ['instrumental'], {}, output_root=base)
            self.assertEqual(dst.stat().st_ino, observed[0])
            self.assertEqual(list(dst.iterdir()), [])
            self.assertEqual(list(base.glob('.music-delivery-*')), [])

    def test_native_exclusive_publish_preserves_empty_target(self):
        self.assertTrue(callable(getattr(delivery, '_publish_exclusive', None)),
                        'Exclusive native publication is missing')
        with tempfile.TemporaryDirectory(dir=ROOT, prefix='parent-exclusive-') as tmp:
            base = Path(tmp)
            (base/'stage').mkdir()
            (base/'stage'/'marker').write_text('new content')
            (base/'target').mkdir()
            inode = (base/'target').stat().st_ino
            fd = os.open(base, os.O_RDONLY | os.O_DIRECTORY)
            try:
                with self.assertRaises(FileExistsError):
                    delivery._publish_exclusive(fd, 'stage', fd, 'target')
                self.assertEqual((base/'target').stat().st_ino, inode)
                self.assertEqual(list((base/'target').iterdir()), [])
                self.assertEqual((base/'stage'/'marker').read_text(), 'new content')
            finally:
                os.close(fd)

    def test_caller_provenance_is_preserved_without_rights_inference(self):
        with tempfile.TemporaryDirectory(dir=ROOT, prefix='parent-provenance-') as tmp:
            base = Path(tmp)
            src, dst = base/'source.wav', base/'target'
            make_wav(src)
            provenance = {'source_commit': 'exact-fixture-revision', 'rights_status': 'RESEARCH_ONLY',
                          'audition_status': 'PENDING', 'lyrics': 'original test fixture'}
            delivery.export_piece(src, dst, DESCRIPTION, ['instrumental'], provenance, output_root=base)
            receipt = json.loads((dst/'production.json').read_text())
            self.assertEqual(receipt['provenance'], provenance)
            self.assertEqual(receipt['tag_validation_status'], 'UNVERIFIED')
            self.assertEqual(receipt['audition_status'], 'PENDING')

    def test_stereo_truncated_payload_is_rejected(self):
        with tempfile.TemporaryDirectory(dir=ROOT, prefix='parent-delivery-') as tmp:
            base = Path(tmp)
            src, dst = base/'source.wav', base/'target'
            make_wav(src)
            raw = src.read_bytes()
            # Header still advertises 32,000 payload bytes; 20,000 remains.
            src.write_bytes(raw[:20044])
            with self.assertRaisesRegex(ValueError, 'truncated'):
                delivery.export_piece(src, dst, DESCRIPTION, ['instrumental'], {}, output_root=base)
            self.assertFalse(dst.exists())


if __name__ == '__main__':
    unittest.main()
