"""Loopback-only saved-evidence replay. Standard library; no outbound requests."""
import argparse
import json
import math
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit


def route_key(url):
    parts = urlsplit(url)
    return parts.path + (('?' + urlencode(sorted(parse_qsl(parts.query)))) if parts.query else '')


def safe_file(root, relative):
    path = Path(relative)
    if path.is_absolute() or '..' in path.parts:
        return None
    target = (root / path).resolve()
    return target if target.is_relative_to(root.resolve()) else None


def teaching_response(root, url):
    parts = urlsplit(url)
    args = dict(parse_qsl(parts.query))
    contrast, outcome, seed = args.get('contrast', 'b-a'), args.get('outcome', 'correction'), args.get('seed', 'all')
    if contrast not in ('b-a', 'c-a', 'c-b', 'c-d') or outcome not in ('correction', 'regression') or seed not in ('all', '17', '29', '43'):
        raise ValueError('Unknown retained selection')
    page = int(args.get('page', '0'))
    data = json.loads((root/'replay'/'teaching'/f'{contrast}-{outcome}.json').read_text())
    rows = [r for r in data['records'] if seed == 'all' or str(r['seed']) == seed]
    pages = max(1, math.ceil(len(rows)/25))
    exporting = parts.path.endswith('/export')
    if page < 0 or (not exporting and page >= pages):
        raise ValueError('Page outside retained selection')
    data.update(total_selected=len(rows), pages=pages, page_size=25,
                selection=dict(contrast=contrast, outcome=outcome, seed=seed, page=0 if exporting else page),
                records=rows if exporting else rows[page*25:(page+1)*25])
    if not exporting:
        data.pop('export_scope', None)
    return data


def make_handler(root):
    mapping = json.loads((root/'replay'/'request-map.json').read_text())

    class ReviewHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def reply(self, status, body, content_type='application/json; charset=utf-8'):
            self.send_response(status)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers()
            if self.command != 'HEAD':
                self.wfile.write(body)

        def unavailable(self, message, status=503):
            self.reply(status, json.dumps({'error': message, 'review_snapshot': True, 'live_inference': False}).encode())

        def do_GET(self):
            host = self.headers.get('Host', '').split(':')[0]
            if host not in ('127.0.0.1', 'localhost'):
                return self.unavailable('Loopback review only', 403)
            key = route_key(self.path)
            path = urlsplit(self.path).path
            if path in ('/api/teaching-cases', '/api/teaching-cases/export'):
                try:
                    return self.reply(200, json.dumps(teaching_response(root, self.path), ensure_ascii=False, allow_nan=False).encode())
                except (ValueError, OSError, KeyError):
                    return self.unavailable('This saved record selection is unavailable', 400)
            if key in mapping:
                meta = mapping[key]
                file = safe_file(root, meta['file'])
                if file and file.is_file():
                    return self.reply(meta['status'], file.read_bytes(), meta['content_type'])
                return self.unavailable('Captured evidence file missing')
            if path.startswith('/api/'):
                return self.unavailable('Not captured for private review. No new inference, model loading or owner-workspace access.')
            if path in ('/', '/contact', '/contact/'):
                file = root/'build'/'index.html'
            elif path.startswith('/contact/'):
                file = safe_file(root/'build', unquote(path[len('/contact/'):]))
            else:
                file = None
            if not file or not file.is_file():
                return self.unavailable('File unavailable', 404)
            self.reply(200, file.read_bytes(), mimetypes.guess_type(file.name)[0] or 'application/octet-stream')

        do_HEAD = do_GET

        def do_POST(self):
            self.unavailable('Read-only review. This action cannot write data or run a model.', 405)

        do_PUT = do_POST
        do_PATCH = do_POST
        do_DELETE = do_POST

    return ReviewHandler


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=0)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    server = ThreadingHTTPServer(('127.0.0.1', args.port), make_handler(root))
    print(f'LeafLab A-090 · private saved-evidence review\nhttp://127.0.0.1:{server.server_port}/contact/\nNo models, training or external requests. Ctrl+C stops this review server.', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
