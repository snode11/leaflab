"""Explicit test-only browser fixture. Never used by the shipped launcher."""
import sys as _sys; from pathlib import Path as _Path
_L = _Path(__file__).resolve().parents[1]; _sys.path[:0] = [str(p) for p in [_L, *_L.iterdir()] if p.is_dir() and not p.name.startswith(('.', '__'))]
import json
import os
from pathlib import Path
import tempfile

from PIL import Image, ImageDraw
from leaflab.storage import Store
from leaflab.app.server import make_server
from leaflab.app.worker import Controller
from test_app_journey import GeneratedPredictor


if __name__=='__main__':
    root=Path(tempfile.mkdtemp(prefix='leaflab-v1-browser-')).resolve()
    leaf=Image.new('RGB',(320,240),'#e4ecdc')
    drawing=ImageDraw.Draw(leaf)
    drawing.ellipse((85,30,230,195),fill='#487a46')
    drawing.line((155,215,162,45),fill='#c7dbad',width=4)
    drawing.text((12,12),'GENERATED QA FIXTURE',fill='#20392e')
    leaf.save(root/'generated.png')
    store=Store(root/'workspace')
    controller=Controller(store,Path('/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification'),
                          predictor_factory=GeneratedPredictor)
    server=make_server(store,controller.legacy_root,controller=controller)
    controller.start()
    fd=os.open(root/'bootstrap.json',os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as stream:
        json.dump({'url':f'http://127.0.0.1:{server.server_port}/#token={server.session_token}'},stream)
    print(json.dumps({'fixture_root':str(root),'port':server.server_port}),flush=True)
    try:server.serve_forever()
    finally:controller.shutdown();server.server_close()
