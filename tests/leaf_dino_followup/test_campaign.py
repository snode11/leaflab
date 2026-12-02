"""Generated states and records only; no tensor deserialization or pixels."""
import copy
import hashlib
import importlib
import json
from pathlib import Path

import pytest

from experiments.leaf_refinement.assets import digest,json_bytes
from experiments.leaf_dino_followup import protocol

from tests.leaf_dino_followup._support.campaign import source, write_fit


def api():
    return importlib.import_module('experiments.leaf_dino_followup.campaign')


def context(tmp_path,monkeypatch):
    mod=api(); root=tmp_path/'run';(root/'inputs').mkdir(parents=True);(root/'jobs').mkdir()
    authority=source();comparison={'synthetic':True,'fixture':'comparison-metadata-only'}
    admission=dict(schema_version=1,architecture='dinov2_vits14',source_revision='r',
        source_files={},weights_sha256='b'*64,weights_bytes=88283115,license='Apache-2.0')
    raw=json_bytes(admission);(root/'inputs/admission.json').write_bytes(raw)
    config={'admission_sha256':hashlib.sha256(raw).hexdigest(),'device':'cpu','producer_sha256':digest({'fixture':'c'*64})}
    raw=json_bytes(config);(root/'inputs/config.json').write_bytes(raw)
    c=dict(config=config,config_sha256=hashlib.sha256(raw).hexdigest(),authority=authority,
        comparison=comparison,encoder_identity=dict(admission,implementation='author_vit_small_cpu_sdpa_v1'),
        trainer_hashes={'fixture':'d'*64})
    monkeypatch.setattr(mod,'code_hashes',lambda:{'fixture':'c'*64})
    monkeypatch.setattr(mod,'trainer_code_hashes',lambda:{'fixture':'d'*64})
    monkeypatch.setattr(mod,'load_inputs',lambda config:dict(authority=authority,comparison=comparison))
    return root,c


def test_six_finals_seal_before_any_prediction(tmp_path,monkeypatch):
    root,c=context(tmp_path,monkeypatch)
    finals=[j for j in protocol.jobs() if j['stage']=='final']
    for job in finals[:-1]:write_fit(root,c,job)
    with pytest.raises(ValueError):api().publish_final_seal(root,c)
    assert not (root/'final_seal.json').exists()
    write_fit(root,c,finals[-1]);seal=api().publish_final_seal(root,c)
    assert set(seal['finals'])=={j['id'] for j in finals}
    assert api().authenticate_final_seal(root/'final_seal.json',root/'jobs',c['authority'],
        c['comparison'],config_sha256=c['config_sha256'])==seal


@pytest.mark.parametrize('bad',['checkpoint','receipt','seed','pair','comparison','config','missing'])
def test_seal_and_final_identity_tamper_refuse(tmp_path,monkeypatch,bad):
    root,c=context(tmp_path,monkeypatch);finals=[j for j in protocol.jobs() if j['stage']=='final']
    for job in finals:write_fit(root,c,job)
    api().publish_final_seal(root,c)
    directory=root/'jobs'/finals[-1]['id']
    if bad=='checkpoint':(directory/'adapted.pt').write_bytes(b'changed')
    if bad=='receipt':(directory/'receipt.json').write_bytes(b'{}')
    if bad in ('seed','pair'):
        r=json.loads((directory/'receipt.json').read_bytes())
        r['actual_seed' if bad=='seed' else 'initialization_sha256']=123 if bad=='seed' else '0'*64
        (directory/'receipt.json').write_bytes(json_bytes(r))
    if bad=='comparison': c['comparison']={'changed':True}
    if bad=='config': (root/'inputs/config.json').write_text('{}')
    if bad=='missing': (directory/'adapted.pt').rename(directory/'preserved-old.pt')
    with pytest.raises(ValueError):api().authenticate_final_seal(root/'final_seal.json',root/'jobs',
        c['authority'],c['comparison'],config_sha256=c['config_sha256'])
