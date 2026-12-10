"""Contracts for the note-authored adapter, using real renderer JSON."""
import copy
import unittest

BRIEF = {'genre_or_tradition':'folk','subject_emotional_journey':'hesitation into resolve','duration':14.0,'instrumental_vs_sung':'instrumental','use':'research'}
CHOICE = {'title':'Paper Lantern Test','tempo_hint':96,'motif':[60,64,67,69,67,65,62,60], 'chords':['C','Am','F','G'], 'rhythm_id':'eighths_with_rest','development':'fragment','source_ids':[]}


class InstrumentalTests(unittest.TestCase):
    def test_unknown_locked_control_is_reported_instead_of_ignored(self):
        from music_pipeline.engines.instrumental import compile_score
        brief=copy.deepcopy(BRIEF)
        brief['_user_locked_exact_bowed_articulation']='sul ponticello'
        with self.assertRaisesRegex(ValueError,'Locked'):
            compile_score(brief,CHOICE)

    def test_locked_tempo_is_preserved_when_it_fits_the_requested_duration(self):
        from music_pipeline.engines.instrumental import compile_score
        brief=copy.deepcopy(BRIEF)
        brief['duration']=26
        brief['_user_locked_tempo']=80
        score=compile_score(brief,CHOICE)
        self.assertEqual(score['clock']['tempo'][0][1],80)
        self.assertEqual(score['clock']['bars'],8)

    def test_locked_unsupported_tuning_is_not_silently_reinterpreted(self):
        from music_pipeline.engines.instrumental import compile_score
        brief = copy.deepcopy(BRIEF)
        brief['_user_locked_tuning'] = '31EDO'
        with self.assertRaisesRegex(ValueError,'tuning'):
            compile_score(brief,CHOICE)

    def test_model_choices_with_executable_extra_fields_are_rejected(self):
        from music_pipeline.engines.instrumental import compile_score
        bad = copy.deepcopy(CHOICE)
        bad['command'] = 'must never run'
        with self.assertRaises(ValueError):
            compile_score(BRIEF,bad)

    def test_accepted_bounded_choices_become_a_timed_editable_score(self):
        try:
            from music_pipeline.engines.instrumental import compile_score
        except ImportError:
            self.fail('A usable instrumental compiler is missing')
        score = compile_score(BRIEF, CHOICE)
        self.assertEqual(score['schema'],'music-production/v1')
        self.assertEqual(score['title'],CHOICE['title'])
        self.assertEqual(score['clock']['meter'],[4,4])
        total = score['clock']['bars']*4*60/score['clock']['tempo'][0][1]+score['clock']['tail_seconds']
        self.assertAlmostEqual(total,BRIEF['duration'])
        self.assertGreaterEqual(len(score['tracks']),3)
        self.assertTrue(all(track['notes'] for track in score['tracks']))
        self.assertEqual(BRIEF['duration'],14.0)
