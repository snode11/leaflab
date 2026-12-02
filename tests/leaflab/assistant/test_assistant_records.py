import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from leaflab.storage import Store, StorageError
from test_assistant_collections import setup_collections
from test_app_storage import image_bytes
from leaflab.assistant.records import AssistantRecords
from leaflab.assistant.exports import export_saved

IDENTITY={'model':'openclip','revision':'retained-test-revision','dimensions':512,'runtime':{'device':'cpu','dtype':'float32'}}


class RecordsTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()
        self.store=Store(self.root/'workspace',min_free_bytes=0)
        self.collections=setup_collections(self.root,self.store)
        self.records=AssistantRecords(self.store,self.collections)
        self.members=self.collections.items('source')

    def index(self):
        entries=[dict(item_id=x['id'],image_sha256=x['image_sha256'],group_id=x['group_id'],vector=[1.]+[0.]*511) for x in self.members]
        return self.records.publish_index('source',self.members,IDENTITY,entries)

    def find_result(self,index):
        member=self.members[0]
        return dict(schema_version=1,kind='find',query={'collection_id':'source','query_text':'green leaf'},
            index_id=index['id'],encoder_identity=IDENTITY,matches=[dict(item_id=member['id'],image_sha256=member['image_sha256'],
                group_id=member['group_id'],rank=1,similarity=.75)])

    def test_full_index_atomic_identity_staleness_and_vectors(self):
        index=self.index()
        self.assertEqual(index,self.index())
        self.assertEqual(self.records.latest_index('source',IDENTITY),index)
        self.assertIsNone(self.records.latest_index('source',dict(IDENTITY,revision='different')))
        for vectors in ([],[dict(index['entries'][0],vector=[1.,0.])],
                        [dict(index['entries'][0],vector=[float('nan')]+[0.]*511)],
                        [dict(index['entries'][0],image_sha256='b'*64)]):
            with self.assertRaises(StorageError):self.records.publish_index('source',self.members,IDENTITY,vectors)
        changed=[dict(self.members[0],image_sha256='c'*64)]
        with patch.object(self.collections,'items',return_value=changed):
            self.assertIsNone(self.records.latest_index('source',IDENTITY))
            with self.assertRaises(StorageError):self.index()
        self.assertEqual(self.records.latest_index('source',IDENTITY),index)

    def test_job_idempotence_conflict_progress_cancel_recovery_reservations(self):
        request={'collection_id':'source','query_text':'green leaf'}
        job=self.records.enqueue('one','find',request)
        request['query_text']='mutated caller'
        self.assertEqual(self.records.enqueue('one','find',job['request']),job)
        with self.assertRaises(StorageError):self.records.enqueue('one','find',dict(job['request'],query_text='other'))
        self.assertGreater(self.store.health()['reserved_bytes'],0)
        self.records.start_job(job['id'])
        self.records.progress(job['id'],1,2,'indexing')
        with self.assertRaises(StorageError):self.records.progress(job['id'],0,2,'indexing')
        self.records.cancel_job(job['id'])
        self.assertEqual(self.records.get_job(job['id'])['status'],'cancelled')
        self.assertEqual(self.store.health()['reserved_bytes'],0)
        with self.assertRaises(StorageError):self.records.finish_job(job['id'],{})
        again=self.records.enqueue('two','describe',{'item_id':self.members[0]['id']})
        self.records.start_job(again['id']);self.assertEqual(self.records.recover_jobs(),1)
        self.assertEqual(self.records.get_job(again['id'])['status'],'interrupted')

    def test_completed_find_and_immutable_save_then_no_model_export(self):
        index=self.index();result=self.find_result(index)
        job=self.records.enqueue('find','find',result['query']);self.records.start_job(job['id'])
        wrong=copy.deepcopy(result);wrong['matches'][0]['image_sha256']='b'*64
        with self.assertRaises(StorageError):self.records.finish_job(job['id'],wrong)
        self.records.finish_job(job['id'],result)
        saved=self.records.save('save',job['id'],self.members[0]['id'],title='<script>alert(1)</script>')
        result['matches'][0]['similarity']=.1
        self.assertEqual(self.records.get_saved(saved['id'])['snapshot']['result']['matches'][0]['similarity'],.75)
        self.assertEqual(self.records.save('save',job['id'],self.members[0]['id'],title=saved['title']),saved)
        with self.assertRaises(StorageError):self.records.save('save',job['id'],title='changed')
        with patch('socket.socket',side_effect=AssertionError('network')):
            raw=export_saved(saved)
            encoded=export_saved(saved,format='json')
        self.assertIn(b'&lt;script&gt;',raw);self.assertNotIn(b'<script>',raw);self.assertNotIn(b'<img',raw)
        self.assertEqual(json.loads(encoded)['saved']['snapshot']['result']['matches'][0]['similarity'],.75)
        thumb=export_saved(saved,thumbnails={self.members[0]['id']:image_bytes()})
        self.assertIn(b'data:image/jpeg;base64,',thumb)
        self.assertNotIn(b'private original annotation',thumb)

    def test_description_authority_saved_snapshot_and_privacy(self):
        member=self.members[0]
        job=self.records.enqueue('describe','describe',{'item_id':member['id']});self.records.start_job(job['id'])
        result=dict(schema_version=1,kind='describe',input_sha256=member['image_sha256'],text='A green leaf.',
            identity={'model':'Qwen','revision':'fixed','snapshot_path':'/Users/private/weights'},completion_reason='eos',
            elapsed_seconds=1.,limitations=['Generated visible content, unverified.'])
        self.records.finish_job(job['id'],result)
        saved=self.records.save('card',job['id'])
        self.assertEqual(saved['snapshot']['result'],result)
        self.assertNotIn(b'/Users/private',export_saved(saved,format='json'))
        self.assertNotIn(b'snapshot_path',export_saved(saved))

    def test_case_active_guards_and_changed_query_before_finish(self):
        case=self.store.create_case('Case');image=self.store.import_image(case['id'],image_bytes())
        cid='case_'+case['id'];member=self.collections.items(cid)[0]
        job=self.records.enqueue('casejob','describe',{'item_id':member['id']})
        with self.assertRaises(StorageError):self.store.trash_case(case['id'])
        self.records.cancel_job(job['id']);self.store.trash_case(case['id'])
        self.store.purge_case(case['id'],'DELETE')
        self.assertEqual(self.records.get_job(job['id'])['status'],'cancelled')

    def test_index_publication_rolls_back_on_commit_failure(self):
        from contextlib import contextmanager
        @contextmanager
        def failure(*args):
            c=self.store.connect()
            try:
                c.execute('BEGIN IMMEDIATE');yield c
                raise StorageError('Injected commit failure.')
            finally:c.rollback();c.close()
        with patch.object(self.store,'_mutation',failure):
            with self.assertRaises(StorageError):self.index()
        self.assertIsNone(self.records.latest_index('source',IDENTITY))

    def test_invalid_identity_is_typed_and_active_reservation_does_not_bypass_capacity(self):
        from leaflab.assistant.records import FIND_RESERVATION
        self.records.enqueue('reserve','find',{'collection_id':'source','query_text':'green'})
        with self.assertRaises(StorageError):
            self.records.publish_index('source',self.members,{'bad':float('nan')},[])
        self.store.quota_bytes=self.store.health()['used_bytes']+FIND_RESERVATION
        with self.assertRaises(StorageError):self.index()

    def test_replaced_input_refuses_start_and_finish_without_result(self):
        job=self.records.enqueue('changed','describe',{'item_id':self.members[0]['id']})
        original=self.collections.get_item
        def changed(item_id):return dict(original(item_id),image_sha256='c'*64)
        with patch.object(self.collections,'get_item',side_effect=changed):
            with self.assertRaises(StorageError):self.records.start_job(job['id'])
        self.records.start_job(job['id'])
        result=dict(schema_version=1,kind='describe',input_sha256=self.members[0]['image_sha256'],text='Visible leaf.',
            identity={'model':'Qwen'},completion_reason='eos',elapsed_seconds=1.,limitations=[])
        with patch.object(self.collections,'get_item',side_effect=changed):
            with self.assertRaises(StorageError):self.records.finish_job(job['id'],result)
        self.assertIsNone(self.records.get_job(job['id'])['result'])

    def test_query_image_exclusion_and_unknown_thumbnail_refuse(self):
        index=self.index()
        query={'collection_id':'source','image_id':self.members[0]['id']}
        job=self.records.enqueue('image','find',query);self.records.start_job(job['id'])
        result=self.find_result(index);result['query']=query
        with self.assertRaises(StorageError):self.records.finish_job(job['id'],result)
        result['matches']=[]
        self.records.finish_job(job['id'],result)
        saved=self.records.save('empty',job['id'])
        with self.assertRaises(StorageError):export_saved(saved,thumbnails={'unknown':image_bytes()})

    def test_uncertain_post_reconciles_by_public_command_identity(self):
        request={'collection_id':'source','query_text':'green leaf'}
        job=self.records.enqueue('uncertain_post','find',request)
        matched=[row for row in self.records.list_jobs() if row['command_id']=='uncertain_post']
        self.assertEqual(matched,[job])
        self.assertEqual(self.records.get_job(job['id'])['command_id'],'uncertain_post')
        self.assertEqual(self.records.enqueue('uncertain_post','find',request),job)
