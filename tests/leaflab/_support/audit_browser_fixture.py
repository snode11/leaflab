"""Disposable generated-only browser fixture; no real model or image inputs."""
import json
from pathlib import Path
import tempfile
from leaflab.audit.example import create_example
from leaflab.app.server import make_server
from leaflab.storage import Store

root=Path(tempfile.mkdtemp(prefix='leaflab-audit-generated-')).resolve()
create_example(root)
store=Store(root/'workspace',quota_bytes=32*2**20,min_free_bytes=0)
server=make_server(store,root)
print(json.dumps(dict(root=str(root),port=server.server_port,url=f'http://127.0.0.1:{server.server_port}/#token={server.session_token}')),flush=True)
try:server.serve_forever()
finally:server.server_close()
