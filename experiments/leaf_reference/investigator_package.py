"""Fresh-only portable Investigator kit; stream bytes, never decode or infer.

Original manifests remain unchanged. Main's prepare command rebinds image_root
to KIT/data/images, retaining item image_path (including its images/ prefix).
"""
import ast
from collections import Counter
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import tarfile
import tempfile

ROOT = 'investigator_gpu_20260923'
ENCODER_SHA256 = '047dcff4addef86ea5bc2eff13c9614dc11f47ab1160d0a71a25e7db994f4e1f'
ENTRY_POINTS = ('investigator.py', 'investigator_gpu_train.py', 'investigator_gpu_predict.py',
                'investigator_gpu_evaluate.py', 'investigator_runtime.py', 'investigator_rental.py')
HASH_DEPENDENCIES = ('investigator_train.py', 'relative_train.py', 'automatic_train.py',
                     'automatic_data.py', 'data.py', 'train.py', 'evaluate.py')
RENTAL_FILES = ('setup.sh', 'launch.sh', 'README.md', 'recipe.json', 'requirements-gpu.txt')
CHUNK = 1024 * 1024
MIN_FREE = 15 * 1024**3
MAX_TOTAL = 4 * 1024**3
LABELS = ['early_blight', 'late_blight', 'leaf_mold']


def _json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('duplicate JSON key')
            result[key] = value
        return result
    try:
        return json.loads(raw, object_pairs_hook=unique,
                          parse_constant=lambda value: (_ for _ in ()).throw(ValueError('nonfinite JSON')))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError('invalid package JSON') from exc


def _canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _valid_digest(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}', value) is not None


def _safe_name(name):
    if (type(name) is not str or not name or '\\' in name or ':' in name
            or any(ord(c) < 32 or ord(c) > 126 for c in name)):
        raise ValueError('unsafe package path')
    path = PurePosixPath(name)
    forbidden = {'tests', 'test', 'venv', '__pycache__', '__MACOSX', 'node_modules'}
    if (not path.parts or path.is_absolute() or path.as_posix() != name
            or any(p in ('', '.', '..') or p.startswith('.') or p in forbidden for p in path.parts)):
        raise ValueError('unsafe package path')
    return name


def _file(path):
    path = Path(path).absolute()
    if path.resolve() != path or not path.is_file():
        raise ValueError('package source must be a real regular file')
    return path


def _directory(path):
    path = Path(path).absolute()
    if path.resolve() != path or not path.is_dir():
        raise ValueError('package directory must be real')
    return path


def _code_files(code_root):
    """AST closure, including lazy imports and literal code-hash dependencies.

    Only project-local modules are bundled; dependencies are installed from
    Main's exact requirements/setup files. No inspected module is imported.
    """
    root = _directory(code_root)
    pending = {f'experiments/leaf_reference/{name}' for name in (*ENTRY_POINTS, *HASH_DEPENDENCIES)}
    result = {}
    for package in ('experiments/__init__.py', 'experiments/leaf_reference/__init__.py'):
        if (root/package).exists(): pending.add(package)
    while pending:
        relative = pending.pop()
        if relative in result: continue
        _safe_name(relative)
        path = _file(root/relative)
        raw = path.read_bytes()
        tree = ast.parse(raw, filename=relative)
        result[relative] = raw
        package = list(PurePosixPath(relative).parent.parts)
        dependencies = set()
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names if a.name.startswith('experiments.')]
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    base = package[:len(package) - node.level + 1]
                    if not base or base[0] != 'experiments':
                        raise ValueError('local import escapes code root')
                    if node.module: names = ['.'.join(base + node.module.split('.'))]
                    else: names = ['.'.join(base + [a.name]) for a in node.names]
                elif node.module and node.module.startswith('experiments.'):
                    names = [node.module]
            for name in names:
                local = name.replace('.', '/')
                if (root/(local + '.py')).is_file(): dependencies.add(local + '.py')
                elif (root/local/'__init__.py').is_file(): dependencies.add(local + '/__init__.py')
                else: raise ValueError(f'missing local import: {name}')
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == 'code_hashes':
                for literal in ast.walk(node):
                    if isinstance(literal, ast.Constant) and type(literal.value) is str and literal.value.endswith('.py'):
                        dependencies.add((PurePosixPath(relative).parent/literal.value).as_posix())
        pending.update(dependencies - result.keys())
    for name in RENTAL_FILES:
        relative = 'experiments/leaf_reference/investigator_rental/' + name
        result[relative] = _file(root/relative).read_bytes()
    return result


def _input_files(prepared_dir, extra_provenance, synthetic):
    prepared = _directory(prepared_dir)
    result = {f'data/manifests/{name}.json': _file(prepared/f'{name}.json').read_bytes()
              for name in ('source', 'validation', 'heldout', 'receipt')}
    docs = {name: _json(result[f'data/manifests/{name}.json']) for name in ('source', 'validation', 'heldout')}
    receipt = _json(result['data/manifests/receipt.json'])
    if type(synthetic) is not bool or docs['source'].get('synthetic') is not synthetic:
        raise ValueError('explicit matching synthetic flag required')
    if type(receipt) is not dict:
        raise ValueError('explicit cohort receipt required')
    images = {}; rows_by_role = {}; cohort_paths = set(); cohort_hashes = set()
    required_provenance = set()
    for role, doc in docs.items():
        if (type(doc) is not dict or doc.get('synthetic') is not synthetic or doc.get('labels') != LABELS
                or doc.get('workflow') != 'automatic_leaf_whole_image_v1'
                or doc.get('input_kind') != 'whole_image' or doc.get('schema_version') != 1
                or type(doc.get('items')) is not list or not doc['items']):
            raise ValueError('invalid prepared manifest')
        declared = receipt.get('outputs', {}).get(role)
        expected = dict(filename=f'{role}.json', count=len(doc['items']),
                        sha256=_digest(result[f'data/manifests/{role}.json']))
        if declared != expected: raise ValueError('prepared receipt differs')
        image_root = _directory(doc['image_root'])
        cohort_paths.add(_file(doc['source_cohort']))
        cohort_hashes.add(doc['source_cohort_sha256'])
        seen = set(); rows_by_role[role] = doc['items']
        for item in doc['items']:
            if (type(item) is not dict or type(item.get('image_id')) is not str or not item['image_id']
                    or item['image_id'] in seen or item.get('eligibility') != 'leaf'
                    or item.get('label_id') not in LABELS or type(item.get('group_id')) is not str
                    or not item['group_id'] or not _valid_digest(item.get('image_sha256'))):
                raise ValueError('invalid admitted item')
            seen.add(item['image_id'])
            pair = (item.get('dataset_id'), item.get('split'))
            allowed = ({('plantseg','test'),('plantcity','external'),('imtiaz','external')} if role == 'heldout'
                       else {(d,s) for d in ('plantseg','plantvillage') for s in ('train','validation')})
            if pair not in allowed or (role == 'validation' and item['split'] != 'validation'):
                raise ValueError('cohort role differs')
            relative = _safe_name(item['image_path'])
            if PurePosixPath(relative).suffix.lower() not in ('.jpg', '.jpeg', '.png'):
                raise ValueError('unexpected image filename')
            path = _file(image_root/relative)
            name = 'data/images/' + relative
            entry = (path, item['image_sha256'])
            if name in images and images[name] != entry:
                raise ValueError('conflicting image destination')
            images[name] = entry
        if not synthetic:
            admission = doc.get('admission', {})
            review = admission.get('organ_review_provenance', {})
            for key in ('decisions_sha256', 'parent_manifest_sha256'):
                required_provenance.add(admission.get(key))
            required_provenance.add(review.get('source_txt_sha256'))
    source = rows_by_role['source']; validation = rows_by_role['validation']; heldout = rows_by_role['heldout']
    if sorted(validation, key=lambda r:r['image_id']) != sorted(
            (r for r in source if r['split']=='validation'), key=lambda r:r['image_id']):
        raise ValueError('validation is not exact source subset')
    for key in ('image_id', 'group_id', 'image_sha256'):
        if {r[key] for r in source} & {r[key] for r in heldout}:
            raise ValueError('source/heldout identity overlap')
        if {r[key] for r in source if r['split']=='train'} & {r[key] for r in validation}:
            raise ValueError('train/validation identity overlap')
    if not synthetic:
        if (Counter(r['split'] for r in source) != {'train':580,'validation':138}
                or Counter((r['dataset_id'],r['split']) for r in heldout) != {
                    ('plantseg','test'):39,('plantcity','external'):842,('imtiaz','external'):59}
                or receipt.get('excluded_count') != 76 or len(receipt.get('exclusions', [])) != 76):
            raise ValueError('frozen leaf population differs')
        excluded = {r['image_id'] for r in receipt['exclusions']}
        if excluded & {r['image_id'] for r in source + heldout}:
            raise ValueError('excluded image retained')
    if len(cohort_paths) != 1 or len(cohort_hashes) != 1:
        raise ValueError('source cohort identity differs')
    cohort_raw = next(iter(cohort_paths)).read_bytes()
    if _digest(cohort_raw) != next(iter(cohort_hashes)):
        raise ValueError('source cohort checksum differs')
    result['data/provenance/source_cohort.json'] = cohort_raw
    for path in extra_provenance:
        path = _file(path); name = 'data/provenance/' + _safe_name(path.name)
        if path.suffix.lower() not in ('.json', '.txt', '.md') or name in result:
            raise ValueError('duplicate or unsupported provenance file')
        if any(word in path.name.lower() for word in ('credential', 'secret', 'token', 'api_key')):
            raise ValueError('sensitive provenance filename refused')
        result[name] = path.read_bytes()
    present = {_digest(raw) for name,raw in result.items() if name.startswith('data/provenance/')}
    if not all(_valid_digest(x) for x in required_provenance) or not required_provenance <= present:
        raise ValueError('missing original organ/source provenance digest')
    return result, images


class _HashIO:
    def __init__(self, file):
        self.file = file; self.hash = hashlib.sha256(); self.bytes = 0

    def read(self, size=-1):
        raw = self.file.read(size); self.hash.update(raw); self.bytes += len(raw)
        return raw

    def write(self, raw):
        count = self.file.write(raw)
        self.hash.update(raw[:count]); self.bytes += count
        return count

    def __getattr__(self, name):
        return getattr(self.file, name)


def _info(name, size):
    info = tarfile.TarInfo(ROOT + '/' + _safe_name(name))
    info.size = size; info.mode = 0o755 if name.endswith('.sh') else 0o644
    info.mtime = 0; info.uid = info.gid = 0
    return info


def _stream_file(archive, name, path, expected):
    path = _file(path)
    before = path.stat()
    with path.open('rb') as file:
        opened = os.fstat(file.fileno())
        if not stat.S_ISREG(opened.st_mode) or (opened.st_dev,opened.st_ino) != (before.st_dev,before.st_ino):
            raise ValueError('source changed before packaging')
        reader = _HashIO(file)
        archive.addfile(_info(name, before.st_size), reader)
        def content_stamp(value):
            # Reading can legitimately update atime (not content) on Linux.
            return value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns
        if (file.read(1) or content_stamp(path.stat()) != content_stamp(before)
                or content_stamp(os.fstat(file.fileno())) != content_stamp(opened)):
            raise ValueError('source changed during packaging')
        digest = reader.hash.hexdigest()
        if digest != expected or reader.bytes != before.st_size:
            raise ValueError('source image/initializer checksum differs')
        return dict(bytes=reader.bytes, sha256=digest)


def _cleanup(path, identity):
    try:
        current = path.lstat()
        if (current.st_dev,current.st_ino) == identity: path.unlink()
    except FileNotFoundError:
        pass


def _fsync_dir(path):
    fd = os.open(path, os.O_RDONLY)
    try: os.fsync(fd)
    finally: os.close(fd)


def build_kit(code_root, prepared_dir, encoder_path, output_path, *, extra_provenance=(), synthetic=False):
    """Stream a fresh archive and .json receipt; never build a staging image tree.

    Publication is no-clobber. A failure after archive publication preserves that
    archive for explicit verification/recovery, never deletes an existing output.
    """
    out = Path(output_path).absolute(); parent = _directory(out.parent)
    side = Path(str(out)+'.json')
    if out.resolve() != out or side.resolve() != side or out.exists() or side.exists():
        raise ValueError('fresh archive and receipt destinations required')
    if shutil.disk_usage(parent).free < MIN_FREE:
        raise ValueError('15 GiB disk headroom required')
    small = _code_files(code_root)
    inputs, images = _input_files(prepared_dir, extra_provenance, synthetic)
    small.update(inputs)
    streams = dict(images)
    streams['models/mobilenet_v3_small-047dcff4.pth'] = (_file(encoder_path), ENCODER_SHA256)
    estimated = sum(len(v) for v in small.values()) + sum(p.stat().st_size for p,_ in streams.values())
    if estimated > MAX_TOTAL or shutil.disk_usage(parent).free < MIN_FREE + estimated + CHUNK:
        raise ValueError('package size exceeds disk headroom')
    temporary = []
    try:
        fd, filename = tempfile.mkstemp(prefix='.investigator-', dir=parent)
        archive_temp = Path(filename); st = os.fstat(fd)
        temporary.append((archive_temp, (st.st_dev,st.st_ino)))
        members = {}
        with os.fdopen(fd, 'wb') as file:
            sink = _HashIO(file)
            with gzip.GzipFile(filename='', mode='wb', fileobj=sink, mtime=0) as compressed:
                with tarfile.open(fileobj=compressed, mode='w|', format=tarfile.PAX_FORMAT) as archive:
                    for name in sorted(small):
                        raw = small[name]; archive.addfile(_info(name, len(raw)), io.BytesIO(raw))
                        members[name] = dict(bytes=len(raw), sha256=_digest(raw))
                    for name in sorted(streams):
                        path, expected = streams[name]
                        members[name] = _stream_file(archive, name, path, expected)
                    manifest = _canonical(dict(schema_version=1, root=ROOT, files=members))
                    archive.addfile(_info('KIT_MANIFEST.json', len(manifest)), io.BytesIO(manifest))
            file.flush(); os.fsync(file.fileno())
            receipt = dict(schema_version=1, root=ROOT, filename=out.name, sha256=sink.hash.hexdigest(),
                           bytes=sink.bytes, member_count=len(members)+1, kit_manifest_sha256=_digest(manifest))
        fd, filename = tempfile.mkstemp(prefix='.investigator-', dir=parent)
        receipt_temp = Path(filename); st = os.fstat(fd)
        temporary.append((receipt_temp, (st.st_dev,st.st_ino)))
        with os.fdopen(fd, 'wb') as file:
            file.write(_canonical(receipt)); file.flush(); os.fsync(file.fileno())
        # link() publishes a complete inode atomically without overwriting a race.
        os.link(archive_temp, out)
        os.link(receipt_temp, side)
        _fsync_dir(parent)
        return receipt
    finally:
        for path, identity in temporary: _cleanup(path, identity)


def verify_archive(path, receipt_path=None):
    """Check every regular member and optional trusted receipt without extraction.

    Internal checks prove consistency, not external authenticity by themselves;
    use the retained receipt to authenticate an archive after transfer.
    """
    path = _file(path); members = {}; manifest_raw = None; total = 0
    try:
        with path.open('rb') as file:
            source = _HashIO(file)
            with gzip.GzipFile(fileobj=source, mode='rb') as compressed:
                with tarfile.open(fileobj=compressed, mode='r|') as archive:
                    for item in archive:
                        if (not item.isfile() or not item.name.startswith(ROOT+'/')
                                or manifest_raw is not None or len(members) >= 20000
                                or item.size < 0 or item.size > MAX_TOTAL):
                            raise ValueError('unexpected archive member')
                        name = _safe_name(item.name[len(ROOT)+1:])
                        if name in members: raise ValueError('duplicate archive member')
                        total += item.size
                        if total > MAX_TOTAL: raise ValueError('archive too large')
                        stream = archive.extractfile(item)
                        if name == 'KIT_MANIFEST.json':
                            if item.size > 16*CHUNK: raise ValueError('oversized kit manifest')
                            manifest_raw = stream.read()
                        else:
                            digest = hashlib.sha256(); count = 0
                            while True:
                                raw = stream.read(CHUNK)
                                if not raw: break
                                digest.update(raw); count += len(raw)
                            if count != item.size: raise ValueError('truncated member')
                            members[name] = dict(bytes=count, sha256=digest.hexdigest())
                # Finish gzip CRC/length validation, including buffered tar padding.
                while compressed.read(CHUNK): pass
            while source.read(CHUNK): pass
            archive_sha = source.hash.hexdigest(); archive_bytes = source.bytes
    except (tarfile.TarError, OSError, EOFError) as exc:
        raise ValueError('invalid or incomplete archive') from exc
    if manifest_raw is None: raise ValueError('missing kit manifest')
    manifest = _json(manifest_raw)
    if manifest != dict(schema_version=1, root=ROOT, files=members):
        raise ValueError('kit manifest member checksum/size set differs')
    receipt = dict(schema_version=1, root=ROOT, filename=path.name, sha256=archive_sha,
                   bytes=archive_bytes, member_count=len(members)+1, kit_manifest_sha256=_digest(manifest_raw))
    if receipt_path is not None and _json(_file(receipt_path).read_bytes()) != receipt:
        raise ValueError('archive receipt differs')
    return receipt
