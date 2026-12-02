import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from leaflab.storage import Store, StorageError


def image_bytes(color='green'):
    from PIL import Image
    stream = io.BytesIO()
    image = Image.new('RGB', (48, 48), color)
    exif = Image.Exif()
    exif[270] = 'private original annotation'
    image.save(stream, format='JPEG', exif=exif)
    return stream.getvalue()


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve() / 'workspace'
        self.store = Store(self.root, min_free_bytes=0)

    def test_case_persistence_observations_and_validation(self):
        case = self.store.create_case('First leaf', plant='Plant A', plot='North')
        self.store.update_case(case['id'], title='Updated', observed_on='2026-09-29')
        note = self.store.add_observation(case['id'], 'Human note', suggested_label='leaf_mold', uncertain=True)
        reopened = Store(self.root, min_free_bytes=0).get_case(case['id'])
        self.assertEqual(reopened['title'], 'Updated')
        self.assertEqual(reopened['observations'][0]['id'], note['id'])
        self.assertTrue(reopened['observations'][0]['uncertain'])
        self.assertEqual(len(self.store.list_cases(query='Updated')), 1)
        for call in (lambda: self.store.update_case(case['id'], id='forged'),
                     lambda: self.store.add_observation(case['id'], 'x'*8193),
                     lambda: self.store.add_observation(case['id'], 'x', uncertain=1)):
            with self.assertRaises(StorageError):
                call()

    def test_original_dedup_preview_and_metadata_only(self):
        a, b = self.store.create_case('A'), self.store.create_case('B')
        data = image_bytes()
        first = self.store.import_image(a['id'], data, filename='/private/camera.jpg')
        second = self.store.import_image(b['id'], data)
        self.assertEqual(first['sha256'], second['sha256'])
        self.assertEqual(self.store.read_image(first['id']), data)
        self.assertEqual(len(list((self.root/'blobs').iterdir())), 1)
        preview = self.store.preview(first['id'])
        self.assertLessEqual(len(preview), 256*1024)
        from PIL import Image
        with Image.open(io.BytesIO(preview)) as decoded:
            self.assertEqual(decoded.format, 'JPEG')
            self.assertFalse(decoded.getexif())
        metadata = self.store.import_image(a['id'], data, retain_original=False)
        self.assertFalse(metadata['retained_original'])
        with self.assertRaises(StorageError):
            self.store.read_image(metadata['id'])
        self.assertNotIn('/private/', json.dumps(self.store.get_case(a['id'])))

    def test_trash_purge_preserves_other_case_blob(self):
        a, b = self.store.create_case('A'), self.store.create_case('B')
        data = image_bytes()
        self.store.import_image(a['id'], data)
        image = self.store.import_image(b['id'], data)
        self.store.trash_case(a['id'])
        self.assertEqual(len(self.store.list_cases()), 1)
        self.assertEqual(len(self.store.list_cases(trash=True)), 1)
        self.store.restore_case(a['id'])
        with self.assertRaises(StorageError):
            self.store.purge_case(a['id'], 'DELETE')
        self.store.trash_case(a['id'])
        with self.assertRaises(StorageError):
            self.store.purge_case(a['id'], 'yes')
        self.store.purge_case(a['id'], 'DELETE')
        self.assertEqual(self.store.read_image(image['id']), data)
        self.store.trash_case(b['id'])
        self.store.purge_case(b['id'], 'DELETE')
        self.assertFalse(list((self.root/'blobs').iterdir()))

    def test_quota_free_space_and_invalid_image_leave_no_rows(self):
        case = self.store.create_case('A')
        for data in (b'', b'not an image', b'x'*(8*1024**2+1)):
            with self.assertRaises(StorageError):
                self.store.import_image(case['id'], data)
        self.store.quota_bytes = self.store.health()['used_bytes']
        with self.assertRaises(StorageError):
            self.store.import_image(case['id'], image_bytes())
        self.assertEqual(self.store.get_case(case['id'])['images'], [])
        self.assertFalse(list((self.root/'blobs').iterdir()))
        self.store.quota_bytes = 2*1024**3
        self.store.min_free_bytes = 10**20
        with self.assertRaises(StorageError):
            self.store.create_case('no space')

    def test_safe_roots_blob_tamper_and_exports(self):
        case = self.store.create_case('=SUM(1,2)', plant='<script>alert(1)</script>')
        image = self.store.import_image(case['id'], image_bytes())
        self.store.add_observation(case['id'], '+formula', author='Human')
        csv = self.store.export_case(case['id'], 'csv').decode()
        html = self.store.export_case(case['id'], 'html').decode()
        self.assertIn("'=SUM", csv)
        self.assertNotIn('<script>', html)
        self.assertIn('&lt;script&gt;', html)
        exported = json.loads(self.store.export_case(case['id']))
        self.assertNotIn('original_base64', json.dumps(exported))
        self.assertIn('original_base64', self.store.export_case(case['id'], include_images=True).decode())
        target = self.root/'blobs'/f"{image['sha256']}.bin"
        target.write_bytes(b'tampered')
        with self.assertRaises(StorageError):
            self.store.read_image(image['id'])
        alias = self.root.parent/'alias'
        alias.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(StorageError):
            Store(alias, min_free_bytes=0)

    def test_connection_and_result_surface(self):
        case = self.store.create_case('Results')
        image = self.store.import_image(case['id'], image_bytes())
        connection = self.store.connect()
        try:
            self.assertEqual(connection.execute('PRAGMA foreign_keys').fetchone()[0], 1)
            self.assertIsInstance(connection.execute('SELECT 1').fetchone(), sqlite3.Row)
            connection.execute('CREATE TABLE analysis_runs(id TEXT PRIMARY KEY,case_id TEXT,image_id TEXT,job_id TEXT,attempt INTEGER,result_json TEXT,created_at TEXT)')
            connection.execute('INSERT INTO analysis_runs VALUES(?,?,?,?,?,?,?)',
                               ('r',case['id'],image['id'],'j',1,json.dumps({'status':'success'}),'2026-09-29T00:00:00Z'))
            connection.commit()
        finally:
            connection.close()
        self.assertEqual(self.store.get_case(case['id'])['runs'][0]['result'], {'status':'success'})
        self.store.add_observation(case['id'], 'not model truth')
        self.assertEqual(self.store.get_case(case['id'])['runs'][0]['result'], {'status':'success'})

    def test_active_job_trash_refusal_reservations_and_full_quota_purge(self):
        from leaflab.app.jobs import JobStore
        case = self.store.create_case('Job case')
        image = self.store.import_image(case['id'], image_bytes())
        jobs = JobStore(self.store)
        job = jobs.enqueue('command', case['id'], [image['id']], ['compact'])
        self.assertEqual(self.store.health()['reserved_bytes'], 1024**2)
        with self.assertRaises(StorageError):
            self.store.trash_case(case['id'])
        self.assertFalse(self.store.get_case(case['id'])['trashed'])
        jobs.cancel(job['id'])
        self.store.trash_case(case['id'])
        self.store.quota_bytes = 1
        self.store.min_free_bytes = 10**20
        self.store.purge_case(case['id'], 'DELETE')
        self.assertFalse(list((self.root/'blobs').iterdir()))

    def test_html_is_readable_and_explicit_images_are_only_previews(self):
        case = self.store.create_case('Leaf report', plant='Plant 7')
        self.store.import_image(case['id'], image_bytes())
        self.store.add_observation(case['id'], '<b>Human note</b>')
        report = self.store.export_case(case['id'], 'html', include_images=True).decode()
        self.assertIn('<h2>Observations</h2>', report)
        self.assertIn('data:image/jpeg;base64,', report)
        self.assertNotIn('original_base64', report)
        self.assertNotIn('<pre>', report)
        self.assertIn('&lt;b&gt;Human note&lt;/b&gt;', report)
        self.assertNotIn('data:image', self.store.export_case(case['id'], 'html').decode())

    def test_image_commit_failure_retains_no_unpublished_original(self):
        case = self.store.create_case('Rollback')
        original_connect = self.store.connect
        class CommitFailure(sqlite3.Connection):
            def commit(self):
                raise sqlite3.OperationalError('injected commit failure')
        def connection():
            value = sqlite3.connect(self.store.db_path, factory=CommitFailure)
            value.row_factory = sqlite3.Row
            value.execute('PRAGMA foreign_keys=ON')
            return value
        with patch.object(self.store,'connect',side_effect=connection):
            with self.assertRaises(StorageError):
                self.store.import_image(case['id'],image_bytes())
        self.assertFalse(list((self.root/'blobs').iterdir()))
        self.assertFalse(list((self.root/'previews').iterdir()))
        self.assertEqual(self.store.get_case(case['id'])['images'],[])

    def test_blob_fsync_failure_rolls_back_unpublished_link(self):
        case = self.store.create_case('Durability')
        with patch('leaflab.storage.files.sync_directory', side_effect=OSError('fsync failed')):
            with self.assertRaises(StorageError):
                self.store.import_image(case['id'],image_bytes())
        self.assertFalse(list((self.root/'blobs').iterdir()))
        self.assertEqual(self.store.get_case(case['id'])['images'],[])


if __name__ == '__main__':
    unittest.main()
