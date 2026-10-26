"""Score-blind metadata freeze from caller-reviewed admission; never reads pixels.

Receipts are supplied by the reviewed caller, not issued/approved by this helper.
Host paths do not enter portable identities. Six development profiles execute;
all twelve categories remain represented in the full role manifest.
"""
from contextlib import contextmanager
from dataclasses import dataclass, replace
import hashlib
import fcntl
import json
import os
from pathlib import Path
import stat
import time
import uuid

from leaflab.reliability import native_contracts as n
from leaflab.reliability.contracts import DEVELOPMENT, HELD, ReliabilityError, identifier
from .native_assets import AssetReceipt

CSV_REVISION = '2a692ab575001cbde74d402d897a7286086c6199'
CSV_SHA256 = 'a48557e6033318cb90556f706196bc9d247a776a23ea51aecee5a80dd0332995'
DOCUMENT_FIELDS = frozenset(('schema_version','source_id','source_revision','source_csv_sha256',
    'licence_record_id','admission_record_id','acquisition_record_id','grouping_version',
    'allocation_version','allocation_seed','links','quarantine_ids','limitations','rows'))
ROW_FIELDS = frozenset(('sample_id','source_relative_path','content_sha256','official_split',
    'category','label','original_group_ids','alias_ids','asset_receipt_id'))

SOURCE_CAPS=frozenset(('max_archive_bytes','max_csv_bytes','max_members','max_member_bytes',
    'max_total_image_bytes','max_rows','max_output_bytes'))


def _member_path(name):
    from pathlib import PurePosixPath
    if type(name) is not str or '\\' in name or '\x00' in name:
        raise ReliabilityError('unsafe archive member')
    if name.startswith('./'): name=name[2:]
    name=name.rstrip('/')
    path=PurePosixPath(name)
    if (not name or path.is_absolute() or '..' in path.parts
            or str(path)!=name):
        raise ReliabilityError('unsafe archive member')
    return name


def audit_source_archive(archive_path, *, archive_sha256, archive_size_bytes,
                         csv_path, csv_size_bytes, document, caps):
    """Raw-byte inventory only; Main invokes on acquired files after review.

    The supplied rights/group/quarantine record IDs are NOT issued here. All
    twelve image sets are integrity-hashed; no raster decoder or extraction runs.
    Masks are inventoried by name/size only, never read into image receipts.
    """
    import csv
    import io
    import tarfile
    from .native_assets import verified_file,positive
    _closed(caps,SOURCE_CAPS)
    for value in caps.values(): positive(value)
    _closed(document,DOCUMENT_FIELDS-{'rows'})
    if (document['source_revision']!=CSV_REVISION or document['source_csv_sha256']!=CSV_SHA256
            or type(document['schema_version']) is not int or document['schema_version']!=1
            or type(document['allocation_seed']) is not int or document['allocation_seed']!=17):
        raise ReliabilityError('pinned source/allocation required')
    for key in ('source_id','licence_record_id','admission_record_id','acquisition_record_id',
                'grouping_version','allocation_version'): identifier(document[key])
    for key in ('links','quarantine_ids','limitations'):
        if type(document[key]) is not list: raise ReliabilityError('reviewed disposition required')
    with verified_file(csv_path,CSV_SHA256,csv_size_bytes,caps['max_csv_bytes']) as stream:
        try: text=stream.read().decode('utf-8')
        except UnicodeError: raise ReliabilityError('invalid pinned CSV') from None
    reader=csv.DictReader(io.StringIO(text))
    if reader.fieldnames!=['object','split','label','image','mask']:
        raise ReliabilityError('exact official CSV schema required')
    joined={}
    for row in reader:
        if len(joined)>=caps['max_rows'] or set(row)!=set(reader.fieldnames) or None in row.values():
            raise ReliabilityError('CSV row bound/schema refused')
        path=_member_path(row['image'])
        category=row['object'];split=row['split'];label=row['label']
        if (category not in DEVELOPMENT|HELD or split not in ('train','test')
                or label not in ('normal','anomaly') or split=='train' and label!='normal'
                or not path.startswith(category+'/Data/Images/') or path in joined):
            raise ReliabilityError('CSV source membership refused')
        joined[path]=(category,split,0 if label=='normal' else 1)
    if {v[0] for v in joined.values()}!=DEVELOPMENT|HELD:
        raise ReliabilityError('full twelve-category source required')
    seen=set();inventory=[];rows=[];receipts={};total=0
    try:
        with verified_file(archive_path,archive_sha256,archive_size_bytes,caps['max_archive_bytes']) as stream:
            with tarfile.open(fileobj=stream,mode='r|') as archive:
                for member in archive:
                    path=_member_path(member.name)
                    if path in seen or len(seen)>=caps['max_members']:
                        raise ReliabilityError('duplicate/oversized archive inventory')
                    seen.add(path)
                    if not member.isdir() and not member.isfile():
                        raise ReliabilityError('nonregular archive member refused')
                    if member.size<0 or member.size>caps['max_member_bytes']:
                        raise ReliabilityError('archive member bound refused')
                    entry=dict(path=path,kind='directory' if member.isdir() else 'regular',
                               size_bytes=member.size,sha256=None)
                    inventory.append(entry)
                    if path not in joined:
                        if '/Data/Images/' in path and member.isfile():
                            raise ReliabilityError('image outside pinned CSV refused')
                        continue
                    if not member.isfile() or member.size==0:
                        raise ReliabilityError('CSV image member unavailable')
                    total+=member.size
                    if total>caps['max_total_image_bytes']:
                        raise ReliabilityError('image byte bound refused')
                    digest=hashlib.sha256();observed=0
                    with archive.extractfile(member) as image:
                        while chunk:=image.read(65536):
                            observed+=len(chunk);digest.update(chunk)
                    if observed!=member.size: raise ReliabilityError('truncated image member')
                    entry['sha256']=digest.hexdigest()
                    sample='visa-'+hashlib.sha256(path.encode()).hexdigest()
                    receipt=AssetReceipt(1,'image','asset-'+sample,
                        'https://amazon-visual-anomaly.s3.us-west-2.amazonaws.com/VisA_20220922.tar',
                        'visa20220922',CSV_REVISION,entry['sha256'],observed,
                        document['acquisition_record_id'],document['licence_record_id'],'raster-v1')
                    category,split,label=joined[path]
                    rows.append(dict(sample_id=sample,source_relative_path=path,
                        content_sha256=receipt.sha256,official_split=split,category=category,label=label,
                        original_group_ids=[],alias_ids=[],asset_receipt_id=receipt.record_id))
                    receipts[sample]=receipt
    except (tarfile.TarError,OSError):
        raise ReliabilityError('source archive unavailable') from None
    if {r['source_relative_path'] for r in rows}!=set(joined):
        raise ReliabilityError('CSV image membership incomplete')
    result=dict(document={**document,'rows':sorted(rows,key=lambda r:r['sample_id'])},
        image_receipts=receipts,inventory=inventory,archive_sha256=archive_sha256,
        archive_size_bytes=archive_size_bytes,source_csv_sha256=CSV_SHA256,
        held_pixels_decoded=False,rights_approval_issued=False,
        independence_status='known-components-only-physical-independence-unverified')
    wire={**result,'image_receipts':{i:r.to_dict() for i,r in receipts.items()}}
    if len(encode(wire))>caps['max_output_bytes']:
        raise ReliabilityError('source inventory output bound refused')
    return result


def encode(document):
    # canonical_digest validates finite/serializable values before publication.
    n.canonical_digest(document)
    return (json.dumps(document, sort_keys=True, separators=(',', ':'),
                       ensure_ascii=False, allow_nan=False)+'\n').encode('utf-8')


@contextmanager
def private_directory(root, *, create=False):
    """Descriptor-relative writes; never follow a symlink or chmod foreign state."""
    if not isinstance(root, Path) or not root.is_absolute() or '..' in root.parts:
        raise ReliabilityError('absolute private output required')
    fd = None
    try:
        for part in reversed(root.parents):
            if stat.S_ISLNK(part.lstat().st_mode):
                raise ReliabilityError('output ancestor symlink refused')
        if create and not root.exists() and not root.is_symlink():
            root.mkdir(mode=0o700)
        before = root.lstat()
        if not stat.S_ISDIR(before.st_mode) or before.st_mode & 0o077:
            raise ReliabilityError('private nonsymlink output required')
        fd = os.open(root, os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
        opened = os.fstat(fd)
        if (before.st_dev,before.st_ino)!=(opened.st_dev,opened.st_ino):
            raise ReliabilityError('output identity changed')
        yield fd
        after = root.lstat()
        if (after.st_dev,after.st_ino)!=(opened.st_dev,opened.st_ino):
            raise ReliabilityError('output identity changed')
    except OSError:
        raise ReliabilityError('output unavailable') from None
    finally:
        if fd is not None: os.close(fd)


def read_document(root, name):
    if type(name) is not str or '/' in name or name in ('','.', '..'):
        raise ReliabilityError('simple evidence name required')
    with private_directory(root) as directory:
        try:
            fd = os.open(name, os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC, dir_fd=directory)
            with os.fdopen(fd, 'rb') as stream:
                opened=os.fstat(stream.fileno())
                if (not stat.S_ISREG(opened.st_mode) or opened.st_nlink!=1 or opened.st_mode & 0o077):
                    raise ReliabilityError('private unlinked regular evidence required')
                data = stream.read()
            return n.parse_document(data.decode('utf-8'))
        except (OSError, UnicodeError):
            raise ReliabilityError('evidence unavailable') from None


class PublicationBusy(RuntimeError):
    """No exact snapshot available within the monitor's finite wait budget."""


@contextmanager
def publication_directory(root, *, create=False, exclusive=False, deadline=None):
    """Serialize owned link/unlink publication with descriptor-based accounting."""
    if deadline is None: deadline=time.monotonic()+.5
    with private_directory(root, create=create) as directory:
        operation=fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH
        while True:
            try:
                fcntl.flock(directory,operation|fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic()>=deadline:
                    raise PublicationBusy('publication accounting busy') from None
                time.sleep(.01)
        try:
            yield directory
        finally:
            fcntl.flock(directory, fcntl.LOCK_UN)


def retained_directory_bytes(root, *, directory=None, deadline=None):
    """Exact stable regular-file bytes; optionally reuse the caller's root lock.

    Reusing an already locked descriptor prevents self-deadlock. Every orphan
    counts; symlinks, unexplained hardlinks and vanished entries refuse.
    """
    if deadline is None: deadline=time.monotonic()+.5
    if directory is None:
        with publication_directory(root,deadline=deadline) as opened:
            return retained_directory_bytes(root,directory=opened,deadline=deadline)
    total=0
    for name in os.listdir(directory):
        entry=os.stat(name,dir_fd=directory,follow_symlinks=False)
        if stat.S_ISDIR(entry.st_mode):
            total+=retained_directory_bytes(root/name,deadline=deadline)
            after=os.stat(name,dir_fd=directory,follow_symlinks=False)
            if (entry.st_dev,entry.st_ino)!=(after.st_dev,after.st_ino):
                raise ReliabilityError('retained directory identity changed')
        elif stat.S_ISREG(entry.st_mode) and entry.st_nlink==1:
            total+=entry.st_size
        else:
            raise ReliabilityError('retained output integrity refused')
    return total


def immutable_json(root, name, document):
    """Atomic no-replace link, file+directory fsync; matching resume is read-only."""
    if type(name) is not str or '/' in name or name in ('','.', '..'):
        raise ReliabilityError('simple evidence name required')
    payload = encode(document)
    with publication_directory(root, create=True, exclusive=True) as directory:
        try:
            fd = os.open(name, os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC, dir_fd=directory)
        except FileNotFoundError:
            fd = None
        if fd is not None:
            with os.fdopen(fd, 'rb') as stream:
                s = os.fstat(stream.fileno())
                if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or s.st_mode & 0o077:
                    raise ReliabilityError('private regular evidence required')
                if stream.read() != payload:
                    raise ReliabilityError('immutable evidence conflict')
            return hashlib.sha256(payload).hexdigest()
        temp = '.pending-'+uuid.uuid4().hex
        try:
            fd = os.open(temp, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,
                         0o600, dir_fd=directory)
            with os.fdopen(fd, 'wb') as stream:
                stream.write(payload); stream.flush(); os.fsync(stream.fileno())
            os.link(temp, name, src_dir_fd=directory, dst_dir_fd=directory, follow_symlinks=False)
            os.unlink(temp, dir_fd=directory)
            os.fsync(directory)
        except OSError:
            raise ReliabilityError('immutable publication incomplete') from None
        finally:
            try: os.unlink(temp, dir_fd=directory)
            except FileNotFoundError: pass
    return hashlib.sha256(payload).hexdigest()


@dataclass(frozen=True)
class FrozenAdmission:
    manifest: n.RoleManifest
    specs: tuple
    ledger: dict

    @property
    def expected_ids(self):
        return tuple(r.sample_id for r in self.manifest.rows if r.role in ('fit','tune'))

    def to_dict(self):
        return dict(manifest=n.to_document(self.manifest), specs=[n.to_document(s) for s in self.specs],
                    ledger=json.loads(encode(self.ledger)), expected_ids=list(self.expected_ids))


def _publish_member(root,name,source,receipt):
    """Copy one audited raw member, no replace; verify before its final name exists."""
    from .native_assets import verified_file
    with publication_directory(root,exclusive=True) as directory:
        try: existing=os.stat(name,dir_fd=directory,follow_symlinks=False)
        except FileNotFoundError: existing=None
        if existing is not None:
            if (not stat.S_ISREG(existing.st_mode) or existing.st_nlink!=1
                    or existing.st_mode & 0o077):
                raise ReliabilityError('private raw member required')
            with verified_file(root/name,receipt.sha256,receipt.size_bytes,receipt.size_bytes): pass
            return
        temporary='.pending-'+uuid.uuid4().hex
        try:
            fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,
                       0o600,dir_fd=directory)
            digest=hashlib.sha256();observed=0
            with os.fdopen(fd,'wb') as target:
                while chunk:=source.read(65536):
                    observed+=len(chunk)
                    if observed>receipt.size_bytes: raise ReliabilityError('raw member exceeds receipt')
                    digest.update(chunk);target.write(chunk)
                if observed!=receipt.size_bytes or digest.hexdigest()!=receipt.sha256:
                    raise ReliabilityError('raw member receipt mismatch')
                target.flush();os.fsync(target.fileno())
            os.link(temporary,name,src_dir_fd=directory,dst_dir_fd=directory,follow_symlinks=False)
            os.unlink(temporary,dir_fd=directory);os.fsync(directory)
        finally:
            try: os.unlink(temporary,dir_fd=directory)
            except FileNotFoundError: pass


def materialize_admitted_source(archive_path, *, audit, frozen, selected_ids, caps, output):
    """Explicit second pass after reviewed metadata freeze; no masks/Cal/held output.

    First-pass raw integrity is not execution authority. Main supplies the reviewed
    freeze and exact selection. Interrupted private copies remain; no cleanup or
    reconstruction of rights, grouping or resource approval occurs here.
    """
    import tarfile
    from .native_assets import verified_file,positive
    _closed(caps,SOURCE_CAPS)
    for value in caps.values(): positive(value)
    if type(frozen) is not FrozenAdmission:
        raise ReliabilityError('reviewed typed freeze required')
    n.validate_role_manifest(n.to_document(frozen.manifest))
    if (type(selected_ids) is not tuple or not selected_ids
            or len(set(selected_ids))!=len(selected_ids)):
        raise ReliabilityError('exact nonempty member selection required')
    rows={r.sample_id:r for r in frozen.manifest.rows}
    allowed={i for s in frozen.specs for i in s.bank_member_ids}
    allowed.update(rep.sample_id for s in frozen.specs for rep in s.score_representatives)
    allowed.update(frozen.expected_ids)
    for spec in frozen.specs: n.validate_profile_spec(n.to_document(spec),frozen.manifest)
    if not set(selected_ids)<=allowed or any(rows[i].category not in DEVELOPMENT for i in selected_ids):
        raise ReliabilityError('member outside first-census execution scope')
    receipts=audit['image_receipts'];total=0;paths={}
    source_rows={r['sample_id']:r for r in audit['document']['rows']}
    for sample in selected_ids:
        row=rows[sample];receipt=receipts[sample]
        if (type(receipt) is not AssetReceipt or replace(receipt).kind!='image'
                or receipt.to_dict()!=frozen.ledger['image_receipts'][sample]
                or receipt.sha256!=row.content_sha256
                or source_rows[sample]['source_relative_path']!=row.source_relative_path
                or source_rows[sample]['content_sha256']!=row.content_sha256):
            raise ReliabilityError('frozen/source member binding refused')
        if receipt.size_bytes>caps['max_member_bytes']:
            raise ReliabilityError('selected member byte bound refused')
        path=_member_path(row.source_relative_path)
        total+=receipt.size_bytes;paths[path]=sample
    if total>min(caps['max_total_image_bytes'],caps['max_output_bytes']):
        raise ReliabilityError('selected materialization bound refused')
    # Verify the original archive BEFORE creating any output.
    result={};seen=set()
    try:
        with verified_file(archive_path,audit['archive_sha256'],audit['archive_size_bytes'],
                           caps['max_archive_bytes']) as stream:
            with publication_directory(output,create=True,exclusive=True) as output_directory, \
                    tarfile.open(fileobj=stream,mode='r|') as archive:
                retained=retained_directory_bytes(output,directory=output_directory)
                missing=0
                for path,sample in paths.items():
                    destination=output/path;receipt=receipts[sample]
                    try: destination.lstat()
                    except FileNotFoundError: missing+=receipt.size_bytes
                    else:
                        # Credit only an actual receipt-verified already retained file.
                        with verified_file(destination,receipt.sha256,receipt.size_bytes,
                                           caps['max_member_bytes']): pass
                if retained+missing>min(caps['max_total_image_bytes'],caps['max_output_bytes']):
                    raise ReliabilityError('retained plus transient copy bound refused')
                for member in archive:
                    path=_member_path(member.name)
                    if path in seen or len(seen)>=caps['max_members']:
                        raise ReliabilityError('duplicate/oversized archive inventory')
                    seen.add(path)
                    if not member.isdir() and not member.isfile():
                        raise ReliabilityError('nonregular archive member refused')
                    if path not in paths: continue
                    sample=paths[path];receipt=receipts[sample]
                    if not member.isfile() or member.size!=receipt.size_bytes:
                        raise ReliabilityError('selected source member mismatch')
                    destination=output
                    for part in Path(path).parts[:-1]:
                        if destination==output:
                            try: os.mkdir(part,mode=0o700,dir_fd=output_directory)
                            except FileExistsError: pass
                        else:
                            with publication_directory(destination,exclusive=True) as parent:
                                try: os.mkdir(part,mode=0o700,dir_fd=parent)
                                except FileExistsError: pass
                        destination=destination/part
                        with private_directory(destination): pass
                    with archive.extractfile(member) as source:
                        _publish_member(destination,Path(path).name,source,receipt)
                    result[sample]=destination/Path(path).name
    except (tarfile.TarError,OSError):
        raise ReliabilityError('selected source materialization unavailable') from None
    if set(result)!=set(selected_ids): raise ReliabilityError('selected source membership incomplete')
    return result


def _closed(value, fields):
    if type(value) is not dict or set(value) != fields:
        raise ReliabilityError('closed admission metadata required')


def _metadata(document, receipts, checkpoint):
    _closed(document, DOCUMENT_FIELDS)
    if (type(document['schema_version']) is not int or document['schema_version'] != 1
            or document['source_revision'] != CSV_REVISION or document['source_csv_sha256'] != CSV_SHA256
            or type(document['allocation_seed']) is not int or document['allocation_seed'] != 17):
        raise ReliabilityError('pinned source/allocation required')
    for key in ('source_id','licence_record_id','admission_record_id','acquisition_record_id',
                'grouping_version','allocation_version'): identifier(document[key])
    for key in ('rows','links','quarantine_ids','limitations'):
        if type(document[key]) is not list: raise ReliabilityError('admission collection required')
    for value in document['limitations']: identifier(value)
    if type(checkpoint) is not AssetReceipt or replace(checkpoint).kind != 'checkpoint':
        raise ReliabilityError('reviewed checkpoint receipt required')
    if type(receipts) is not dict: raise ReliabilityError('exact image receipts required')
    rows = {}
    for row in document['rows']:
        _closed(row, ROW_FIELDS)
        sample = row['sample_id']
        if sample in rows: raise ReliabilityError('duplicate admission ID')
        # Reuse closed path/category/label/link validation before allocation.
        role = ('bank' if row['official_split']=='train' else
                'fit' if row['category'] in DEVELOPMENT else 'evaluation')
        candidate = {k:v for k,v in row.items() if k!='asset_receipt_id'}
        candidate.update(role=role, component_id=sample)
        for key in ('original_group_ids','alias_ids'):
            if type(candidate[key]) is not list: raise ReliabilityError('immutable links required')
            candidate[key] = tuple(sorted(set(candidate[key])))
        n.RoleRow(**candidate)
        receipt = receipts.get(sample)
        if (type(receipt) is not AssetReceipt or replace(receipt).kind!='image'
                or (receipt.sha256,receipt.record_id,receipt.acquisition_record_id) !=
                (row['content_sha256'],row['asset_receipt_id'],document['acquisition_record_id'])):
            raise ReliabilityError('reviewed image receipt mismatch')
        rows[sample] = candidate
    if set(receipts)!=set(rows) or {r['category'] for r in rows.values()} != DEVELOPMENT|HELD:
        raise ReliabilityError('full twelve-category admission required')
    if len({r['source_relative_path'] for r in rows.values()})!=len(rows):
        raise ReliabilityError('duplicate source path')
    return rows


def _components(rows, links):
    parent = {sample:sample for sample in rows}
    def root(sample):
        while parent[sample] != sample:
            parent[sample] = parent[parent[sample]]
            sample = parent[sample]
        return sample
    def join(a,b):
        if a not in parent or b not in parent: raise ReliabilityError('unresolved known link')
        x,y = root(a),root(b)
        parent[max(x,y)] = min(x,y)
    groups, contents = {}, {}
    for sample,row in sorted(rows.items()):
        for alias in row['alias_ids']: join(sample,alias)
        for group in row['original_group_ids']: join(sample,groups.setdefault(group,sample))
        join(sample,contents.setdefault(row['content_sha256'],sample))
    for link in links:
        _closed(link, {'left','right','kind','record_id'})
        if link['kind'] not in ('alias','source_group','exact_duplicate','near_duplicate'):
            raise ReliabilityError('reviewed link rule required')
        identifier(link['record_id']); join(link['left'],link['right'])
        # Preserve the explicit link in the accepted manifest's closure vocabulary.
        r = rows[link['left']]
        r['alias_ids'] = tuple(sorted(set(r['alias_ids'])|{link['right']}))
    result = {}
    for sample in sorted(rows): result.setdefault(root(sample),[]).append(sample)
    return result


def _allocation_key(document, category, component):
    return (n.canonical_digest(dict(allocation_version=document['allocation_version'], seed=17,
                                   category=category, component_id=component)),component)


def validate_and_freeze_admission(document, *, image_receipts, checkpoint_receipt, output=None):
    """Review authority is external. Freeze metadata only, never grant asset access."""
    rows = _metadata(document, image_receipts, checkpoint_receipt)
    components = _components(rows, document['links'])
    quarantine = set(document['quarantine_ids'])
    if (len(quarantine)!=len(document['quarantine_ids']) or not quarantine<=rows.keys()):
        raise ReliabilityError('unknown/duplicate quarantine ID')
    usable = {}
    for component, members in components.items():
        conflict = len({(rows[i]['category'],rows[i]['official_split']) for i in members})!=1
        if (conflict or quarantine.intersection(members)) and not set(members)<=quarantine:
            raise ReliabilityError('whole conflicting component quarantine required')
        if not set(members)<=quarantine: usable[component]=members
    achieved = []
    for category in sorted(DEVELOPMENT|HELD):
        normal = [c for c,ids in usable.items() if rows[ids[0]]['category']==category
                  and rows[ids[0]]['official_split']=='train']
        normal.sort(key=lambda c:_allocation_key(document,category,c))
        cut = 3*len(normal)//5
        for index,c in enumerate(normal):
            for i in usable[c]: rows[i]['role']='bank' if index<cut else 'score_reference'
        queries = [c for c,ids in usable.items() if rows[ids[0]]['category']==category
                   and rows[ids[0]]['official_split']=='test']
        queries.sort(key=lambda c:(-len(usable[c]),_allocation_key(document,category,c)))
        if category in HELD:
            for c in queries:
                for i in usable[c]: rows[i]['role']='evaluation'
            continue
        totals = [sum(rows[i]['label']==label for c in queries for i in usable[c]) for label in (0,1)]
        targets = [[3*t//5 for t in totals],[t//5 for t in totals]]
        targets.append([t-targets[0][j]-targets[1][j] for j,t in enumerate(totals)])
        counts = [[0,0] for _ in range(3)]
        roles = ('fit','tune','policy_cal')
        for c in queries:
            labels = [sum(rows[i]['label']==j for i in usable[c]) for j in (0,1)]
            costs = [sum((counts[r][j]+(labels[j] if r==candidate else 0)-targets[r][j])**2
                         for r in range(3) for j in range(2)) for candidate in range(3)]
            chosen = min(range(3),key=lambda k:(costs[k],k))
            counts[chosen]=[counts[chosen][j]+labels[j] for j in (0,1)]
            for i in usable[c]: rows[i]['role']=roles[chosen]
        if any(sum(count)==0 for count in counts): raise ReliabilityError('nonempty development roles required')
        achieved.append(dict(category=category, roles=list(roles), targets=targets, achieved=counts,
                             deviations=[[counts[r][j]-targets[r][j] for j in (0,1)] for r in range(3)]))
    retained=[]
    for c,ids in usable.items():
        for i in ids: retained.append({**rows[i],'component_id':min(ids)})
    core = {k:document[k] for k in ('schema_version','source_id','source_revision','source_csv_sha256',
        'licence_record_id','admission_record_id','grouping_version','allocation_version','allocation_seed')}
    core['rows']=sorted(retained,key=lambda r:r['sample_id'])
    core['manifest_id']=n.canonical_digest(core)
    manifest=n.validate_role_manifest(json.loads(encode(core)))
    specs=tuple(n.make_profile_spec(manifest,category=category,
        checkpoint_record_id=checkpoint_receipt.record_id,checkpoint_sha256=checkpoint_receipt.sha256)
        for category in sorted(DEVELOPMENT))
    if any(len(s.score_representatives)<100 for s in specs):
        raise ReliabilityError('100 distinct reference components required')
    ledger=dict(schema_version=1, manifest_id=manifest.manifest_id,
        independence_status='known-components-only-physical-independence-unverified',
        links=sorted(document['links'],key=lambda v:encode(v)),
        quarantine_ids=sorted(quarantine), limitations=sorted(document['limitations']), allocation=achieved,
        checkpoint_receipt=checkpoint_receipt.to_dict(),
        image_receipts={i:image_receipts[i].to_dict() for i in sorted(image_receipts)})
    frozen=FrozenAdmission(manifest,specs,ledger)
    if output is not None:
        wire=frozen.to_dict()
        # One all-input document makes a changed ledger conflict BEFORE any other write.
        immutable_json(output,'freeze.json',wire)
        hashes={name:immutable_json(output,name,doc) for name,doc in (
            ('manifest.json',wire['manifest']),('profiles.json',wire['specs']),('ledger.json',wire['ledger']))}
        immutable_json(output,'completion.json',dict(freeze_id=n.canonical_digest(wire),hashes=hashes))
    return frozen
