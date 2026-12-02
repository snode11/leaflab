import importlib.util
import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path


MODULE = Path(__file__).resolve().parents[2] / 'tools/demo_library_20261029.py'


class DemoLibraryTests(unittest.TestCase):
    def test_preserved_demo_library_is_read_only_and_complete(self):
        self.assertTrue(MODULE.is_file(), 'A separate read-only demo library has not been created')
        spec = importlib.util.spec_from_file_location('demo_library', MODULE)
        lib = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(lib)
        self.assertGreaterEqual(len(lib.APPS), 9)
        self.assertGreaterEqual(len(lib.ARCHIVES), 12)
        self.assertGreaterEqual(len(lib.PROTOTYPES), 5)
        self.assertGreaterEqual(len(lib.TOOLS), 9)
        self.assertTrue(all(Path(row['path']).is_file() for row in lib.PROTOTYPES))
        server = ThreadingHTTPServer(('127.0.0.1', 0), lib.Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        base = f'http://127.0.0.1:{server.server_port}'
        try:
            with urllib.request.urlopen(base + '/') as response:
                body = response.read().decode()
                self.assertIn('The earlier demos are still here', body)
                self.assertIn('Background experiment', body)
                self.assertIn('Saved view', body)
                self.assertIn('APERTURE', body)
                self.assertIn('No models run from this library', body)
            with urllib.request.urlopen(base + '/inventory.json') as response:
                inventory = json.load(response)
                self.assertEqual(len(inventory['apps']), len(lib.APPS))
                self.assertEqual(len(inventory['archives']), len(lib.ARCHIVES))
            for path in ['/../../etc/passwd', '/workspace/leaflab.sqlite3', '/api/jobs', '/prototype/unknown.html']:
                with self.assertRaises(urllib.error.HTTPError) as error:
                    urllib.request.urlopen(base + path)
                self.assertEqual(error.exception.code, 404)
            request = urllib.request.Request(base + '/api/jobs', data=b'{}', method='POST')
            with self.assertRaises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(request)
            self.assertEqual(error.exception.code, 405)
        finally:
            server.shutdown()
            server.server_close()
            worker.join()


if __name__ == '__main__':
    unittest.main()
