"""Small byte-only transfer package; never decode images or include model weights."""
import hashlib
import io
import json
from pathlib import Path
import tarfile
from .training import json_bytes


def build_package(manifest, roots, repo, output):
    repo=Path(repo).resolve();output=Path(output)
    sources={}
    for relative in ('src/leaflab','experiments/leaf_evidence_guided'):
        for path in sorted((repo/relative).rglob('*')):
            if path.is_file() and path.suffix in ('.py','.mjs','.css','.html') and '__pycache__' not in path.parts:
                sources[str(path.relative_to(repo))]=path
    for name in ('__init__.py','data.py','qwen_runtime.py'):
        path=repo/'experiments/leaf_reference'/name
        if path.is_file():sources[str(path.relative_to(repo))]=path
    if (repo/'experiments/__init__.py').is_file():sources['experiments/__init__.py']=repo/'experiments/__init__.py'
    for row in manifest['items']:
        for reference in (row['image'],row['mask']):
            if reference is None:continue
            root=Path(roots[reference['root']]).resolve(strict=True)
            path=root/reference['path']
            if path.resolve(strict=True)!=path or not path.is_file():raise ValueError('unsafe asset')
            digest=hashlib.sha256(path.read_bytes()).hexdigest()
            if digest!=reference['sha256']:raise ValueError('asset checksum changed')
            sources['assets/'+reference['root']+'/'+reference['path']]=path
    records=[]
    with output.open('xb') as stream,tarfile.open(fileobj=stream,mode='w:gz') as archive:
        def add(name,raw):
            item=tarfile.TarInfo(name);item.size=len(raw);item.mode=0o600
            archive.addfile(item,io.BytesIO(raw))
            records.append(dict(path=name,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()))
        add('manifest.json',json_bytes(manifest))
        for name,path in sources.items():add(name,path.read_bytes())
        raw=json_bytes(dict(files=records))
        item=tarfile.TarInfo('inventory.json');item.size=len(raw);item.mode=0o600
        archive.addfile(item,io.BytesIO(raw))
    return dict(files=len(records),raw_bytes=sum(r['bytes'] for r in records),
        bytes=output.stat().st_size,sha256=hashlib.sha256(output.read_bytes()).hexdigest())
