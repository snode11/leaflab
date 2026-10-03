"""Actual tiny CPU fits across owner interfaces; not pretrained study evidence.

The finite runner/export use separate generated tests. This test specifically
checks real serializers, strict receipts and the real six-state seal together.
"""
import hashlib
import importlib.util
import json
from pathlib import Path

from experiments.leaf_refinement.assets import digest, json_bytes


def helper(name,relative):
    path=Path(__file__).parents[1]/relative
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def test_tiny_actual_fold_final_seal_prediction_cpu_evaluation(tmp_path,monkeypatch):
    from experiments.leaf_dino_followup import campaign,train,protocol,cpu,evaluate
    from experiments.leaf_refinement import assets
    tiny=helper('tiny_full_followup','leaf_adaptation/adaptation_fixtures.py')
    a,admission,images=tiny.generated_authority(tmp_path)
    a['records'].sort(key=lambda r:r['image_id'])
    admission.write_bytes(json_bytes(dict(schema_version=1,architecture='dinov2_vits14',
        source_revision=assets.SOURCE_REVISION,source_files={},weights_sha256=assets.ENCODER_SHA256,
        weights_bytes=assets.ENCODER_BYTES,license='Apache-2.0',
        source_root=str(tmp_path/'absent-author'),weights_path=str(tmp_path/'absent-weights'))))
    identity=campaign.encoder_identity(json.loads(admission.read_bytes()))
    monkeypatch.setattr(assets,'load_encoder',lambda _: (tiny.encoder(),identity))
    target=helper('target_generated','leaf_dino_followup/test_train.py').comparison_fixture(images)
    root=tmp_path/'run';(root/'inputs').mkdir(parents=True);(root/'jobs').mkdir()
    config=dict(admission_sha256=hashlib.sha256(admission.read_bytes()).hexdigest(),
        device='cpu',producer_sha256=digest(campaign.code_hashes()))
    raw=json_bytes(config);(root/'inputs/config.json').write_bytes(raw)
    (root/'inputs/admission.json').write_bytes(admission.read_bytes())
    context=dict(authority=a,comparison=target,config=config,config_sha256=hashlib.sha256(raw).hexdigest(),
        trainer_hashes=campaign.trainer_code_hashes(),encoder_identity=identity)
    # This metadata seam replaces no serializer/receipt/seal/model operation;
    # the 23-member real admission path is independently covered in test_admission.
    monkeypatch.setattr(campaign,'load_inputs',lambda _:dict(authority=a,comparison=target))
    source_helper=helper('history_generated','leaf_dino_followup/test_protocol.py')
    history,pins=source_helper.historical_fixture(a,source_helper.streams_fixture(a))
    historical=protocol.load_historical(history,pins,a)
    streams=dict(historical['streams']);comparisons={};reads=[]
    original_read=train.read_image
    def tracked_read(row,image_root):
        reads.append(row['image_id']);return original_read(row,image_root)
    monkeypatch.setattr(train,'read_image',tracked_read)
    fits=[j for j in protocol.jobs() if j['stage']!='predict']
    for job in fits:
        folder=root/'jobs'/job['id']
        train.fit_job(a,admission,images,folder,job=job,max_seconds=60,device='cpu')
        _,rows=campaign.validate_fit_directory(folder,job,context)
        if rows:streams.setdefault(f"{job['arm']}-{job['base_seed']}",[]).extend(rows)
    assert len(fits)==18 and not any(key.startswith('target-') for key in reads)
    seal=campaign.publish_final_seal(root,context)
    assert len(seal['finals'])==6
    for job in (j for j in protocol.jobs() if j['stage']=='predict'):
        folder=root/'jobs'/job['id'];final=root/'jobs'/f"final-{job['base_seed']}-{job['arm']}"
        receipt=train.predict_job(a,target,admission,images,final,folder,job=job,
            max_seconds=60,device='cpu',final_seal_path=root/'final_seal.json',final_root=root/'jobs')
        comparisons[f"{job['arm']}-{job['base_seed']}"]=[json.loads(line) for line in (folder/'predictions.jsonl').read_bytes().splitlines()]
        assert receipt['final_seal_sha256']==digest(seal)
    assert sum(key.startswith('target-') for key in reads)==6*9
    timing=cpu.measure_cpu(a,admission,images,root/'jobs/final-20260926-R',root/'cpu.json',max_seconds=60,execute=True)
    assert timing['end_to_end_ms']['n']==24 and timing['accuracy_measured'] is False
    source=evaluate.evaluate_source(a,streams,historical_lineage=historical['historical_lineage'])
    comparison=evaluate.evaluate_comparison(target,comparisons)
    assert source['n_images']==18 and source['automatic_promotion'] is False
    assert set(comparison['datasets'])=={'plantseg','plantcity','imtiaz'}
    assert len(list((root/'jobs').glob('*/adapted.pt')))==18
