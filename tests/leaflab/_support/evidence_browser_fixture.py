"""Disposable browser fixture. GENERATED shapes only; never a production launcher."""
import sys as _sys; from pathlib import Path as _Path
_L = _Path(__file__).resolve().parents[1]; _sys.path[:0] = [str(p) for p in [_L, *_L.iterdir()] if p.is_dir() and not p.name.startswith(('.', '__'))]
import io
import json
import os
from pathlib import Path
import tempfile
from PIL import Image, ImageDraw
from leaflab.storage import Store
from leaflab.app.server import make_server
from leaflab.app.evidence import EvidenceController, EvidenceService
from leaflab.evidence.collection import EvidenceCollection
from test_evidence_collection import fixture

if __name__ == '__main__':
    root=Path(tempfile.mkdtemp(prefix='leaflab-lens-generated-')).resolve()
    manifest,digest,rows=fixture(root)
    # Only generated images and tiny disposable records; production minimum is unchanged.
    store=Store(root/'workspace',quota_bytes=8*1024**2,min_free_bytes=0)
    collection=EvidenceCollection(root,store,manifest_path=manifest,manifest_sha256=digest,
                                  image_root=root,prediction_sources=())
    controller=EvidenceController(store,root)
    server=make_server(store,root,controller=controller)
    server.evidence_service=EvidenceService(store,root,controller,collection=collection)
    controller.start()
    bootstrap=root/'bootstrap.json'
    fd=os.open(bootstrap,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'w') as stream:
        json.dump({'url':f'http://127.0.0.1:{server.server_port}/#token={server.session_token}'},stream)
    print(json.dumps({'generated_fixture':True,'root':str(root),'port':server.server_port}),flush=True)
    try:server.serve_forever()
    finally:controller.shutdown();server.server_close()

