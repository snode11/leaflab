"""Bounded local archive intake. The HTTP layer authenticates before calling this."""
from datetime import datetime, timezone
import hashlib
import os
import uuid

from leaflab.storage.errors import require, sanitized
from leaflab.storage.files import sync_directory
from leaflab.storage.store import DB_MARGIN

MAX_INCOMING = 2*1024**3 + 4*1024**2


@sanitized
def import_backup(store, stream, length):
    """Read exactly the framed body, verify data-only content, then publish an ID.

    Slow/intentionally incomplete clients must be bounded by the HTTP socket
    timeout. No path or filename from the browser is accepted. A writer
    transaction reserves capacity during the bounded stream; the verifier has
    its own short database-copy reservation and must run outside that lock.
    """
    require(type(length) is int and 0 < length <= min(MAX_INCOMING,store.quota_bytes),
            'Backup is empty or exceeds the workspace import limit.', 'size_limit')
    backup_id=uuid.uuid4().hex
    temporary=store.root/'tmp'/('incoming-'+backup_id+'.zip')
    final=store.root/'exports'/('imported-'+backup_id+'.zip')
    published=False
    try:
        with store._mutation(length+DB_MARGIN):
            fd=os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            digest=hashlib.sha256()
            with os.fdopen(fd,'wb') as output:
                remaining=length
                while remaining:
                    block=stream.read(min(65536,remaining))
                    require(type(block) is bytes and 0 < len(block) <= remaining,
                            'The backup upload was interrupted or malformed.', 'incomplete_upload')
                    output.write(block);digest.update(block);remaining-=len(block)
                output.flush();os.fsync(output.fileno())
        verification=store.verify_backup(temporary)
        require(verification.get('verified') is True and verification['sha256']==digest.hexdigest(),
                'Uploaded archive identity did not verify.', 'integrity')
        stamp=datetime.now(timezone.utc).isoformat()
        with store._mutation(DB_MARGIN) as connection:
            os.link(temporary,final,follow_symlinks=False)
            temporary.unlink()
            sync_directory(final.parent)
            connection.execute('INSERT INTO app_backups(id,filename,sha256,created_at) VALUES(?,?,?,?)',
                               (backup_id,final.name,digest.hexdigest(),stamp))
        published=True
        return dict(id=backup_id,filename=final.name,sha256=digest.hexdigest(),created_at=stamp,
                    verification=verification)
    finally:
        temporary.unlink(missing_ok=True)
        if not published:
            final.unlink(missing_ok=True)
