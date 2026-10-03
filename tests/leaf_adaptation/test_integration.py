"""Read-only real metadata integration; never a real scientific execution config."""
import subprocess
import sys
import importlib.util
import hashlib
from pathlib import Path

import pytest


def test_real_metadata_preflight_is_model_free_and_execution_disabled():
    root = Path(__file__).resolve().parents[2]
    retained = root/'outputs/leaf_refinement/prepared_20260924'
    if not retained.is_dir():
        pytest.skip('local seven-member metadata not retained in this checkout')
    code = r'''
import builtins, hashlib, json, pathlib, tempfile, time
original = builtins.__import__
def guarded(name, *args, **kwargs):
    if name.split('.')[0] in {'torch','torchvision','PIL','numpy','transformers','socket','requests'}:
        raise AssertionError('model/network import during metadata preflight: '+name)
    return original(name, *args, **kwargs)
builtins.__import__ = guarded
from experiments.leaf_adaptation.campaign import code_hashes, preflight, execute_campaign
from experiments.leaf_refinement.assets import digest, json_bytes
root=pathlib.Path.cwd()
admission=root/'outputs/leaf_refinement/assets/dinov2_vits14/admission.json'
with tempfile.TemporaryDirectory(prefix='leaf-adaptation-preflight-') as temporary:
    # Only generated fixture resource values. This is not a billing observation
    # or real execution approval; config is false and removed with the test.
    now=time.time()
    config=dict(schema_version=1,execution_authorized=False,
        prepared_root=str(root/'outputs/leaf_refinement/prepared_20260924'),
        inventory_sha256='7e88f9fd057855a1405ac606546f3e220e60cb5fdd84f32cd0d00fa6bb2813fa',
        admission_path=str(admission),admission_sha256=hashlib.sha256(admission.read_bytes()).hexdigest(),
        image_root=str(root/'outputs/rental/tomato_image_pair_20260917/data/prepared_image_pair_v2'),
        output_root=str(pathlib.Path(temporary).resolve()/'never-created'),
        device='cpu',producer_sha256=digest(code_hashes()),
        resource=dict(started_at=now,deadline=now+1000,max_campaign_seconds=1000,
            fit_seconds=100,evaluation_seconds=100,preservation_seconds=100,
            cumulative_ceiling='300',observed_spend='20',outstanding='0',reserve='120',
            hourly_rate='0',storage_transfer='0'))
    path=pathlib.Path(temporary).resolve()/'disabled.json'
    raw=json_bytes(config); path.write_bytes(raw)
    context=preflight(path,hashlib.sha256(raw).hexdigest(),now=now)
    assert len(context['authority']['records'])==580
    assert context['config']['execution_authorized'] is False
    try: execute_campaign(context,execute=True)
    except ValueError as exc: assert 'authority' in str(exc)
    else: raise AssertionError('disabled execution was allowed')
    assert not pathlib.Path(config['output_root']).exists()
print('580 original records; model-free preflight; execution refused; no output')
'''
    process = subprocess.run([sys.executable,'-B','-c',code],cwd=root,
                             text=True,capture_output=True,timeout=30)
    assert process.returncode == 0, process.stderr
    assert '580 original records; model-free preflight' in process.stdout


def test_tensor_fit_receipt_crosses_executor_boundary(tmp_path, monkeypatch):
    """Real tensor updates on generated pixels/encoder; no pretrained assets."""
    fixture_path = Path(__file__).with_name('adaptation_fixtures.py')
    spec = importlib.util.spec_from_file_location('integration_adaptation_fixtures',fixture_path)
    fixtures = importlib.util.module_from_spec(spec); spec.loader.exec_module(fixtures)
    from experiments.leaf_refinement import assets
    from experiments.leaf_refinement.runtime import PREPROCESS_IDENTITY
    from experiments.leaf_adaptation import train, campaign
    authority, admission, images = fixtures.generated_authority(tmp_path)
    identity = {'engineering_only':True, 'generated_encoder':'dimension-four-dino-shaped'}
    monkeypatch.setattr(assets,'load_encoder',lambda _: (fixtures.encoder(),identity))
    directory=tmp_path/'fit'
    receipt=train.fit_fold(authority,admission,images,directory,
                           arm='B',fold=0,max_seconds=45,device='cpu')
    context=dict(authority=authority,encoder_identity=identity,
        preprocess_identity=PREPROCESS_IDENTITY,trainer_hashes=train.code_hashes(),
        config=dict(admission_sha256=hashlib.sha256(admission.read_bytes()).hexdigest(),device='cpu'))
    checked, rows = campaign.validate_receipt(directory,(0,'B'),context)
    assert checked == receipt and len(rows) == 6
    assert checked['engineering'] is True
    assert checked['optimizer_steps'] == 50
    # Authentication is not satisfied by merely finding an artifact filename.
    (directory/'held_predictions.jsonl').write_bytes(b'altered')
    with pytest.raises(ValueError,match='artifact'):
        campaign.validate_receipt(directory,(0,'B'),context)
