"""Private workshop source custody. Registration never imports or calls a model."""
import base64
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import stat
import warnings

from leaflab.app.demo import _strict_json

MAX_IMAGE_BYTES = 8 * 1024**2
MAX_UPLOADS = 16
MAX_UPLOAD_BYTES = 128 * 1024**2
MAX_WORKSPACE_BYTES = 1024**3
MAX_SOURCE_BODY = 4 * ((MAX_IMAGE_BYTES + 2) // 3) + 2048
SOURCE_ID = r'(?:reference-[0-9]+|upload-[a-f0-9]{64})'


def metadata_digest(source):
    return hashlib.sha256(json.dumps(source, sort_keys=True, ensure_ascii=False,
        separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def private_read(path, limit):
    """Only a bounded, ordinary private file, never a link supplied by HTTP."""
    descriptor = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
    with os.fdopen(descriptor, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > limit:
            raise ValueError('Unsafe or oversized source custody file')
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError('Oversized source custody file')
    return raw


def private_write(path, raw):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def admit_workspace(workspace, incoming, reserve):
    """Account for all source, input, receipt and result bytes before a write."""
    used = 0
    for path in Path(workspace).rglob('*'):
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or not (stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode)):
            raise ValueError('Unsafe private workspace entry')
        if stat.S_ISREG(info.st_mode):
            used += info.st_size
    if used + incoming > MAX_WORKSPACE_BYTES:
        raise ValueError('1GiB private workspace limit would be exceeded')
    if reserve and shutil.disk_usage(workspace).free < 25 * 1024**3 + 2 * incoming:
        raise ValueError('25GiB free storage reserve required after admitted write')


def image_metadata(raw, declared_mime=None):
    from PIL import Image, ImageOps, UnidentifiedImageError
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_IMAGE_BYTES:
        raise ValueError('Choose a JPEG or PNG up to8MiB')
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as opened:
                mime = {'JPEG': 'image/jpeg', 'PNG': 'image/png'}.get(opened.format)
                if mime is None or (declared_mime is not None and declared_mime != mime):
                    raise ValueError('Only matching JPEG/PNG source MIME is accepted')
                if getattr(opened, 'n_frames', 1) != 1 or opened.width * opened.height > 20_000_000:
                    raise ValueError('Use one frame with at most20 million pixels')
                image = ImageOps.exif_transpose(opened)
                if min(image.size) < 32:
                    raise ValueError('Oriented source must be at least32 by32')
                image.convert('RGB').load()
                width, height = image.size
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError,
            Image.DecompressionBombWarning) as error:
        raise ValueError('Source image cannot be decoded safely') from error
    return dict(sha256=hashlib.sha256(raw).hexdigest(), mime=mime, bytes=len(raw), width=width, height=height)


class SourceRegistry:
    def __init__(self, packet, workspace, reviewed, resolver, *, reserve=True):
        self.packet, self.workspace, self.resolver, self.reserve = packet, Path(workspace), resolver, reserve
        self.directory = self.workspace / 'sources'
        self.cases = copy.deepcopy(reviewed)
        for source in self.cases.values():
            source['origin'] = dict(kind='reviewed', split='test', credit=source.get('credit'),
                scope='Previously examined official-test photograph; whole-photo reference only, not crop truth')
        self.registered = {}

    def library(self):
        name = self.packet.mapping['api']['/api/demo/field-guide/catalog']['file']
        tasks = self.packet.json(name)['tasks']
        flowers = [row for row in tasks if row['task_id'] == 'flowers']
        if len(flowers) != 1:
            raise ValueError('Exactly one Flowers catalogue is required')
        names, references = flowers[0]['class_names'], flowers[0]['references']
        if (type(names) is not list or len(names) != 102 or any(type(n) is not str or not n for n in names)
                or type(references) is not list or len(references) != 204):
            raise ValueError('Expected102 classes and204 training references')
        items, seen, counts = [], set(), [0] * 102
        for ref in references:
            identifier, class_id = ref['id'], ref['class_id']
            if (type(identifier) is not str or not re.fullmatch(r'flower-reference-[0-9]+', identifier)
                    or identifier in seen or type(class_id) is not int or not 0 <= class_id < 102
                    or ref['split'] != 'train' or ref['display_name'] != names[class_id]
                    or ref['image_url'] != '/api/demo/field-guide/images/' + identifier
                    or type(ref['credit']) is not str or not ref['credit']):
                raise ValueError('Training reference identity, label or route conflicts')
            seen.add(identifier); counts[class_id] += 1
            items.append({k: ref[k] for k in ('id', 'class_id', 'display_name', 'image_url', 'split', 'credit')})
        if counts != [2] * 102:
            raise ValueError('Expected exactly two training references for every class')
        return dict(schema='leaflab.workshop-library.v1', class_names=list(names),
                    items=sorted(items, key=lambda row: (row['class_id'], row['id'])))

    def _reference(self, library_id):
        ref = next((row for row in self.library()['items'] if row['id'] == library_id), None)
        if ref is None:
            raise ValueError('Unknown training library ID')
        route = self.packet.mapping['api'][ref['image_url']]
        pin = self.packet.members[route['file']]
        if (route['status'] != 200 or type(pin['bytes']) is not int
                or not 0 < pin['bytes'] <= MAX_IMAGE_BYTES):
            raise ValueError('Unavailable or oversized canonical reference')
        raw = self.packet.read(route['file'])
        info = image_metadata(raw, route['content_type'])
        if info['sha256'] != pin['sha256'] or info['bytes'] != pin['bytes']:
            raise ValueError('Canonical reference hash or byte count changed')
        identifier = library_id.replace('flower-reference-', 'reference-', 1)
        source = dict(id=identifier, title=ref['display_name'],
            image=dict(url='/workshop/source-images/' + identifier, **info),
            reference=dict(class_id=ref['class_id'], display_name=ref['display_name'],
                           tier='training_reference', source='Oxford Flowers 102 training catalogue'),
            origin=dict(kind='training_reference', split='train', credit=ref['credit'],
                        scope='Whole training photograph only; no crop truth or unseen-image claim'))
        return source, raw

    def _receipt(self, identifier):
        if self.directory.is_symlink() or not self.directory.is_dir():
            raise ValueError('Private source directory unavailable')
        receipt = _strict_json(private_read(self.directory / (identifier + '.json'), 16384))
        if (type(receipt) is not dict or set(receipt) != {'schema', 'source', 'source_sha256'}
                or receipt['schema'] != 'leaflab.workshop-source.v1'
                or receipt['source_sha256'] != metadata_digest(receipt['source'])
                or receipt['source']['id'] != identifier):
            raise ValueError('Source receipt identity changed')
        return receipt['source']

    def restore(self):
        if not self.directory.exists():
            return
        if self.directory.is_symlink() or not self.directory.is_dir():
            raise ValueError('Unsafe private source directory')
        for path in sorted(self.directory.iterdir()):
            if path.name.endswith('.image'):
                identifier = path.name[:-6]
                if (not re.fullmatch(r'upload-[a-f0-9]{64}', identifier)
                        or not (self.directory / (identifier + '.json')).is_file()):
                    raise ValueError('Unbound private source bytes')
                continue
            if not re.fullmatch(SOURCE_ID + r'\.json', path.name):
                raise ValueError('Unknown private source receipt')
            identifier = path.name[:-5]
            source = self._receipt(identifier)
            self.registered[identifier] = source
            self.cases[identifier] = copy.deepcopy(source)
            self.read(identifier)
        uploads = [s for s in self.registered.values() if s['origin']['kind'] == 'upload']
        if len(uploads) > MAX_UPLOADS or sum(s['image']['bytes'] for s in uploads) > MAX_UPLOAD_BYTES:
            raise ValueError('Restored upload allowance exceeded')

    def read(self, identifier):
        if identifier not in self.cases:
            raise ValueError('Unknown registered source ID')
        source = self.cases[identifier]
        if identifier not in self.registered:
            status, mime, raw = self.resolver(self.packet, '/presenter/' + source['image']['url'])
            if status != 200 or hashlib.sha256(raw).hexdigest() != source['image']['sha256']:
                raise ValueError('Reviewed source bytes changed')
            return mime, raw
        if self._receipt(identifier) != source:
            raise ValueError('Immutable source metadata changed')
        if source['origin']['kind'] == 'training_reference':
            expected, raw = self._reference('flower-' + identifier)
            if expected != source:
                raise ValueError('Canonical training source metadata changed')
        elif source['origin']['kind'] == 'upload':
            raw = private_read(self.directory / (identifier + '.image'), MAX_IMAGE_BYTES)
            info = image_metadata(raw, source['image']['mime'])
            if (identifier != 'upload-' + info['sha256'] or source['reference'] is not None
                    or source['origin']['split'] is not None
                    or source['image'] != dict(url='/workshop/source-images/' + identifier, **info)):
                raise ValueError('Uploaded source identity changed')
        else:
            raise ValueError('Unknown registered source origin')
        return source['image']['mime'], raw

    def register(self, body, *, reserved_bytes=0):
        if type(body) is not dict:
            raise ValueError('A closed library or upload request is required')
        raw = None
        if set(body) == {'library_id'} and type(body['library_id']) is str:
            source, _ = self._reference(body['library_id'])
        elif set(body) == {'data_base64', 'display_name'}:
            name, encoded = body['display_name'], body['data_base64']
            if (type(name) is not str or not name.strip() or len(name) > 120
                    or any(ord(c) < 32 or c in '/\\' for c in name)
                    or type(encoded) is not str or not 0 < len(encoded) <= 4 * ((MAX_IMAGE_BYTES + 2) // 3)):
                raise ValueError('Bounded upload name and image encoding required')
            raw = base64.b64decode(encoded, validate=True)
            if base64.b64encode(raw).decode() != encoded:
                raise ValueError('Canonical base64 image required')
            info = image_metadata(raw)
            identifier = 'upload-' + info['sha256']
            if identifier in self.registered:
                self.read(identifier)
                return copy.deepcopy(self.registered[identifier])
            uploads = [s for s in self.registered.values() if s['origin']['kind'] == 'upload']
            if len(uploads) >= MAX_UPLOADS or sum(s['image']['bytes'] for s in uploads) + len(raw) > MAX_UPLOAD_BYTES:
                raise ValueError('At most16 unique uploads and128MiB are admitted')
            source = dict(id=identifier, title=name.strip(), image=dict(url='/workshop/source-images/' + identifier, **info),
                reference=None, origin=dict(kind='upload', split=None, credit='Local user upload',
                    scope='Unknown whole-photo truth; private exploratory input, not a benchmark'))
        else:
            raise ValueError('Choose either a library ID or an encoded local upload; never a path')
        identifier = source['id']
        if identifier in self.registered:
            self.read(identifier)
            if self.registered[identifier] != source:
                raise ValueError('Source ID is already bound to different metadata')
            return copy.deepcopy(source)
        receipt = dict(schema='leaflab.workshop-source.v1', source=source, source_sha256=metadata_digest(source))
        receipt_bytes = json.dumps(receipt, ensure_ascii=False, allow_nan=False).encode()
        admit_workspace(self.workspace, (len(raw) if raw is not None else 0) + len(receipt_bytes) + reserved_bytes, self.reserve)
        if not self.directory.exists():
            self.directory.mkdir(mode=0o700)
        if self.directory.is_symlink() or not self.directory.is_dir():
            raise ValueError('Unsafe private source directory')
        if raw is not None:
            private_write(self.directory / (identifier + '.image'), raw)
        private_write(self.directory / (identifier + '.json'), receipt_bytes)
        self.registered[identifier] = copy.deepcopy(source)
        self.cases[identifier] = copy.deepcopy(source)
        return copy.deepcopy(source)
