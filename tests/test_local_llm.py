"""Local model boundaries; hand-authored JSON fixtures are not model evidence."""
import json
import unittest
from test_instrumental import CHOICE


class LocalModelTests(unittest.TestCase):
    def test_repair_cannot_rewrite_the_recorded_first_wire_request(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from threading import Thread
        from pathlib import Path
        import tempfile
        from test_instrumental import BRIEF
        from music_pipeline.engines.local_llm import request_choice
        sent=[]
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):
                pass
            def do_POST(self):
                payload=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                sent.append(payload)
                self.send_response(422 if len(sent)==1 else 200)
                self.send_header('Content-Type','application/json');self.end_headers()
                response={'fixture_error':'first attempt deliberately rejected'} if len(sent)==1 else {
                    'model':'music-pipeline-completion-9b','fixture_not_model_evidence':True,
                    'choices':[{'message':{'content':json.dumps(CHOICE)}}]}
                self.wfile.write(json.dumps(response).encode())
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        worker=Thread(target=server.serve_forever,daemon=True);worker.start()
        try:
            with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
                report=request_choice(BRIEF,Path(tmp)/'job',assisted=False,max_repairs=1,
                    endpoint='http://127.0.0.1:'+str(server.server_port)+'/v1')
            self.assertEqual(len(report['attempts']),2)
            self.assertEqual(report['attempts'][0]['request'],sent[0])
            self.assertEqual(report['attempts'][1]['request'],sent[1])
        finally:
            server.shutdown();server.server_close();worker.join()

    def test_remote_or_credential_bearing_endpoint_is_rejected_before_io(self):
        from music_pipeline.engines import local_llm
        self.assertTrue(callable(getattr(local_llm,'validate_endpoint',None)))
        for url in ['https://api.example.com/v1','http://127.0.0.1.evil.invalid/v1',
                    'http://user:secret@127.0.0.1:1234/v1','file:///etc/passwd',
                    'http://127.0.0.1:1234/v1?token=secret']:
            with self.subTest(url=url),self.assertRaises(ValueError):
                local_llm.validate_endpoint(url)
        self.assertEqual(local_llm.validate_endpoint('http://127.0.0.1:1234/v1'),'http://127.0.0.1:1234/v1')

    def test_duplicate_json_fields_cannot_override_an_earlier_value(self):
        from music_pipeline.engines.local_llm import parse_choice
        text = json.dumps(CHOICE)[:-1] + ',"title":"overridden"}'
        with self.assertRaises(ValueError):
            parse_choice(text,allowed_source_ids=[])

    def test_valid_model_json_is_validated_as_musical_data(self):
        try:
            from music_pipeline.engines.local_llm import parse_choice
        except ImportError:
            self.fail('A usable bounded local-model adapter is missing')
        self.assertEqual(parse_choice(json.dumps(CHOICE),allowed_source_ids=[]),CHOICE)

    def test_decoded_surrogates_are_plain_validation_errors_not_encoding_exceptions(self):
        from music_pipeline.engines.local_llm import _parse_object
        for text in ('{"reason":"\\ud800"}', '{"reason":"\\udc00"}',
                     '{"\\ud800":"value"}', '{"nested":["\\udc00"]}', chr(0xD800)):
            with self.subTest(text=repr(text)):
                with self.assertRaises(ValueError) as caught:
                    _parse_object(text)
                self.assertIs(type(caught.exception), ValueError)
                self.assertIn('Unicode', str(caught.exception))

    def test_receipt_json_losslessly_escapes_arbitrary_decoded_strings(self):
        from pathlib import Path
        import tempfile
        from music_pipeline.engines.local_llm import _write_json_receipt
        value = {'response': {chr(0xD800): ['valid 羽🪶', chr(0xDC00), r'\ud800']}}
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            directory = Path(tmp)
            _write_json_receipt(directory, 'fixture.json', value)
            raw = (directory / 'fixture.json').read_bytes()
        self.assertEqual(json.loads(raw), value)
        self.assertIn(b'\\ud800', raw)
        self.assertIn(b'\\udc00', raw)
