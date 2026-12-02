from dataclasses import replace
from pathlib import Path

import pytest

from experiments.leaf_second_opinion.contracts import CollectionError, canonical_bytes, sha


def trusted_native_exchange():
    """Generated metadata at the trusted verifier seam, not native authority."""
    from experiments.leaf_second_opinion.synthetic import generated_collection
    from experiments.leaf_second_opinion.admission import REAL_SOURCE, REAL_RECEIPTS, REAL_CHECKPOINTS, REAL_PREPARED, REAL_AUTHORITY
    from experiments.leaf_second_opinion.contracts import canonical_bytes, sha
    a, c = generated_collection()
    names = ('source','compact_0','compact_1','compact_2','dino_0','dino_1','dino_2','prepared','authority')
    bindings = tuple(zip(names,(REAL_SOURCE,*REAL_RECEIPTS,REAL_PREPARED,REAL_AUTHORITY)))
    states = tuple(replace(s,checkpoint_sha256=p) for s,p in zip(a.fold_states,REAL_CHECKPOINTS))
    a = replace(a,synthetic=False,bindings=bindings,fold_states=states,admission_sha256='')
    a = replace(a,admission_sha256=sha(canonical_bytes(a)))
    checkpoints = {(s.model,s.fold):s.checkpoint_sha256 for s in states}
    rows = tuple(replace(r,synthetic=False,admission_sha256=a.admission_sha256,
                 checkpoint_sha256=None if r.key.model=='qwen' else checkpoints[r.key.model,r.key.fold]) for r in c.attempts)
    loads = tuple(replace(r,checkpoint_sha256=None if r.model=='qwen' else checkpoints[r.model,r.fold]) for r in c.loads)
    return a,replace(c,attempts=rows,loads=loads,bindings=bindings)


class FakeMonitor:
    """No device probe: actual spawned model/writer processes remain supervised."""
    def __init__(self, *args, **kwargs): self.owned = {}; self.telemetry = None
    def sample(self, processes): return self.report()
    def report(self): return {'synthetic_monitor': True}
    def drain(self, processes, *, deadline):
        from experiments.leaf_second_opinion.cuda_kit import _direct_drain
        return _direct_drain(processes, deadline)


class GeneratedAdapter:
    def __init__(self, model): self.model = model
    def predict(self, data):
        return {'raw_text': 'early_blight'} if self.model == 'qwen' else {
            'probabilities': [.8, .1, .1], 'predicted_label': 'early_blight'}
    def close(self): pass


def generated_factory(spec, bundle):
    return GeneratedAdapter(spec.model), {'synthetic_adapter': True}


def generated_image(item, root):
    import io
    from PIL import Image
    stream = io.BytesIO()
    Image.new('RGB', (448,448), (20,90,30)).save(stream, format='JPEG')
    return stream.getvalue()


def run_generated_campaign(authority_files, monkeypatch):
    c, package, mp, ap, manifest, _, save, admission = authority_files
    from experiments.leaf_second_opinion import admission as pins
    image_sha = sha(generated_image(None, None))
    bound = replace(admission,
        source_items=tuple(replace(item, image_sha256=image_sha) for item in admission.source_items),
        bindings=tuple(zip(('source','compact_0','compact_1','compact_2','dino_0','dino_1','dino_2',
                            'prepared','authority'), (pins.REAL_SOURCE,*pins.REAL_RECEIPTS,
                                                     pins.REAL_PREPARED,pins.REAL_AUTHORITY))),
        fold_states=tuple(replace(state, checkpoint_sha256=pins.REAL_CHECKPOINTS[i])
                          for i,state in enumerate(admission.fold_states)), admission_sha256='')
    bound = replace(bound, admission_sha256=sha(canonical_bytes(bound)))
    manifest['admission_sha256'] = bound.admission_sha256
    monkeypatch.setattr(c, '_admit_manifest', lambda _: bound)
    monkeypatch.setattr(c, 'CudaMonitor', FakeMonitor)
    original_spawn = c._spawn_model
    def fake_spawn(bundle, index, deadline, *, startup_deadline, check, register):
        return c._start_worker(c._model_worker,
            (bundle,index,deadline,generated_factory,generated_image), startup_deadline, check, register)
    monkeypatch.setattr(c, '_spawn_model', fake_spawn)
    result = c.run_source_campaign(package, mp, ap, save())
    assert result['computation_status'] == 'complete'
    assert result['writer_completion_confirmed'] is True
    assert result['counts'] == {'loads':16, 'attempts':6389, 'fits':252}
    assert result['cleanup'] == {'ok':True, 'unknown':False, 'remaining':0}
    output = Path(manifest['output_root'])
    candidate = __import__('json').loads((output/'campaign.json').read_bytes())
    assert candidate['writer_completion_confirmed'] is False
    assert (output/'analysis/manifest.json').is_file()
    assert len((output/'collection/attempts.jsonl').read_bytes().splitlines()) == 6389
    assert c.inspect_campaign(output)['writer_completion_confirmed'] is False
    with pytest.raises(CollectionError): c.run_source_campaign(package, mp, ap, sha(ap.read_bytes()))
