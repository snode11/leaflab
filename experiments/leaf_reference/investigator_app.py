"""Loopback-only Leaf Investigator demo. Uploads are decoded in memory, not saved."""
import argparse
import base64
import binascii
import hashlib
import io
import json
import secrets
import threading
import warnings
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps, UnidentifiedImageError

from .data import LABELS

MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_REQUEST_BYTES = 12 * 1024 * 1024
MAX_PIXELS = 20_000_000
STATIC = {'/': ('index.html', 'text/html; charset=utf-8'),
          '/app.js': ('app.js', 'text/javascript; charset=utf-8'),
          '/style.css': ('style.css', 'text/css; charset=utf-8')}


def decode_image(encoded):
    if type(encoded) is not str or len(encoded) > (MAX_IMAGE_BYTES + 2) // 3 * 4:
        raise ValueError('Choose a JPEG, PNG or WebP smaller than 8 MiB.')
    try:
        raw = base64.b64decode(encoded, validate=True)
        if not raw or len(raw) > MAX_IMAGE_BYTES:
            raise ValueError('Image must be nonempty and smaller than 8 MiB.')
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as opened:
                if (opened.format not in ('JPEG', 'PNG', 'WEBP')
                        or opened.width * opened.height > MAX_PIXELS
                        or min(opened.size) < 32 or getattr(opened, 'n_frames', 1) != 1):
                    raise ValueError('Use a single image, 32 pixels or larger, up to 20 megapixels.')
                return ImageOps.exif_transpose(opened).convert('RGB')
    except (binascii.Error, OSError, UnidentifiedImageError, Image.DecompressionBombError,
            Image.DecompressionBombWarning) as exc:
        raise ValueError('The image could not be decoded. Use JPEG, PNG or WebP.') from exc


def generated_sample():
    image = Image.new('RGB', (900, 650), '#e8e9de')
    drawing = ImageDraw.Draw(image)
    drawing.ellipse((210, 60, 690, 590), fill='#658454')
    drawing.line((435, 555, 465, 95), fill='#d9ddb3', width=5)
    for y in range(180, 500, 60):
        drawing.line((450, y + 20, 285, y - 45), fill='#a5b37d', width=3)
        drawing.line((450, y + 20, 605, y - 45), fill='#a5b37d', width=3)
    return image


def source_sample(manifest_path):
    """One admitted TRAIN image; never use validation/evaluation for demo tuning."""
    from .automatic_data import load_whole_image_manifest
    manifest = load_whole_image_manifest(manifest_path, purpose='train')
    item = next(row for row in manifest['items'] if row['split'] == 'train')
    raw = (Path(manifest['image_root']) / item['image_path']).read_bytes()
    if hashlib.sha256(raw).hexdigest() != item['image_sha256']:
        raise ValueError('Source example changed since admission.')
    with Image.open(io.BytesIO(raw)) as opened:
        return ImageOps.exif_transpose(opened).convert('RGB')


def make_server(model=None, metadata=None, *, port=8767, sample_image=None):
    if type(port) is not int or not 0 <= port <= 65535:
        raise ValueError('invalid local port')
    if model is not None and (not isinstance(metadata, dict)
            or type(metadata.get('synthetic')) is not bool):
        raise ValueError('loaded model requires explicit checkpoint metadata')
    metadata = metadata or {}
    token = secrets.token_urlsafe(32)
    work_lock = threading.Lock()
    image = sample_image if sample_image is not None else generated_sample()
    sample = io.BytesIO()
    image.save(sample, format='PNG')
    static_root = Path(__file__).parent / 'investigator_web'

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(15)

        def log_message(self, *_):
            pass

        def reply(self, status, content, content_type='application/json'):
            raw = json.dumps(content, allow_nan=False).encode() if content_type == 'application/json' else content
            self.send_response(status)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(raw)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; "
                "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; "
                "frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
            self.end_headers()
            try:
                self.wfile.write(raw)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def allowed(self):
            hosts = {f'127.0.0.1:{self.server.server_port}', f'localhost:{self.server.server_port}'}
            host = self.headers.get('Host', '')
            origin = self.headers.get('Origin')
            if host not in hosts or (origin is not None and origin not in {f'http://{h}' for h in hosts}):
                self.reply(403, {'error': 'Only this local demo origin is allowed.'})
                return False
            return True

        def do_GET(self):
            if not self.allowed():
                return
            if self.path == '/api/info':
                from .investigator import BOXES, PAIRS
                self.reply(200, dict(ready=model is not None, token=token, labels=list(LABELS),
                    boxes=BOXES, pairs=PAIRS, mode=('setup' if model is None else
                    'engineering_only' if metadata['synthetic'] else 'research_prototype'),
                    checkpoint=None if model is None else {
                        'sha256': metadata.get('checkpoint_sha256'), 'synthetic': metadata['synthetic'],
                        'stage': metadata.get('stage'), 'seed': metadata.get('seed'),
                        'image_size': metadata['config']['image_size'],
                        'classifier_epochs': metadata['config']['epochs'],
                        'selector_epochs': metadata['config']['policy_epochs']},
                    sample_kind='source_training' if sample_image is not None else 'generated'))
            elif self.path == '/api/sample':
                self.reply(200, sample.getvalue(), 'image/png')
            elif self.path in STATIC:
                filename, content_type = STATIC[self.path]
                self.reply(200, (static_root / filename).read_bytes(), content_type)
            else:
                self.reply(404, {'error': 'Not found.'})

        def do_POST(self):
            if not self.allowed():
                return
            if not secrets.compare_digest(self.headers.get('X-Investigator-Token', ''), token):
                self.reply(403, {'error': 'Reload the local demo before running an inspection.'})
                return
            if self.path != '/api/investigate':
                self.reply(404, {'error': 'Not found.'})
                return
            if model is None:
                self.reply(503, {'error': 'No checkpoint loaded. Start the demo with a completed Investigator checkpoint.'})
                return
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= MAX_REQUEST_BYTES:
                    self.reply(413, {'error': 'Request must be nonempty and below 12 MiB.'})
                    return
                if self.headers.get('Content-Type') != 'application/json':
                    self.reply(415, {'error': 'JSON upload required.'})
                    return
                def unique(entries):
                    value = {}
                    for key, item in entries:
                        if key in value:
                            raise ValueError('Duplicate request field.')
                        value[key] = item
                    return value
                payload = json.loads(self.rfile.read(length), object_pairs_hook=unique)
                fields = {'image_base64', 'policy', 'max_steps', 'seed', 'manual_pairs', 'stop_on_nonpositive'}
                if not isinstance(payload, dict) or set(payload) - fields or 'image_base64' not in payload:
                    raise ValueError('Invalid inspection request fields.')
                uploaded = decode_image(payload.pop('image_base64'))
                if not work_lock.acquire(blocking=False):
                    self.reply(409, {'error': 'An inspection is already running. Wait for it to finish.'})
                    return
                try:
                    from .investigator_runtime import investigate
                    from .investigator_evaluate import validate_trace
                    trace = investigate(model, uploaded, image_size=metadata['config']['image_size'], **payload)
                    validate_trace(trace)
                finally:
                    work_lock.release()
                self.reply(200, dict(trace=trace, checkpoint_sha256=metadata.get('checkpoint_sha256'),
                                     engineering_only=metadata['synthetic']))
            except (ValueError, TypeError, UnicodeError) as exc:
                self.reply(400, {'error': str(exc)})
            except Exception:
                self.reply(500, {'error': 'Inference failed. No prediction was recorded; inspect the local checkpoint/runtime.'})

    server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    server.daemon_threads = True
    return server


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkpoint', type=Path)
    parser.add_argument('--source-manifest', type=Path)
    parser.add_argument('--port', type=int, default=8767)
    args = parser.parse_args(argv)
    model, metadata = None, None
    if args.checkpoint:
        import torch
        from .investigator_train import load_investigator_checkpoint
        torch.set_num_threads(2)
        model, metadata = load_investigator_checkpoint(args.checkpoint, device='cpu')
    sample_image = source_sample(args.source_manifest) if args.source_manifest else None
    server = make_server(model, metadata, port=args.port, sample_image=sample_image)
    print(f'Leaf Investigator: http://127.0.0.1:{server.server_port}', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
