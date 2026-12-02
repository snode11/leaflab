"""Small-record reference admission, not a model evaluation run."""
import importlib
import io
import json
import tarfile

import pytest

from tests.leaf_reference._support.cross_source_campaign_evaluate import authority, mod as campaign_mod
from tests.leaf_reference._support.cross_source_evaluate import LABELS, save, sha


def mod():return importlib.import_module('experiments.leaf_reference.cross_source_reference')


def candidate(tmp_path,monkeypatch):
    from experiments.leaf_reference.qwen8_runtime import PROMPT_SHA256
    source,target,_,_,_=authority(tmp_path,monkeypatch)
    bundle=campaign_mod().admit_campaign(source,target,synthetic=True)
    rows=[dict(schema_version=1,method_id='qwen8b_leaf_lora_v1',condition='qwen8b_pretrained',
        synthetic=True,**{k:r[k] for k in ('image_id','dataset_id','group_id','image_sha256','split')},
        raw_text=r['label_id'],predicted_label=r['label_id'],status='valid',error=None,
        parser_version='qwen_leaf_exact_v1') for r in bundle['items']]
    predictions=tmp_path/'predictions.jsonl'
    predictions.write_text(''.join(json.dumps(r)+'\n' for r in rows))
    binding=dict(schema_version=1,method_id='qwen8b_leaf_lora_v1',condition='qwen8b_pretrained',
        synthetic=True,scope='external',model_id='Qwen/Qwen3-VL-8B-Instruct',
        model_revision='0c351dd01ed87e9c1b53cbc748cba10e6187ff3b',snapshot_sha256='e'*64,
        parser_version='qwen_leaf_exact_v1',prompt_sha256=PROMPT_SHA256,labels=LABELS,
        manifest_sha256=bundle['target_manifest_sha256'],source_manifest_sha256=bundle['source_manifest_sha256'],
        population_items_sha256=bundle['target_items_sha256'],source_cohort_sha256=bundle['cohort_sha256'],
        validation_items_sha256=campaign_mod().items_digest([r for r in bundle['source_items'] if r['split']=='validation']),
        output_sha256=sha(predictions.read_bytes()),code_sha256s={'producer.py':'d'*64},adapter_sha256=None)
    side=tmp_path/'predictions.jsonl.binding.json';save(side,binding)
    return bundle,dict(condition='qwen8b_pretrained',source=source,target=target,predictions=predictions,
        binding=side,provenance=dict(archive='generated.tar.gz',archive_sha256='c'*64,verification='generated fixture'))


def test_reference_relocation_and_reauthentication(tmp_path,monkeypatch):
    bundle,entry=candidate(tmp_path,monkeypatch)
    path=mod().build_reference_manifest(bundle,[entry],tmp_path/'references')
    manifest=json.loads(path.read_text())
    assert manifest['included'][0]['condition']=='qwen8b_pretrained'
    assert all(not value.startswith('/') for value in manifest['included'][0]['files'].values())
    result=mod().evaluate_references(path,bundle)
    assert result['conditions']['qwen8b_pretrained']['sources']['plantcity']['accuracy']==1.
    p=path.parent/manifest['included'][0]['files']['predictions']
    p.write_bytes(p.read_bytes()+b'{}\n')
    with pytest.raises(ValueError):mod().evaluate_references(path,bundle)


@pytest.mark.parametrize('fault',['cohort','label','missing','truth','receipt','model','path'])
def test_incompatible_reference_explicit_exclusion(tmp_path,monkeypatch,fault):
    bundle,entry=candidate(tmp_path,monkeypatch)
    rows=[json.loads(line) for line in entry['predictions'].read_text().splitlines()]
    binding=json.loads(entry['binding'].read_text())
    if fault=='cohort':binding['population_items_sha256']='f'*64
    if fault=='label':rows[0]['predicted_label']='wrong'
    if fault=='missing':rows.pop()
    if fault=='truth':rows[0]['label_id']=LABELS[0]
    if fault=='model':binding['model_revision']='f'*40
    if fault=='path':entry['predictions']=tmp_path/'absent.jsonl'
    else:
        entry['predictions'].write_text(''.join(json.dumps(r)+'\n' for r in rows))
        binding['output_sha256']=sha(entry['predictions'].read_bytes())
    if fault=='receipt':binding['output_sha256']='f'*64
    save(entry['binding'],binding)
    path=mod().build_reference_manifest(bundle,[entry],tmp_path/'references')
    result=json.loads(path.read_text())
    assert result['included']==[]
    assert result['excluded'][0]['condition']=='qwen8b_pretrained'
    assert result['excluded'][0]['reason']


def test_selected_archive_records_only(tmp_path):
    archive=tmp_path/'small.tar.gz'
    with tarfile.open(archive,'w:gz') as stream:
        for name,raw in [('records/predictions.jsonl',b'{}\n'),('weights.pt',b'not loaded')]:
            info=tarfile.TarInfo(name);info.size=len(raw);stream.addfile(info,io.BytesIO(raw))
    assert mod().read_archive_records(archive,['records/predictions.jsonl'])=={'records/predictions.jsonl':b'{}\n'}
    for bad in ('weights.pt','../escape.json','/absolute.json'):
        with pytest.raises(ValueError):mod().read_archive_records(archive,[bad])


def test_archive_symlink_is_not_a_record(tmp_path):
    archive=tmp_path/'unsafe.tar'
    with tarfile.open(archive,'w') as stream:
        info=tarfile.TarInfo('records.json');info.type=tarfile.SYMTYPE;info.linkname='/outside';stream.addfile(info)
    with pytest.raises(ValueError):mod().read_archive_records(archive,['records.json'])


def test_archive_import_missing_is_explicit_not_core_blocker(tmp_path,monkeypatch):
    bundle,_=candidate(tmp_path,monkeypatch)
    path=mod().prepare_local_references(bundle,tmp_path/'archives',tmp_path/'references')
    manifest=json.loads(path.read_text())
    assert manifest['included']==[]
    assert {r['condition'] for r in manifest['excluded']}==set(mod().CONDITIONS)
    assert all('archive' in r['reason'] for r in manifest['excluded'])


def test_nested_archive_small_record_selection(tmp_path):
    nested=io.BytesIO()
    with tarfile.open(fileobj=nested,mode='w:gz') as stream:
        raw=b'{}\n';info=tarfile.TarInfo('prepared/source.json');info.size=len(raw);stream.addfile(info,io.BytesIO(raw))
    archive=tmp_path/'outer.tar.gz'
    with tarfile.open(archive,'w:gz') as stream:
        raw=nested.getvalue();info=tarfile.TarInfo('nested.tar.gz');info.size=len(raw);stream.addfile(info,io.BytesIO(raw))
    assert mod().read_archive_records(archive,['prepared/source.json'],nested_member='nested.tar.gz')=={'prepared/source.json':b'{}\n'}


def test_retained_archive_import_uses_real_temporary_paths(tmp_path,monkeypatch):
    from experiments.leaf_reference.train import _json_bytes
    bundle,entry=candidate(tmp_path,monkeypatch)
    folder=tmp_path/'archives/full_leaf_refinement_20260923';folder.mkdir(parents=True)
    archive=folder/'full_refinement_results.tar.gz'
    records={}
    for condition in ('qwen8b_pretrained','qwen8b_lora'):
        rows=[json.loads(line) for line in entry['predictions'].read_text().splitlines()]
        for row in rows:row['condition']=condition
        raw=b''.join(_json_bytes(row).replace(b'\n',b'')+b'\n' for row in rows)
        binding=json.loads(entry['binding'].read_text());binding.update(condition=condition,output_sha256=sha(raw),
            adapter_sha256='a'*64 if condition.endswith('_lora') else None)
        name=f'full_state/qwen8_results/external-{condition}/predictions.jsonl'
        records[name]=raw;records[name+'.binding.json']=_json_bytes(binding)
    nested=io.BytesIO()
    with tarfile.open(fileobj=nested,mode='w:gz') as stream:
        for name,path in [('prepared/source.json',entry['source']),('prepared/heldout.json',entry['target'])]:
            raw=path.read_bytes();info=tarfile.TarInfo(name);info.size=len(raw);stream.addfile(info,io.BytesIO(raw))
    records['investigator_results.tar.gz']=nested.getvalue()
    with tarfile.open(archive,'w:gz') as stream:
        for name,raw in records.items():
            info=tarfile.TarInfo(name);info.size=len(raw);stream.addfile(info,io.BytesIO(raw))
    receipt=dict(bytes=archive.stat().st_size,sha256=sha(archive.read_bytes()),member_sha256={n:sha(r) for n,r in records.items()})
    save(folder/'full_refinement_results.tar.gz.json',receipt)
    save(folder/'backup_verification.json',dict(receipt,verified=True))
    path=mod().prepare_local_references(bundle,tmp_path/'archives',tmp_path/'references')
    assert [r['condition'] for r in json.loads(path.read_text())['included']]==['qwen8b_pretrained','qwen8b_lora']
