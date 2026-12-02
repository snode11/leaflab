"""Open the existing macOS Flower Lab service. Never submit or retry a model job."""
import argparse
from http.cookiejar import CookieJar
import json
import os
from pathlib import Path
import plistlib
import re
import socket
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import build_opener, HTTPCookieProcessor, ProxyHandler, HTTPRedirectHandler


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise URLError('Local readiness never follows redirects')


def probe_service(port):
    opener = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()), NoRedirects())
    base = f'http://127.0.0.1:{port}'
    try:
        with opener.open(base+'/workshop', timeout=2) as response:
            if response.status != 200:
                return None
        with opener.open(base+'/workshop/state', timeout=3) as response:
            data = json.loads(response.read(4*1024*1024))
        return data if isinstance(data,dict) and data.get('schema') == 'leaflab.workshop.v1' else None
    except (URLError, TimeoutError, OSError, ValueError):
        return None


def port_listening(port):
    try:
        with socket.create_connection(('127.0.0.1', port), timeout=1):
            return True
    except OSError:
        return False


def load_config(plist):
    with plist.open('rb') as stream:
        value = plistlib.load(stream)
    args = value['ProgramArguments']
    allowed = ('--archive','--assets-root','--workspace','--port')
    if (len(args)!=12 or args[1]!='-B' or not args[2].endswith('/serve_counterexample_workshop.py')
            or args.count('--resume-closed')!=1 or any(args.count(flag)!=1 for flag in allowed)
            or any(arg.startswith('-') and arg not in (*allowed,'-B','--resume-closed') for arg in args)):
        raise ValueError('Service arguments must contain exactly one bound journal, port and closed resume')
    if (value.get('Label') != 'com.leaflab.current-demo' or value.get('KeepAlive') is not False
            or '--resume-closed' not in args or '--extend-limit' in args or '--grant-upload-capacity' in args):
        raise ValueError('Expected the existing no-retry Flower Lab service definition')
    server = next(arg for arg in args if arg.endswith('/serve_counterexample_workshop.py'))
    workspace = Path(args[args.index('--workspace')+1])
    port = int(args[args.index('--port')+1])
    if not workspace.is_absolute() or workspace.is_symlink() or not workspace.is_dir() or not 1 <= port <= 65535:
        raise ValueError('Expected the existing absolute private journal and local port')
    domain = f'gui/{os.getuid()}'
    return dict(plist=plist.resolve(), workspace=workspace, port=port, server=server, argv=args,
                domain=domain, target=domain+'/'+value['Label'])


def registration_matches(loaded, config):
    match=re.search(r'^\s*arguments = \{\n(.*?)^\s*\}',loaded.stdout,re.MULTILINE|re.DOTALL)
    if not match:
        return False
    return [line.strip() for line in match[1].splitlines()] == config['argv']


def owner_owns_port(loaded, port):
    match=re.search(r'^\s*pid = (\d+)\s*$',loaded.stdout,re.MULTILINE)
    if loaded.returncode or 'state = running' not in loaded.stdout or not match:
        return False
    pid=match[1]
    listener=subprocess.run(['lsof','-nP','-t','-a','-p',pid,f'-iTCP:{port}','-sTCP:LISTEN'],capture_output=True,text=True)
    return listener.returncode==0 and set(listener.stdout.split())=={pid}


def ensure_running(config, *, run=subprocess.run, probe=probe_service, listening=port_listening,
                   owns_port=owner_owns_port, sleep=time.sleep):
    """One deliberate startup, or reuse. Polling checks readiness only."""
    loaded = run(['launchctl', 'print', config['target']], capture_output=True, text=True)
    is_loaded = loaded.returncode == 0
    if is_loaded and not registration_matches(loaded,config):
        raise RuntimeError('A different service owns this label; nothing was changed')
    healthy = probe(config['port'])
    if healthy is not None:
        if not is_loaded or 'state = running' not in loaded.stdout or not owns_port(loaded,config['port']):
            raise RuntimeError('The port does not belong to the registered running owner; nothing was changed')
        return dict(action='reused', state=healthy)
    starting = is_loaded and 'state = running' in loaded.stdout
    if not starting:
        if listening(config['port']):
            raise RuntimeError('The local port is occupied; nothing was restarted')
        workspace = config['workspace']
        prior = 0
        while (workspace / f'resume-{prior+1}.json').exists():
            prior += 1
        closure = workspace / (f'closure-{prior}.json' if prior else 'closure.json')
        if closure.is_symlink() or not closure.is_file():
            raise RuntimeError('The previous service has no verified closure. Keep all saved files; recovery is needed')
        record = json.loads(closure.read_bytes())
        if record.get('native_closed') is not True:
            raise RuntimeError('The previous native closure is not verified; no startup attempted')
        command = (['launchctl','kickstart',config['target']] if is_loaded else
                   ['launchctl','bootstrap',config['domain'],str(config['plist'])])
        started = run(command, capture_output=True, text=True)
        if started.returncode:
            raise RuntimeError('The service did not start. Saved results are untouched; inspect the service log')
    for _ in range(30):
        healthy = probe(config['port'])
        if healthy is not None:
            current=run(['launchctl','print',config['target']],capture_output=True,text=True)
            if not registration_matches(current,config) or not owns_port(current,config['port']):
                raise RuntimeError('The ready port belongs to a different owner; no retry was issued')
            return dict(action='waited' if starting else 'started', state=healthy)
        sleep(1)
    raise RuntimeError('Startup has not become ready. No retry was issued; keep saved results and inspect the service log')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plist',type=Path,required=True)
    parser.add_argument('--no-open',action='store_true')
    args=parser.parse_args()
    config=load_config(args.plist)
    print('Opening Flower Lab. Preserving existing images and results; no model runs on startup.',flush=True)
    result=ensure_running(config)
    url=f"http://127.0.0.1:{config['port']}/flower-lab"
    state=result['state']
    capacity = ('no cumulative run cap' if state.get('run_policy') == 'local_unlimited'
                and state.get('limit') is None and state.get('remaining') is None
                else f"{state['remaining']} paired inputs available")
    print(f"Ready ({result['action']}): {state['used']} saved attempts; {capacity}.\n{url}")
    if not args.no_open:
        subprocess.run(['open',url],check=True)


if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError,RuntimeError,KeyError,StopIteration) as error:
        print(f'Flower Lab: {error}',file=sys.stderr)
        sys.exit(1)
