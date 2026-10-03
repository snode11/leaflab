"""Loopback-only HTTP boundary. No runtime is created implicitly."""

import base64
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets

from .adapter import decode_image, image_uri

MAX_REQUEST_BYTES = 12 * 1024 * 1024
WEB = Path(__file__).with_name('web')


def make_server(session, *, host='127.0.0.1', port=8769, generated_test=False, reference_loader=None):
    """Caller admits the trained runtime; generated_test only marks QA visibly.

    reference_loader is a trusted local image-id resolver, never a browser path.
    Returned bytes are rechecked against the training bank's content digest.
    """
    if host != '127.0.0.1':
        raise ValueError('Only 127.0.0.1 loopback binding is allowed.')
    token = secrets.token_urlsafe(32)

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(5)

        def log_message(self, *_):
            pass  # No upload, request or local-path logging.

        def _allowed(self):
            allowed = {f'127.0.0.1:{self.server.server_port}', f'localhost:{self.server.server_port}'}
            hosts = self.headers.get_all('Host', [])
            origins = self.headers.get_all('Origin', [])
            return (len(hosts) == 1 and hosts[0] in allowed and len(origins) <= 1
                    and (not origins or origins[0] in {'http://' + x for x in allowed}))

        def _send(self, status, payload, mime='application/json'):
            body = json.dumps(payload, allow_nan=False).encode() if mime == 'application/json' else payload
            self.send_response(status)
            self.send_header('Content-Type', mime + '; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.send_header('Content-Security-Policy', "default-src 'self'; img-src 'self' data: blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if not self._allowed():
                return self._send(403, {'error': 'Local origin required.'})
            routes = {'/': ('index.html', 'text/html'), '/app.js': ('app.js', 'text/javascript'),
                      '/style.css': ('style.css', 'text/css')}
            if self.path not in routes:
                return self._send(404, {'error': 'Not found.'})
            name, mime = routes[self.path]
            content = (WEB / name).read_text()
            if name == 'index.html':
                content = content.replace('__TOKEN__', token).replace('__QA__',
                    'GENERATED TEST · no scientific predictions' if generated_test else 'LOCAL RESEARCH · three-class model')
            self._send(200, content.encode(), mime)

        def do_POST(self):
            if (not self._allowed() or len(self.headers.get_all('X-Session-Token', [])) != 1
                    or not secrets.compare_digest(self.headers.get('X-Session-Token', ''), token)):
                return self._send(403, {'error': 'Local session token required.'})
            response, status = None, 400
            try:
                lengths = self.headers.get_all('Content-Length', [])
                if (len(lengths) != 1 or not lengths[0].isdigit()
                        or not 0 < int(lengths[0]) <= MAX_REQUEST_BYTES
                        or self.headers.get('Transfer-Encoding') is not None
                        or self.headers.get_all('Content-Type') != ['application/json']):
                    raise ValueError('Invalid request bounds or content type.')
                body = self.rfile.read(int(lengths[0]))
                payload = json.loads(body)
                fields = {'/api/upload': {'image'}, '/api/baseline': {'upload_id'},
                    '/api/focus': {'upload_id', 'parent_event_id', 'box'},
                    '/api/undo': {'upload_id'}, '/api/reset': set(), '/api/export': set(),
                    '/api/preview': {'event_id'}, '/api/reference': {'image_id'}}
                if self.path not in fields:
                    return self._send(404, {'error': 'Not found.'})
                if type(payload) is not dict or set(payload) != fields[self.path]:
                    raise ValueError('Invalid request fields.')
                if self.path == '/api/upload':
                    response = session.upload(payload['image'])
                elif self.path == '/api/baseline':
                    response = session.predict_baseline(**payload)
                elif self.path == '/api/focus':
                    response = session.predict_focus(**payload)
                elif self.path == '/api/undo':
                    response = session.undo(**payload)
                elif self.path == '/api/reset':
                    response = session.reset()
                elif self.path == '/api/export':
                    response = session.export_record()
                    response['generated_test'] = generated_test
                    response['evidence_status'] = (
                        'generated fixture; no scientific predictions' if generated_test
                        else 'research prediction; not a clinical diagnosis')
                elif self.path == '/api/preview':
                    previews = session.previews(payload['event_id'])
                    response = {'previews': previews,
                                'preview': previews[0]['image_data_url'] if len(previews) == 1 else None}
                else:
                    cards = session.export_record()['references']
                    card = next((c for c in cards if c['image_id'] == payload['image_id']), None)
                    if card is None or reference_loader is None:
                        raise ValueError('Reference image unavailable.')
                    raw = reference_loader(card['image_id'])
                    if type(raw) is not bytes or hashlib.sha256(raw).hexdigest() != card['content_sha256']:
                        raise ValueError('Reference image integrity failure.')
                    image, _ = decode_image(base64.b64encode(raw).decode())
                    image.thumbnail((280, 280))
                    response = {'preview': image_uri(image)}
                status = 200
            except Exception:
                # Never echo exceptions, filesystem paths, input bodies or pixels.
                response = {'error': 'Request failed. Check the input, session state or available runtime; retry or reset.'}
            self._send(status, response)

    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    server.session_token = token
    return server
