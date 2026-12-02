import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

class VersionTests(unittest.TestCase):
    def test_unlisted_code_or_bytecode_invalidates_a_verified_snapshot(self):
        from music_pipeline.versions import stage_version,verify_version
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            root=Path(tmp);source=root/'source';source.mkdir();(source/'probe.py').write_text('baseline')
            stage_version(root/'versions','baseline',source,['probe.py'])
            extra=root/'versions/baseline/unlisted.py';extra.write_text('unverified extra source')
            with self.assertRaisesRegex(ValueError,'inventory'):verify_version(root/'versions','baseline')
            extra.unlink();cache=root/'versions/baseline/__pycache__';cache.mkdir();(cache/'probe.pyc').write_bytes(b'unverified bytecode')
            with self.assertRaisesRegex(ValueError,'inventory'):verify_version(root/'versions','baseline')

    def test_changed_snapshot_and_component_traversal_cannot_be_promoted(self):
        from music_pipeline.versions import stage_version,promote
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            root=Path(tmp);source=root/'source';source.mkdir();(source/'probe.py').write_text('baseline')
            with self.assertRaises(ValueError):stage_version(root/'v','bad',source,['../outside'])
            manifest=stage_version(root/'v','base',source,['probe.py'])
            (root/'v/base/probe.py').write_text('changed')
            with self.assertRaises(ValueError):promote(root/'v','base',{'candidate_digest':manifest['digest'],'test_exit_code':0,'scope':'fixture'})

    def test_staged_promotion_changes_the_executed_component_and_rollback_restores_it(self):
        from music_pipeline import versions
        self.assertTrue(callable(getattr(versions,'stage_version',None)))
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            root=Path(tmp);source=root/'source';source.mkdir();store=root/'versions'
            script=source/'probe.py';script.write_text("print('baseline component')\n")
            a=versions.stage_version(store,'baseline',source,['probe.py'])
            versions.promote(store,'baseline',{'candidate_digest':a['digest'],'test_exit_code':0,'scope':'technical fixture'})
            script.write_text("print('candidate component')\n")
            b=versions.stage_version(store,'candidate',source,['probe.py'])
            with self.assertRaises(ValueError):
                versions.promote(store,'candidate',{'candidate_digest':b['digest'],'test_exit_code':1,'scope':'technical fixture'})
            self.assertEqual(versions.active_root(store).name,'baseline')
            versions.promote(store,'candidate',{'candidate_digest':b['digest'],'test_exit_code':0,'scope':'technical fixture'})
            def output():return subprocess.check_output([sys.executable,str(versions.active_root(store)/'probe.py')],text=True).strip()
            self.assertEqual(output(),'candidate component')
            versions.rollback(store,'baseline')
            self.assertEqual(output(),'baseline component')
