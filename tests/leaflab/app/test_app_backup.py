import hashlib
import json
from pathlib import Path
import sqlite3
import stat
import tempfile
import struct
import unittest
from unittest.mock import patch
import zipfile

from leaflab.storage import Store, StorageError
from leaflab.app.schema import TABLES
from test_app_storage import image_bytes


class BackupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.parent = Path(self.temp.name).resolve()
        self.store = Store(self.parent/'workspace', min_free_bytes=0)
        self.case = self.store.create_case('Saved case')
        self.data = image_bytes()
        self.image = self.store.import_image(self.case['id'], self.data)

    def test_snapshot_restore_originals_and_fresh_destination(self):
        self.store.add_observation(self.case['id'], 'Human history')
        archive = self.store.backup()
        self.assertEqual(archive.parent, self.store.root/'exports')
        check = self.store.verify_backup(archive)
        self.assertTrue(check['verified'])
        target = self.parent/'restored'
        result = self.store.restore_backup(archive, target, min_free_bytes=0)
        self.assertTrue(result['restored'])
        restored = Store(target, min_free_bytes=0)
        self.assertEqual(restored.read_image(self.image['id']), self.data)
        self.assertEqual(restored.get_case(self.case['id'])['observations'][0]['note'], 'Human history')
        with self.assertRaises(StorageError):
            self.store.restore_backup(archive, target, min_free_bytes=0)

    def test_unknown_schema_and_executable_objects_refuse(self):
        connection = self.store.connect()
        try:
            connection.execute('CREATE TRIGGER dangerous AFTER INSERT ON cases BEGIN DELETE FROM observations; END')
            connection.commit()
        finally:
            connection.close()
        with self.assertRaises(StorageError):
            self.store.backup()
        self.assertFalse(list((self.store.root/'exports').iterdir()))

    def test_missing_tampered_traversal_duplicate_and_link_members_refuse(self):
        original = self.store.backup()
        with zipfile.ZipFile(original) as archive:
            members = [(info, archive.read(info)) for info in archive.infolist()]
        variants = ('tamper', 'missing', 'traversal', 'duplicate', 'symlink', 'executable')
        for kind in variants:
            bad = self.parent/(kind+'.zip')
            with zipfile.ZipFile(bad, 'w') as archive:
                for info, data in members:
                    if kind == 'missing' and info.filename.startswith('blobs/'):
                        continue
                    if kind == 'tamper' and info.filename.startswith('blobs/'):
                        data = b'changed'
                    archive.writestr(info, data)
                if kind in ('traversal', 'duplicate', 'symlink', 'executable'):
                    name = {'traversal':'../escape','duplicate':'manifest.json',
                            'symlink':'blobs/'+'a'*64+'.bin','executable':'run.py'}[kind]
                    info = zipfile.ZipInfo(name)
                    info.create_system = 3
                    info.external_attr = ((stat.S_IFLNK if kind == 'symlink' else stat.S_IFREG)|0o600)<<16
                    archive.writestr(info, b'bad')
            with self.subTest(kind=kind), self.assertRaises(StorageError):
                self.store.restore_backup(bad, self.parent/('target-'+kind), min_free_bytes=0)
            self.assertFalse((self.parent/('target-'+kind)).exists())

    def test_backup_includes_jobs_but_restore_never_autoruns(self):
        connection = self.store.connect()
        try:
            for sql in TABLES.values():
                connection.execute(sql)
            request = json.dumps({'case_id':self.case['id'],'image_ids':[self.image['id']], 'models':['compact']})
            connection.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                               ('a'*32,'b'*32,request,self.case['id'],'queued','queued',0,1048576,'now','now',None))
            connection.execute('INSERT INTO job_items VALUES(?,?,?,?,?,?,?,?,?)',
                               ('c'*32,'a'*32,self.image['id'],'compact',self.image['sha256'],0,'pending',0,None))
            connection.commit()
        finally:
            connection.close()
        archive = self.store.backup()
        target = self.parent/'jobs-restored'
        self.store.restore_backup(archive, target, min_free_bytes=0)
        connection = Store(target, min_free_bytes=0).connect()
        try:
            row = connection.execute('SELECT status,reserved_bytes FROM jobs').fetchone()
            self.assertEqual(tuple(row), ('interrupted',0))
            self.assertEqual(connection.execute('SELECT status FROM job_items').fetchone()[0], 'interrupted')
        finally:
            connection.close()

    def test_restore_failure_rolls_back_owned_target_and_low_disk(self):
        archive = self.store.backup()
        target = self.parent/'failed'
        with self.assertRaises(StorageError):
            self.store.restore_backup(archive, target, min_free_bytes=10**20)
        self.assertFalse(target.exists())
        with patch('leaflab.storage.backup.copy_member', side_effect=OSError('injected')):
            with self.assertRaises(StorageError):
                self.store.restore_backup(archive, target, min_free_bytes=0)
        self.assertFalse(target.exists())
        self.assertEqual(self.store.read_image(self.image['id']), self.data)

    def test_archive_count_bound_is_checked_before_zip_directory_load(self):
        archive = self.store.backup()
        raw = bytearray(archive.read_bytes())
        offset = raw.rfind(b'PK\x05\x06')
        struct.pack_into('<HH', raw, offset+8, 10001,10001)
        malicious = self.parent/'oversized-count.zip'
        malicious.write_bytes(raw)
        with patch('leaflab.storage.backup.zipfile.ZipFile', side_effect=AssertionError('central directory loaded')):
            with self.assertRaises(StorageError):
                self.store.verify_backup(malicious)

    def test_backup_reserves_manifest_and_zip_directory_envelope(self):
        original = self.store._capacity
        reservations = []
        def capture(connection, amount):
            reservations.append(amount)
            return original(connection,amount)
        with patch.object(self.store,'_capacity',side_effect=capture):
            self.store.backup()
        # The bounded manifest alone may reach 1 MiB; reserve it before writing.
        self.assertGreaterEqual(reservations[0],1024**2)

    def test_archive_replaced_at_final_check_rolls_back_restore(self):
        from leaflab.storage.backup import copy_member
        archive = self.store.backup()
        target = self.parent/'changed-backup'
        def changing(archive_object, info, path):
            result = copy_member(archive_object, info, path)
            if path.parent.name == 'previews':
                with archive.open('ab') as output:
                    output.write(b'changed')
            return result
        with patch('leaflab.storage.backup.copy_member', side_effect=changing):
            with self.assertRaises(StorageError):
                self.store.restore_backup(archive,target,min_free_bytes=0)
        self.assertFalse(target.exists())


if __name__ == '__main__':
    unittest.main()
