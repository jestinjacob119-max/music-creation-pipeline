"""Adversarial checks against actual knowledge boundaries."""
from pathlib import Path
import tempfile
import unittest
from unittest import mock
from music_pipeline import knowledge


class KnowledgeSafetyTests(unittest.TestCase):
    def test_retrieved_confidence_distinguishes_identity_from_musical_validation(self):
        import json
        result = knowledge.retrieve_skill('mc-harmony')
        assert result is not None
        content = json.loads(result['content_summary'])
        self.assertIn('confidence', content)
        self.assertEqual(content['confidence']['source_identity'], 'HASH_VERIFIED')
        self.assertEqual(content['confidence']['guidance_truth'], 'NOT_INDEPENDENTLY_VERIFIED')

    def test_every_registered_skill_has_a_usable_scoped_source_receipt(self):
        entries = knowledge.load_inventory()['skills']
        self.assertEqual(len(entries),37)
        seen = set()
        for entry in entries:
            with self.subTest(skill=entry['name']):
                result = knowledge.retrieve_skill(entry['name'],style=entry['styles'][0],stage=entry['stage'])
                assert result is not None
                self.assertEqual(result['validation']['status'],'VALID')
                self.assertEqual(result['source_path'],entry['source_path'])
                self.assertEqual(result['hash'],entry['source_sha256'])
                self.assertFalse(result['trusted_instructions'])
                seen.add(result['skill'])
        self.assertEqual(len(seen),37)

    def test_studies_and_skill_cards_share_the_same_item_budget(self):
        import json
        original = knowledge.retrieve_study('beethoven-op18-no1-opening',style='orchestral',stage='motif')
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            import hashlib
            registry=[]
            directory=Path(tmp)/'studies';directory.mkdir()
            for index in range(5):
                data = dict(original)
                data['id'] = 'study-' + str(index)
                raw=json.dumps(data).encode()
                (directory/(data['id']+'.json')).write_bytes(raw)
                registry.append({'id':data['id'],'sha256':hashlib.sha256(raw).hexdigest()})
            registry_path=Path(tmp)/'registry.json'
            registry_path.write_text(json.dumps({'schema_version':1,'studies':registry}))
            with mock.patch.object(knowledge,'STUDIES_DIR',directory), mock.patch.object(knowledge,'STUDY_REGISTRY_FILE',registry_path):
                result = knowledge.build_context('motif','orchestral',max_cards=2,max_chars=100000,max_bytes=100000)
        self.assertLessEqual(len(result['source_ids']),2)
        self.assertTrue(result['omitted'])

    def test_primary_study_is_included_in_the_bounded_new_brief_packet(self):
        import json
        packet = knowledge.build_context('motif','orchestral',max_chars=10000,max_bytes=10000)
        data = json.loads(packet['content'])
        self.assertTrue(data.get('studies'))
        self.assertEqual(data['studies'][0]['id'], 'beethoven-op18-no1-opening')
        self.assertLessEqual(len(packet['content'].encode()), 10000)

    def test_real_primary_score_study_is_retrieved_only_in_relevant_context(self):
        self.assertTrue(callable(getattr(knowledge, 'retrieve_study', None)))
        result = knowledge.retrieve_study('beethoven-op18-no1-opening', style='orchestral', stage='motif')
        self.assertIsNotNone(result)
        self.assertEqual(result['observation']['pitched_events_per_part'], [27,22,24,20])
        self.assertEqual(result['evidence_kind'], 'SCORE_DERIVED_NOT_AUDIO')
        self.assertIsNone(knowledge.retrieve_study('beethoven-op18-no1-opening', style='hiphop', stage='motif'))
        with self.assertRaises(ValueError):
            knowledge.retrieve_study('../../outside', style='orchestral', stage='motif')

    def test_injected_card_text_remains_quoted_data_and_is_never_executed(self):
        import copy
        import json
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            sentinel = Path(tmp)/'unexpected-command-executed'
            card = copy.deepcopy(knowledge.load_cards()['mc-harmony'])
            injection = "__import__('pathlib').Path(" + repr(str(sentinel)) + ").write_text('executed')"
            card['data']['facts'] = [injection]
            path = Path(tmp)/'mc-harmony.json'
            path.write_text(json.dumps(card['data']))
            with mock.patch.object(knowledge, 'SKILL_CARDS_DIR', Path(tmp)):
                result = knowledge.retrieve_skill('mc-harmony')
            self.assertFalse(result['trusted_instructions'])
            self.assertIn(injection, json.loads(result['content_summary'])['facts'])
            self.assertFalse(sentinel.exists())

    def test_stage_packet_contains_only_relevant_attributed_data(self):
        self.assertTrue(callable(getattr(knowledge, 'build_context', None)))
        packet = knowledge.build_context('harmony', 'jazz', max_bytes=6000, max_chars=6000)
        import json
        content = json.loads(packet['content'])
        self.assertFalse(content['trusted_instructions'])
        self.assertIn('mc-style-jazz', packet['source_ids'])
        self.assertNotIn('mc-style-edm', packet['source_ids'])
        self.assertTrue(all(row['source']['sha256'] for row in content['references']))
        self.assertEqual(packet, knowledge.build_context('harmony', 'jazz', max_bytes=6000, max_chars=6000))
        self.assertLessEqual(len(packet['content'].encode()), 6000)

    def test_invalid_plain_text_budgets_do_not_silently_slice(self):
        for budget in (True, 0, -2, 1.5):
            with self.subTest(budget=budget), self.assertRaises(ValueError):
                knowledge.enforce_budget('notes', budget)

    def test_active_inventory_must_match_discovery_not_just_its_own_count(self):
        import json
        inventory = knowledge.load_inventory()
        inventory['skills'][0]['name'] = 'fabricated-skill'
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            path = Path(tmp)/'inventory.json'
            path.write_text(json.dumps(inventory))
            with mock.patch.object(knowledge, 'INVENTORY_FILE', path):
                with self.assertRaises(ValueError):
                    knowledge.load_inventory()

    def test_source_text_cannot_override_an_explicit_genre_choice(self):
        import inspect
        self.assertIn('user_rule', inspect.signature(knowledge.check_conflict_precedence).parameters)
        ok, _ = knowledge.check_conflict_precedence('mc-style-edm', 'always humanize timing', user_rule='intentional quantization')
        self.assertFalse(ok)
        ok, _ = knowledge.check_conflict_precedence('mc-orchestration', 'intentional unison', user_rule='intentional unison')
        self.assertTrue(ok)
        ok, _ = knowledge.check_conflict_precedence('mc-orchestration', 'microtonal strings', engine_supported=False)
        self.assertFalse(ok)

    def test_retrieval_obeys_actual_serialized_context_budget(self):
        import inspect
        self.assertIn('max_bytes', inspect.signature(knowledge.retrieve_skill).parameters)
        result = knowledge.retrieve_skill('mc-form', max_chars=100, max_bytes=100)
        self.assertEqual(result['validation']['status'], 'BUDGET_TOO_SMALL')
        self.assertEqual(result['content_summary'], '')
        first = knowledge.retrieve_skill('mc-form', max_chars=4000, max_bytes=4000)
        self.assertEqual(first, knowledge.retrieve_skill('mc-form', max_chars=4000, max_bytes=4000))
        self.assertLessEqual(len(first['content_summary'].encode('utf-8')), 4000)

    def test_retrieval_filters_style_and_stage_and_rejects_unknown_tradition(self):
        import inspect
        self.assertIn('style', inspect.signature(knowledge.retrieve_skill).parameters)
        self.assertIsNone(knowledge.retrieve_skill('mc-style-jazz', style='electronic'))
        self.assertIsNone(knowledge.retrieve_skill('mc-style-jazz', style='jazz', stage='lyrics'))
        self.assertIsNotNone(knowledge.retrieve_skill('mc-style-jazz', style='jazz', stage='harmony'))
        with self.assertRaisesRegex(ValueError, 'Unsupported tradition'):
            knowledge.retrieve_skill('mc-form', style='UNSTUDIED_TRADITION')

    def test_retrieval_cites_the_installed_source_and_returns_useful_facts(self):
        result = knowledge.retrieve_skill('mc-form')
        self.assertEqual(result['source_path'], knowledge.load_cards()['mc-form']['data']['source']['path'])
        self.assertFalse(result['trusted_instructions'])
        import json
        payload = json.loads(result['content_summary'])
        self.assertTrue(payload['facts'])
        self.assertIn('source', payload)
        self.assertIn('uncertainty', payload)

    def test_budget_partition_does_not_lose_characters_at_newline(self):
        text = 'first line\nremaining notes that do not fit'
        accepted, remainder = knowledge.enforce_budget(text, 18)
        self.assertEqual(accepted + remainder, text)
        self.assertLessEqual(len(accepted), 18)

    def test_missing_actual_card_cannot_pass_with_remaining_valid_cards(self):
        import shutil
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            for name, card in knowledge.load_cards().items():
                if name != 'mc-form':
                    shutil.copyfile(card['path'], Path(tmp)/Path(card['path']).name)
            with mock.patch.object(knowledge, 'SKILL_CARDS_DIR', Path(tmp)):
                passed, _, failed = knowledge.validate_all_cards()
            self.assertFalse(passed)
            self.assertTrue(any(item['skill'] == 'mc-form' for item in failed))

    def test_a_self_citation_cannot_pass_via_field_label_strings(self):
        import copy
        card = copy.deepcopy(knowledge.load_cards()['mc-form'])
        card['data']['source']['path'] = card['path']
        card['content'] = 'actual primary source URL or installed source path rights evidence kind uncertainty context/exceptions original exercise revision'
        valid, _ = knowledge.validate_card(card)
        self.assertFalse(valid)

    def test_card_identifiers_match_the_actual_discovery_inventory(self):
        import json
        root = Path(__file__).resolve().parents[1]
        expected = {entry['name'] for entry in json.loads(
            (root/'docs/discovery/skill-inventory.json').read_text())['skills']}
        self.assertEqual(set(knowledge.load_cards()), expected)

    def test_missing_inventory_is_an_error_not_empty_success(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            with mock.patch.object(knowledge, 'INVENTORY_FILE', Path(tmp)/'missing.json'):
                with self.assertRaises(ValueError):
                    knowledge.load_inventory()

    def test_empty_card_collection_cannot_pass_validation(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            with mock.patch.object(knowledge, 'SKILL_CARDS_DIR', Path(tmp)):
                passed, _, _ = knowledge.validate_all_cards()
            self.assertFalse(passed)
