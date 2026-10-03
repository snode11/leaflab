"""Portable campaign code and original cohort records; never models or images."""
import argparse
import ast
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import tarfile

PREFIX = 'leaf_cross_source_campaign_20260923'
MAX_KIT_BYTES = 10 * 1024**2
ENTRYPOINTS = ('cross_source_campaign.py', 'cross_source_campaign_launch.py',
    'cross_source_runtime.py', 'cross_source_campaign_evaluate.py',
    'cross_source_campaign_export.py', 'cross_source_campaign_package.py')


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _json(value):
    return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()


def _regular(path):
    path=Path(path).absolute()
    if path.resolve()!=path or path.is_symlink() or not path.is_file():
        raise ValueError('regular nonsymlink input required')
    return path


def _read(path):
    path=_regular(path); before=path.stat(); raw=path.read_bytes(); after=path.stat()
    if (before.st_size,before.st_mtime_ns,before.st_ctime_ns,before.st_ino)!=(
            after.st_size,after.st_mtime_ns,after.st_ctime_ns,after.st_ino):
        raise ValueError('input changed while reading')
    return raw


def _safe(name):
    path=PurePosixPath(name)
    if (type(name) is not str or not name or path.is_absolute() or '..' in path.parts
            or str(path)!=name or '\\' in name or any(ord(c)<32 for c in name)):
        raise ValueError('unsafe archive path')
    return name


def source_closure(root):
    root=Path(root).absolute()
    pending={'experiments/leaf_reference/'+name for name in ENTRYPOINTS}
    for name in ('experiments/__init__.py','experiments/leaf_reference/__init__.py'):
        if (root/name).is_file(): pending.add(name)
    result={}
    while pending:
        name=pending.pop()
        if name in result: continue
        raw=_read(root/name); result[name]=raw
        package=list(PurePosixPath(name).parent.parts)
        for node in ast.walk(ast.parse(raw,filename=name)):
            modules=[]
            if isinstance(node,ast.Import):
                modules=[a.name for a in node.names if a.name.startswith('experiments.')]
            elif isinstance(node,ast.ImportFrom):
                if node.level:
                    base=package[:len(package)-node.level+1]
                    modules=(['.'.join(base+node.module.split('.'))] if node.module else
                             ['.'.join(base+[a.name]) for a in node.names])
                elif node.module and node.module.startswith('experiments.'):
                    modules=[node.module]
            for module in modules:
                if not module.startswith('experiments.'): raise ValueError('nonlocal relative import')
                stem=module.replace('.','/')
                if (root/(stem+'.py')).is_file(): pending.add(stem+'.py')
                elif (root/stem/'__init__.py').is_file(): pending.add(stem+'/__init__.py')
                else: raise ValueError(f'missing dependency {module}')
            if isinstance(node,ast.Constant) and type(node.value) is str and re.fullmatch(r'[a-z][a-z0-9_]*\.py',node.value):
                sibling=(PurePosixPath(name).parent/node.value).as_posix()
                if (root/sibling).is_file(): pending.add(sibling)
        pending.difference_update(result)
    if sum(map(len,result.values()))>MAX_KIT_BYTES: raise ValueError('code closure exceeds10MiB')
    return result


def publish_archive(archive,files,*,kind,max_bytes,details=None):
    archive=Path(archive).absolute(); side=Path(str(archive)+'.json')
    if any(p.exists() or p.is_symlink() or p.resolve()!=p for p in (archive,side)):
        raise ValueError('fresh archive and receipt required; preserve existing backup')
    if not files or len(files)>1500 or 'ARCHIVE_MANIFEST.json' in files:
        raise ValueError('bounded nonempty member map required')
    for name,raw in files.items():
        _safe(name)
        if type(raw) is not bytes: raise ValueError('archive members must be bytes')
    manifest=dict(schema_version=1,kind=kind,files={k:_digest(v) for k,v in sorted(files.items())},
                  details=details or {})
    files=dict(files,**{'ARCHIVE_MANIFEST.json':_json(manifest)})
    expanded=sum(map(len,files.values()))
    if expanded>max_bytes: raise ValueError('archive expanded size exceeds bound')
    archive.parent.mkdir(parents=True,exist_ok=True)
    with archive.open('xb') as stream:
        with tarfile.open(fileobj=stream,mode='w:gz') as bundle:
            for name,raw in sorted(files.items()):
                info=tarfile.TarInfo(name);info.mode=0o644;info.size=len(raw)
                bundle.addfile(info,io.BytesIO(raw))
    with archive.open('rb') as stream: archive_sha=hashlib.file_digest(stream,'sha256').hexdigest()
    receipt=dict(schema_version=1,kind=kind,archive_bytes=archive.stat().st_size,
        archive_sha256=archive_sha,expanded_bytes=expanded,
        files={name:_digest(raw) for name,raw in sorted(files.items())},details=details or {})
    with side.open('xb') as stream: stream.write(_json(receipt))
    return receipt


def verify_archive(archive,*,kind,max_bytes,receipt=None):
    archive=_regular(archive)
    doc=json.loads(_read(receipt or Path(str(archive)+'.json')))
    if doc.get('kind')!=kind or doc.get('archive_bytes')!=archive.stat().st_size:
        raise ValueError('archive kind/size mismatch')
    with archive.open('rb') as stream: actual=hashlib.file_digest(stream,'sha256').hexdigest()
    if actual!=doc.get('archive_sha256'): raise ValueError('archive checksum mismatch')
    expected=doc.get('files')
    if type(expected) is not dict or not expected or len(expected)>1500:
        raise ValueError('bounded receipt members required')
    seen={}; expanded=0; manifest=None
    with tarfile.open(archive,'r:gz') as bundle:
        for member in bundle:
            _safe(member.name)
            if not member.isfile() or member.name in seen or member.name not in expected or member.size>max_bytes:
                raise ValueError('unsafe/duplicate/unexpected archive member')
            expanded+=member.size
            if expanded>max_bytes: raise ValueError('expanded archive exceeds bound')
            raw=bundle.extractfile(member).read()
            seen[member.name]=_digest(raw)
            if seen[member.name]!=expected[member.name]: raise ValueError('member checksum mismatch')
            if member.name=='ARCHIVE_MANIFEST.json': manifest=json.loads(raw)
    if seen!=expected or expanded!=doc.get('expanded_bytes'):
        raise ValueError('exact complete member set/size required')
    if (type(manifest) is not dict or manifest.get('kind')!=kind
            or manifest.get('files')!={k:v for k,v in seen.items() if k!='ARCHIVE_MANIFEST.json'}
            or manifest.get('details')!=doc.get('details')):
        raise ValueError('embedded manifest mismatch')
    return dict(verified=True,archive_sha256=actual,archive_bytes=archive.stat().st_size,
                expanded_bytes=expanded,members=len(seen),files=seen,details=manifest['details'])


def build_campaign_package(code_root,source_manifest,heldout_manifest,output_archive,*,references=None):
    from .cross_source_train import RECIPE
    files=source_closure(code_root)
    files['inputs/source.json']=_read(source_manifest)
    files['inputs/heldout.json']=_read(heldout_manifest)
    files['README.md']=_read(Path(code_root)/'experiments/leaf_reference/cross_source_campaign_README.md')
    files['recipe.json']=_json(dict(RECIPE,arms=['frozen','finetune','supcon','cross_source'],
        final_seeds=[20260926,20260927,20260928],fold_seed=20260926,fits=24,
        prediction_streams=12,external_benchmark_reused=True,preparation_only=True))
    if references is not None:
        ref=Path(references).absolute()
        if ref.resolve()!=ref or not ref.is_dir(): raise ValueError('reference directory required')
        for path in sorted(ref.rglob('*')):
            if path.is_dir(): continue
            if path.suffix not in ('.json','.jsonl','.md'): raise ValueError('small reference records only')
            files['references/'+path.relative_to(ref).as_posix()]=_read(path)
    return publish_archive(output_archive,{PREFIX+'/'+k:v for k,v in files.items()},
        kind='cross-source-campaign-kit',max_bytes=MAX_KIT_BYTES,
        details=dict(fits=24,prediction_streams=12,includes_weights=False,includes_images=False))


def verify_campaign_package(archive):
    result=verify_archive(archive,kind='cross-source-campaign-kit',max_bytes=MAX_KIT_BYTES)
    required={PREFIX+'/'+name for name in ('inputs/source.json','inputs/heldout.json','README.md','recipe.json')}
    required|={PREFIX+'/experiments/leaf_reference/'+name for name in ENTRYPOINTS}
    if not required<=set(result['files']): raise ValueError('incomplete campaign kit')
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('build','verify'))
    parser.add_argument('--archive',required=True,type=Path)
    parser.add_argument('--code-root',type=Path,default=Path(__file__).resolve().parents[2])
    parser.add_argument('--source-manifest',type=Path)
    parser.add_argument('--heldout-manifest',type=Path)
    parser.add_argument('--references',type=Path)
    args=parser.parse_args(argv)
    if args.command=='build':
        if not args.source_manifest or not args.heldout_manifest: parser.error('both manifests required')
        value=build_campaign_package(args.code_root,args.source_manifest,args.heldout_manifest,args.archive,references=args.references)
    else: value=verify_campaign_package(args.archive)
    print(json.dumps({k:v for k,v in value.items() if k!='files'},indent=2,sort_keys=True))


if __name__=='__main__': main()
