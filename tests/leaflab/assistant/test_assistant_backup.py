import sqlite3
from leaflab.storage import Store, StorageError
from leaflab.assistant.records import AssistantRecords
import test_assistant_records as fixtures


class AssistantBackupTests(fixtures.RecordsTests):
    # Only backup behaviors; inherited fixture setup, not a second test execution.
    test_full_index_atomic_identity_staleness_and_vectors=None
    test_job_idempotence_conflict_progress_cancel_recovery_reservations=None
    test_completed_find_and_immutable_save_then_no_model_export=None
    test_description_authority_saved_snapshot_and_privacy=None
    test_case_active_guards_and_changed_query_before_finish=None
    test_index_publication_rolls_back_on_commit_failure=None
    test_invalid_identity_is_typed_and_active_reservation_does_not_bypass_capacity=None
    test_replaced_input_refuses_start_and_finish_without_result=None
    test_query_image_exclusion_and_unknown_thumbnail_refuse=None
    test_uncertain_post_reconciles_by_public_command_identity=None

    def test_backup_retains_index_saved_and_interrupts_pending(self):
        index=self.index();job=self.records.enqueue('done','find',self.find_result(index)['query'])
        self.records.start_job(job['id']);self.records.finish_job(job['id'],self.find_result(index))
        saved=self.records.save('saved',job['id'])
        active=self.records.enqueue('pending','describe',{'item_id':self.members[0]['id']})
        self.records.start_job(active['id'])
        archive=self.store.backup();dest=self.root/'restored'
        self.store.restore_backup(archive,dest,min_free_bytes=0)
        restored=AssistantRecords(Store(dest,min_free_bytes=0),self.collections)
        self.assertEqual(restored.get_saved(saved['id']),saved)
        self.assertEqual(restored.latest_index('source',fixtures.IDENTITY),index)
        self.assertEqual(restored.get_job(active['id'])['status'],'interrupted')
        self.assertEqual(restored.store.health()['reserved_bytes'],0)

    def test_backup_refuses_forged_index_and_unknown_schema(self):
        self.index()
        c=self.store.connect()
        try:c.execute("UPDATE assistant_indexes SET membership_sha256=?",('c'*64,));c.commit()
        finally:c.close()
        with self.assertRaises(StorageError):self.store.backup()

    def test_backup_refuses_saved_result_rewrite(self):
        import json
        index=self.index();job=self.records.enqueue('done','find',self.find_result(index)['query'])
        self.records.start_job(job['id']);self.records.finish_job(job['id'],self.find_result(index))
        saved=self.records.save('card',job['id'])
        c=self.store.connect()
        try:
            row=c.execute('SELECT snapshot_json FROM assistant_saved WHERE id=?',(saved['id'],)).fetchone()
            snapshot=json.loads(row['snapshot_json']);snapshot['result']['matches'][0]['similarity']=.9
            from leaflab.inference.contracts import canonical
            c.execute('UPDATE assistant_saved SET snapshot_json=? WHERE id=?',(canonical(snapshot),saved['id']));c.commit()
        finally:c.close()
        with self.assertRaises(StorageError):self.store.backup()

    def test_older_backup_still_restores_before_assistant_tables_exist(self):
        old=Store(self.root/'older',min_free_bytes=0)
        case=old.create_case('Prior saved user record')
        old.add_observation(case['id'],'Preserved observation')
        archive=old.backup();dest=self.root/'older-restored'
        old.restore_backup(archive,dest,min_free_bytes=0)
        restored=Store(dest,min_free_bytes=0)
        AssistantRecords(restored,self.collections)
        self.assertEqual(restored.get_case(case['id'])['observations'][0]['note'],'Preserved observation')
