import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from leaflab.storage import Store, StorageError
from test_app_storage import image_bytes
from leaflab.evidence.collection import EvidenceCollection, LABELS


def fixture(root):
    images = root / 'images'
    images.mkdir()
    rows = []
    for n, label in enumerate(LABELS):
        raw = image_bytes(('green', 'red', 'blue')[n])
        path = images / f'{n}.jpg'
        path.write_bytes(raw)
        rows.append(dict(image_id=f'image-{n}', image_path=f'images/{n}.jpg',
                         image_sha256=hashlib.sha256(raw).hexdigest(), group_id=f'group-{n}',
                         dataset_id='plantseg', split=('train','validation','test')[n],
                         label_id=label, eligibility='leaf'))
    path = root / 'inventory.json'
    path.write_text(json.dumps(dict(items=rows, labels=list(LABELS), synthetic=False)))
    return path, hashlib.sha256(path.read_bytes()).hexdigest(), rows


class CollectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.path,self.digest,self.rows = fixture(self.root)

    def collection(self, **kw):
        return EvidenceCollection(self.root, manifest_path=self.path,
            manifest_sha256=self.digest, image_root=self.root, prediction_sources=(), **kw)

    def test_metadata_pagination_identity_missing_not_agree(self):
        with patch('socket.socket', side_effect=AssertionError('network')):
            c = self.collection()
            page = c.list_items(limit=2)
        self.assertEqual(page['total'], 3)
        self.assertEqual(len(page['items']), 2)
        self.assertEqual(c.list_items(offset=2)['items'][0]['id'], c.list_items()['items'][2]['id'])
        self.assertTrue(all(x['disagreement'] is None for x in page['items']))
        self.assertEqual(c.list_items(disagreement=True)['total'], 0)
        self.assertEqual(c.list_items(split='validation')['total'], 1)
        self.assertNotIn(str(self.root), json.dumps(page))
        self.assertEqual(c.list_items(query='leaf_mold')['total'], 1)
        for kwargs in ({'limit':True}, {'offset':-1}, {'disagreement':'false'}):
            with self.assertRaises(StorageError): c.list_items(**kwargs)

    def test_preview_only_admitted_bytes_tamper_and_symlink_refuse(self):
        c = self.collection()
        item = c.list_items()['items'][0]
        identity = c.query_identity(item['id'])
        row = next(r for r in self.rows if r['image_id']==identity['query_image_id'])
        self.assertEqual(hashlib.sha256(c.read_image(item['id'])).hexdigest(),row['image_sha256'])
        self.assertNotIn(b'private original annotation', c.preview(item['id']))
        with self.assertRaises(StorageError): c.read_image('../inventory.json')
        target = self.root/row['image_path']
        target.write_bytes(b'tampered')
        with self.assertRaises(StorageError): c.read_image(item['id'])
        target.unlink()
        target.symlink_to(self.path)
        with self.assertRaises(StorageError): c.preview(item['id'])

    def test_saved_cases_have_no_scientific_label(self):
        store=Store(self.root/'workspace',min_free_bytes=0)
        case=store.create_case('Human leaf')
        saved=store.import_image(case['id'],image_bytes())
        c=self.collection(store=store)
        item=next(x for x in c.list_items()['items'] if x['source']=='saved_case')
        self.assertIsNone(item['label_id'])
        self.assertEqual(c.read_image(item['id']),store.read_image(saved['id']))
        self.assertIsNone(c.query_identity(item['id'])['query_group'])

    def test_manifest_rejects_unadmitted_path_and_duplicate(self):
        for alter in ('path','duplicate','label'):
            rows=json.loads(json.dumps(self.rows))
            if alter=='path': rows[0]['image_path']='../escape.jpg'
            elif alter=='duplicate': rows.append(rows[0])
            else: rows[0]['label_id']='unknown'
            self.path.write_text(json.dumps(dict(items=rows,labels=list(LABELS),synthetic=False)))
            self.digest=hashlib.sha256(self.path.read_bytes()).hexdigest()
            with self.assertRaises(StorageError): self.collection()

    def test_recorded_pair_requires_exact_pinned_order_identity_and_content(self):
        sources=[]
        for model,scores in (('compact',[.8,.1,.1]),('dino',[.1,.8,.1])):
            path=self.root/(model+'.jsonl')
            row=dict(schema_version=1,sha256=self.rows[0]['image_sha256'],labels=list(LABELS),
                     status='success',probabilities=scores,predicted_label=LABELS[scores.index(max(scores))])
            path.write_text(json.dumps(row)+'\n')
            summary=self.root/(model+'-summary.json')
            summary.write_text(json.dumps(dict(model=model,labels=list(LABELS),complete=True,
                identity=dict(checkpoint_sha256='a'*64))))
            sources.append(dict(model=model,path=path,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                summary_path=summary,summary_sha256=hashlib.sha256(summary.read_bytes()).hexdigest(),checkpoint_sha256='a'*64))
        def create():
            return EvidenceCollection(self.root,manifest_path=self.path,manifest_sha256=self.digest,
                                      image_root=self.root,prediction_sources=sources)
        c=create()
        self.assertEqual(c.list_items(disagreement=True)['total'],1)
        self.assertEqual(c.list_items()['summary']['missing_model_evidence'],2)
        sources[1]['checkpoint_sha256']='b'*64
        with self.assertRaises(StorageError): create()
        sources[1]['checkpoint_sha256']='a'*64
        raw=json.loads(sources[1]['path'].read_text());raw['labels']=list(reversed(LABELS))
        sources[1]['path'].write_text(json.dumps(raw)+'\n')
        sources[1]['sha256']=hashlib.sha256(sources[1]['path'].read_bytes()).hexdigest()
        with self.assertRaises(StorageError): create()
