import hashlib
import json
from pathlib import Path
import tempfile
import unittest

class CleanupTests(unittest.TestCase):
    def test_active_changed_symlinked_and_traversing_targets_are_preserved(self):
        from music_pipeline.cleanup import cleanup_plan,apply_cleanup
        for case in ('active','changed','symlink','traversal','stale-plan','final-changed'):
            with self.subTest(case=case),tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
                root=Path(tmp);final,temp,manifest=self.fixture(root)
                plan=cleanup_plan(root)
                if case=='active':manifest['active']=True
                elif case=='changed':temp.write_bytes(b'changed disposable')
                elif case=='symlink':temp.unlink();temp.symlink_to(final)
                elif case=='traversal':manifest['files'][0]['path']='../outside'
                elif case=='stale-plan':manifest['files'][0]['references']=['another active run']
                else:final.write_bytes(b'changed final')
                (root/'cleanup-manifest.json').write_text(json.dumps(manifest))
                with self.assertRaises((ValueError,OSError)):apply_cleanup(plan,dry_run=False)
                self.assertTrue(final.exists());self.assertTrue(temp.exists())
    def test_interrupt_during_quarantine_restores_all_undestroyed_originals(self):
        from music_pipeline import cleanup
        from unittest.mock import patch
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            root=Path(tmp);final,temp,manifest=self.fixture(root)
            plan=cleanup.cleanup_plan(root)
            original=cleanup.os.unlink
            def interrupted(name,*args,**kwargs):
                if name=='item-0':raise KeyboardInterrupt('injected before destruction')
                return original(name,*args,**kwargs)
            with patch.object(cleanup.os,'unlink',side_effect=interrupted):
                with self.assertRaises(KeyboardInterrupt):cleanup.apply_cleanup(plan,dry_run=False)
            self.assertTrue(temp.is_file());self.assertTrue(final.is_file())
    def test_shared_model_and_source_rows_are_never_disposable(self):
        from music_pipeline.cleanup import cleanup_plan,apply_cleanup
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            root=Path(tmp);final,temp,manifest=self.fixture(root)
            model=root/'cache/model.safetensors';model.write_bytes(b'model sentinel')
            manifest['files'].append({'path':'cache/model.safetensors','sha256':hashlib.sha256(model.read_bytes()).hexdigest(),
                                      'kind':'cache','disposable':True,'references':[]})
            manifest['files'].append({'path':'preview/music.wav','sha256':hashlib.sha256(final.read_bytes()).hexdigest(),
                                      'kind':'temporary','disposable':True,'references':[]})
            (root/'cleanup-manifest.json').write_text(json.dumps(manifest))
            plan=cleanup_plan(root);self.assertEqual(len(plan['protected']),2)
            apply_cleanup(plan,dry_run=False)
            self.assertTrue(model.exists());self.assertTrue(final.exists())

    def fixture(self,root):
        (root/'cache').mkdir();(root/'preview').mkdir()
        final=root/'preview/music.wav';final.write_bytes(b'explicit unit-test final sentinel, not production audio')
        temp=root/'cache/task.tmp';temp.write_bytes(b'owned disposable fixture')
        digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
        manifest={'owner':root.name,'active':False,'delivery_verified':True,
                  'final_files':{'preview/music.wav':digest(final)},
                  'files':[{'path':'cache/task.tmp','sha256':digest(temp),'kind':'temporary','disposable':True,'references':[]}]}
        (root/'cleanup-manifest.json').write_text(json.dumps(manifest))
        return final,temp,manifest
    def test_dry_run_preserves_files_and_explicit_cleanup_removes_only_owned_temporary(self):
        from music_pipeline import cleanup
        self.assertTrue(callable(getattr(cleanup,'cleanup_plan',None)))
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            root=Path(tmp);final,temp,manifest=self.fixture(root)
            plan=cleanup.cleanup_plan(root)
            self.assertEqual(len(plan['eligible']),1)
            cleanup.apply_cleanup(plan)
            self.assertTrue(temp.exists())
            result=cleanup.apply_cleanup(plan,dry_run=False)
            self.assertEqual(len(result['removed']),1)
            self.assertFalse(temp.exists())
            self.assertTrue(final.is_file())
