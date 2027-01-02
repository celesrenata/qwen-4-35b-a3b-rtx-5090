"""Offline stream and crossover tests. Run from FOXFIRE-66 after sourcing path.sh."""
import contextlib
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import controller as ctl


class FixtureServer(ThreadingHTTPServer):
    request_queue_size = 64


class Stream(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'basalt_gpu_expert_slots{gpu="0"} 10240\n')

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.send_response(200)
        self.end_headers()

        def send(data):
            self.wfile.write(b'data: ' + json.dumps(data).encode() + b'\n\n')

        send(dict(choices=[dict(delta=dict(content='private'))]))
        self.server.sync.wait(5)
        time.sleep(.02)
        send(dict(choices=[dict(delta=dict(content=' text'), finish_reason='length')]))
        send(dict(choices=[], usage=dict(completion_tokens=req['max_tokens'],
                                        prompt_tokens_details=dict(cached_tokens=0))))
        if req['model'] != 'broken':
            self.wfile.write(b'data: [DONE]\n\n')


class TestController(unittest.TestCase):
    def test_crossover(self):
        arms = []

        @contextlib.contextmanager
        def server(out, engine):
            arms.append(engine.name)
            yield

        with (tempfile.TemporaryDirectory() as tmp,
              FixtureServer(('127.0.0.1', 0), Stream) as http,
              patch.object(ctl.measure, 'URL', f'http://127.0.0.1:{http.server_port}'),
              patch.object(ctl, 'preflight'),
              patch.object(ctl.common, 'server', server),
              patch.object(ctl.common, 'req', return_value={'data': [{'id': 'test'}]}),
              patch.object(ctl, 'PLAN', [('mixed', 16, 128)])):
            http.sync = threading.Barrier(16)
            thread = threading.Thread(target=http.serve_forever)
            thread.start()
            try:
                root = Path(tmp)
                ctl.run(root)
                self.assertEqual(tuple(arms), ctl.ORDER)
                for i in range(2):
                    pair, = json.loads((root / f'pair-{i}.json').read_text())
                    self.assertTrue(pair['valid'] and pair['slots_matched'] and pair['cache_matched'])
                    self.assertEqual(pair['output_mismatches'], [])
                raw = (root / '0-engine/mixed-16.json').read_text()
                self.assertNotIn('private', raw)
                a, b = json.loads(raw), json.loads(raw)
                b['rows'][7]['sha'] = 'changed'
                self.assertEqual(ctl.compare(a, b)['output_mismatches'], [7])
                http.sync = threading.Barrier(1)
                self.assertFalse(ctl.measure.cell('broken', 'mixed', 1, 8)['valid'])
            finally:
                http.shutdown()
                thread.join()

    def test_busy_gpu(self):
        with patch.object(ctl.subprocess, 'check_output', return_value='4077'):
            with self.assertRaisesRegex(RuntimeError, 'free'):
                ctl.preflight()


if __name__ == '__main__':
    unittest.main()
