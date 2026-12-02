import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROJECT=Path(__file__).resolve().parents[1]
BRIEF={'schema_version':2,'genre_or_tradition':'folk','subject':'CLI mechanical fixture','emotion':'no human emotional judgment','subject_emotional_journey':'CLI mechanical fixture; intended emotion: no human emotional judgment','vocal_type':'not_applicable','duration':26,'duration_range':[24,30],'instrumental_vs_sung':'instrumental','lyrics_language':None,'use':'research'}
CHOICE={'title':'CLI research fixture','tempo_hint':96,'motif':[60,64,67,69,67,65,62,60],'chords':['C','Am','F','G'],'rhythm_id':'eighths_with_rest','development':'fragment','source_ids':[]}

class CliTests(unittest.TestCase):
    def test_feedback_command_persists_only_an_explicitly_attributed_event(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            root=Path(tmp);event=root/'event.json'
            event.write_text(json.dumps({'source':'test','by':'CLI fixture, not a human','genre_or_tradition':'folk',
                'decision':'rhythm_id','value':'spacious_quarters','approved':True,'reason':'Mechanical persistence verification only.'}))
            result=self.call('feedback','--event',str(event),'--store',str(root/'feedback'))
            self.assertEqual(result.returncode,0,result.stderr)
            saved=json.loads(result.stdout)
            self.assertEqual(json.loads(Path(saved['record_path']).read_text())['source'],'test')

    def test_identical_new_briefs_get_distinct_request_folders(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            root=Path(tmp);brief=root/'brief.json';brief.write_text(json.dumps(BRIEF))
            paths=[]
            for _ in range(2):
                result=self.call('new','--brief',str(brief),'--root',str(root/'runs'),'--stop-after','plan')
                self.assertEqual(result.returncode,0,result.stderr)
                paths.append(json.loads(result.stdout)['_path'])
            self.assertNotEqual(paths[0],paths[1])

    @unittest.skipUnless(__import__('os').environ.get('MUSIC_REAL_AUDIO')=='1','Actual end-to-end audio gate')
    def test_resume_renders_and_reuses_verified_audio_without_claiming_delivery(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            root=Path(tmp);brief=root/'input.json';brief.write_text(json.dumps(BRIEF))
            choice=root/'choice.json';choice.write_text(json.dumps(CHOICE))
            created=self.call('new','--brief',str(brief),'--root',str(root/'runs'),'--stop-after','plan')
            self.assertEqual(created.returncode,0,created.stderr)
            path=json.loads(created.stdout)['_path']
            result=self.call('resume','--run',path,'--choices',str(choice))
            self.assertEqual(result.returncode,0,result.stderr)
            data=json.loads(result.stdout)
            self.assertEqual(data['state'],'AUDITION_PENDING')
            self.assertIsNot(data['evidence'].get('audition_approved'),True)
            wav=Path(data['evidence']['preview'])/'music.wav'
            self.assertTrue(wav.is_file())
            before=wav.stat().st_mtime_ns
            again=self.call('resume','--run',path)
            self.assertEqual(again.returncode,0,again.stderr)
            self.assertEqual(wav.stat().st_mtime_ns,before)
            self.assertEqual(json.loads(again.stdout)['revision'],data['revision'])
            revised_choice=root/'revision.json'
            revised_choice.write_text(json.dumps({**CHOICE,'motif':[62,65,69,71,69,67,64,62]}))
            old_bytes=wav.read_bytes()
            revised=self.call('revise','--run',path,'--choices',str(revised_choice),'--reason','Change only the motif for a targeted revision fixture')
            self.assertEqual(revised.returncode,0,revised.stderr)
            rerendered=self.call('resume','--run',path)
            self.assertEqual(rerendered.returncode,0,rerendered.stderr)
            updated=json.loads(rerendered.stdout)
            second=Path(updated['evidence']['preview'])/'music.wav'
            self.assertNotEqual(second,wav)
            self.assertEqual(wav.read_bytes(),old_bytes)
            self.assertEqual(updated['brief'],data['brief'])
            self.assertNotEqual(second.read_bytes(),old_bytes)
            wav=second
            (wav.parent/'Description.md').write_text('tampered review metadata')
            tampered=self.call('resume','--run',path)
            self.assertNotEqual(tampered.returncode,0,'Resume must detect a changed research package')

    def test_symlinked_run_root_never_creates_directories_outside_ownership(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            root=Path(tmp);outside=root/'outside';outside.mkdir()
            link=root/'link';link.symlink_to(outside,target_is_directory=True)
            brief=root/'brief.json';brief.write_text(json.dumps(BRIEF))
            result=self.call('new','--brief',str(brief),'--root',str(link/'new-folder'),'--stop-after','plan')
            self.assertNotEqual(result.returncode,0)
            self.assertEqual(list(outside.iterdir()),[])

    def call(self,*args):
        return subprocess.run([sys.executable,'-m','music_pipeline',*args],cwd=PROJECT,capture_output=True,text=True)
    def test_new_run_reaches_a_persistent_plan_and_status_can_read_it(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            root=Path(tmp);brief=root/'input.json';brief.write_text(json.dumps(BRIEF))
            result=self.call('new','--brief',str(brief),'--root',str(root/'runs'),'--stop-after','plan')
            self.assertEqual(result.returncode,0,result.stderr)
            data=json.loads(result.stdout)
            self.assertEqual(data['state'],'PLAN')
            status=self.call('status','--run',data['_path'])
            self.assertEqual(status.returncode,0,status.stderr)
            self.assertEqual(json.loads(status.stdout)['brief'],BRIEF)
