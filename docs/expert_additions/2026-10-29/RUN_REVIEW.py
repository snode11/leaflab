"""Read-only loopback preview. No native models, external network or installation."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit
import json

ROOT = Path(__file__).resolve().parent


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_GET(self):
        path = unquote(urlsplit(self.path).path)
        if '\\' in path or '..' in PurePosixPath(path).parts:
            self.send_error(403); return
        if path.startswith('/api/'):
            body=json.dumps({'ready':False,'error':{'message':'Portable saved review. Native weights and service are not included.'}}).encode()
            self.send_response(503); self.send_header('Content-Type','application/json')
            self.send_header('Content-Length',str(len(body))); self.end_headers(); self.wfile.write(body); return
        if path.startswith(('/contact/', '/tools/')):
            self.send_error(503,'Earlier instruments are outside this compact packet. Research reports remain in retained/.'); return
        if path == '/': self.path='/START_HERE.html'
        super().do_GET()

    def do_POST(self): self.send_error(405,'Read-only review. No native request can execute.')
    do_PUT=do_POST
    do_PATCH=do_POST
    do_DELETE=do_POST


if __name__=='__main__':
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    print(f'Open http://127.0.0.1:{server.server_port}/demo/ and explicitly choose Saved replay.',flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
