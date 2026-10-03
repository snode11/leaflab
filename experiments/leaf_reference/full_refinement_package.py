"""Stream the accepted small kit into a full kit without changing its producers."""
import argparse
import ast
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import tarfile
import tempfile

from .investigator_package import (_HashIO, _canonical, _cleanup, _digest, _file,
                                  _fsync_dir, _json, _safe_name)

ROOT = 'full_leaf_refinement_20260923'
BASE_ROOT = 'investigator_gpu_20260923'
ENTRY_POINTS = ('full_refinement_rental.py', 'full_refinement_assets.py',
                'full_refinement_package.py', 'qwen8_runtime.py',
                'qwen8_train.py', 'qwen8_evaluate.py')
SCRIPT_FILES = ('setup.sh', 'launch.sh', 'README.md', 'requirements-gpu.txt',
                'recipe.json', 'qwen8_snapshot.json')
CHUNK = 1024*1024
LIMIT = 4*1024**3


def collect_code(code_root, entry_points=ENTRY_POINTS):
    root = Path(code_root).resolve()
    pending = {f'experiments/leaf_reference/{name}' for name in entry_points}
    result = {}
    for name in ('experiments/__init__.py','experiments/leaf_reference/__init__.py'):
        if (root/name).is_file(): pending.add(name)
    while pending:
        name = pending.pop()
        if name in result: continue
        _safe_name(name)
        raw = _file(root/name).read_bytes()
        if len(raw)>16*CHUNK: raise ValueError('oversized code file')
        tree = ast.parse(raw, filename=name)
        result[name] = raw
        package = list(PurePosixPath(name).parent.parts)
        dependencies = set()
        for node in ast.walk(tree):
            imports = []
            if isinstance(node, ast.Import):
                imports = [x.name for x in node.names if x.name.startswith('experiments.')]
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    base = package[:len(package)-node.level+1]
                    if not base or base[0]!='experiments': raise ValueError('import escapes package')
                    imports = (['.'.join(base+node.module.split('.'))] if node.module else
                               ['.'.join(base+[x.name]) for x in node.names])
                elif node.module and node.module.startswith('experiments.'):
                    local = root/node.module.replace('.','/')
                    if local.with_suffix('.py').is_file():
                        imports = [node.module]
                    elif local.is_dir():
                        # A namespace package has no __init__.py; aliases can be
                        # actual submodules rather than symbols in a .py file.
                        if (local/'__init__.py').is_file(): imports.append(node.module)
                        for alias in node.names:
                            child = local/alias.name
                            if child.with_suffix('.py').is_file() or (child/'__init__.py').is_file():
                                imports.append(node.module+'.'+alias.name)
                        if not imports: raise ValueError('unresolved local namespace import')
                    else:
                        imports = [node.module]
            for module in imports:
                path=module.replace('.','/')
                if (root/(path+'.py')).is_file(): dependencies.add(path+'.py')
                elif (root/path/'__init__.py').is_file(): dependencies.add(path+'/__init__.py')
                else: raise ValueError('missing local dependency: '+module)
            if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)) and node.name=='code_hashes':
                for child in ast.walk(node):
                    if isinstance(child,ast.Constant) and type(child.value) is str and child.value.endswith('.py'):
                        dependencies.add(str(PurePosixPath(name).parent/child.value))
        pending.update(dependencies-result.keys())
    for name in SCRIPT_FILES:
        relative='experiments/leaf_reference/full_refinement_rental/'+name
        result[relative]=_file(root/relative).read_bytes()
    return result


def _info(name, size):
    info=tarfile.TarInfo(ROOT+'/'+_safe_name(name))
    info.size=size;info.mode=0o755 if name.endswith('.sh') else 0o644
    info.mtime=0
    return info


def _copy_base(base_path, target, additions):
    receipt=_json(Path(str(base_path)+'.json').read_bytes())
    seen={};original=None;count=0
    with _file(base_path).open('rb') as raw:
        reader=_HashIO(raw)
        with gzip.GzipFile(fileobj=reader,mode='rb') as compressed:
            with tarfile.open(fileobj=compressed,mode='r|') as source:
                for member in source:
                    if (not member.isfile() or not member.name.startswith(BASE_ROOT+'/')
                            or original is not None or not 0<=member.size<=LIMIT):
                        raise ValueError('invalid base member')
                    name=_safe_name(member.name[len(BASE_ROOT)+1:])
                    if name in seen or len(seen)>=20000: raise ValueError('duplicate/oversized base archive')
                    count+=member.size
                    if count>LIMIT: raise ValueError('oversized base archive')
                    stream=source.extractfile(member)
                    if name=='KIT_MANIFEST.json':
                        if member.size>16*CHUNK: raise ValueError('oversized base manifest')
                        original=stream.read();doc=_json(original)
                        if (doc.get('root')!=BASE_ROOT or doc.get('schema_version')!=1
                                or doc.get('files')!=seen):
                            raise ValueError('base manifest integrity differs')
                        target.addfile(_info(name,len(original)),io.BytesIO(original))
                        seen[name]=dict(bytes=len(original),sha256=_digest(original))
                    else:
                        bounded=_HashIO(stream)
                        target.addfile(_info(name,member.size),bounded)
                        record=dict(bytes=bounded.bytes,sha256=bounded.hash.hexdigest())
                        if record['bytes']!=member.size: raise ValueError('truncated base member')
                        if name in additions:
                            if record!=dict(bytes=len(additions[name]),sha256=_digest(additions[name])):
                                raise ValueError('accepted producer would change: '+name)
                            del additions[name]
                        seen[name]=record
            while compressed.read(CHUNK): pass
        while reader.read(CHUNK): pass
    if (original is None or receipt.get('sha256')!=reader.hash.hexdigest()
            or receipt.get('bytes')!=reader.bytes or receipt.get('root')!=BASE_ROOT
            or receipt.get('member_count')!=len(seen)
            or receipt.get('kit_manifest_sha256')!=_digest(original)):
        raise ValueError('base archive receipt differs')
    return seen, _digest(original)


def build_full_kit(base_archive,code_root,output_path,*,entry_points=ENTRY_POINTS,provenance=()):
    output=Path(output_path).absolute();side=Path(str(output)+'.json')
    if (output.resolve()!=output or side.resolve()!=side or output.exists() or side.exists()):
        raise ValueError('fresh output and receipt required')
    if not output.parent.is_dir(): raise ValueError('output parent missing')
    if shutil.disk_usage(output.parent).free<15*2**30+Path(base_archive).stat().st_size:
        raise ValueError('15 GiB free headroom required')
    additions=collect_code(code_root,entry_points)
    for file in provenance:
        path=_file(file);name='data/provenance/full_'+path.name
        _safe_name(name)
        if name in additions: raise ValueError('duplicate provenance name')
        if path.stat().st_size>16*CHUNK: raise ValueError('oversized provenance')
        additions[name]=path.read_bytes()
    temps=[]
    try:
        fd,name=tempfile.mkstemp(prefix='.full-refinement-',dir=output.parent)
        temporary=Path(name);st=os.fstat(fd);temps.append((temporary,(st.st_dev,st.st_ino)))
        with os.fdopen(fd,'wb') as raw:
            sink=_HashIO(raw)
            with gzip.GzipFile(filename='',fileobj=sink,mode='wb',mtime=0) as compressed:
                with tarfile.open(fileobj=compressed,mode='w|') as bundle:
                    files,base_sha=_copy_base(base_archive,bundle,additions)
                    for name,value in sorted(additions.items()):
                        if name in files: raise ValueError('duplicate full member')
                        bundle.addfile(_info(name,len(value)),io.BytesIO(value))
                        files[name]=dict(bytes=len(value),sha256=_digest(value))
                    manifest=_canonical(dict(schema_version=1,root=ROOT,
                                             base_manifest_sha256=base_sha,files=files))
                    bundle.addfile(_info('FULL_MANIFEST.json',len(manifest)),io.BytesIO(manifest))
            raw.flush();os.fsync(raw.fileno())
            receipt=dict(schema_version=1,root=ROOT,filename=output.name,bytes=sink.bytes,
                         sha256=sink.hash.hexdigest(),member_count=len(files)+1,
                         full_manifest_sha256=_digest(manifest),base_manifest_sha256=base_sha)
        fd,name=tempfile.mkstemp(prefix='.full-refinement-',dir=output.parent)
        receipt_temp=Path(name);st=os.fstat(fd);temps.append((receipt_temp,(st.st_dev,st.st_ino)))
        with os.fdopen(fd,'wb') as raw:
            raw.write(_canonical(receipt));raw.flush();os.fsync(raw.fileno())
        os.link(temporary,output);os.link(receipt_temp,side);_fsync_dir(output.parent)
        return receipt
    finally:
        for path,identity in temps: _cleanup(path,identity)


def verify_full_archive(path):
    path=_file(path);receipt=_json(Path(str(path)+'.json').read_bytes())
    seen={};manifest=None;total=0
    with path.open('rb') as raw:
        reader=_HashIO(raw)
        with gzip.GzipFile(fileobj=reader,mode='rb') as compressed:
            with tarfile.open(fileobj=compressed,mode='r|') as bundle:
                for item in bundle:
                    if (manifest is not None or not item.isfile() or not item.name.startswith(ROOT+'/')
                            or not 0<=item.size<=LIMIT or len(seen)>=20000):
                        raise ValueError('invalid full archive member')
                    name=_safe_name(item.name[len(ROOT)+1:]);total+=item.size
                    if name in seen or total>LIMIT: raise ValueError('duplicate/oversized full archive')
                    stream=bundle.extractfile(item)
                    if name=='FULL_MANIFEST.json':
                        if item.size>16*CHUNK: raise ValueError('oversized full manifest')
                        manifest=stream.read()
                    else:
                        hashed=_HashIO(stream)
                        while hashed.read(CHUNK): pass
                        if hashed.bytes!=item.size: raise ValueError('truncated full member')
                        seen[name]=dict(bytes=hashed.bytes,sha256=hashed.hash.hexdigest())
            while compressed.read(CHUNK): pass
        while reader.read(CHUNK): pass
    if manifest is None: raise ValueError('missing full manifest')
    doc=_json(manifest)
    if (set(doc)!={'schema_version','root','base_manifest_sha256','files'}
            or doc['schema_version']!=1 or doc['root']!=ROOT or doc['files']!=seen
            or seen.get('KIT_MANIFEST.json',{}).get('sha256')!=doc['base_manifest_sha256']
            or receipt.get('sha256')!=reader.hash.hexdigest() or receipt.get('bytes')!=reader.bytes
            or receipt.get('full_manifest_sha256')!=_digest(manifest)
            or receipt.get('base_manifest_sha256')!=doc['base_manifest_sha256']
            or receipt.get('member_count')!=len(seen)+1 or receipt.get('root')!=ROOT):
        raise ValueError('full archive integrity differs')
    return receipt


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive')
    args=parser.parse_args()
    print(json.dumps(verify_full_archive(args.archive),indent=2,sort_keys=True))


if __name__=='__main__': main()
