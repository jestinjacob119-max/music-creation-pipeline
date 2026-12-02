import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from music_pipeline.versions import stage_version,promote,rollback

PROJECT=Path(__file__).resolve().parents[1]
class LaunchTests(unittest.TestCase):
    def test_launcher_executes_verified_active_snapshot_and_rollback(self):
        self.assertTrue((PROJECT/'scripts/launch.py').is_file(),'Missing version-aware launcher')
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            root=Path(tmp);source=root/'source';(source/'music_pipeline').mkdir(parents=True);store=root/'versions'
            component=source/'music_pipeline/__main__.py'
            component.write_text("print('verified version A')")
            a=stage_version(store,'A',source,['music_pipeline/__main__.py'])
            promote(store,'A',{'test_exit_code':0,'candidate_digest':a['digest'],'scope':'isolated launcher fixture'})
            def launch():
                result=subprocess.run([sys.executable,str(PROJECT/'scripts/launch.py'),'--version-store',str(store)],capture_output=True,text=True)
                self.assertEqual(result.returncode,0,result.stderr);return result.stdout.strip()
            self.assertEqual(launch(),'verified version A')
            component.write_text("print('verified version B')")
            b=stage_version(store,'B',source,['music_pipeline/__main__.py'])
            promote(store,'B',{'test_exit_code':0,'candidate_digest':b['digest'],'scope':'isolated launcher fixture'})
            self.assertEqual(launch(),'verified version B')
            rollback(store,'A');self.assertEqual(launch(),'verified version A')
            (store/'A/music_pipeline/__main__.py').write_text("print('modified candidate must not execute')")
            result=subprocess.run([sys.executable,str(PROJECT/'scripts/launch.py'),'--version-store',str(store)],capture_output=True,text=True)
            self.assertNotEqual(result.returncode,0)
            self.assertNotIn('modified candidate must not execute',result.stdout)
