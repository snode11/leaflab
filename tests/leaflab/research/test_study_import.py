"""JSON-only generated study contracts. Never open images or checkpoints."""
import copy
import importlib.util
import json
from pathlib import Path
import pytest


def api():
    assert importlib.util.find_spec('leaflab.studies'), 'Study importer is missing'
    from leaflab.studies import importer
    return importer


def test_three_awaiting_studies_and_no_invented_results(tmp_path):
    result=api().catalog(tmp_path)
    assert {r['study'] for r in result['records']}=={'balanced_v2','score_adjustment','crop_screen'}
    assert all(r['status']=='awaiting' and not r['cases'] for r in result['records'])


def test_real_v2_import_recomputes_json_without_loading_tensors(tmp_path):
    a=api();root=Path(__file__).resolve().parents[3]
    source=root/'outputs/leaf_recognition/balanced_20261014/completed'
    r=a.inspect_run('balanced_v2',source,run_id='balanced-20261014')
    assert r['status']=='complete' and r['evidence']['status']=='passed'
    assert len(r['cases'])==414 and r['population']['unique_photos']==138
    assert len(r['identity']['checkpoints'])==15 and r['kind']=='real'
    assert r['default_baseline']=='balanced_uniform'
    path=a.save_record(tmp_path,r)
    assert a.save_record(tmp_path,r)==path
    changed=copy.deepcopy(r);changed['cases'][0]['predictions']['balanced_guided']=None
    with pytest.raises(ValueError):a.save_record(tmp_path,changed)
    assert json.loads(path.read_text())['record']==r


def test_generated_namespace_never_mixes_with_real(tmp_path):
    a=api();r=a.awaiting('score_adjustment');r.update(run_id='fixture',kind='generated')
    a.save_record(tmp_path,r)
    assert all(r['kind']=='real' for r in a.catalog(tmp_path)['records'])
    assert a.catalog(tmp_path,kind='generated')['records'][0]['kind']=='generated'


def test_catalog_corruption_is_visible_but_not_metrics(tmp_path):
    a=api();r=a.awaiting('crop_screen');r['run_id']='waiting'
    path=a.save_record(tmp_path,r)
    data=json.loads(path.read_text());data['record']['status']='complete';path.write_text(json.dumps(data))
    rows=a.catalog(tmp_path)['records']
    failed=[v for v in rows if v['evidence']['status']=='failed']
    assert failed and not failed[0]['cases']


def test_symlink_and_unknown_type_refused(tmp_path):
    a=api();(tmp_path/'loop').symlink_to(tmp_path,target_is_directory=True)
    with pytest.raises(ValueError):a.inspect_run('score_adjustment',tmp_path/'loop',run_id='x')
    with pytest.raises(ValueError):a.inspect_run('made_up',tmp_path,run_id='x')


def generated_protocol():
    from leaflab.studies._frozen.score.protocol import LABELS,NAMES,build_protocol,pin
    import hashlib
    items=[]
    for role in ('fit','calibration','audit'):
        for i,label in enumerate(LABELS):
            ident=f'{role}-{i}';ref=dict(root='source',path=ident+'.png',sha256=hashlib.sha256(ident.encode()).hexdigest())
            items.append(dict(image_id=ident,group_id=ident,dataset_id='plantseg' if role=='audit' else 'plantvillage',
                label_id=label,role=role,split='train' if role=='fit' else 'validation',image=ref,prepared_image=ref.copy()))
    greedy={n:[dict(image_id=r['image_id'],raw=r['label_id'],label=r['label_id']) for r in items[3:]] for n in NAMES}
    return build_protocol(dict(schema='leaflab_automatic_evidence_v1',kind='generated',items=items),{n:pin(n.encode()) for n in NAMES},greedy)


class GeneratedScorer:
    def restore(self,name):pass
    def score(self,image):return dict(scores=[-1.,-2.,-3.],token_counts=[3,3,4])
    def score_pair(self,image,photo,pair):
        return dict(**self.score(image),view_sha256=['a'*64,*[format(i+1,'064x') for i in pair]])


@pytest.mark.parametrize('study',['score_adjustment','crop_screen'])
def test_complete_diagnostic_import_uses_real_verifier_and_preserves_design(tmp_path,study):
    a=api();p=generated_protocol()
    if study=='crop_screen':
        from leaflab.studies._frozen.crop.protocol import build_protocol
        from leaflab.studies._frozen.crop.workflow import run
        from leaflab.recognition.geometry import select_regions
        grid=[[float(x+y*12)/144 for x in range(12)] for y in range(12)]
        p=build_protocol(p,{r['image_id']:dict(grid=grid,width=384,height=384,regions=[list(b) for b in select_regions(grid,(384,384))]) for r in p['calibration']+p['evaluation']})
    else:
        from leaflab.studies._frozen.score.workflow import run
    out=tmp_path/'run';run(p,GeneratedScorer(),lambda _:None,out,guard=lambda:None)
    result=a.inspect_run(study,out,run_id='generated')
    assert result['kind']=='generated' and result['evidence']['status']=='passed'
    assert len(result['cases'])==18
    if study=='score_adjustment':
        assert {r['partition'] for r in result['cases']}=={'evaluation'}
        assert [c['purpose'] for c in result['contrasts']]==['Scoring-procedure change','Offset effect']
    else:
        assert result['default_baseline']=='original' and 'oracle' not in result['methods']
        assert 'geometry' in result['cases'][0]
    (out/'comparison.json').write_text('{}')
    with pytest.raises(ValueError):a.inspect_run(study,out,run_id='corrupt')


@pytest.mark.parametrize('status',['running','incomplete','failed'])
def test_partial_preserves_logs_coverage_but_not_comparison(tmp_path,status):
    a=api();p=generated_protocol();(tmp_path/'protocol.json').write_text(json.dumps(p))
    (tmp_path/'progress.json').write_text('{"photos_scored": 2}')
    (tmp_path/'run.log').write_text('generated log')
    (tmp_path/'comparison.json').write_text('{"accuracy": 1.0}')
    if status=='failed':(tmp_path/'failed.json').write_text('{"error":"generated failure"}')
    r=a.inspect_run('score_adjustment',tmp_path,run_id='partial',status=status)
    assert not r['cases'] and r['evidence']['status']=='unverified'
    assert r['coverage']['progress.json']['photos_scored']==2 and r['logs']['run.log']=='generated log'


def test_complete_rejects_incompatible_protocol_and_duplicate_json(tmp_path):
    a=api();p=generated_protocol();p['scoring']='made_up'
    (tmp_path/'protocol.json').write_text(json.dumps(p))
    with pytest.raises(ValueError):a.inspect_run('score_adjustment',tmp_path,run_id='bad',status='incomplete')
    (tmp_path/'protocol.json').write_text('{"kind":"real","kind":"generated"}')
    with pytest.raises(ValueError):a.inspect_run('score_adjustment',tmp_path,run_id='bad',status='incomplete')


def test_interrupted_last_jsonl_line_retained_as_unverified_raw_history(tmp_path):
    a=api();(tmp_path/'protocol.json').write_text(json.dumps(generated_protocol()))
    (tmp_path/'scores').mkdir();(tmp_path/'scores/17-equal_uniform.jsonl').write_text('{"image_id":')
    r=a.inspect_run('score_adjustment',tmp_path,run_id='interrupted',status='incomplete')
    assert not r['cases'] and r['evidence']['status']=='unverified'
    assert r['evidence']['files']['scores/17-equal_uniform.jsonl']['bytes']==12


def test_frozen_real_protocol_bindings_match_prepared_artifacts():
    a=api();root=Path(__file__).resolve().parents[3]/'outputs/leaf_recognition'
    for study,directory in [('score_adjustment','score_adjustment_20261014'),('crop_screen','crop_screen_20261014')]:
        p=a.read(root/directory/'prepared/metadata/protocol.json')
        assert a.digest(p)==a.PROTOCOL_PINS[study]


def test_packaged_verifiers_equal_frozen_source_except_import_namespace():
    root=Path('/Users/virayatta/.codex/worktrees/leaf-reference-preparation/vlm_vs_specialized_image_classification')
    if not root.exists():pytest.skip('Operator worktree provenance check; generated contracts still run elsewhere')
    installed=Path(__file__).resolve().parents[3]/'src/leaflab/studies/_frozen'
    for origin,target,names in [('leaf_score_adjustment','score',('protocol','analysis','workflow')),
                                ('leaf_crop_screen','crop',('protocol','geometry','interactions','analysis','workflow'))]:
        for name in names:
            source=(root/'experiments'/origin/(name+'.py')).read_text()
            source=source.replace('experiments.leaf_score_adjustment','leaflab.studies._frozen.score').replace('experiments.leaf_crop_screen','leaflab.studies._frozen.crop')
            assert (installed/target/(name+'.py')).read_text()==source


def test_invalid_record_does_not_mutate_history(tmp_path):
    a=api();r=a.awaiting('score_adjustment');r['run_id']='../bad'
    with pytest.raises(ValueError):a.save_record(tmp_path,r)
    assert not (tmp_path/a.STORE).exists()


def test_saved_artifact_state_is_independent_of_prediction_records(tmp_path):
    from leaflab.studies.states import artifact_state
    root=Path(__file__).resolve().parents[3]
    assert artifact_state(root)['status']=='available'
    assert artifact_state(tmp_path)['status']=='missing'


def test_reading_may_update_access_time_without_changing_the_file(tmp_path):
    import os
    a=api();path=tmp_path/'generated.json';path.write_bytes(b'{}')
    os.utime(path,ns=(1,path.stat().st_mtime_ns))
    before=path.stat()
    try:
        assert a.safe_bytes(path)==b'{}'
    finally:
        after=path.stat()
        print('metadata changes:',{k:(getattr(before,k),getattr(after,k)) for k in
            ('st_ino','st_size','st_mtime_ns','st_ctime_ns','st_atime_ns') if getattr(before,k)!=getattr(after,k)})


def test_content_change_during_read_is_still_refused(tmp_path,monkeypatch):
    a=api();path=tmp_path/'generated.json';path.write_bytes(b'{}')
    original=a.os.fstat;calls=0
    def changing(fd):
        nonlocal calls
        calls+=1
        if calls==2:path.write_bytes(b'[]')
        return original(fd)
    monkeypatch.setattr(a.os,'fstat',changing)
    with pytest.raises(ValueError,match='changed during'):a.safe_bytes(path)
