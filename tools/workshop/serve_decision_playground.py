"""Independent loopback-only prototype. Reads the existing verified packet in place."""
import argparse
import hashlib
import importlib.util
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'apps/decision-playground'
MODULE = ROOT / 'docs/expert_demo_handoff/2026-10-30-ambitious/RUN_REVIEW.py'
spec = importlib.util.spec_from_file_location('playground_retained_reader', MODULE)
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)
FILES = frozenset(('index.html', 'app.mjs', 'lab.mjs', 'photo.mjs', 'render.mjs', 'playground.css', 'dock.css',
                   'studio.html', 'studio.mjs', 'study.mjs', 'studio-render.mjs', 'studio.css'))
STUDY = 'evidence/frozen-source-data/flowers/canonical_test_analysis.json'


def project_study(packet):
    """A bounded projection of manifest-verified integer counts, not a model."""
    canonical = packet.json(STUDY)
    catalog_path = packet.mapping['api']['/api/demo/field-guide/catalog']['file']
    catalog = next(t for t in packet.json(catalog_path)['tasks'] if t['task_id'] == 'flowers')
    names = catalog['class_names']
    if len(names) != 102:
        raise ValueError('Class map length')
    refs = {}
    for ref in catalog['references']:
        if ref['split'] != 'train' or not 0 <= ref['class_id'] < 102:
            raise ValueError('Class reference scope')
        refs.setdefault(ref['class_id'], ref)
    seeds = (17, 29, 43)
    arms = {key: {r['seed']: r for r in canonical['metrics']['arms'][key]['seeds']} for key in ('A', 'B')}
    paired = {r['seed']: r for r in canonical['metrics']['contrasts']['B-A']['seeds']}
    if any(set(rows) != set(seeds) for rows in (*arms.values(), paired)):
        raise ValueError('Fitted seed mismatch')
    classes = []
    for i, name in enumerate(names):
        fits, support = {}, None
        for seed in seeds:
            fit = {}
            for key in ('A', 'B'):
                rows = arms[key][seed]['classes']
                matrix = arms[key][seed]['confusion']
                if len(rows) != 102 or len(matrix) != 102 or rows[i]['label'] != i:
                    raise ValueError('Class identity')
                row, counts = rows[i], matrix[i]
                if support is None:
                    support = row['support']
                if type(support) is not int or support <= 0 or row['support'] != support:
                    raise ValueError('Support mismatch')
                if len(counts) != 102 or any(type(n) is not int or n < 0 for n in counts):
                    raise ValueError('Confusion count')
                if sum(counts) != support or counts[i] != row['correct'] or abs(row['recall'] - row['correct']/support) > 1e-12:
                    raise ValueError('Confusion/recall mismatch')
                fit[key] = {'correct': row['correct'], 'confusion': counts}
            p = paired[seed]['classes'][i]
            if p['label'] != i or p['support'] != support or any(type(p[k]) is not int or p[k] < 0 for k in ('corrections', 'regressions')):
                raise ValueError('Paired class mismatch')
            if fit['B']['correct'] - fit['A']['correct'] != p['corrections'] - p['regressions']:
                raise ValueError('Paired difference mismatch')
            if p['regressions'] > fit['A']['correct'] or p['corrections'] > support - fit['A']['correct']:
                raise ValueError('Impossible paired outcomes')
            fit.update(corrections=p['corrections'], regressions=p['regressions'])
            fits[seed] = fit
        classes.append(dict(id=i, name=name, support=support, reference=refs[i], fits=fits))
    if sum(c['support'] for c in classes) != 6149:
        raise ValueError('Official-test support mismatch')
    return dict(schema='leaflab.study-lens.v1', seeds=seeds, classes=classes,
                source=dict(path=STUDY, sha256=packet.members[STUDY]['sha256']),
                native_execution=False, scope='Retained official test; subsets are exploratory, not new benchmarks')


def resolve_playground(packet, url, method='GET', host='127.0.0.1'):
    def error(status):
        return status, 'application/json', b'{"ready":false,"native_execution":false,"error":"Read-only prototype; route unavailable"}'
    if host.split(':')[0] not in ('127.0.0.1', 'localhost'):
        return error(403)
    if method not in ('GET', 'HEAD'):
        return error(405)
    try:
        parsed = urlsplit(url)
        path = unquote(parsed.path)
        if parsed.scheme or parsed.netloc or path.startswith('//') or '\\' in path or '..' in PurePosixPath(path).parts:
            return error(400)
        if path == '/study-lens.json':
            return 200, 'application/json', json.dumps(project_study(packet), allow_nan=False, ensure_ascii=False).encode()
        name = 'studio.html' if path in ('/studio', '/studio/') else path.lstrip('/') or 'index.html'
        if name in FILES:
            target = SOURCE / name
            if target.is_symlink() or target.resolve().parent != SOURCE.resolve():
                return error(400)
            body = target.read_bytes()
            if len(body) > 512 * 1024:
                return error(400)
            mime = 'text/javascript' if name.endswith('.mjs') else mimetypes.guess_type(name)[0]
            return 200, mime, body
        if path.startswith(('/presenter/', '/api/')):
            return review.resolve(packet, url, method, host)
        return error(404)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, StopIteration):
        return error(400)


def handler(packet):
    class Playground(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def serve(self):
            status, mime, body = resolve_playground(packet, self.path, self.command, self.headers.get('Host', ''))
            self.send_response(status)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; connect-src 'self'; frame-src 'none'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
            self.end_headers()
            if self.command != 'HEAD':
                self.wfile.write(body)
        do_GET = serve
        do_HEAD = serve
        do_POST = serve
        do_PUT = serve
        do_PATCH = serve
        do_DELETE = serve
        do_OPTIONS = serve

    return Playground


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--port', type=int, default=0)
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error('Invalid loopback port')
    packet = review.Packet(archive=args.archive)
    server = ThreadingHTTPServer(('127.0.0.1', args.port), handler(packet))
    print(json.dumps(dict(url=f'http://127.0.0.1:{server.server_port}/', read_only=True,
                          candidate='Decision Playground', models_loaded=False,
                          source_sha256={name: hashlib.sha256((SOURCE / name).read_bytes()).hexdigest() for name in sorted(FILES)})), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        packet.close()


if __name__ == '__main__':
    main()
