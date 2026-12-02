import importlib
import io
import pytest

from leaflab.storage import Store, StorageError
from leaflab.app.jobs import JobStore


def importer():
    try:return importlib.import_module('leaflab.app.backup_import').import_backup
    except ModuleNotFoundError:pytest.fail('Bounded backup intake is missing')


def test_import_verified_backup_is_registered_and_restorable(tmp_path):
    store=Store(tmp_path/'workspace',min_free_bytes=0)
    JobStore(store)
    case=store.create_case('External archive recovery')
    original=store.backup().read_bytes()
    record=importer()(store,io.BytesIO(original),len(original))
    assert record['verification']['verified'] is True
    file=store.root/'exports'/record['filename']
    assert file.read_bytes()==original
    with store.connect() as c:
        assert c.execute('SELECT filename FROM app_backups WHERE id=?',(record['id'],)).fetchone()[0]==record['filename']
    store.restore_backup(file,tmp_path/'restored',min_free_bytes=0)
    assert Store(tmp_path/'restored',min_free_bytes=0).get_case(case['id'])['title']=='External archive recovery'


@pytest.mark.parametrize('raw,length',[(b'broken archive',14),(b'cut',50),(b'',0),(b'x',True)])
def test_invalid_or_truncated_backup_never_published(tmp_path,raw,length):
    store=Store(tmp_path/'workspace',min_free_bytes=0);JobStore(store)
    ingest=importer()
    with pytest.raises(StorageError):ingest(store,io.BytesIO(raw),length)
    assert list((store.root/'exports').iterdir())==[]
    assert list((store.root/'tmp').iterdir())==[]
    with store.connect() as c:assert c.execute('SELECT COUNT(*) FROM app_backups').fetchone()[0]==0


def test_space_rejection_happens_before_reading_request(tmp_path):
    store=Store(tmp_path/'workspace',min_free_bytes=0);JobStore(store)
    store.quota_bytes=1
    class Unreadable:
        def read(self,*args):pytest.fail('Must preflight before upload read')
    with pytest.raises(StorageError):importer()(store,Unreadable(),100)
