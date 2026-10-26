"""Operator-only binding of a verified real training bundle to the photo API."""
import hashlib
import json
from pathlib import Path


def read_bundle(root):
    root=Path(root).resolve(strict=True)
    inventory=json.loads((root/'inventory.json').read_text())
    if inventory.get('kind')!='real':
        raise ValueError('only real completed training may serve predictions')
    seen=set()
    for record in inventory['files']:
        name=record['path'];path=root/name
        if name in seen or Path(name).name!=name or path.resolve(strict=True)!=path:
            raise ValueError('invalid bundle inventory')
        seen.add(name)
        if path.stat().st_size!=record['bytes'] or hashlib.sha256(path.read_bytes()).hexdigest()!=record['sha256']:
            raise ValueError('bundle checksum mismatch')
    if {p.name for p in root.iterdir()}!=seen|{'inventory.json'}:
        raise ValueError('bundle has unaccounted files')
    if not {'region_lora.pt','manifest.json','completed.json','started.json'}<=seen or 'failed.json' in seen:
        raise ValueError('bundle incomplete')
    from .training import CONFIG,check_manifest,json_bytes
    result=json.loads((root/'completed.json').read_text())
    started=json.loads((root/'started.json').read_text())
    manifest=json.loads((root/'manifest.json').read_text());check_manifest(manifest)
    digest=hashlib.sha256(json_bytes(manifest)).hexdigest()
    if (result['kind']!='real' or manifest['kind']!='real' or started['kind']!='real'
            or result['selection']!='prespecified_region_lora' or started['config']!=CONFIG
            or result['manifest_sha256']!=digest or started['manifest_sha256']!=digest
            or set(result['conditions'])!=set(CONFIG['conditions'])):
        raise ValueError('bundle protocol/provenance mismatch')
    return root,digest


class TrainedBackend:
    def __init__(self, bundle, snapshot):
        import sys
        if sys.platform!='linux':
            raise ValueError('trained inference is Linux GPU only in this preparation')
        self.root,self.manifest_sha=read_bundle(bundle)
        self.snapshot=snapshot;self.recognizer=None

    def __call__(self, raw):
        from io import BytesIO
        from PIL import Image,ImageOps
        with Image.open(BytesIO(raw)) as opened:
            if opened.format not in ('JPEG','PNG','WEBP') or opened.width*opened.height>20_000_000 or getattr(opened,'n_frames',1)!=1:
                raise ValueError('unsupported image')
            opened.load();image=ImageOps.exif_transpose(opened).convert('RGB')
        if self.recognizer is None:
            import torch
            from .native import NativeRecognizer,restore
            # Recheck immutable bundle at allocation, then load safe tensor-only payload.
            read_bundle(self.root)
            runtime=NativeRecognizer.from_local(self.snapshot)
            state=torch.load(self.root/'region_lora.pt',map_location='cpu',weights_only=True)
            restore(state,runtime.adapters,runtime.scorer,'region_lora',self.manifest_sha)
            runtime.scorer.requires_grad_(False)
            self.recognizer=runtime
        return self.recognizer.predict(image)


def serve(bundle,snapshot,workspace,legacy_root,port):
    from leaflab.storage import Store
    from leaflab.app.server import make_server
    from leaflab.app.recognition import RecognitionService
    backend=TrainedBackend(bundle,snapshot)
    server=make_server(Store(workspace),legacy_root,port=port)
    server.recognition_service=RecognitionService(backend)
    print(f'http://127.0.0.1:{server.server_port}/#token={server.session_token}',flush=True)
    print('Loopback only. Use an SSH tunnel from your Mac; models run on this GPU host.',flush=True)
    try:
        server.serve_forever()
    finally:
        server.controller.shutdown('cancel');server.server_close()
