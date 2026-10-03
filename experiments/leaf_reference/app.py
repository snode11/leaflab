"""Local, prediction-blind region marking. No model or network service is needed."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import secrets
import tempfile
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

from PIL import Image, ImageOps

from .data import load_manifest, validate_annotation


class AnnotationStore:
    def __init__(self, manifest_path, output_dir, annotator_id):
        if not isinstance(annotator_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,40}', annotator_id):
            raise ValueError('Use an annotator name with 1–40 letters, digits, hyphens or underscores.')
        self.annotator_id = annotator_id
        self.manifest_path = Path(manifest_path).resolve()
        self.manifest = load_manifest(self.manifest_path)
        self.manifest_sha256 = hashlib.sha256(self.manifest_path.read_bytes()).hexdigest()
        self.root = Path(self.manifest['image_root']).resolve()
        self.items = {item['image_id']: item for item in self.manifest['items']}
        self.output = Path(output_dir).resolve() / (annotator_id + '.json')
        self.lock = threading.RLock()
        self.annotations = {}
        self.revisions = []
        if self.output.exists():
            saved = json.loads(self.output.read_text())
            if saved.get('manifest_sha256') != self.manifest_sha256:
                raise ValueError('Saved annotations belong to a different manifest; preserve them and choose a new folder.')
            if saved.get('annotator_id') != annotator_id or saved.get('schema_version') != 1:
                raise ValueError('Invalid saved annotation identity/schema.')
            for row in saved['annotations']:
                self._validate(row)
                if row['image_id'] in self.annotations:
                    raise ValueError('Duplicate saved annotation.')
                self.annotations[row['image_id']] = row
            self.revisions = saved.get('revisions', [])

    def public_items(self):
        with self.lock:
            return [{'image_id': key, 'saved': key in self.annotations} for key in self.items]

    def image(self, image_id):
        if image_id not in self.items:
            raise KeyError(image_id)
        item = self.items[image_id]
        path = (self.root / item['image_path']).resolve()
        if not path.is_relative_to(self.root):
            raise ValueError('Image path must stay inside the declared image root.')
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != item['image_sha256']:
            raise ValueError('Image changed since preparation; annotation stopped.')
        with Image.open(io.BytesIO(raw)) as opened:
            return ImageOps.exif_transpose(opened).convert('RGB')

    def _validate(self, row):
        if not isinstance(row, dict) or row.get('annotator_id') != self.annotator_id:
            raise ValueError('Annotation author does not match this session.')
        if row.get('image_id') not in self.items:
            raise ValueError('Unknown image.')
        if row.get('human_confirmed') is not True:
            raise ValueError('Actual human review must be confirmed.')
        image = self.image(row['image_id'])
        return validate_annotation(row, self.items[row['image_id']], image.size)

    def get_annotation(self, image_id):
        with self.lock:
            return self.annotations.get(image_id)

    def save(self, row):
        with self.lock:
            checked = self._validate(row)
            checked['saved_at'] = datetime.now(timezone.utc).isoformat()
            image_id = row['image_id']
            updated = {**self.annotations, image_id: checked}
            revisions = list(self.revisions)
            if image_id in self.annotations:
                revisions.append(self.annotations[image_id])
            payload = dict(schema_version=1, annotator_id=self.annotator_id,
                           manifest_sha256=self.manifest_sha256,
                           annotations=list(updated.values()), revisions=revisions)
            self.output.parent.mkdir(parents=True, exist_ok=True)
            # Atomic replacement prevents a partly written annotation file after interruption.
            with tempfile.NamedTemporaryFile(mode='w', suffix='.tmp', dir=self.output.parent,
                                             delete=False, encoding='utf-8') as handle:
                temporary = Path(handle.name)
                try:
                    json.dump(payload, handle, indent=2, allow_nan=False)
                    handle.flush()
                    os.fsync(handle.fileno())
                except BaseException:
                    temporary.unlink(missing_ok=True)
                    raise
            try:
                os.replace(temporary, self.output)
            finally:
                temporary.unlink(missing_ok=True)
            self.annotations, self.revisions = updated, revisions


def make_server(store, port=8765):
    token = secrets.token_urlsafe(32)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def reply(self, status, content, content_type='application/json'):
            raw = json.dumps(content, allow_nan=False).encode() if content_type == 'application/json' else content
            self.send_response(status)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(raw)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; frame-ancestors 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(raw)

        def local_request(self):
            allowed = {f'127.0.0.1:{self.server.server_port}', f'localhost:{self.server.server_port}'}
            return self.headers.get('Host') in allowed

        def do_GET(self):
            if not self.local_request():
                return self.reply(403, {'error': 'Local access only.'})
            route = urlsplit(self.path).path
            try:
                if route in ('/', '/app.js', '/style.css'):
                    file = {'/': 'index.html', '/app.js': 'app.js', '/style.css': 'style.css'}[route]
                    kind = {'/': 'text/html; charset=utf-8', '/app.js': 'text/javascript; charset=utf-8', '/style.css': 'text/css; charset=utf-8'}[route]
                    return self.reply(200, (Path(__file__).parent / 'web' / file).read_bytes(), kind)
                if route == '/api/session':
                    return self.reply(200, dict(annotator_id=store.annotator_id, items=store.public_items(),
                                                token=token, model_status='not_loaded'))
                if route.startswith('/image/'):
                    photo = store.image(unquote(route[7:]))
                    buffer = io.BytesIO()
                    photo.save(buffer, format='PNG')
                    return self.reply(200, buffer.getvalue(), 'image/png')
                if route.startswith('/api/annotation/'):
                    image_id = unquote(route[len('/api/annotation/'):])
                    if image_id not in store.items:
                        raise KeyError(image_id)
                    return self.reply(200, store.get_annotation(image_id))
                return self.reply(404, {'error': 'Not found.'})
            except KeyError:
                return self.reply(404, {'error': 'Unknown image.'})
            except (ValueError, OSError) as error:
                return self.reply(400, {'error': str(error)})

        def do_POST(self):
            origin = self.headers.get('Origin')
            allowed_origin = {'http://127.0.0.1:' + str(self.server.server_port),
                              'http://localhost:' + str(self.server.server_port)}
            if (not self.local_request() or (origin is not None and origin not in allowed_origin)
                    or not secrets.compare_digest(self.headers.get('X-Session-Token', ''), token)):
                return self.reply(403, {'error': 'Only the local annotation page may save.'})
            if urlsplit(self.path).path != '/api/annotation':
                return self.reply(404, {'error': 'Not found.'})
            try:
                size = int(self.headers.get('Content-Length', '0'))
                if not 0 < size <= 65536 or self.headers.get_content_type() != 'application/json':
                    raise ValueError('Expected a small JSON annotation.')
                store.save(json.loads(self.rfile.read(size)))
                return self.reply(200, {'saved': True})
            except (ValueError, TypeError, OSError) as error:
                return self.reply(400, {'error': str(error)})

    return ThreadingHTTPServer(('127.0.0.1', port), Handler)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', default='experiments/leaf_reference/config.json')
    parser.add_argument('--annotator', required=True, help='Your own pseudonym; do not label as another person.')
    parser.add_argument('--port', type=int, default=8765)
    args = parser.parse_args()
    config = json.loads(Path(args.config).read_text())
    store = AnnotationStore(config['pilot_manifest'], config['annotation_dir'], args.annotator)
    # Prevent two servers from concurrently overwriting the same person's small record.
    import fcntl
    store.output.parent.mkdir(parents=True, exist_ok=True)
    with store.output.with_suffix('.lock').open('a') as lock:
        try:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.error('This annotator already has an active server.')
        server = make_server(store, args.port)
        print(f'Annotation tool: http://127.0.0.1:{server.server_port}', flush=True)
        print(f'Annotations: {store.output}', flush=True)
        print('No trained model is loaded. No disease predictions are generated.', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()


if __name__ == '__main__':
    main()
