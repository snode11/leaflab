import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zipfile

from leaflab.storage import Store, StorageError
from leaflab.app.jobs import JobStore
from leaflab.inference.contracts import PredictionResult, canonical
from test_app_storage import image_bytes


class BackupSecurityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.parent = Path(self.temp.name).resolve()
        self.store = Store(self.parent/'workspace',min_free_bytes=0)
        self.case = self.store.create_case('Synthetic example')
        self.image = self.store.import_image(self.case['id'],image_bytes())

    def rewritten_database(self, archive_path, sql, values=()):
        with zipfile.ZipFile(archive_path) as archive:
            members = {info.filename:(info,archive.read(info)) for info in archive.infolist()}
        db = self.parent/'edit.sqlite3'
        db.write_bytes(members['database.sqlite3'][1])
        connection = sqlite3.connect(db)
        try:
            connection.execute(sql,values)
            connection.commit()
        finally:
            connection.close()
        data = db.read_bytes()
        manifest = json.loads(members['manifest.json'][1])
        manifest['members']['database.sqlite3'] = {'sha256':hashlib.sha256(data).hexdigest(),'size':len(data)}
        modified = self.parent/'modified.zip'
        with zipfile.ZipFile(modified,'w') as archive:
            for name,(info,raw) in members.items():
                if name == 'database.sqlite3':
                    raw = data
                elif name == 'manifest.json':
                    raw = json.dumps(manifest).encode()
                archive.writestr(info,raw)
        return modified

    def test_self_consistent_archive_cannot_introduce_execution_schema(self):
        archive = self.store.backup()
        bad = self.rewritten_database(archive, 'CREATE VIEW execute_payload AS SELECT load_extension("evil")')
        with self.assertRaises(StorageError):
            self.store.restore_backup(bad,self.parent/'malicious',min_free_bytes=0)
        self.assertFalse((self.parent/'malicious').exists())

    def test_persisted_job_cannot_select_unregistered_loader(self):
        jobs = JobStore(self.store)
        job = jobs.enqueue('first',self.case['id'],[self.image['id']],['compact'])
        archive = self.store.backup()
        request = {'case_id':self.case['id'],'image_ids':[self.image['id']],
                   'models':['compact'],'loader':'evil.import_and_execute'}
        bad = self.rewritten_database(archive,'UPDATE jobs SET request_json=? WHERE id=?',
                                      (json.dumps(request),job['id']))
        with self.assertRaises(StorageError):
            self.store.verify_backup(bad)

    def test_completed_prediction_is_unchanged_after_restore(self):
        jobs = JobStore(self.store)
        job = jobs.enqueue('completed',self.case['id'],[self.image['id']],['compact'])
        jobs.start(job['id'])
        item = job['items'][0]
        attempt = jobs.begin(item['id'],'processing')
        prediction = PredictionResult('compact',self.image['sha256'],'success',(.2,.3,.5),'leaf_mold',
                                      canonical({'model':'compact'})).to_dict()
        jobs.commit(item['id'],attempt,prediction)
        before = self.store.get_case(self.case['id'])['runs']
        self.store.add_observation(self.case['id'],'Human disagreement',suggested_label='early_blight')
        archive = self.store.backup()
        restored = self.parent/'result-restored'
        self.store.restore_backup(archive,restored,min_free_bytes=0)
        after = Store(restored,min_free_bytes=0).get_case(self.case['id'])['runs']
        self.assertEqual(before,after)

    def test_metadata_library_without_image_or_ml_runtime(self):
        root = self.parent/'model-free'
        script = r'''
import builtins, pathlib, socket, sys
original = builtins.__import__
def guarded(name,*args,**kwargs):
    if name.split('.')[0] in {'PIL','torch','torchvision','numpy','transformers','open_clip','requests','httpx','keyring'}:
        raise AssertionError('forbidden runtime: '+name)
    return original(name,*args,**kwargs)
builtins.__import__ = guarded
def forbidden(*args,**kwargs):
    raise AssertionError('network forbidden')
socket.socket = socket.create_connection = forbidden
from leaflab.storage import Store
store = Store(pathlib.Path(sys.argv[1]),min_free_bytes=0)
case = store.create_case('Offline metadata')
assert store.get_case(case['id'])['images'] == []
assert store.export_case(case['id'])
backup = store.backup()
assert store.verify_backup(backup)['verified']
assert store.restore_backup(backup,pathlib.Path(sys.argv[1]+'-restored'),min_free_bytes=0)['restored']
print('metadata/backup/restore without image or ML runtime PASS')
'''
        result = subprocess.run([sys.executable,'-B','-c',script,str(root)],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn('PASS',result.stdout)


if __name__ == '__main__':
    unittest.main()
