"""Read retained small authorities; freeze metadata without image/model reads."""
from dataclasses import dataclass
import ast
from importlib.metadata import version
import json
from pathlib import Path
import platform

from leaflab.inference.contracts import LABELS,canonical
from leaflab.storage.files import read_bytes,regular,safe_path,directory,write_blob
from leaflab.storage.errors import StorageError
from .validation_inputs import require,sha,decode,compose_eligibility,freeze_panel

PREP='outputs/selective_prediction/preparation_20261008/'
COHORT='outputs/rental/tomato_image_pair_20260917/data/prepared_image_pair_v2/'
PATHS=dict(admission=PREP+'candidate_admission.json',bindings=PREP+'producer_bindings.json',
    ledger=PREP+'resolution_ledger.json',adjudication=PREP+'group_adjudication.json',
    inventory='outputs/leaf_reference/preparation/inventory.json',
    eligibility='outputs/leaf_reference/preparation/non_leaf_review_20260922/eligibility.json',
    source_manifest='outputs/leaf_refinement/prepared_20260924/inputs/source.json',
    source_rows=COHORT+'curator/source_rows.json',rights=COHORT+'source_admission.json',cohort=COHORT+'cohort.json')
PROTOCOL='docs/superpowers/specs/2026-10-08-selective-prediction-validation-protocol.md'
CODE_FILES=('cross_source_train.py','cross_source_data.py','cross_source_model.py','challenger.py',
    'challenger_train.py','investigator.py','investigator_gpu_train.py','relative_train.py','data.py','train.py')
METADATA_FIELDS=('schema_version','method_id','complete','synthetic','arm','fold','labels','config',
    'source_manifest_sha256','source_items_sha256','fit_items_sha256','held_items_sha256','fit_image_ids',
    'held_image_ids','fold_assignments_sha256','encoder_sha256','code_sha256s','parameter_count',
    'total_parameters','model_seed','batch_schedule_sha256','environment')
NORMALIZED_SOURCE_SCHEME='single-literal-compatibility-admissions-empty-v1'


def normalized_compatibility_source_sha256(raw):
    """Only the issued literal is excluded; all executable source bytes remain bound."""
    try:tree=ast.parse(raw)
    except (SyntaxError,UnicodeError):raise ValueError('compatibility_source_shape') from None
    assignments=[n for n in tree.body if isinstance(n,ast.Assign) and
                 any(isinstance(t,ast.Name) and t.id=='COMPATIBILITY_ADMISSIONS' for t in n.targets)]
    stores=[n for n in ast.walk(tree) if isinstance(n,ast.Name) and n.id=='COMPATIBILITY_ADMISSIONS'
            and isinstance(n.ctx,ast.Store)]
    require(len(assignments)==len(stores)==1,'compatibility_source_shape')
    node=assignments[0]
    require(len(node.targets)==1 and isinstance(node.value,ast.Tuple),'compatibility_source_shape')
    for element in node.value.elts:
        require(isinstance(element,ast.Constant) and type(element.value) is str,'literal_admission_required')
        value=decode(element.value)
        require(type(value) is dict and canonical(value)==element.value,'canonical_admission_required')
    lines=raw.splitlines(keepends=True)
    start=sum(map(len,lines[:node.lineno-1]))+node.col_offset
    end=sum(map(len,lines[:node.end_lineno-1]))+node.end_col_offset
    return sha(raw[:start]+b'COMPATIBILITY_ADMISSIONS=()'+raw[end:])


def _read(path,limit=8*2**20,expected=None):
    try:
        return read_bytes(path,limit,expected)
    except (StorageError,OSError):
        raise ValueError('native_metadata_integrity') from None


def _path(root,name):
    require(type(name) is str and name and not Path(name).is_absolute() and '..' not in Path(name).parts,
            'relative_retained_path')
    return safe_path(root/name)


def scope_pins(root):
    from leaflab.assistant.retrieval_assets import admit_assets
    value=admit_assets(root)  # Stat checkpoint; only small config/BPE bytes.
    pins={k:v for k,v in value.items() if k!='checkpoint'}
    pins['source_sha256']={name:sha(_read(root/'src/leaflab/assistant'/name))
                          for name in ('retrieval.py','retrieval_assets.py')}
    return pins


def runtime_pins():
    return dict(python=platform.python_version(),packages={n:version(n) for n in
        ('torch','torchvision','open-clip-torch','Pillow','numpy','ftfy','regex','timm')},
        device='cpu',precision='float32',batch_size=1,threads=2)


def _index(rows):
    require(type(rows) is list and all(type(r) is dict and type(r.get('image_id')) is str for r in rows))
    result={r['image_id']:r for r in rows}
    require(len(result)==len(rows),'duplicate_retained_id')
    return result


@dataclass(frozen=True)
class NativePreparation:
    panel: object
    bindings_json: str
    image_root: str
    compatibility_ids: tuple[str,...]
    input_sha256: str


def prepare_native_inputs(legacy_root):
    root=Path(legacy_root)
    require(root.is_absolute() and root.resolve()==root and root.is_dir(),'real_retained_root')
    raw={k:_read(_path(root,v)) for k,v in PATHS.items()}
    documents={k:decode(v) for k,v in raw.items()}
    pins={k:sha(v) for k,v in raw.items()}
    protocol=root/PROTOCOL
    # Fixtures use a scalar text authority; production reads the exact retained protocol.
    pins['protocol']=sha(_read(protocol))
    inventory=documents['inventory']; admission=documents['admission']; eligibility=documents['eligibility']
    items=_index(inventory['items']); source=_index(documents['source_rows'])
    cohort=_index(documents['cohort']['records'])
    require(len(items)==1734 and set(items)==set(source)==set(cohort),'full_original_parent')
    require(inventory['synthetic'] is False and inventory['labels']==list(LABELS)
            and inventory['source_cohort_sha256']==pins['cohort'])
    require(admission['provenance']['recorded_parent_sha256']==pins['inventory']
            and admission['provenance']['recorded_cohort_sha256']==pins['cohort'])
    require(eligibility['coverage_confirmed'] is True and eligibility['confirmation_provenance']
            and eligibility['identity']['inventory_sha256']==pins['inventory']
            and len(set(eligibility['excluded_image_ids']))==76,'human_scope_reference')
    rights=documents['rights'];inherited=admission['rights']
    basis='Pinned publisher licence declarations with attribution and the prior recovery decision; private noncommercial project work only.'
    require(rights['status']==inherited['status']=='main_integrated_private_local_use'
            and rights['records_after_screen']==inherited['local_use_cleared_rows']==1734
            and rights['source_use_basis']==inherited['source_use_basis']==basis
            and rights['authority']==inherited['authority']
            and inherited['authority_path']==PATHS['rights']
            and inherited['curator_source_rows']==PATHS['source_rows']
            and inherited['cohort_admission']==documents['cohort']['admission']
            and all(inherited['cohort_admission'][key] is True for key in
                ('rights_reviewed','historical_and_duplicate_audit_complete','whole_photo_labels_reviewed'))
            and all(rights[key] is False and inherited[key] is False for key in
                ('api_upload_authorized','cloud_upload_authorized','public_redistribution_authorized')),
            'retained_local_rights')
    unknown=[]
    for identity,item in items.items():
        original=source[identity]
        require(original.get('local_use_cleared') is True and original.get('rights_scope'),'row_local_rights')
        if not original.get('source_revision') or not original.get('release_license'):
            require(original['dataset_id']=='plantvillage' and original.get('source_revision') is None
                    and original.get('release_license') is None
                    and original['rights_scope']=='private noncommercial academic preparation; no upload or redistribution grant'
                    and original.get('local_use_basis')=='source_admission.json in the prepared cohort','row_local_rights')
            unknown.append(identity)  # Preserve historical unknowns under the recorded parent basis.
        require(all(original[k]==item[k] for k in ('dataset_id','label_id','split','group_id')),'source_join_changed')
        require(all(cohort[identity][k]==item[k] for k in
            ('dataset_id','label_id','split','group_id','image_sha256','image_path')),'prepared_join_changed')
    require(not unknown or len(unknown)==545,'recorded_plantvillage_unknowns')
    image_root=Path(inventory['image_root'])
    require(image_root.is_absolute() and image_root.resolve()==image_root and image_root.is_dir())
    for item in items.values():
        try:regular(_path(image_root,item['image_path']))  # Stat only; no image hashing/decoding.
        except (StorageError,OSError):raise ValueError('prepared_image_locator') from None
    codes={n:sha(_read(root/'experiments/leaf_reference'/n)) for n in CODE_FILES}
    held=[];folds=[];held_pins={};receipt_pins={};checkpoint_pins={}
    supported={r['image_id'] for r in admission['records'] if r['role']=='supported-development-candidate'}
    require(len(supported)==580)
    fitted=_index(documents['source_manifest']['items'])
    require({i for i,r in fitted.items() if r['split']=='train'}==supported,'original_fitted_source')
    for item in fitted.values():
        require(all(item[k]==items[item['image_id']][k] for k in
            ('dataset_id','group_id','label_id','split','image_path','image_sha256')),'fitted_item_changed')
    family=documents['bindings']['folds']
    require(len(family)==3 and {f['fold'] for f in family}=={0,1,2})
    for binding in sorted(family,key=lambda f:f['fold']):
        f=binding['fold']; receipt_raw=_read(_path(root,binding['receipt_path']),128*2**10)
        receipt=decode(receipt_raw);cp=binding['checkpoint']
        require(receipt['complete'] is True and receipt['synthetic'] is False
                and receipt['method_id']=='leaf_cross_source_fit_v1' and receipt['arm']=='cross_source'
                and receipt['fold']==f and receipt['model_seed']==20260926+f
                and receipt['labels']==list(LABELS) and receipt['code_sha256s']==codes
                and receipt['config']['image_size']==224 and receipt['config']['threads']==2
                and receipt['source_manifest_sha256']==pins['source_manifest'],'original_fold_metadata')
        require(receipt['selected_checkpoint_sha256']==cp['recorded_sha256']==receipt['outputs']['selected.pt']
                and receipt['checkpoint_bytes']==cp['bytes'],'fold_checkpoint_pin')
        checkpoint=_path(root,cp['path'])
        require(regular(checkpoint).st_size==cp['bytes'],'fold_checkpoint_size')
        stream=binding['held_streams'][0]
        held_raw=_read(_path(root,stream['path']),512*2**10,stream['recorded_sha256'])
        require(sha(held_raw)==receipt['outputs']['held_predictions.jsonl'] and len(held_raw)==stream['bytes'])
        rows=[decode(line) for line in held_raw.splitlines()]
        require(len(rows)==[197,193,190][f] and {r['image_id'] for r in rows}==set(binding['held_ids'])
                ==set(receipt['held_image_ids']) and set(receipt['fit_image_ids'])==supported-set(binding['held_ids']))
        held.extend(rows)
        metadata={k:receipt[k] for k in METADATA_FIELDS}
        metadata['checkpoint_sha256']=cp['recorded_sha256']
        folds.append(dict(fold=f,checkpoint_path=str(checkpoint),metadata=metadata))
        held_pins[str(f)]=sha(held_raw);receipt_pins[str(f)]=sha(receipt_raw);checkpoint_pins[str(f)]=cp['recorded_sha256']
    eligible=compose_eligibility(**{k:documents[k] for k in ('admission','bindings','ledger','adjudication')})
    records={r['image_id']:r for r in admission['records']}
    candidates=[c for c in admission['known_components'] if set(c['unsupported_ids'])&set(eligible['eligible_ids'])]
    ordered=sorted(candidates,key=lambda c:(sha(('selective_u_order_v1\0'+c['component_id']).encode()),c['component_id']))[:60]
    selected=[]
    for c in ordered:
        representatives=sorted(set(c['unsupported_ids'])&set(eligible['eligible_ids']))
        inherited={records[i]['held_fold'] for i in c['supported_ids']}
        require(len(inherited)<=1)
        fold=next(iter(inherited)) if inherited else int(sha(('selective_u_fold_v1\0'+c['component_id']).encode()),16)%3
        selected.append(dict(sample_id=representatives[0],component_id=c['component_id'],fold=fold))
    require(selected,'no_compatibility_candidates')
    runner={name:sha(_read(Path(__file__).with_name(name))) for name in
            ('native_inputs.py','validation_inputs.py','validation_runner.py','fold_adapter.py')}
    runner['native_compatibility.py']=normalized_compatibility_source_sha256(
        _read(Path(__file__).with_name('native_compatibility.py')))
    packages=runtime_pins();scope=scope_pins(root)
    producer_pins=dict(runtime_pins=packages,held_stream_sha256s=held_pins,fold_receipt_sha256s=receipt_pins,
        fold_checkpoint_pins=checkpoint_pins,producer_source_sha256s=codes,runner_source_sha256s=runner)
    panel=freeze_panel(documents=documents,held_rows=held,selected_u=selected,input_sha256s=pins,
                       generated=False,producer_pins=producer_pins)
    ids=tuple(min(x['sample_id'] for x in selected if x['fold']==f) for f in sorted({x['fold'] for x in selected}))
    binding_json=canonical(dict(legacy_root=str(root),image_root=str(image_root),folds=folds,scope=scope,
        runtime=packages,compatibility_ids=list(ids),input_sha256s=pins,source_rows_sha256=pins['source_rows'],
        runner_source_identity_scheme={name:NORMALIZED_SOURCE_SCHEME if name=='native_compatibility.py'
                                      else 'raw-sha256' for name in runner}))
    digest=sha((panel.input_json+'\n'+binding_json).encode())
    return NativePreparation(panel,binding_json,str(image_root),ids,digest)


def write_preparation(root,preparation):
    root=Path(root);directory(root,create=True)
    data={'inputs.json':(preparation.panel.input_json+'\n').encode(),
          'bindings.json':(preparation.bindings_json+'\n').encode()}
    manifest=dict(artifact_kind='selective-native-preparation',input_sha256=preparation.input_sha256,
                  scientific_execution=False,output_hashes={k:sha(v) for k,v in data.items()},
                  output_bytes={k:len(v) for k,v in data.items()})
    for name,raw in data.items():write_blob(root/name,raw)
    write_blob(root/'manifest.json',(canonical(manifest)+'\n').encode())
    return manifest


def load_preparation(root,legacy_root):
    root=Path(root);directory(root)
    require({p.name for p in root.iterdir()}=={'inputs.json','bindings.json','manifest.json'})
    manifest=decode(_read(root/'manifest.json',65536))
    require(manifest['artifact_kind']=='selective-native-preparation' and manifest['scientific_execution'] is False)
    for name in ('inputs.json','bindings.json'):
        require(len(_read(root/name,8*2**20,manifest['output_hashes'][name]))==manifest['output_bytes'][name])
    current=prepare_native_inputs(legacy_root)
    require(manifest['input_sha256']==current.input_sha256
            and _read(root/'inputs.json')==(current.panel.input_json+'\n').encode()
            and _read(root/'bindings.json')==(current.bindings_json+'\n').encode(),'native_preparation_changed')
    return current
