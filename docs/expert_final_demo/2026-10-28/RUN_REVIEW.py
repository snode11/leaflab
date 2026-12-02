"""Read-only LeafLab reference preview. No ML, downloads or owner-workspace access."""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
from pathlib import Path, PurePosixPath
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit
import zipfile

NAME='LeafLab_Final_Demo_Expert_Pack_2026-10-28'


def safe_name(name):
    value=PurePosixPath(name)
    return isinstance(name,str) and bool(name) and not value.is_absolute() and '..' not in value.parts and '\\' not in name


class Packet:
    def __init__(self,archive=None):
        self.root=Path(__file__).resolve().parent
        self.archive=zipfile.ZipFile(archive) if archive else None
        self.manifest=json.loads(self.raw('MANIFEST.json'))
        self.members={r['path']:r for r in self.manifest['files']}
        self.mapping=self.json('preview/MAP.json')

    def raw(self,name):
        if not safe_name(name):raise ValueError('Unsafe packet path')
        if self.archive:return self.archive.read(NAME+'/'+name)
        target=self.root/name
        if target.is_symlink() or not target.resolve().is_relative_to(self.root.resolve()):raise ValueError('Unsafe packet file')
        return target.read_bytes()

    def read(self,name):
        row=self.members[name]
        if row['bytes']>12*1024**2:raise ValueError('Oversize member')
        body=self.raw(name)
        if len(body)!=row['bytes'] or hashlib.sha256(body).hexdigest()!=row['sha256']:raise ValueError('Member integrity failed')
        return body

    def json(self,name):return json.loads(self.read(name))


def key(url):
    parsed=urlsplit(url)
    return parsed.path+('?' +urlencode(sorted(parse_qsl(parsed.query))) if parsed.query else '')


def teaching(packet,url):
    parsed=urlsplit(url);args=dict(parse_qsl(parsed.query))
    contrast,outcome,seed=args.get('contrast','b-a'),args.get('outcome','correction'),args.get('seed','all')
    if contrast not in ('b-a','c-a','c-b','c-d') or outcome not in ('correction','regression') or seed not in ('all','17','29','43'):raise ValueError('Unknown selection')
    value=packet.json(f'replay/teaching/{contrast}-{outcome}.json')
    rows=[r for r in value['records'] if seed=='all' or str(r['seed'])==seed]
    pages=max(1,math.ceil(len(rows)/25));page=int(args.get('page','0'));export=parsed.path.endswith('/export')
    if page<0 or (not export and page>=pages):raise ValueError('Page outside selection')
    value.update(total_selected=len(rows),pages=pages,page_size=25,
        selection=dict(contrast=contrast,outcome=outcome,seed=seed,page=0 if export else page),
        records=rows if export else rows[page*25:(page+1)*25])
    if not export:value.pop('export_scope',None)
    return json.dumps(value,allow_nan=False,ensure_ascii=False).encode()


def handler(packet,version):
    routes=packet.mapping['api'];build=packet.mapping['builds'][version]
    class Review(BaseHTTPRequestHandler):
        def log_message(self,*args):pass

        def send(self,status,body,mime='application/json; charset=utf-8'):
            self.send_response(status);self.send_header('Content-Type',mime)
            self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff');self.end_headers()
            if self.command!='HEAD':self.wfile.write(body)

        def unavailable(self,status=503):
            self.send(status,json.dumps(dict(error='Portable saved review only. This action cannot run a model, train, write or access the owner workspace.',review_snapshot=True,live_inference=False)).encode())

        def do_GET(self):
            if self.headers.get('Host','').split(':')[0] not in ('localhost','127.0.0.1'):return self.unavailable(403)
            path=urlsplit(self.path).path
            try:
                if path in ('/api/teaching-cases','/api/teaching-cases/export'):
                    return self.send(200,teaching(packet,self.path))
                route=routes.get(key(self.path))
                if route:return self.send(route['status'],packet.read(route['file']),route['content_type'])
                if path.startswith('/api/'):return self.unavailable()
                if path in ('/','/contact','/contact/'):relative='index.html'
                elif path.startswith('/contact/'):relative=unquote(path[len('/contact/'):])
                else:return self.unavailable(404)
                row=build.get(relative)
                if not row:return self.unavailable(404)
                self.send(200,packet.read(row['file']),row['mime'])
            except (KeyError,ValueError,OSError,zipfile.BadZipFile):self.unavailable(400)

        do_HEAD=do_GET
        def do_POST(self):self.unavailable(405)
        do_PUT=do_POST
        do_PATCH=do_POST
        do_DELETE=do_POST
    return Review


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path,help='Optional direct ZIP preview; no extraction needed')
    parser.add_argument('--version',choices=('previous','rejected'),default='previous')
    parser.add_argument('--port',type=int,default=0)
    args=parser.parse_args()
    if not 0<=args.port<=65535:parser.error('Use a loopback port from0 to65535')
    packet=Packet(args.archive)
    server=ThreadingHTTPServer(('127.0.0.1',args.port),handler(packet,args.version))
    route='/tomato/light-table' if args.version=='previous' else '/tomato/guide'
    print(json.dumps(dict(port=server.server_port,version=args.version,
        url=f'http://127.0.0.1:{server.server_port}/contact/#{route}',read_only=True,model_execution=False)),flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:
        server.server_close()
        if packet.archive:packet.archive.close()


if __name__=='__main__':main()
