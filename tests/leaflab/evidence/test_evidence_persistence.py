import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from leaflab.storage import Store, StorageError
from leaflab.evidence.collection import EvidenceCollection, LABELS
from leaflab.evidence.persistence import EvidencePersistence
from test_evidence_collection import fixture


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root=Path(self.temp.name).resolve()
        path,digest,rows=fixture(root)
        self.store=Store(root/'workspace',min_free_bytes=0)
        self.collection=EvidenceCollection(root,manifest_path=path,manifest_sha256=digest,
            image_root=root,prediction_sources=())
        self.p=EvidencePersistence(self.store,self.collection)
        self.item=self.collection.list_items()['items'][0]

    def test_notes_reviews_append_and_do_not_change_authority(self):
        before=self.collection.get_item(self.item['id'])
        self.p.add_note(self.item['id'],'Human observation')
        self.p.add_review(self.item['id'],'needs_expert')
        self.p.add_review(self.item['id'],'reviewed')
        history=self.p.history(self.item['id'])
        self.assertEqual(len(history['notes']),1)
        self.assertEqual([r['status'] for r in history['reviews']],['needs_expert','reviewed'])
        self.assertEqual(before,self.collection.get_item(self.item['id']))
        self.assertEqual(self.p.review_statuses(),{self.item['id']:'reviewed'})
        with self.assertRaises(StorageError): self.p.add_review(self.item['id'],'corrected_truth')

    def test_practice_hides_then_commits_before_reveal_idempotent_conflict(self):
        q=self.p.create_practice(self.item['id'])
        self.assertEqual(set(q),{'id','item_id','created_at','answered'})
        self.assertFalse(q['answered'])
        self.assertNotIn(self.item['label_id'],json.dumps(q))
        result=self.p.answer_practice(q['id'],guess=LABELS[0])
        self.assertTrue(result['answered'])
        self.assertEqual(result['reveal']['label_id'],self.item['label_id'])
        self.assertEqual(result,self.p.answer_practice(q['id'],guess=LABELS[0]))
        with self.assertRaises(StorageError): self.p.answer_practice(q['id'],guess=LABELS[1])
        self.assertEqual(len(self.p.practice_history()),1)

    def result(self,run):
        from leaflab.inference.contracts import PredictionResult,canonical
        prediction=PredictionResult(run['model_id'],run['input_sha256'],'success',
            (.8,.1,.1),LABELS[0],canonical({'model':run['model_id'],'checkpoint_sha256':'a'*64})).to_dict()
        return dict(schema_version=1,model=run['model_id'],input_sha256=run['input_sha256'],
            view=dict(kind='original' if run['box'] is None else 'crop',box=run['box'],
                      pixel_box=None,width=48,height=48,pixel_sha256='b'*64,encoded_sha256=run['input_sha256']),
            prediction=prediction,references=dict(status='unavailable',identity=None,cards=[],limitations=[]))

    def test_runs_idempotent_bounded_crops_terminal_immutable_recovery(self):
        run=self.p.create_run(command_id='one',item_id=self.item['id'],model_id='compact')
        self.assertEqual(run,self.p.create_run(command_id='one',item_id=self.item['id'],model_id='compact'))
        with self.assertRaises(StorageError): self.p.create_run(command_id='one',item_id=self.item['id'],model_id='dino')
        with self.assertRaises(StorageError):
            self.p.create_run(command_id='premature',item_id=self.item['id'],model_id='compact',box=[0,0,.5,.5],investigation_id=run['investigation_id'])
        self.p.start_run(run['id'])
        self.p.finish_run(run['id'],self.result(run))
        with self.assertRaises(StorageError): self.p.fail_run(run['id'],'runtime_failure')
        for n in (1,2):
            crop=self.p.create_run(command_id=f'crop{n}',item_id=self.item['id'],model_id='compact',
                box=[0,0,.5,.5],investigation_id=run['investigation_id'])
            self.p.fail_run(crop['id'],'runtime_failure')
        with self.assertRaises(StorageError):
            self.p.create_run(command_id='crop3',item_id=self.item['id'],model_id='compact',box=[0,0,.5,.5],investigation_id=run['investigation_id'])
        other=self.p.create_run(command_id='two',item_id=self.item['id'],model_id='dino')
        self.p.start_run(other['id'])
        self.assertEqual(self.p.recover_runs(),1)
        self.assertEqual(self.p.get_run(other['id'])['status'],'interrupted')
        self.assertEqual(len(self.p.list_runs(self.item['id'])),4)

    def test_wrong_result_and_bad_box_refuse(self):
        for box in ([0,0,0,1],[0,0,2,1],[False,0,.5,.5],'bad'):
            with self.assertRaises(StorageError):
                self.p.create_run(command_id='bad',item_id=self.item['id'],model_id='compact',box=box)
        run=self.p.create_run(command_id='good',item_id=self.item['id'],model_id='compact')
        self.p.start_run(run['id'])
        bad=self.result(run);bad['input_sha256']='c'*64
        with self.assertRaises(StorageError): self.p.finish_run(run['id'],bad)
        self.assertEqual(self.p.get_run(run['id'])['status'],'running')

    def test_backup_retains_history_and_interrupts_pending_with_reservation(self):
        self.p.add_note(self.item['id'],'Retained human note')
        challenge=self.p.create_practice(self.item['id'])
        self.p.answer_practice(challenge['id'],unsure=True)
        run=self.p.create_run(command_id='backup',item_id=self.item['id'],model_id='compact')
        self.assertEqual(self.store.health()['reserved_bytes'],1024**2)
        archive=self.store.backup()
        destination=self.store.root.parent/'restored'
        self.store.restore_backup(archive,destination,min_free_bytes=0)
        restored=EvidencePersistence(Store(destination,min_free_bytes=0),self.collection)
        self.assertEqual(restored.get_run(run['id'])['status'],'interrupted')
        self.assertEqual(restored.store.health()['reserved_bytes'],0)
        self.assertEqual(restored.history(self.item['id'])['notes'][0]['note'],'Retained human note')
        self.assertTrue(restored.practice_history()[0]['unsure'])

    def test_backup_rejects_forged_run_and_answer(self):
        run=self.p.create_run(command_id='forge',item_id=self.item['id'],model_id='compact')
        c=self.store.connect()
        try:
            c.execute('UPDATE evidence_runs SET input_sha256=? WHERE id=?',('c'*64,run['id']))
            c.commit()
        finally: c.close()
        with self.assertRaises(StorageError): self.store.backup()

    def test_crop_cannot_rewrite_even_unavailable_original_references(self):
        original=self.p.create_run(command_id='original',item_id=self.item['id'],model_id='compact')
        self.p.start_run(original['id'])
        self.p.finish_run(original['id'],self.result(original))
        crop=self.p.create_run(command_id='crop',item_id=self.item['id'],model_id='compact',
                               box=[0,0,.5,.5],investigation_id=original['investigation_id'])
        self.p.start_run(crop['id'])
        wrong=self.result(crop)
        wrong['references']['cards']=[{'label':'leaf_mold'}]
        with self.assertRaises(StorageError): self.p.finish_run(crop['id'],wrong)
        correct=self.result(crop)
        correct['references'].update(origin_run_id=original['id'],reference_view='original',
                                    original_input_sha256=original['input_sha256'])
        self.p.finish_run(crop['id'],correct)
        self.assertEqual(self.p.get_run(crop['id'])['result'],correct)
        archive=self.store.backup()
        self.assertTrue(self.store.verify_backup(archive)['verified'])

    def test_practice_visits_all_pages_before_repeating(self):
        items=[dict(self.item,id=f'{n:032x}') for n in range(1,102)]
        def page(*,offset=0,limit=30,**kw):
            return dict(items=items[offset:offset+limit],total=len(items),offset=offset,limit=limit)
        with patch.object(self.collection,'list_items',side_effect=page), patch.object(
                self.collection,'get_item',side_effect=lambda key:next(r for r in items if r['id']==key)):
            selected=[self.p.create_practice()['item_id'] for _ in items]
        self.assertEqual(len(set(selected)),101)

    def test_answer_commit_failure_reveals_nothing(self):
        challenge=self.p.create_practice(self.item['id'])
        from contextlib import contextmanager
        @contextmanager
        def fail_commit(*args):
            c=self.store.connect()
            try:
                c.execute('BEGIN IMMEDIATE')
                yield c
                raise StorageError('Simulated commit failure.')
            finally:
                c.rollback();c.close()
        with patch.object(self.store,'_mutation',fail_commit):
            with self.assertRaises(StorageError): self.p.answer_practice(challenge['id'],guess=LABELS[0])
        record=self.p.practice_history()[0]
        self.assertFalse(record['answered'])
        self.assertNotIn('reveal',record)
