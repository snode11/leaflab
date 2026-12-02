import importlib.util
import io
from pathlib import Path

from PIL import Image

PATH = Path(__file__).resolve().parents[2] / 'tools/workshop/serve_counterexample_workshop.py'


def module():
    assert PATH.exists(), 'The bounded workshop adapter has not been implemented'
    spec = importlib.util.spec_from_file_location('workshop_server', PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def pixels():
    im = Image.new('RGB', (96, 80))
    im.putdata([(x % 256, y % 256, (x + y) % 256) for y in range(80) for x in range(96)])
    out = io.BytesIO(); im.save(out, format='PNG')
    return out.getvalue(), im


class Engine:
    def __init__(self): self.jobs = {}; self.calls = 0
    def flower_guide_readiness(self): return {'ready': True}
    def handle(self, method, path, query, body):
        if method == 'POST':
            self.calls += 1
            self.jobs[body['command_id']] = dict(id=body['command_id'], status='running')
        return 202, self.jobs[body['command_id'] if method == 'POST' else path.split('/')[-1]], 'application/json', {}
    def shutdown(self): return True


def command(i=1, kind='control', bounds=None):
    return dict(command_id=f'{i:032x}', case_id='flowers-74', kind=kind, bounds=bounds)
