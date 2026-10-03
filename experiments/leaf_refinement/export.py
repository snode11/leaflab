"""Explicit selected-member preservation, without encoder/cache/optimizer copies."""
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import tarfile
import tempfile

from .campaign import _directory, read_file
from .evaluate import require, sha


def _members(members, required_members):
    require(type(members) is dict and members, 'explicit member inventory required')
    require(type(required_members) in (tuple, list) and required_members,
            'explicit required inventory required')
    require(len(set(required_members)) == len(required_members) and set(required_members) <= set(members),
            'missing required preservation members')
    folded = set()
    for name, digest in members.items():
        require(type(name) is str and name and '\\' not in name and
                not Path(name).is_absolute() and all(p not in ('', '.', '..') for p in name.split('/'))
                and all(32 <= ord(c) < 127 for c in name), 'unsafe member')
        require(name.casefold() not in folded and sha(digest), 'duplicate member or invalid digest')
        folded.add(name.casefold())
        parts = name.casefold().split('/')
        require(not any(part in ('cache', 'caches', '__pycache__', 'weights', 'optimizer') for part in parts[:-1]),
                'excluded bulk state')
        require(Path(name).suffix in ('.json', '.jsonl', '.pt', '.md', '.txt', '.py')
                or Path(name).name in ('LICENSE', 'NOTICE'), 'unsupported preservation member')
        if Path(name).suffix == '.pt':
            require(Path(name).name in ('head.pt', 'selected.pt'), 'only selected heads are permitted')


def export_selected(source_root, output_path, *, members, required_members):
    """Export only an explicitly authenticated, complete caller-selected inventory.

    Required scientific members come from the sealed campaign adapter, not a
    directory glob. This helper does not certify the contents as scientific results.
    """
    _members(members, required_members)
    source = _directory(source_root)
    output = Path(output_path).absolute()
    _directory(output.parent)
    require(output != source and source not in output.parents, 'export must be outside source root')
    payload = {}
    for name, digest in sorted(members.items()):
        data = read_file(source / name)
        require(len(data) <= (2 * 2**20 if Path(name).suffix == '.pt' else 16 * 2**20), 'oversized selected member')
        require(hashlib.sha256(data).hexdigest() == digest, 'member identity changed')
        payload[name] = data
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode='wb', filename='', mtime=0, compresslevel=9) as compressed:
        with tarfile.open(fileobj=compressed, mode='w', format=tarfile.USTAR_FORMAT) as archive:
            for name, data in payload.items():
                entry = tarfile.TarInfo(name)
                entry.size = len(data); entry.mode = 0o644; entry.mtime = 0
                archive.addfile(entry, io.BytesIO(data))
    data = buffer.getvalue()
    result = dict(schema_version=1, archive_sha256=hashlib.sha256(data).hexdigest(),
                  archive_bytes=len(data), files=dict(sorted(members.items())))
    if output.exists() or output.is_symlink():
        require(read_file(output) == data, 'conflicting existing export')
        return result
    fd, temporary = tempfile.mkstemp(prefix='.selected-', dir=output.parent)
    try:
        with os.fdopen(fd, 'wb') as handle:
            handle.write(data); handle.flush(); os.fsync(handle.fileno())
        try:
            os.link(temporary, output)
        except FileExistsError:
            require(read_file(output) == data, 'conflicting existing export')
        parent_fd = os.open(output.parent, os.O_RDONLY | os.O_DIRECTORY)
        try: os.fsync(parent_fd)
        finally: os.close(parent_fd)
    finally:
        os.unlink(temporary)
    return verify_export(output, result)


def verify_export(path, receipt):
    """Check member bytes and names in memory; never extract an archive."""
    try:
        data = read_file(path)
        require(type(receipt) is dict and receipt.get('schema_version') == 1, 'export receipt schema')
        require(len(data) == receipt['archive_bytes'] and hashlib.sha256(data).hexdigest() == receipt['archive_sha256'],
                'archive identity changed')
        members = receipt['files']; _members(members, tuple(members))
        with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
            entries = archive.getmembers()
            require([e.name for e in entries] == sorted(members), 'archive members differ')
            for entry in entries:
                require(entry.isfile() and not entry.linkname and entry.mode == 0o644,
                        'unsafe archive entry')
                require(hashlib.sha256(archive.extractfile(entry).read()).hexdigest() == members[entry.name],
                        'archive member digest differs')
        return receipt
    except (KeyError, TypeError, OSError, tarfile.TarError) as exc:
        raise ValueError('invalid selected export') from exc


def export_campaign(root, output_path):
    """Derive the required inventory from all completed jobs, never a broad glob."""
    root = _directory(root)
    complete = json.loads(read_file(root/'complete.json'))
    require(complete.get('complete') is True and complete.get('outcome') in ('no_go','P','M'), 'complete finite campaign required')
    members = dict(complete['artifacts'])
    require({'provenance.json','analysis.json'} <= set(members), 'scientific provenance/evaluation missing')
    provenance = json.loads(read_file(root/'provenance.json'))
    require(provenance.get('producers') and provenance.get('authority') and provenance.get('incumbent')
            and provenance.get('cpu_feasibility'), 'complete source/model/recipe provenance required')
    for name,digest in provenance['producers'].items():
        require(members.get('producer/'+name)==digest, 'producer inventory incomplete')
    expected = {f'source-{a}-{f}' for a in ('P','A','M') for f in range(3)} | {'decision'}
    if complete['outcome']!='no_go':
        arms=('P',) if complete['outcome']=='P' else ('P','M')
        expected |= {f'{phase}-{a}-{s}' for phase in ('final','target') for a in arms for s in (20260926,20260927,20260928)}
        members['final_seal.json']=hashlib.sha256(read_file(root/'final_seal.json')).hexdigest()
    require(set(complete['receipts'])==expected, 'finite job receipts incomplete')
    for job,digest in complete['receipts'].items():
        name=f'jobs/{job}/receipt.json';raw=read_file(root/name)
        require(hashlib.sha256(raw).hexdigest()==digest, 'changed completed receipt')
        members[name]=digest
        outputs=json.loads(raw)['result'].get('outputs',{})
        require(outputs, 'required scientific outputs missing')
        for relative,value in outputs.items():
            members[f'jobs/{job}/{relative}']=value
    for name in ('campaign.json','complete.json'):
        members[name]=hashlib.sha256(read_file(root/name)).hexdigest()
    return export_selected(root,output_path,members=members,required_members=tuple(members))
