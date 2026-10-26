"""Consistent SQLite snapshots plus exact referenced content, verified before restore."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import stat
import struct
import tempfile
import uuid
import zipfile

from .errors import StorageError, require
from .files import directory, identity, regular, safe_path, sync_directory, publish_file
from .images import MAX_IMAGE, MAX_PREVIEW
from .store import DB_MARGIN
from .validation import strict_json, sha, validate_database

MAX_DB = 256*1024**2
MAX_TOTAL = 2*1024**3
MAX_MEMBERS = 10000


def member_limit(name):
    if name == 'manifest.json':
        return 1024**2
    if name == 'database.sqlite3':
        return MAX_DB
    if re.fullmatch(r'blobs/[0-9a-f]{64}\.bin', name):
        return MAX_IMAGE
    if re.fullmatch(r'previews/[0-9a-f]{64}\.jpg', name):
        return MAX_PREVIEW
    raise StorageError('Backup contains an unexpected member.', 'invalid_backup')


def zip_info(name):
    info = zipfile.ZipInfo(name, date_time=(1980,1,1,0,0,0))
    info.create_system = 3
    info.external_attr = (stat.S_IFREG | 0o600) << 16
    info.compress_type = zipfile.ZIP_STORED
    return info


def stream_digest(stream, limit, output=None):
    digest, size = hashlib.sha256(), 0
    while True:
        block = stream.read(min(65536, limit-size+1))
        if not block:
            break
        size += len(block)
        require(size <= limit, 'Expanded backup content exceeds its bound.', 'invalid_backup')
        digest.update(block)
        if output is not None:
            output.write(block)
    return dict(sha256=digest.hexdigest(), size=size)


def file_into_zip(archive, name, path):
    before = regular(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as stream, archive.open(zip_info(name),'w') as output:
        require(identity(before) == identity(os.fstat(stream.fileno())), 'Backup source changed.', 'integrity')
        entry = stream_digest(stream, member_limit(name), output)
        require(identity(before) == identity(os.fstat(stream.fileno())) == identity(regular(path)),
                'Backup source changed.', 'integrity')
        return entry


@contextmanager
def database(path):
    connection = sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1', uri=True)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute('PRAGMA trusted_schema=OFF')
        connection.execute('PRAGMA query_only=ON')
        yield connection
    finally:
        connection.close()


def backup(store):
    # This write reservation blocks B's reservation/commit decisions while C's
    # lock prevents concurrent import/purge of referenced files. WAL readers can
    # still create the SQLite online backup from the committed database.
    connection = store.connect()
    try:
        with store._lock():
            connection.execute('BEGIN IMMEDIATE')
            required = validate_database(connection)
            require(len(required)+2 <= MAX_MEMBERS, 'Too many backup members.', 'size_limit')
            db_estimate = connection.execute('PRAGMA page_count').fetchone()[0] * connection.execute('PRAGMA page_size').fetchone()[0]
            require(db_estimate <= MAX_DB, 'Database exceeds the backup limit.', 'size_limit')
            estimate = sum(regular(store.root/name).st_size for name in required)
            # Include both copies of the database, bounded manifest and ZIP headers.
            overhead = 1024**2 + 256*(len(required)+2) + DB_MARGIN
            store._capacity(connection, 2*db_estimate + estimate + overhead)
            with tempfile.TemporaryDirectory(prefix='backup-', dir=store.root/'tmp') as tmp:
                temporary = Path(tmp)
                snapshot = temporary/'database.sqlite3'
                fd = os.open(snapshot, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                os.close(fd)
                reader, destination = store.connect(), sqlite3.connect(snapshot)
                try:
                    reader.backup(destination)
                finally:
                    destination.close(); reader.close()
                with database(snapshot) as checked:
                    snapshot_required = validate_database(checked)
                require(snapshot_required == required, 'Snapshot references changed.', 'integrity')
                pending = temporary/'archive.zip'
                entries = {}
                with zipfile.ZipFile(pending,'x') as archive:
                    entries['database.sqlite3'] = file_into_zip(archive,'database.sqlite3',snapshot)
                    for name, expected in sorted(required.items()):
                        entries[name] = file_into_zip(archive,name,store.root/name)
                        require(entries[name]['sha256'] == expected, 'Referenced content is corrupt.', 'integrity')
                    manifest = json.dumps(dict(schema_version=1, members=entries), sort_keys=True,
                                          separators=(',',':'), allow_nan=False).encode()
                    require(len(manifest) <= 1024**2, 'Too many backup members.', 'size_limit')
                    archive.writestr(zip_info('manifest.json'), manifest)
                os.chmod(pending,0o600)
                with pending.open('rb') as stream:
                    os.fsync(stream.fileno())
                final = store.root/'exports'/('backup-'+uuid.uuid4().hex+'.zip')
                publish_file(pending,final)
            return final
    except (zipfile.BadZipFile, RuntimeError) as exc:
        if isinstance(exc, StorageError):
            raise
        raise StorageError('Backup could not be completed.', 'invalid_backup') from exc
    finally:
        connection.rollback(); connection.close()


def copy_member(archive, info, target):
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd,'wb') as output, archive.open(info,'r') as source:
        result = stream_digest(source,member_limit(info.filename),output)
        output.flush(); os.fsync(output.fileno())
    return result


@contextmanager
def bounded_zip(stream, size):
    """Bound the central directory before ZipFile allocates its entry objects."""
    tail_size = min(size,65557)
    stream.seek(size-tail_size)
    tail = stream.read(tail_size)
    offset = tail.rfind(b'PK\x05\x06')
    require(offset >= 0 and len(tail)-offset >= 22, 'Missing ZIP directory.', 'invalid_backup')
    _, disk, directory_disk, disk_count, count, directory_size, directory_offset, comment = struct.unpack_from('<4s4H2LH',tail,offset)
    require(disk == directory_disk == 0 and disk_count == count and 2 <= count <= MAX_MEMBERS
            and directory_size <= 4*1024**2 and directory_offset + directory_size == size-tail_size+offset
            and offset+22+comment == len(tail), 'Unsupported or excessive ZIP directory.', 'invalid_backup')
    stream.seek(0)
    with zipfile.ZipFile(stream,'r') as archive:
        require(len(archive.infolist()) == count, 'ZIP directory count differs.', 'invalid_backup')
        yield archive


@contextmanager
def inspected_archive(store, path):
    path = safe_path(Path(path))
    before = regular(path)
    require(before.st_size <= MAX_TOTAL + 4*1024**2, 'Backup archive is too large.', 'size_limit')
    fd = os.open(path,os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        with os.fdopen(fd,'rb') as stream, bounded_zip(stream,before.st_size) as archive:
            require(identity(before) == identity(os.fstat(stream.fileno())), 'Backup changed.', 'integrity')
            infos = archive.infolist()
            names = [info.filename for info in infos]
            require(2 <= len(infos) <= MAX_MEMBERS and len(set(names)) == len(names)
                    and len({name.casefold() for name in names}) == len(names),
                    'Duplicate or excessive backup members.', 'invalid_backup')
            total = 0
            for info in infos:
                limit = member_limit(info.filename)
                mode = info.external_attr >> 16
                require(stat.S_ISREG(mode) and stat.S_IMODE(mode) == 0o600
                        and not info.flag_bits & 1 and info.file_size <= limit and info.file_size >= 0
                        and info.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED),
                        'Unsafe backup member type, mode or size.', 'invalid_backup')
                total += info.file_size
            require(total <= min(MAX_TOTAL,store.quota_bytes), 'Expanded backup exceeds quota.', 'quota_exceeded')
            require('manifest.json' in names and 'database.sqlite3' in names, 'Incomplete backup.', 'invalid_backup')
            manifest = strict_json(archive.read('manifest.json').decode('utf-8'))
            require(type(manifest) is dict and set(manifest) == {'schema_version','members'}
                    and type(manifest['schema_version']) is int and manifest['schema_version'] == 1
                    and type(manifest['members']) is dict
                    and set(manifest['members']) == set(names)-{'manifest.json'},
                    'Backup manifest membership differs.', 'invalid_backup')
            for name, entry in manifest['members'].items():
                require(type(entry) is dict and set(entry) == {'sha256','size'}
                        and type(entry['size']) is int and entry['size'] >= 0, 'Invalid manifest entry.', 'invalid_backup')
                sha(entry['sha256'])
                with archive.open(name) as source:
                    require(stream_digest(source, member_limit(name)) == entry,
                            'Backup digest or size differs.', 'integrity')
            # Only the bounded database is materialized to inspect its fixed schema.
            with store._mutation(archive.getinfo('database.sqlite3').file_size + DB_MARGIN):
                with tempfile.TemporaryDirectory(prefix='verify-',dir=store.root/'tmp') as tmp:
                    snapshot = Path(tmp)/'database.sqlite3'
                    copy_member(archive, archive.getinfo('database.sqlite3'), snapshot)
                    with database(snapshot) as checked:
                        required = validate_database(checked)
                    require(set(required) == set(names)-{'database.sqlite3','manifest.json'},
                            'Backup contains missing or unreferenced blobs.', 'invalid_backup')
                    require(all(manifest['members'][name]['sha256'] == digest for name,digest in required.items()),
                            'Blob names are not bound to their content.', 'integrity')
            stream.seek(0)
            archive_digest = stream_digest(stream, MAX_TOTAL+4*1024**2)['sha256']
            require(identity(before) == identity(os.fstat(stream.fileno())) == identity(regular(path)),
                    'Backup changed during verification.', 'integrity')
            yield archive, manifest, dict(verified=True, sha256=archive_digest, members=len(infos), expanded_bytes=total)
            require(identity(before) == identity(os.fstat(stream.fileno())) == identity(regular(path)),
                    'Backup changed during use.', 'integrity')
    except (zipfile.BadZipFile, NotImplementedError, RuntimeError) as exc:
        if isinstance(exc, StorageError):
            raise
        raise StorageError('Backup is invalid or unsupported.', 'invalid_backup') from exc


def verify_backup(store,path):
    with inspected_archive(store,path) as (_,__,result):
        return result


def restore_backup(store,path,destination,min_free_bytes):
    owned = []
    try:
        return _restore_backup(store,path,destination,min_free_bytes,owned)
    except BaseException as primary:
        if owned:
            path, before = owned[0]
            try:
                current = path.lstat()
                if (current.st_dev,current.st_ino) == (before.st_dev,before.st_ino) and not path.is_symlink():
                    shutil.rmtree(path)
            except OSError:
                primary.add_note('Owned restore cleanup was incomplete; no existing workspace was changed.')
        raise


def _restore_backup(store,path,destination,min_free_bytes,owned):
    destination = safe_path(Path(destination))
    require(type(min_free_bytes) is int and min_free_bytes >= 0, 'Invalid disk headroom.')
    require(not destination.exists(), 'Restore requires a fresh destination.', 'destination_exists')
    require(destination.parent.is_dir(), 'Restore parent does not exist.', 'unsafe_path')
    with inspected_archive(store,path) as (archive,manifest,result):
        require(shutil.disk_usage(destination.parent).free - result['expanded_bytes'] - DB_MARGIN >= min_free_bytes,
                'Insufficient disk headroom to restore.', 'low_disk')
        destination.mkdir(mode=0o700,exist_ok=False)
        owned.append((destination,destination.lstat()))
        try:
            for name in ('blobs','previews','exports','tmp'):
                directory(destination/name,create=True)
            for name, entry in manifest['members'].items():
                target = destination/('leaflab.sqlite3' if name == 'database.sqlite3' else name)
                require(copy_member(archive,archive.getinfo(name),target) == entry,
                        'Restored content differs.', 'integrity')
            connection = sqlite3.connect(destination/'leaflab.sqlite3')
            connection.row_factory = sqlite3.Row
            try:
                connection.execute('PRAGMA trusted_schema=OFF')
                if connection.execute("SELECT 1 FROM sqlite_master WHERE name='jobs'").fetchone():
                    connection.execute("UPDATE jobs SET status='interrupted',phase='finished',reserved_bytes=0,error='Restored backup; explicit resume required.' WHERE status IN ('queued','running')")
                    connection.execute('UPDATE jobs SET reserved_bytes=0')
                    connection.execute("UPDATE job_items SET status='interrupted' WHERE status IN ('pending','running')")
                    connection.execute("UPDATE job_attempts SET status='interrupted',error='Restored backup; explicit resume required.' WHERE status='running'")
                if connection.execute("SELECT 1 FROM sqlite_master WHERE name='evidence_runs'").fetchone():
                    from leaflab.evidence.persistence import interrupt_evidence
                    interrupt_evidence(connection)
                if connection.execute("SELECT 1 FROM sqlite_master WHERE name='robust_runs'").fetchone():
                    from leaflab.evidence.robustness_store import interrupt_robustness
                    interrupt_robustness(connection)
                if connection.execute("SELECT 1 FROM sqlite_master WHERE name='assistant_jobs'").fetchone():
                    from leaflab.assistant.records import interrupt_assistant
                    interrupt_assistant(connection)
                if connection.execute("SELECT 1 FROM sqlite_master WHERE name='curation_jobs'").fetchone():
                    from leaflab.curation.records import interrupt_curation
                    interrupt_curation(connection)
                if connection.execute("SELECT 1 FROM sqlite_master WHERE name='bench_runs'").fetchone():
                    from leaflab.testbench.records import interrupt_testbench
                    interrupt_testbench(connection)
                if connection.execute("SELECT 1 FROM sqlite_master WHERE name='description_jobs'").fetchone():
                    from leaflab.descriptions.records import interrupt_descriptions
                    interrupt_descriptions(connection)
                if connection.execute("SELECT 1 FROM sqlite_master WHERE name='selective_runs'").fetchone():
                    from leaflab.selective.records import interrupt_selective
                    interrupt_selective(connection)
                connection.commit()
            finally:
                connection.close()
            with (destination/'leaflab.sqlite3').open('rb') as stream:
                os.fsync(stream.fileno())
            for name in ('blobs','previews','exports','tmp'):
                sync_directory(destination/name)
            sync_directory(destination); sync_directory(destination.parent)
        except BaseException:
            # This fresh private directory belongs solely to this restore call.
            raise
    return dict(restored=True, destination_name=destination.name, verification=result,
                jobs='Interrupted; explicit resume required. Originals and committed results preserved.')
