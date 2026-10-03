"""Loopback fixed-view classifier demo; distinct from the Leaf Investigator.

Uploads and rendered views stay in memory. The original ten-view preprocessing,
checkpoint loader and equal probability fusion are unchanged. No downloads.
"""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import re
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .data import LABELS
from .investigator_app import decode_image, generated_sample, MAX_REQUEST_BYTES


def _metadata(metadata):
    from .cross_source_model import ARMS
    if (type(metadata) is not dict or metadata.get('method_id') != 'leaf_cross_source_fit_v1'
            or type(metadata.get('synthetic')) is not bool or metadata.get('arm') not in ARMS
            or metadata.get('fold') is not None or metadata.get('labels') != list(LABELS)
            or type(metadata.get('checkpoint_sha256')) is not str
            or not re.fullmatch('[0-9a-f]{64}', metadata['checkpoint_sha256'])):
        raise ValueError('Explicit final cross-source checkpoint metadata required.')
    config = metadata.get('config', {})
    if (type(config) is not dict or type(config.get('seed')) is not int or config['seed'] != 20260926
            or type(config.get('image_size')) is not int or not 64 <= config['image_size'] <= 512
            or (not metadata['synthetic'] and config['image_size'] != 224)):
        raise ValueError('Primary-seed final checkpoint with original image size required.')
    return metadata


def _png(image):
    stream = io.BytesIO(); image.save(stream, format='PNG'); return stream.getvalue()


def predict_image(model, metadata, image):
    """Forward receives only [1,10,3,H,W] pixels; never labels or source identities."""
    import torch
    from PIL import Image
    from .cross_source_data import image_views
    from .cross_source_runtime import _state
    from .investigator import BOXES
    _metadata(metadata)
    if any(p.device.type != 'cpu' for p in model.parameters()):
        raise ValueError('This local deployment demo requires CPU parameters.')
    started = time.monotonic()
    with _state(torch.device('cpu')), torch.inference_mode():
        # image_views accepts a file-like object through PIL.Image.open; reuse
        # its exact orientation, crops, resize and ImageNet normalization.
        views = image_views(io.BytesIO(_png(image)), image_size=metadata['config']['image_size'])
        model.eval(); outputs = model(views.unsqueeze(0))
        if type(outputs) is not dict:
            raise ValueError('Original cross-source tensor outputs required.')
        for key in ('preview_logits', 'detail_logits', 'fusion_probs'):
            value = outputs.get(key)
            if (not isinstance(value, torch.Tensor) or value.shape != (1, 3)
                    or value.dtype != torch.float32 or value.device.type != 'cpu'
                    or not torch.isfinite(value).all()):
                raise ValueError('Finite CPU float32 three-class outputs required.')
        preview = outputs['preview_logits'].softmax(-1)[0]
        detail = outputs['detail_logits'].softmax(-1)[0]
        scores = outputs['fusion_probs'][0]
        if not torch.allclose(scores, (preview+detail)*.5, rtol=1e-5, atol=1e-6):
            raise ValueError('Output differs from the original equal probability fusion.')
        elapsed = time.monotonic()-started
        # Render the actual resized input tensors, not browser-simulated crops
        # or invented saliency. No class-specific crop scores are claimed.
        mean = views.new_tensor([.485, .456, .406])[None, :, None, None]
        std = views.new_tensor([.229, .224, .225])[None, :, None, None]
        rgb = ((views*std+mean).clamp(0, 1)*255).round().to(torch.uint8)
        rendered = []
        for i, pixels in enumerate(rgb):
            tile = Image.fromarray(pixels.permute(1, 2, 0).numpy())
            rendered.append(dict(kind='overview' if i == 0 else 'fixed_tile',
                region_id=None if i == 0 else i-1, box=[0,0,1,1] if i == 0 else list(BOXES[i-1]),
                image_data_url='data:image/png;base64,'+base64.b64encode(_png(tile)).decode()))
        return dict(labels=list(LABELS), predicted_label=LABELS[int(scores.argmax())],
            scores=scores.tolist(), preview_scores=preview.tolist(), detail_scores=detail.tolist(),
            preview_logits=outputs['preview_logits'][0].tolist(),
            detail_logits=outputs['detail_logits'][0].tolist(), views=rendered, view_count=10,
            fusion='0.5 * overview probabilities + 0.5 * nine-tile detail probabilities',
            calibrated=False, device='cpu', threads=2, elapsed_seconds=elapsed,
            timing_scope='in-memory ten-view preparation and forward, excluding upload decode/render',
            checkpoint_sha256=metadata['checkpoint_sha256'], engineering_only=metadata['synthetic'])


def source_sample(manifest_path, metadata, *, image_root=None):
    """Authenticate one deterministic source-training example; never open held pixels."""
    from .cross_source_evaluate import _admit_metadata
    from .data import safe_image_path
    document, digest = _admit_metadata(manifest_path, synthetic=metadata['synthetic'])
    if digest != metadata.get('source_manifest_sha256'):
        raise ValueError('Source example manifest differs from the checkpoint source.')
    item = min((r for r in document['items'] if r['split'] == 'train'), key=lambda r: r['image_id'])
    path = safe_image_path(item, image_root or document['image_root'])
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != item['image_sha256']:
        raise ValueError('Source training example bytes changed.')
    return decode_image(base64.b64encode(raw).decode())


def make_server(model=None, metadata=None, *, port=8768, sample_image=None, sample_kind='generated'):
    if type(port) is not int or not 0 <= port <= 65535:
        raise ValueError('Invalid local port.')
    if model is not None: _metadata(metadata)
    if sample_kind not in ('generated', 'source_training') or (sample_kind == 'source_training' and sample_image is None):
        raise ValueError('Explicit sample provenance required.')
    token = secrets.token_urlsafe(32); work_lock = threading.Lock()
    sample = _png(sample_image if sample_image is not None else generated_sample())
    root = Path(__file__).parent
    static = {'/': (root/'deployment_web/index.html', 'text/html; charset=utf-8'),
              '/app.js': (root/'deployment_web/app.js', 'text/javascript; charset=utf-8'),
              '/style.css': (root/'investigator_web/style.css', 'text/css; charset=utf-8')}

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup(); self.connection.settimeout(15)

        def log_message(self, *_):
            pass

        def reply(self, status, content, content_type='application/json'):
            raw = json.dumps(content, allow_nan=False).encode() if content_type == 'application/json' else content
            self.send_response(status)
            for name, value in {'Content-Type': content_type, 'Content-Length': str(len(raw)),
                    'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff',
                    'Referrer-Policy': 'no-referrer', 'Content-Security-Policy':
                    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                    "img-src 'self' data: blob:; connect-src 'self'; frame-ancestors 'none'; "
                    "base-uri 'none'; form-action 'self'"}.items():
                self.send_header(name, value)
            self.end_headers()
            try: self.wfile.write(raw)
            except (BrokenPipeError, ConnectionResetError): pass

        def allowed(self):
            hosts = {f'127.0.0.1:{self.server.server_port}', f'localhost:{self.server.server_port}'}
            origin = self.headers.get('Origin')
            if self.headers.get('Host', '') not in hosts or (origin is not None and origin not in {'http://'+h for h in hosts}):
                self.reply(403, {'error': 'Only this local demo origin is allowed.'}); return False
            return True

        def do_GET(self):
            if not self.allowed(): return
            if self.path == '/api/info':
                from .investigator import BOXES
                checkpoint = None if model is None else dict(arm=metadata['arm'],
                    seed=metadata['config']['seed'], image_size=metadata['config']['image_size'],
                    sha256=metadata['checkpoint_sha256'], synthetic=metadata['synthetic'],
                    model='MobileNetV3-Small overview/detail classifier')
                self.reply(200, dict(ready=model is not None, token=token, labels=list(LABELS),
                    boxes=BOXES, checkpoint=checkpoint, sample_kind=sample_kind,
                    mode='setup' if model is None else 'engineering_only' if metadata['synthetic'] else 'research_prototype'))
            elif self.path == '/api/sample': self.reply(200, sample, 'image/png')
            elif self.path in static:
                path, content_type = static[self.path]; self.reply(200, path.read_bytes(), content_type)
            else: self.reply(404, {'error': 'Not found.'})

        def do_POST(self):
            if not self.allowed(): return
            if not secrets.compare_digest(self.headers.get('X-Deployment-Token', ''), token):
                self.reply(403, {'error': 'Reload the local page before predicting.'}); return
            if self.path != '/api/predict':
                self.reply(404, {'error': 'Not found.'}); return
            if model is None:
                self.reply(503, {'error': 'No checkpoint loaded. Start with a verified final checkpoint.'}); return
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= MAX_REQUEST_BYTES:
                    self.reply(413, {'error': 'Request must be nonempty and below 12 MiB.'}); return
                if self.headers.get('Content-Type') != 'application/json':
                    self.reply(415, {'error': 'JSON upload required.'}); return
                def unique(entries):
                    result = {}
                    for key, value in entries:
                        if key in result: raise ValueError('Duplicate request field.')
                        result[key] = value
                    return result
                payload = json.loads(self.rfile.read(length), object_pairs_hook=unique)
                if type(payload) is not dict or set(payload) != {'image_base64'}:
                    raise ValueError('Supply only image_base64; labels and policies are not inference inputs.')
                if not work_lock.acquire(blocking=False):
                    self.reply(409, {'error': 'A prediction is running. Wait for it to finish.'}); return
                try:
                    image = decode_image(payload['image_base64'])
                    result = predict_image(model, metadata, image)
                finally: work_lock.release()
                self.reply(200, result)
            except (ValueError, TypeError, UnicodeError):
                self.reply(400, {'error': 'Invalid image/request. Choose one JPEG, PNG or WebP under 8 MiB, 32px–20MP; no labels.'})
            except Exception:
                self.reply(500, {'error': 'Inference failed. No prediction retained; retry a valid image or inspect the local runtime.'})

    server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    server.daemon_threads = True
    return server


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkpoint', type=Path)
    parser.add_argument('--source-manifest', type=Path)
    parser.add_argument('--image-root', type=Path)
    parser.add_argument('--port', type=int, default=8768)
    args = parser.parse_args(argv)
    if args.image_root and not args.source_manifest: parser.error('--image-root requires --source-manifest')
    if args.source_manifest and not args.checkpoint: parser.error('--source-manifest requires --checkpoint')
    model, metadata = None, None
    if args.checkpoint:
        if args.checkpoint.is_symlink() or not args.checkpoint.is_file():
            raise ValueError('Existing regular local checkpoint required.')
        import torch
        from .cross_source_train import load_cross_source
        torch.set_num_threads(2)
        model, metadata = load_cross_source(args.checkpoint, device='cpu')
    sample = source_sample(args.source_manifest, metadata, image_root=args.image_root) if args.source_manifest else None
    server = make_server(model, metadata, port=args.port, sample_image=sample,
                         sample_kind='source_training' if sample is not None else 'generated')
    print(f'Fixed-view leaf classifier: http://127.0.0.1:{server.server_port}', flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()


if __name__ == '__main__': main()
