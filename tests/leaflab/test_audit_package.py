import hashlib
import importlib.util
import tarfile
from pathlib import Path
from test_audit_annotations import inputs
from leaflab.audit.annotations import review_queue
from leaflab.audit import protocol as p


def test_package_contains_pinned_inputs_source_and_adapter_but_not_base_weights(tmp_path):
    assert importlib.util.find_spec('leaflab.audit.package'),'GPU handoff package missing'
    from leaflab.audit.package import build
    m,s,i=inputs(tmp_path/'inputs');q=review_queue(s,i)
    repo=tmp_path/'repo';(repo/'src/leaflab/audit').mkdir(parents=True)
    (repo/'src/leaflab/audit/protocol.py').write_text('# generated source')
    (repo/'experiments/leaf_reference').mkdir(parents=True)
    (repo/'experiments/leaf_reference/combined_requirements.txt').write_text('# generated pins')
    adapter=tmp_path/'selected.pt';adapter.write_bytes(b'generated adapter')
    entries=[dict(id='qwen_lora',family='qwen',snapshot='/existing/qwen/revision',
        files={'model.safetensors':dict(bytes=9000000000,sha256='f'*64)},
        adapter=dict(path=str(adapter),sha256=hashlib.sha256(adapter.read_bytes()).hexdigest()))]
    receipt=build(repo,q,tmp_path/'inputs',entries,tmp_path/'package','/workspace/test-audit')
    assert receipt['readback']=='PASS' and receipt['base_model_bytes_included']==0
    with tarfile.open(tmp_path/'package/leaf-audit-inputs.tar.gz') as archive:
        names=archive.getnames();assert 'runtime.json' in names
        assert not any(x.endswith('safetensors') for x in names)
        runtime=p.decode(archive.extractfile('runtime.json').read())
        assert runtime[0]['snapshot']=='/workspace/test-audit/assets/models/qwen/revision'
        assert runtime[0]['adapter']['path']=='/workspace/test-audit/assets/adapter/selected.pt'
        # The generated fixture reuses one mask path for both drawings.
        assert len([x for x in names if x.startswith('assets/inputs/')])==3
