import hashlib
import importlib
import json


def module():
    return importlib.import_module('experiments.leaf_reference.full_refinement_assets')


def fixture(tmp_path):
    m = module()
    snapshot = tmp_path/m.REVISION
    snapshot.mkdir()
    files = {}
    for name in m.REQUIRED_FILES:
        raw = (name + '\n').encode()
        if name == 'config.json':
            raw = json.dumps({'model_type':'qwen3_vl', 'text_config':{
                'hidden_size':4096, 'num_hidden_layers':36}}).encode()
        path = snapshot/name
        path.write_bytes(raw)
        files[name] = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    config = (snapshot/'config.json').read_bytes()
    metadata = snapshot/'.cache/huggingface/download/config.json.metadata'
    metadata.parent.mkdir(parents=True)
    blob = hashlib.sha1(b'blob '+str(len(config)).encode()+b'\0'+config).hexdigest()
    metadata.write_text(f'{m.REVISION}\n{blob}\n1.0\n')
    pins = tmp_path/'pins.json'
    pins.write_text(json.dumps(dict(schema_version=1, model_id=m.MODEL_ID,
                                   revision=m.REVISION, files=files)))
    return m, snapshot, pins
