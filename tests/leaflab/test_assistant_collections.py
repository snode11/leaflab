import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from leaflab.storage import Store, StorageError
from leaflab.evidence.collection import EvidenceCollection
from test_evidence_collection import fixture
from test_app_storage import image_bytes
from leaflab.assistant.collections import AssistantCollections


def setup_collections(root,store):
    path,digest,_=fixture(root)
    evidence=EvidenceCollection(root,store,manifest_path=path,manifest_sha256=digest,
        image_root=root,prediction_sources=())
    with patch('leaflab.assistant.collections.EvidenceCollection',return_value=evidence):
        return AssistantCollections(root,store)


class CollectionsTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()
        self.store=Store(self.root/'workspace',min_free_bytes=0)
        self.collections=setup_collections(self.root,self.store)

    def test_train_only_no_labels_and_separate_retained_active_case(self):
        self.assertEqual(self.collections.list_collections()[0]['count'],1)
        source=self.collections.items('source')
        self.assertEqual(len(source),1)
        self.assertEqual(set(source[0]),{'id','image_sha256','group_id','collection_id'})
        public=self.collections.get_item(source[0]['id'])
        self.assertNotIn('dataset_label',public)
        self.assertNotIn('predictions',public)
        self.assertEqual(hashlib.sha256(self.collections.read_image(public['id'])).hexdigest(),public['image_sha256'])
        case=self.store.create_case('Private camera filename')
        self.store.import_image(case['id'],image_bytes())
        self.store.import_image(case['id'],image_bytes(),retain_original=False)
        cid='case_'+case['id']
        self.assertEqual(len(self.collections.items(cid)),1)
        self.assertIsNone(self.collections.items(cid)[0]['group_id'])
        self.assertNotIn('Private',str(self.collections.list_collections()))
        self.store.trash_case(case['id'])
        with self.assertRaises(StorageError):self.collections.items(cid)
        with self.assertRaises(StorageError):self.collections.items('../images')

