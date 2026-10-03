"""Small code-only portable bundle. Never includes weights, photos or secrets."""
import ast
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import tarfile

PREFIX = 'leaf_cross_source_20260923'
MAX_BYTES = 10 * 1024**2


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _json(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()


def _regular(path):
    path = Path(path).absolute()
    if path.resolve() != path or not path.is_file():
        raise ValueError('regular nonsymlink input required')
    return path


def _closure(root):
    root = Path(root).absolute()
    pending = {'experiments/leaf_reference/cross_source_run.py',
               'experiments/leaf_reference/cross_source_package.py'}
    result = {}
    for name in ('experiments/__init__.py', 'experiments/leaf_reference/__init__.py'):
        if (root/name).is_file(): pending.add(name)
    while pending:
        relative = pending.pop()
        if relative in result: continue
        raw = _regular(root/relative).read_bytes()
        result[relative] = raw
        package = list(PurePosixPath(relative).parent.parts)
        for node in ast.walk(ast.parse(raw, filename=relative)):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names if a.name.startswith('experiments.')]
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    base = package[:len(package)-node.level+1]
                    names = ['.'.join(base + node.module.split('.'))] if node.module else [
                        '.'.join(base + [a.name]) for a in node.names]
                elif node.module and node.module.startswith('experiments.'):
                    names = [node.module]
            for name in names:
                if not name.startswith('experiments.'):
                    raise ValueError('local dependency outside experiments namespace')
                local = name.replace('.', '/')
                if (root/(local+'.py')).is_file(): pending.add(local+'.py')
                elif (root/local/'__init__.py').is_file(): pending.add(local+'/__init__.py')
                else: raise ValueError(f'missing local dependency {name}')
            # Existing provenance helpers dynamically import literal sibling files.
            if (isinstance(node, ast.Constant) and type(node.value) is str
                    and re.fullmatch(r'[a-z][a-z0-9_]*\.py', node.value)):
                sibling = (PurePosixPath(relative).parent/node.value).as_posix()
                if (root/sibling).is_file(): pending.add(sibling)
        pending.difference_update(result)
    if sum(map(len, result.values())) > MAX_BYTES:
        raise ValueError('source closure exceeds10MiB')
    return result


def build_package(code_root, source_manifest, output_archive):
    archive = Path(output_archive).absolute(); side = archive.with_suffix(archive.suffix+'.json')
    if (archive.resolve() != archive or side.resolve() != side or archive.exists()
            or archive.is_symlink() or side.exists() or side.is_symlink()):
        raise ValueError('fresh archive and receipt required')
    root = Path(code_root).absolute()
    files = _closure(root)
    files['inputs/source.json'] = _regular(source_manifest).read_bytes()
    files['README.md'] = _regular(root/'experiments/leaf_reference/cross_source_README.md').read_bytes()
    from .cross_source_train import RECIPE
    files['recipe.json'] = _json(dict(RECIPE, arms=['frozen','finetune','supcon','cross_source'],
        fits=16, folds=3, external_images_queued=0, preparation_only=True))
    identities = {name:_sha(raw) for name, raw in sorted(files.items())}
    files['KIT_MANIFEST.json'] = _json(dict(schema_version=1, files=identities,
        includes_images=False, includes_weights=False, scope='source-development-preparation'))
    if sum(map(len, files.values())) > MAX_BYTES: raise ValueError('kit exceeds10MiB')
    archive.parent.mkdir(parents=True, exist_ok=True)
    with archive.open('xb') as stream:
        with tarfile.open(fileobj=stream, mode='w:gz') as bundle:
            for name, raw in sorted(files.items()):
                info = tarfile.TarInfo(f'{PREFIX}/{name}'); info.size=len(raw); info.mode=0o644
                bundle.addfile(info, io.BytesIO(raw))
    raw = archive.read_bytes()
    receipt = dict(schema_version=1, archive_sha256=_sha(raw), archive_bytes=len(raw),
        files={f'{PREFIX}/{name}':_sha(value) for name,value in sorted(files.items())})
    with side.open('xb') as stream: stream.write(_json(receipt))
    return receipt


def verify_package(output_archive):
    archive = _regular(output_archive)
    receipt = json.loads(_regular(archive.with_suffix(archive.suffix+'.json')).read_text())
    raw = archive.read_bytes()
    if receipt.get('archive_bytes') != len(raw) or receipt.get('archive_sha256') != _sha(raw):
        raise ValueError('archive checksum/size mismatch')
    expected = receipt.get('files')
    if type(expected) is not dict or not expected: raise ValueError('archive identities missing')
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:gz') as bundle:
        members = bundle.getmembers()
        if len(members) != len(expected) or {m.name for m in members} != set(expected):
            raise ValueError('archive member set mismatch')
        total = 0; found = {}
        for member in members:
            path = PurePosixPath(member.name)
            if (not member.isfile() or path.is_absolute() or '..' in path.parts
                    or not path.parts or path.parts[0] != PREFIX or member.size > MAX_BYTES):
                raise ValueError('unsafe archive member')
            total += member.size
            if total > MAX_BYTES: raise ValueError('archive expanded size exceeds bound')
            content = bundle.extractfile(member).read()
            if _sha(content) != expected[member.name]: raise ValueError('member checksum mismatch')
            found[member.name] = content
        manifest = json.loads(found[f'{PREFIX}/KIT_MANIFEST.json'])
        if manifest['files'] != {k[len(PREFIX)+1:]:_sha(v) for k,v in found.items()
                                 if k != f'{PREFIX}/KIT_MANIFEST.json'}:
            raise ValueError('embedded manifest mismatch')
    return dict(verified=True, archive_sha256=receipt['archive_sha256'],
                archive_bytes=len(raw), members=len(expected), expanded_bytes=total)
