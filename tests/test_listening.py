"""Mechanical review fixtures. None of these events is real listener approval."""
import copy
import importlib
import unittest
from typing import Any
from importlib.util import find_spec

# Pure data fixture, not a renderer receipt or production run.
RUN: dict[str, Any] = {'_path':'/owned/mechanical-fixture','state':'AUDITION_PENDING',
       'brief':{'instrumental_vs_sung':'sung'},
       'evidence':{'preview':'/owned/mechanical-fixture/preview', 'take_index':1,
                   'preview_files':{'music.wav':'a'*64},
                   'lyrics':'[Verse]\nA lantern waits beside the door\nMy coat lies folded on the floor'}}
ASR = {'word_edit_distance':2,'recognized_text':'beside the door'}

class ListeningTests(unittest.TestCase):
    def module(self):
        self.assertIsNotNone(find_spec('music_pipeline.listening'))
        return importlib.import_module('music_pipeline.listening')

    def test_declared_human_lyric_review_does_not_promote_the_song(self):
        module = self.module()
        self.assertTrue(callable(getattr(module, 'validate_review', None)))
        packet = module._packet(RUN, {'asr':ASR})
        event = {'source':'human', 'reviewer':'SIMULATED UNIT FIXTURE, not a person',
                 'audio_sha256':packet['audio_sha256'], 'lyrics_sha256':packet['lyrics_sha256'],
                 'take_index':1, 'heard_full_audio':True,
                 'phrasing_pass':True, 'ending_pass':True, 'vocal_type_match':True,
                 'judgments':[{'line_id':row['line_id'],'heard_text':row['expected'],
                               'verdict':'asr_error'} for row in packet['lines']]}
        result = module.validate_review(packet, event)
        self.assertEqual(result['status'],'LYRICS_CONFIRMED_BY_DECLARED_LISTENER')
        self.assertEqual(result['raw_asr'], ASR)
        self.assertEqual(result['reviewed_lines'], 2)
        self.assertIs(result['audition_approved'],False)
        self.assertIs(result['listener_identity_authenticated'],False)

    def test_invalid_or_stale_declarations_cannot_be_accepted(self):
        module = self.module()
        packet = module._packet(RUN, {'asr':ASR})
        good = {'source':'human', 'reviewer':'SIMULATED UNIT FIXTURE, not a person',
                'audio_sha256':packet['audio_sha256'], 'lyrics_sha256':packet['lyrics_sha256'],
                'take_index':1, 'heard_full_audio':True, 'phrasing_pass':True,
                'ending_pass':True, 'vocal_type_match':True,
                'judgments':[{'line_id':r['line_id'],'heard_text':r['expected'],'verdict':'match'}
                             for r in packet['lines']]}
        for change in ({'source':'model'}, {'source':'test'}, {'reviewer':' '},
                       {'audio_sha256':'b'*64}, {'lyrics_sha256':'b'*64},
                       {'take_index':2}, {'take_index':True}, {'heard_full_audio':1},
                       {'judgments':None}, {'judgments':[good['judgments'][0]]*2},
                       {'judgments':[{'line_id':99,'heard_text':'x','verdict':'match'}]},
                       {'judgments':[{'line_id':True,'heard_text':'x','verdict':'match'}]},
                       {'judgments':[{'line_id':1,'heard_text':'different words','verdict':'match'}]},
                       {'judgments':[{'line_id':1,'heard_text':'x','verdict':'approved'}]},
                       {'judgments':[{'line_id':1,'heard_text':'x','verdict':[]}]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                module.validate_review(packet, {**good, **change})
        partial = module.validate_review(packet, {**good,'judgments':good['judgments'][:1]})
        self.assertEqual(partial['status'], 'REVIEW_INCOMPLETE')
        self.assertIs(partial['audition_approved'],False)
        uncertain = copy.deepcopy(good)
        uncertain['judgments'][0]['verdict'] = 'uncertain'
        self.assertEqual(module.validate_review(packet, uncertain)['status'], 'LYRIC_PROBLEMS_REPORTED')

    @unittest.skipUnless(__import__('os').environ.get('MUSIC_REAL_AUDIO')=='1', 'Real renderer and listening CLI integration')
    def test_real_review_pack_and_declared_event_remain_bound_to_exact_audio(self):
        import json, subprocess, sys, tempfile
        from pathlib import Path
        from music_pipeline.coordinator import new_run
        from test_cli import BRIEF, CHOICE
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            root = Path(tmp)
            run = new_run(BRIEF, root/'runs', choices=CHOICE)
            target = root/'review'
            command = [sys.executable,'-m','music_pipeline','listening-pack',
                       '--run',run['_path'],'--output',str(target)]
            result = subprocess.run(command,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            packet = json.loads((target/'packet.json').read_text())
            self.assertEqual(packet['audio_sha256'],run['evidence']['preview_files']['music.wav'])
            self.assertEqual(packet['status'],'AWAITING_HUMAN_LISTENING')
            repeated = subprocess.run(command,capture_output=True,text=True)
            self.assertNotEqual(repeated.returncode,0)
            # Only an incomplete, explicitly simulated declaration in a disposable fixture.
            event = json.loads((target/'review-template.json').read_text())
            event['source']='human';event['reviewer']='SIMULATED UNIT FIXTURE, not a real listener'
            self.assertTrue(callable(getattr(self.module(),'record_review',None)))
            record = self.module().record_review(run['_path'],event)
            self.assertEqual(record['status'],'REVIEW_INCOMPLETE')
            self.assertIs(record['audition_approved'],False)
            self.assertTrue(Path(record['record_path']).is_file())
            source = Path(run['evidence']['preview'])/'music.wav'
            source.write_bytes(source.read_bytes()+b'tampered')
            with self.assertRaises(ValueError):
                self.module().record_review(run['_path'],event)

    def test_new_sung_release_refuses_missing_lyric_review_before_publication(self):
        import tempfile
        from pathlib import Path
        from music_pipeline.contracts import create_run, _atomic_persist_run
        from music_pipeline.state import load_run
        from music_pipeline.coordinator import approve_run
        from test_english_controls import CURRENT
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            path = create_run(Path(tmp), CURRENT)
            partial = load_run(path)
            partial['state'] = 'AUDITION_PENDING'  # incomplete mechanical state fixture, no rendered evidence
            partial['evidence']['preview_files'] = {'music.wav':'0'*64}  # not audio evidence
            _atomic_persist_run(path, partial)
            event = {'audition_approved':True,'approval_source':'human',
                     'approved_by':'SIMULATED UNIT FIXTURE, not a real listener',
                     'brief_adherence_pass':True,'rights_status':'RESEARCH_ALLOWED',
                     'run':str(path),'take_index':1,'audio_sha256':'0'*64}
            with self.assertRaisesRegex(ValueError,'lyric|listening'):
                approve_run(path,event)
            self.assertFalse(list(path.glob('delivery-*')))

    @unittest.skipUnless(__import__('os').environ.get('MUSIC_REAL_AUDIO')=='1', 'Retained historical qualification package')
    def test_legacy_packet_uses_retained_hashes_without_migrating_frozen_state(self):
        import tempfile
        from pathlib import Path
        root = Path('/Users/jestin/Desktop/OutPut/Music_Works/Music-Work/Tests/Qualification-90f4c3c778/sung-runs/run-b68b00c3ccc2')
        if not root.is_dir():
            self.skipTest('Retained original fixture is not installed on this host')
        before = (root/'state.json').read_bytes()
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            result = self.module().prepare_review(root, Path(tmp)/'review')
            self.assertEqual(result['audio_sha256'],'f49f8036aa05faad7269c28598701cea1a276bb5f7ca584b0cf29652cf2aa54f')
            self.assertEqual(result['status'],'AWAITING_HUMAN_LISTENING')
        self.assertEqual((root/'state.json').read_bytes(),before)

    def test_revision_invalidates_a_prior_listening_pointer(self):
        import tempfile
        from pathlib import Path
        from music_pipeline.contracts import create_run, _atomic_persist_run
        from music_pipeline.state import load_run
        from music_pipeline.coordinator import revise_run
        from test_cli import BRIEF, CHOICE
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            path = create_run(Path(tmp), BRIEF)
            partial = load_run(path)
            partial['state']='AUDITION_PENDING'
            partial['evidence']['listening_review']={'path':'simulation-only','sha256':'a'*64}
            _atomic_persist_run(path,partial)
            changed = revise_run(path,reason='Mechanical acceptance-invalidation fixture',choices=CHOICE)
            self.assertNotIn('listening_review',changed['evidence'])

    def test_changed_expected_lyrics_cannot_relabel_an_existing_take(self):
        with self.assertRaisesRegex(ValueError, 'lyrics'):
            self.module()._packet(RUN, {'asr':ASR,'lyrics':'Different original frozen words'})

    @unittest.skipUnless(__import__('os').environ.get('MUSIC_REAL_AUDIO')=='1', 'Actual two-take stale-declaration rejection')
    def test_actual_changed_take_rejects_the_previous_take_declaration(self):
        import json, tempfile
        from pathlib import Path
        from music_pipeline.coordinator import new_run, revise_run, resume
        from test_cli import BRIEF, CHOICE
        module = self.module()
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            root = Path(tmp)
            first = new_run(BRIEF, root/'runs', choices=CHOICE)
            module.prepare_review(first['_path'],root/'review')
            old_event = json.loads((root/'review/review-template.json').read_text())
            old_event.update(source='human',reviewer='SIMULATED UNIT FIXTURE, not a listener')
            revise_run(first['_path'],reason='Mechanical two-take binding test',
                       choices={**CHOICE,'motif':[62,65,69,71,69,67,64,62]})
            second = resume(first['_path'])
            self.assertNotEqual(second['evidence']['preview_files']['music.wav'],old_event['audio_sha256'])
            with self.assertRaisesRegex(ValueError,'stale|another exact take'):
                module.record_review(second['_path'],old_event)
            self.assertFalse(list((Path(second['_path'])/'evidence').glob('listening-*.json')))

    def test_packet_preserves_raw_errors_without_claiming_listening(self):
        packet = self.module()._packet(RUN, {'asr':ASR})
        self.assertEqual(packet['audio_sha256'], 'a'*64)
        self.assertEqual(packet['raw_asr'], ASR)
        self.assertEqual(packet['lyrics'], RUN['evidence']['lyrics'])
        self.assertEqual(len(packet['lines']), 2)
        self.assertTrue(all(row['status']=='UNREVIEWED' for row in packet['lines']))
        self.assertEqual(packet['status'],'AWAITING_HUMAN_LISTENING')
        self.assertIs(packet['audition_approved'],False)
        self.assertIsNone(packet['reviewer'])

    def test_hindi_and_tamil_unicode_combining_marks_are_preserved_in_review_validation(self):
        import unicodedata
        module = self.module()
        hi_line = 'तेरी आँखों में वो सुबह है'
        ta_line = 'உன் கண்களில் மொழி தொடும்'
        unicode_run = {
            '_path': '/owned/unicode-fixture',
            'state': 'AUDITION_PENDING',
            'brief': {'instrumental_vs_sung': 'sung', 'vocal_type': 'female'},
            'evidence': {
                'preview': '/owned/unicode-fixture/preview',
                'take_index': 1,
                'preview_files': {'music.wav': 'c' * 64},
                'lyrics': f'[Verse 1]\n{hi_line}\n{ta_line}',
            },
        }
        packet = module._packet(unicode_run, {'asr': {'status': 'SKIPPED_NON_ENGLISH'}})
        nfd_hi = unicodedata.normalize('NFD', hi_line) + '।'
        nfd_ta = unicodedata.normalize('NFD', ta_line) + ','
        good_event = {
            'source': 'human',
            'reviewer': 'SIMULATED UNICODE FIXTURE, not a person',
            'audio_sha256': packet['audio_sha256'],
            'lyrics_sha256': packet['lyrics_sha256'],
            'take_index': 1,
            'heard_full_audio': True,
            'phrasing_pass': True,
            'ending_pass': True,
            'vocal_type_match': True,
            'judgments': [
                {'line_id': 1, 'heard_text': nfd_hi, 'verdict': 'match'},
                {'line_id': 2, 'heard_text': nfd_ta, 'verdict': 'match'},
            ],
        }
        confirmed = module.validate_review(packet, good_event)
        self.assertEqual(confirmed['status'], 'LYRICS_CONFIRMED_BY_DECLARED_LISTENER')
        self.assertTrue(confirmed['pilot_listening_pass'])

        # Mutating a single matra / vowel sign / pulli must fail validation.
        for bad_line_1, bad_line_2 in (
            ('तेरा आँखों में वो सुबह है', ta_line),
            ('तेरी आंखों में वो सुबह है', ta_line),
            (hi_line, 'உன் கணகளில் மொழி தொடும்'),
            (hi_line, 'உன் கண்களின் மொழி தொடும்'),
            (hi_line, 'உன் கண்களில் மெழி தொடும்'),
        ):
            bad_event = copy.deepcopy(good_event)
            bad_event['judgments'][0]['heard_text'] = bad_line_1
            bad_event['judgments'][1]['heard_text'] = bad_line_2
            with self.subTest(bad_line_1=bad_line_1, bad_line_2=bad_line_2), self.assertRaises(ValueError):
                module.validate_review(packet, bad_event)
