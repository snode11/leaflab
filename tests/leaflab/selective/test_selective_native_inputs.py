"""Original-shaped scalar metadata; no real asset/image/runtime access."""
import json
from pathlib import Path
import pytest
from tests.leaflab._support.selective_validation_generated import full_documents
from leaflab.selective.native_inputs import (
    PATHS,PROTOCOL,METADATA_FIELDS,CODE_FILES,prepare_native_inputs,write_preparation,load_preparation)
from leaflab.selective.validation_inputs import sha
from leaflab.inference.contracts import LABELS


def put(root,name,value):
    path=root/name;path.parent.mkdir(parents=True,exist_ok=True)
    raw=(json.dumps(value,sort_keys=True)+'\n').encode();path.write_bytes(raw)
    return sha(raw)


@pytest.fixture
def native_tree(tmp_path,monkeypatch):
    root=(tmp_path/'retained').resolve();root.mkdir()
    docs,held=full_documents()
    put(root,PROTOCOL,dict(fixed_protocol=True))
    items=docs['inventory']['items']
    for i in range(1078):
        item=dict(items[0],image_id=f'generated:outside{i}',image_path=f'outside{i}.jpg',
                  split='validation' if i<138 else 'external',
                  dataset_id='plantvillage' if i<545 else items[0]['dataset_id'])
        items.append(item)
        docs['admission']['records'].append(dict(image_id=item['image_id'],role='exposed-comparison',
            status='out-of-study',component_id='generated:outside',held_fold=None))
    image_root=root/'photos';image_root.mkdir()
    for item in items:
        (image_root/item['image_path']).write_bytes(item['image_id'].encode())
    cohort_admission=dict(rights_reviewed=True,historical_and_duplicate_audit_complete=True,
                          whole_photo_labels_reviewed=True)
    cohort_sha=put(root,PATHS['cohort'],dict(records=[dict(x) for x in items],synthetic=False,
                                          admission=cohort_admission))
    inventory=dict(items=items,image_root=str(image_root),labels=list(LABELS),synthetic=False,
                   source_cohort_sha256=cohort_sha)
    inventory_sha=put(root,PATHS['inventory'],inventory)
    source_sha=put(root,PATHS['source_manifest'],dict(items=[dict(x) for x in items
        if x['image_id'] in {r['image_id'] for r in held} or x['split']=='validation'],labels=list(LABELS),synthetic=False))
    eligibility=dict(docs['eligibility'],coverage_confirmed=True,confirmation_provenance='recorded human review',
                     identity=dict(inventory_sha256=inventory_sha))
    put(root,PATHS['eligibility'],eligibility)
    basis='Pinned publisher licence declarations with attribution and the prior recovery decision; private noncommercial project work only.'
    put(root,PATHS['rights'],dict(status='main_integrated_private_local_use',records_after_screen=1734,
        source_use_basis=basis,authority='recorded parent authority',api_upload_authorized=False,
        cloud_upload_authorized=False,public_redistribution_authorized=False))
    docs['admission']['rights']=dict(status='main_integrated_private_local_use',authority='recorded parent authority',
        source_use_basis=basis,authority_path=PATHS['rights'],curator_source_rows=PATHS['source_rows'],
        local_use_cleared_rows=1734,cohort_admission=cohort_admission,
        api_upload_authorized=False,cloud_upload_authorized=False,public_redistribution_authorized=False)
    put(root,PATHS['source_rows'],[dict(x,local_use_cleared=True,source_revision='fixed',
        release_license='retained licence',rights_scope='private noncommercial academic preparation; no upload or redistribution grant',
        local_use_basis='source_admission.json in the prepared cohort',image_sha256=sha(b'raw-origin')) for x in items])
    docs['admission']['provenance']=dict(recorded_parent_sha256=inventory_sha,recorded_cohort_sha256=cohort_sha)
    codes={}
    for name in CODE_FILES:
        p=root/'experiments/leaf_reference'/name;p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text('# original-shaped source fixture\n');codes[name]=sha(p.read_bytes())
    for fold in docs['bindings']['folds']:
        f=fold['fold']; selected=root/f'fold-{f}/selected.pt';selected.parent.mkdir()
        selected.write_bytes(b'not a tensor')
        held_path=f'held-{f}.jsonl'
        raw=b''.join((json.dumps(r,sort_keys=True)+'\n').encode() for r in held if r['fold']==f)
        (root/held_path).write_bytes(raw)
        meta={key:sha(key.encode()) for key in METADATA_FIELDS}
        meta.update(schema_version=1,method_id='leaf_cross_source_fit_v1',complete=True,synthetic=False,
            arm='cross_source',fold=f,labels=list(LABELS),model_seed=20260926+f,
            source_manifest_sha256=source_sha,code_sha256s=codes,
            fit_image_ids=[r['image_id'] for r in held if r['fold']!=f],held_image_ids=fold['held_ids'],
            config=dict(image_size=224,device='cuda',seed=20260926,threads=2),environment=dict(device='cuda'))
        receipt=dict(meta,outputs={'selected.pt':sha(selected.read_bytes()),'held_predictions.jsonl':sha(raw)},
            selected_checkpoint_sha256=sha(selected.read_bytes()),checkpoint_bytes=selected.stat().st_size,
            elapsed_seconds=1,prediction_seconds=1,prediction_timing_scope='historical')
        receipt_path=f'fold-{f}/receipt.json';put(root,receipt_path,receipt)
        fold.update(receipt_path=receipt_path,checkpoint=dict(path=f'fold-{f}/selected.pt',
            recorded_sha256=receipt['selected_checkpoint_sha256'],bytes=receipt['checkpoint_bytes']),
            held_streams=[dict(path=held_path,recorded_sha256=sha(raw),rows=len(fold['held_ids']),bytes=len(raw))])
    for key in ('admission','bindings','ledger','adjudication'):
        put(root,PATHS[key],docs[key])
    monkeypatch.setattr('leaflab.selective.native_inputs.scope_pins',lambda r:dict(
        checkpoint_sha256=sha(b'fake clip'),checkpoint_bytes=10,config_sha256=sha(b'config'),
        bpe_sha256=sha(b'bpe')))
    return root


def test_authenticated_full_preparation_and_exact_immutable_reopen(native_tree,tmp_path,monkeypatch):
    import leaflab.selective.native_inputs as module
    read=module.read_bytes
    def guarded(path,*args,**kwargs):
        assert Path(path).suffix not in ('.pt','.bin','.jpg')
        return read(path,*args,**kwargs)
    monkeypatch.setattr(module,'read_bytes',guarded)
    p=prepare_native_inputs(native_tree)
    assert len(p.panel.rows)==640 and not p.panel.generated
    assert sum(r.scope=='U' for r in p.panel.rows)==60
    by_id={r.sample_id:r for r in p.panel.rows}
    assert [by_id[x].fold for x in p.compatibility_ids]==[0,1,2]
    assert all(r.true_label is None for r in p.panel.rows if r.scope=='U')
    bindings=json.loads(p.bindings_json)['folds']
    assert all(x['metadata']['config']['device']=='cuda' for x in bindings)
    assert all('outputs' not in x['metadata'] and 'checkpoint_sha256' in x['metadata'] for x in bindings)
    out=tmp_path/'prepared';write_preparation(out,p)
    before={x.name:x.read_bytes() for x in out.iterdir()}
    assert load_preparation(out,native_tree)==p
    assert before=={x.name:x.read_bytes() for x in out.iterdir()}


@pytest.mark.parametrize('mutation',['held','receipt_pin','right','reference','source','path','code'])
def test_preparation_refuses_changed_authority(native_tree,mutation):
    if mutation=='held':
        with (native_tree/'held-0.jsonl').open('ab') as stream:stream.write(b'\n')
    elif mutation=='receipt_pin':
        path=native_tree/'fold-0/receipt.json';r=json.loads(path.read_bytes());r['model_seed']=0;put(native_tree,str(path.relative_to(native_tree)),r)
    elif mutation=='code':
        (native_tree/'experiments/leaf_reference'/CODE_FILES[0]).write_text('changed')
    else:
        key={'right':'source_rows','reference':'eligibility','source':'source_manifest','path':'inventory'}[mutation]
        r=json.loads((native_tree/PATHS[key]).read_bytes())
        if mutation=='right':r[0]['local_use_cleared']=False
        elif mutation=='reference':r['coverage_confirmed']=False
        elif mutation=='source':r['items'].pop()
        else:r['items'][0]['image_path']='../escape.jpg'
        put(native_tree,PATHS[key],r)
    with pytest.raises(ValueError):prepare_native_inputs(native_tree)


@pytest.mark.parametrize('mutation',['scope','row_basis','cohort_admission'])
def test_unknown_plantvillage_exact_parent_relationship(native_tree,mutation):
    rows=json.loads((native_tree/PATHS['source_rows']).read_bytes())
    for row in rows:
        if row['dataset_id']=='plantvillage':row.update(source_revision=None,release_license=None)
    row=next(r for r in rows if r['dataset_id']=='plantvillage')
    if mutation=='scope':row['rights_scope']='nonempty but different grant'
    elif mutation=='row_basis':row['local_use_basis']='nonempty but different authority'
    else:
        admission=json.loads((native_tree/PATHS['admission']).read_bytes())
        admission['rights']['cohort_admission']['unrecorded_extra']='different'
        put(native_tree,PATHS['admission'],admission)
    put(native_tree,PATHS['source_rows'],rows)
    with pytest.raises(ValueError):prepare_native_inputs(native_tree)


def test_fitted_source_is_original_receipt_bound_input_not_leaf_only_inventory():
    assert PATHS['source_manifest']=='outputs/leaf_refinement/prepared_20260924/inputs/source.json'


def test_preserved_private_parent_basis_allows_only_recorded_plantvillage_unknowns(native_tree):
    rows=json.loads((native_tree/PATHS['source_rows']).read_bytes())
    parent=json.loads((native_tree/PATHS['inventory']).read_bytes())
    # Real-shaped parent has exactly545 PlantVillage rows with unknown historical fields.
    affected=[r for r in rows if r['dataset_id']=='plantvillage']
    assert len(affected)==545
    for row in affected:row.update(source_revision=None,release_license=None)
    put(native_tree,PATHS['source_rows'],rows)
    result=prepare_native_inputs(native_tree)
    assert len(result.panel.rows)==640
    assert json.loads((native_tree/PATHS['source_rows']).read_bytes())==rows
    assert json.loads((native_tree/PATHS['inventory']).read_bytes())==parent


def test_independent_fixed_u_order_representatives_and_original_source_roles(native_tree):
    import hashlib
    p=prepare_native_inputs(native_tree)
    admission=json.loads((native_tree/PATHS['admission']).read_bytes())
    components=[c for c in admission['known_components'] if c['unsupported_ids']]
    ordered=sorted(components,key=lambda c:(hashlib.sha256(
        b'selective_u_order_v1\0'+c['component_id'].encode()).hexdigest(),c['component_id']))[:60]
    by_id={r['image_id']:r for r in admission['records']}
    expected={}
    for c in ordered:
        fold=by_id[c['supported_ids'][0]]['held_fold'] if c['supported_ids'] else int(
            hashlib.sha256(b'selective_u_fold_v1\0'+c['component_id'].encode()).hexdigest(),16)%3
        expected[min(c['unsupported_ids'])]=(c['component_id'],fold)
    actual={r.sample_id:(r.component_id,r.fold) for r in p.panel.rows if r.scope=='U'}
    assert actual==expected
    assert p.compatibility_ids==tuple(min(i for i,(_,fold) in expected.items() if fold==f) for f in range(3))
    original=json.loads((native_tree/PATHS['source_manifest']).read_bytes())['items']
    assert len(original)==718 and sum(r['split']=='validation' for r in original)==138
    assert not {r['image_id'] for r in original if r['split']=='validation'} & {r.sample_id for r in p.panel.rows}


@pytest.mark.parametrize('mutation',['basis','rights_review','upload','missing_other_source'])
def test_parent_rights_unknown_representation_cannot_relax_other_authority(native_tree,mutation):
    if mutation=='missing_other_source':
        rows=json.loads((native_tree/PATHS['source_rows']).read_bytes())
        row=next(r for r in rows if r['dataset_id']!='plantvillage');row['release_license']=None
        put(native_tree,PATHS['source_rows'],rows)
    else:
        rights=json.loads((native_tree/PATHS['admission']).read_bytes())
        if mutation=='basis':rights['rights']['source_use_basis']='changed'
        elif mutation=='rights_review':rights['rights']['cohort_admission']['rights_reviewed']=False
        else:rights['rights']['api_upload_authorized']=True
        put(native_tree,PATHS['admission'],rights)
    with pytest.raises(ValueError):prepare_native_inputs(native_tree)


def test_only_literal_issuance_is_excluded_from_named_source_identity():
    from leaflab.selective.native_inputs import normalized_compatibility_source_sha256
    raw=b'"""unchanged code"""\nCOMPATIBILITY_ADMISSIONS=()\ndef work():return 1\n'
    record='{"operator":"generated-only"}'
    issued=raw.replace(b'COMPATIBILITY_ADMISSIONS=()',('COMPATIBILITY_ADMISSIONS=('+repr(record)+',)').encode())
    assert normalized_compatibility_source_sha256(raw)==normalized_compatibility_source_sha256(issued)
    assert normalized_compatibility_source_sha256(raw)!=normalized_compatibility_source_sha256(raw.replace(b'return 1',b'return 2'))


@pytest.mark.parametrize('raw',[
    b'COMPATIBILITY_ADMISSIONS=tuple()\n',b'COMPATIBILITY_ADMISSIONS=()\nCOMPATIBILITY_ADMISSIONS=()\n',
    b'x=COMPATIBILITY_ADMISSIONS=()\n',b'COMPATIBILITY_ADMISSIONS=("not canonical JSON",)\n'])
def test_normalized_source_refuses_nonliteral_or_multiple_issuance(raw):
    from leaflab.selective.native_inputs import normalized_compatibility_source_sha256
    with pytest.raises(ValueError):normalized_compatibility_source_sha256(raw)
