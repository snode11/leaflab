"""Metadata-only source collection. No model imports, fitting, or archive reads."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path, PurePosixPath

from leaflab.inference.contracts import LABELS, PredictionResult, canonical
from leaflab.storage.errors import StorageError, require, sanitized
from leaflab.storage.files import read_bytes, safe_path
from leaflab.storage.images import inspect_image, MAX_IMAGE

SOURCE_PATH = 'outputs/leaf_reference/deployment_20260924/provenance/source.json'
SOURCE_SHA = '100c98efa6f0a5bdc928064e3f484945c971e8c4f0af4d94c689cb429be3a14f'
IMAGE_ROOT = 'outputs/rental/tomato_image_pair_20260917/data/prepared_image_pair_v2'
SMOKE_ROOT = 'outputs/leaf_adaptation/core_workflow_main_20260927'
SMOKE_PINS = {
    'compact': ('52f387c843d72af52ec73d1b4ff6f85249dcd89c3309ffcfc9523bc211103921',
                '5a0f8576e6f066a4fb704de012b51f1a244c0bfed81474d12f0ad783d1431572',
                'cf9f5767562bd2bebb16b0c7315a21b63b4d18c95cd72d7b6f3c88273f7043ad'),
    'dino': ('60bc61b616a0bcccab7b52153c24c25340d71d545b8979de19a6add6a53c0f81',
             '385e69d08d2ff2185bf3911bc5d626924bb6a89a1b0a2249ad73dc55f8eba53c',
             '316147c9fcc06f9eaaec3e3bb840b10f0faae86311652267b32938ef84782da6')}


def opaque(kind, value):
    return hashlib.sha256((kind+'\0'+value).encode()).hexdigest()[:32]


def document(raw):
    def unique(pairs):
        result={}
        for key,value in pairs:
            require(key not in result,'Duplicate evidence field.','integrity')
            result[key]=value
        return result
    return json.loads(raw,object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))


class EvidenceCollection:
    @sanitized
    def __init__(self, legacy_root, store=None, *, manifest_path=None, manifest_sha256=None,
                 image_root=None, prediction_sources=None):
        self.legacy_root=safe_path(Path(legacy_root).absolute())
        self.store=store
        default=manifest_path is None
        path=self.legacy_root/SOURCE_PATH if default else Path(manifest_path)
        self.manifest_sha256=SOURCE_SHA if default else manifest_sha256
        require(type(self.manifest_sha256) is str and len(self.manifest_sha256)==64,
                'Pinned collection manifest required.')
        manifest=document(read_bytes(path,8*1024**2,self.manifest_sha256))
        require(manifest.get('labels')==list(LABELS) and manifest.get('synthetic') is False
                and type(manifest.get('items')) is list,'Admitted leaf manifest required.','integrity')
        self.image_root=safe_path(self.legacy_root/IMAGE_ROOT if image_root is None else Path(image_root))
        self._records={}
        seen=set()
        for row in manifest['items']:
            require(type(row) is dict and all(type(row.get(k)) is str and row[k]
                for k in ('image_id','image_path','image_sha256','group_id','dataset_id','split','label_id')),
                'Invalid collection record.','integrity')
            require(row['image_id'] not in seen and row['eligibility']=='leaf'
                and row['label_id'] in LABELS and len(row['image_sha256'])==64
                and all(c in '0123456789abcdef' for c in row['image_sha256']),
                'Invalid or duplicate collection authority.','integrity')
            seen.add(row['image_id'])
            relative=PurePosixPath(row['image_path'])
            require(not relative.is_absolute() and '..' not in relative.parts
                    and '\\' not in row['image_path'] and str(relative)==row['image_path'],
                    'Invalid admitted image path.','unsafe_path')
            if default and row['split']!='train':
                continue
            key=opaque('source',row['image_id']+'\0'+row['image_sha256'])
            self._records[key]=deepcopy(row)
        require(not default or len(self._records)==580,'Exact 580 source-training images required.','integrity')
        self._predictions={}
        self.availability={'collection':'available','scope':'source_training_only' if default else 'explicit_manifest',
            'manifest_sha256':self.manifest_sha256,'models':{}}
        if prediction_sources is None:
            prediction_sources=[dict(model=model,path=self.legacy_root/SMOKE_ROOT/f'smoke_{model}'/'predictions.jsonl',
                sha256=pins[0],summary_path=self.legacy_root/SMOKE_ROOT/f'smoke_{model}'/'summary.json',
                summary_sha256=pins[1],checkpoint_sha256=pins[2]) for model,pins in SMOKE_PINS.items()]
        for source in prediction_sources:
            model=source['model']
            require(model in SMOKE_PINS,'Invalid recorded model.')
            if not Path(source['path']).exists() or not Path(source['summary_path']).exists():
                self.availability['models'][model]='missing'
                continue
            summary=document(read_bytes(source['summary_path'],1024**2,source['summary_sha256']))
            require(summary.get('model')==model and summary.get('labels')==list(LABELS)
                and summary.get('complete') is True and summary['identity']['checkpoint_sha256']==source['checkpoint_sha256'],
                'Recorded prediction identity conflicts.','integrity')
            raw=read_bytes(source['path'],8*1024**2,source['sha256'])
            for line in raw.splitlines():
                row=document(line)
                require(row.get('labels')==list(LABELS),'Recorded label order conflicts.','integrity')
                identity=dict(summary['identity'],model=model)
                try:
                    pred=PredictionResult(model,row['sha256'],row['status'],tuple(row['probabilities']),
                        row['predicted_label'],canonical(identity)).to_dict()
                except (KeyError,TypeError,ValueError,RuntimeError) as exc:
                    raise StorageError('Invalid recorded prediction.','integrity') from exc
                key=(model,pred['image_sha256'])
                require(key not in self._predictions,'Duplicate recorded output.','integrity')
                self._predictions[key]=dict(model_id=model,model_name='Compact' if model=='compact' else 'DINO B',
                    predicted_label=pred['predicted_label'],probabilities=pred['probabilities'],labels=list(LABELS),
                    provenance=dict(identity=identity,predictions_sha256=source['sha256'],
                        summary_sha256=source['summary_sha256'],run_id='source-smoke-20260927',
                        scope='retained_single_source_image_not_accuracy_estimate'))
            self.availability['models'][model]='available'

    def _all(self):
        rows=dict(self._records)
        if self.store is not None:
            for case in self.store.list_cases():
                for image in self.store.get_case(case['id'])['images']:
                    key=opaque('saved',image['id'])
                    rows[key]=dict(image_id=image['id'],image_sha256=image['sha256'],group_id=None,
                        dataset_id='saved_case',split='user_supplied',label_id=None,
                        case_id=case['id'],retained_original=image['retained_original'])
        return rows

    def _record(self,item_id):
        require(type(item_id) is str and len(item_id)==32 and all(c in '0123456789abcdef' for c in item_id),
                'Invalid evidence identity.','not_found')
        row=self._all().get(item_id)
        require(row is not None,'Evidence image was not found.','not_found')
        return row

    def _public(self,key,row):
        predictions=[]
        if row['dataset_id']!='saved_case':
            predictions=[deepcopy(self._predictions[(m,row['image_sha256'])]) for m in ('compact','dino')
                         if (m,row['image_sha256']) in self._predictions]
        disagreement=(predictions[0]['predicted_label']!=predictions[1]['predicted_label']) if len(predictions)==2 else None
        reasons=['model_disagreement'] if disagreement else (['missing_model_evidence'] if disagreement is None else [])
        return dict(id=key,title='Source leaf '+key[:8] if row['dataset_id']!='saved_case' else 'Saved leaf '+key[:8],
            source=row['dataset_id'],split=row['split'],dataset_label=row['label_id'],label_id=row['label_id'],
            image_sha256=row['image_sha256'],group_id=row['group_id'],predictions=predictions,
            disagreement=disagreement,reasons=reasons,review_status='pending',
            preview_url=f'/api/evidence/items/{key}/preview',
            provenance=dict(manifest_sha256=self.manifest_sha256 if row['dataset_id']!='saved_case' else None,
                            kind='admitted_source' if row['dataset_id']!='saved_case' else 'saved_case'))

    @sanitized
    def list_items(self,*,query='',source=None,split=None,disagreement=None,offset=0,limit=30):
        require(type(query) is str and len(query)<=512 and type(offset) is int and offset>=0
                and type(limit) is int and 1<=limit<=100 and (disagreement is None or type(disagreement) is bool)
                and (source is None or type(source) is str) and (split is None or type(split) is str),
                'Invalid collection filter.')
        all_items=[self._public(k,r) for k,r in sorted(self._all().items())]
        items=[r for r in all_items if (source is None or r['source']==source)
            and (split is None or r['split']==split) and (disagreement is None or r['disagreement'] is disagreement)
            and query.casefold() in ' '.join(str(r[k] or '') for k in ('id','title','source','split','label_id')).casefold()]
        return dict(items=items[offset:offset+limit],total=len(items),offset=offset,limit=limit,
            summary=dict(total=len(all_items),disagreements=sum(r['disagreement'] is True for r in all_items),
                         missing_model_evidence=sum(r['disagreement'] is None for r in all_items)),
            availability=deepcopy(self.availability))

    @sanitized
    def get_item(self,item_id):
        return self._public(item_id,self._record(item_id))

    @sanitized
    def query_identity(self,item_id):
        row=self._record(item_id)
        return dict(query_image_id=row['image_id'],query_group=row['group_id'],input_sha256=row['image_sha256'])

    @sanitized
    def read_image(self,item_id):
        row=self._record(item_id)
        if row['dataset_id']=='saved_case':
            return self.store.read_image(row['image_id'])
        return read_bytes(self.image_root/row['image_path'],MAX_IMAGE,row['image_sha256'])

    @sanitized
    def preview(self,item_id):
        return inspect_image(self.read_image(item_id))[3]
