"""Read-only, pinned A17/B17 validation illustrations; never invokes prediction."""
import copy
import hashlib
import json
import re
from pathlib import Path

from leaflab.storage import StorageError
from leaflab.storage.files import read_bytes
from .completed import CompletedStudiesError, strict_json, require, relative, digest, integer, number

TASK='leaflab_flowers102_view_transfer_v1'
MANIFEST_PATH='outputs/final_demo/20261021/cases-manifest.json'
MANIFEST_SHA256='c5158e44865771d1a60e09ddc40fc67451dfa45dec996eed464485d30e13abe9'
IMAGE_ROOT='outputs/datasets/flowers102_official_20261015/images'
NAMES_SHA256='ab5a01c306ee34c15a8b197b40a46f3964972275aba7ec9d7ec55569d19c36a9'
CATEGORIES=('correction','regression','both_correct','both_wrong')
PAIR={
    'baseline':dict(model_id='flowers_fixed:A:17',condition='ordinary',seed=17,selected_epoch=15,
                    checkpoint_sha256='4567916acdc75fb71ab650c79a5c12a4d83fd786c342664f59e88c40b548d41e'),
    'candidate':dict(model_id='flowers_fixed:B:17',condition='view_matched',seed=17,selected_epoch=20,
                     checkpoint_sha256='b61d25a51d2f803040626f876c0a39963330d623939f2016fb82bc7a7fde5cfd')}
INPUTS={
    'baseline':dict(path='outputs/preservation/flowers102_view_transfer_56207047_20261016/retained/run/ordinary-17/validation-predictions.json',
                    sha256='3c8b141f760b789fe6b1add83aa4f9b6325491a12d92a0d044ffe97767543264'),
    'candidate':dict(path='outputs/preservation/flowers102_view_transfer_56207047_20261016/retained/run/view_matched-17/validation-predictions.json',
                     sha256='31f9c5957c50510bda68a6f849ebd8b2b0d73ec921844f88b5908cfde75b0fac'),
    'population':dict(path='outputs/datasets/flowers102_official_20261015/train-val.json',
                      sha256='ec4681eacc89d32de1cb068974afbc20ded26d96ae0376f51e0e7ba51ca569de')}


def probabilities(values,predicted):
    require(type(values) is list and len(values)==102)
    for value in values:number(value,0,1)
    require(abs(sum(values)-1)<1e-5 and predicted==max(range(102),key=values.__getitem__))


def category(a,b):
    return 'both_correct' if a and b else 'regression' if a else 'correction' if b else 'both_wrong'


def validate_manifest(value):
    require(value['schema']=='leaflab_demo_cases_v1' and value['origin']=='saved_study_prediction'
            and value['pair']==PAIR and value['selection']['paired_validation_images']==1020)
    require(value['selection']['order']=='ascending_numeric_image_id_first_available_pinned_image_per_outcome'
            and value['selection']['curated_not_representative'] is True)
    require(set(value['selection']['category_counts'])==set(CATEGORIES)
            and sum(value['selection']['category_counts'].values())==1020)
    for count in value['selection']['category_counts'].values():integer(count,0,1020)
    names=value['class_names']
    if names is not None:
        require(type(names) is list and len(names)==len(set(names))==102 and all(type(n) is str and n for n in names))
        require(hashlib.sha256(json.dumps(names,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()==NAMES_SHA256)
    seen=set()
    for row in value['cases']:
        require(row['category'] in CATEGORIES and row['category'] not in seen)
        seen.add(row['category']);integer(int(row['source_id']),1)
        require(row['id']=='flowers-val-'+row['source_id'] and row['split']=='validation'
                and row['exposure']=='exposed_validation' and row['origin']=='saved_study_prediction')
        integer(row['reference']['class_id'],0,101)
        require(row['reference']['display_name']==(None if names is None else names[row['reference']['class_id']]))
        relative(row['image_path']);require(row['image_path'].startswith(IMAGE_ROOT+'/jpg/'))
        integer(row['image']['bytes'],1,8*1024**2);digest(row['image']['sha256'])
        for side in ('baseline','candidate'):
            output=row[side];integer(output['class_id'],0,101)
            require(output['model']==PAIR[side] and type(output['correct']) is bool
                    and output['correct']==(output['class_id']==row['reference']['class_id']))
            probabilities(output['probabilities'],output['class_id'])
            require(output['display_name']==(None if names is None else names[output['class_id']]))
        require(row['category']==category(row['baseline']['correct'],row['candidate']['correct']))
    require([r['category'] for r in value['cases']]==[c for c in CATEGORIES if c in seen]
            and value['selection']['missing_categories']==[c for c in CATEGORIES if c not in seen])
    for source in value['sources'].values():digest(source['sha256']);integer(source['bytes'],1)
    return value


def build_case_manifest(root,*,source_pins=None):
    """Authenticate saved joins and four image byte pins only; never decode pixels."""
    root=Path(root);sources={};docs={}
    for key,spec in INPUTS.items():
        pin=spec['sha256'] if source_pins is None else source_pins[key]
        try:data=read_bytes(root/spec['path'],16*1024**2,expected=pin)
        except (OSError,StorageError) as error:raise ValueError('Pinned saved-case input is unavailable or changed') from error
        docs[key]=strict_json(data);sources[key]=dict(source_id='flowers_study1_'+key,sha256=pin,bytes=len(data))
    names=None;assets=root/'outputs/final_demo/20261021/demo-assets.json'
    if assets.exists():
        asset_document=strict_json(read_bytes(assets,1024**2));require(asset_document['schema']=='leaflab_demo_assets_v1')
        names=asset_document['flower_names']
        names_raw=json.dumps(names,ensure_ascii=False,separators=(',',':')).encode()
        require(hashlib.sha256(names_raw).hexdigest()==NAMES_SHA256)
        sources['names']=dict(source_id='official_torchvision_0_26_flowers102_ordered_names',sha256=NAMES_SHA256,bytes=len(names_raw))
    population=docs['population'];require(population['num_classes']==102)
    validation=[r for r in population['rows'] if r['split']=='val']
    require(len(validation)==1020 and len({r['image_id'] for r in validation})==1020)
    by_id={r['image_id']:r for r in validation}
    for source in validation:
        integer(source['image_id'],1);integer(source['label'],0,101)
        relative(source['path']);require(re.fullmatch(r'jpg/image_\d{5}\.jpg',source['path']))
        digest(source['sha256']);integer(source['bytes'],1,8*1024**2)
    joined={}
    for side in ('baseline','candidate'):
        document=docs[side];spec=PAIR[side]
        require(document['task_id']==TASK and document['condition']==spec['condition'] and document['seed']==17
                and document['selected_epoch']==spec['selected_epoch'] and document['checkpoint_sha256']==spec['checkpoint_sha256'])
        rows=document['rows'];require(len(rows)==1020 and len({r['image_id'] for r in rows})==1020
                                      and {r['image_id'] for r in rows}==set(by_id))
        for row in rows:
            require(type(row['label']) is int and row['label']==by_id[row['image_id']]['label'])
            integer(row['predicted'],0,101);probabilities(row['probabilities'],row['predicted'])
        joined[side]={r['image_id']:r for r in rows}
    counts={c:0 for c in CATEGORIES};chosen={}
    for identity in sorted(by_id):
        source=by_id[identity];a,b=(joined[k][identity] for k in ('baseline','candidate'))
        ca,cb=a['predicted']==source['label'],b['predicted']==source['label'];kind=category(ca,cb);counts[kind]+=1
        path=IMAGE_ROOT+'/'+source['path']
        if kind in chosen or not (root/path).exists():continue
        # Existing source is pin-bound before any opaque image byte is read.
        image=read_bytes(root/path,8*1024**2,expected=source['sha256'])
        require(len(image)==source['bytes'])
        selected=dict(id='flowers-val-'+str(identity),source_id=str(identity),category=kind,
            origin='saved_study_prediction',split='validation',exposure='exposed_validation',
            reference=dict(class_id=source['label'],display_name=None if names is None else names[source['label']]),image_path=path,
            image=dict(bytes=source['bytes'],sha256=source['sha256']),
            source_provenance=copy.deepcopy(sources))
        for side,row,correct in (('baseline',a,ca),('candidate',b,cb)):
            selected[side]=dict(class_id=row['predicted'],correct=correct,model=copy.deepcopy(PAIR[side]),
                                display_name=None if names is None else names[row['predicted']],
                                probabilities=copy.deepcopy(row['probabilities']))
        chosen[kind]=selected
    value=dict(schema='leaflab_demo_cases_v1',origin='saved_study_prediction',pair=copy.deepcopy(PAIR),sources=sources,
        class_names=names,display_names_status='verified_dataset_display_names' if names is not None else 'unavailable_in_this_saved_projection; explicit zero-based class IDs retained',
        selection=dict(order='ascending_numeric_image_id_first_available_pinned_image_per_outcome',
            pair_rule='fixed_lowest_retained_seed17_not_best_test_or_ensemble',paired_validation_images=1020,
            curated_not_representative=True,category_counts=counts,missing_categories=[c for c in CATEGORIES if c not in chosen]),
        cases=[chosen[c] for c in CATEGORIES if c in chosen])
    return validate_manifest(value)


class DemoCasesService:
    def __init__(self,root,*,test_pin=None):
        self.root=Path(root).absolute();self.expected_sha256=MANIFEST_SHA256 if test_pin is None else test_pin
        self.generated=test_pin is not None;digest(self.expected_sha256)

    def _read(self):
        data=read_bytes(self.root/MANIFEST_PATH,1024**2,expected=self.expected_sha256)
        return validate_manifest(strict_json(data))

    @staticmethod
    def _public(row):
        value={key:copy.deepcopy(row[key]) for key in ('id','source_id','category','origin','split','exposure',
                   'reference','image','baseline','candidate','source_provenance')}
        value['image']['url']='/api/demo/cases/'+value['id']+'/image'
        return value

    def handle(self,method,path,query,body):
        if method!='GET':raise CompletedStudiesError('Saved cases are read-only.',405)
        if type(query) is not dict or query or body is not None:raise CompletedStudiesError('Saved-case GET has no query or body.',400)
        match=re.fullmatch(r'/api/demo/cases(?:/(flowers-val-[1-9][0-9]*)(/image)?)?',path)
        if match is None:raise CompletedStudiesError('Saved-case route not found.',404)
        try:
            document=self._read();selected=None
            if match[1]:
                selected=next((r for r in document['cases'] if r['id']==match[1]),None)
                if selected is None:raise CompletedStudiesError('Saved case not found.',404)
            if match[2]:
                data=read_bytes(self.root/selected['image_path'],8*1024**2,expected=selected['image']['sha256'])
                require(len(data)==selected['image']['bytes'])
                return 200,data,'image/jpeg',{'Cache-Control':'no-store'}
            public=dict(schema='leaflab_demo_cases_v1',status='complete',origin='saved_study_prediction',
                pair=copy.deepcopy(document['pair']),selection=copy.deepcopy(document['selection']),
                display_names_status=document['display_names_status'],sources=copy.deepcopy(document['sources']),
                evidence_kind='generated' if self.generated else 'retained')
            if selected is None:public['cases']=[self._public(r) for r in document['cases']]
            else:public['case']=self._public(selected)
            return 200,public,'application/json',{}
        except CompletedStudiesError:raise
        except (OSError,ValueError,TypeError,KeyError,StorageError,RecursionError,OverflowError):
            return 503,dict(schema='leaflab_demo_cases_v1',status='unavailable',
                reason='Pinned saved-case evidence or image is unavailable; no live fallback was invoked.'),'application/json',{}
