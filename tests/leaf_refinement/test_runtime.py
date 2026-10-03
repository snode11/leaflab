import importlib
import io
import subprocess
import sys

from PIL import Image
import pytest
import torch


def api():
    try: return importlib.import_module('experiments.leaf_refinement.runtime')
    except ModuleNotFoundError as exc: pytest.fail(f'runtime contract missing: {exc}')


class Encoder(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.weight = torch.nn.Parameter(torch.ones(1))
        self.calls = 0

    def forward_features(self, x):
        self.calls += 1
        base = x.mean((1, 2, 3))[:, None] * self.weight
        return dict(x_norm_clstoken=base.expand(-1, 384),
                    x_norm_patchtokens=base[:, None].expand(-1, 400, 384))


def predictor(arm='M'):
    mod = api()
    return mod.engineering_predictor(Encoder(), {'weights_sha256': 'a'*64}, arm=arm, seed=71)


def test_engineering_identity_and_single_cpu_pass():
    p = predictor()
    assert p.describe()['engineering_only'] is True
    result = p.predict(Image.new('RGB', (40, 20), 'green'))
    assert p.encoder.calls == 1
    assert p.encoder.training is False
    assert not any(x.requires_grad for x in p.encoder.parameters())
    assert result['engineering_only'] is True
    assert len(result['scores']) == 3 and sum(result['scores']) == pytest.approx(1)
    assert result['model_identity'] == p.describe()['model_identity']
    assert result['timing_ms'] >= 0


def test_preprocess_exact_recipe_and_focus_does_not_mutate_image():
    mod = api()
    image = Image.new('RGB', (80, 40), (255, 0, 0))
    original = image.tobytes()
    x = mod.preprocess(image)
    assert x.shape == (1, 3, 280, 280) and x.dtype == torch.float32
    assert x[0,:,0,0].tolist() == pytest.approx([(1-.485)/.229, (0-.456)/.224, (0-.406)/.225])
    p = predictor('P')
    result = p.predict(image, mode='focus', focus_box=[.25, .25, .75, .75])
    assert result['mode'] == 'focus' and image.tobytes() == original
    embedding = p.reference_features(image)
    assert len(embedding) == 768
    assert sum(x*x for x in embedding) == pytest.approx(1, abs=1e-5)


@pytest.mark.parametrize('mode,box', [('automatic',[0,0,1,1]), ('focus',None),
    ('focus',[0,0,0,1]), ('focus',[-1,0,1,1]), ('focus',[0,0,float('nan'),1]), ('other',None)])
def test_invalid_focus_refused_before_encoder(mode, box):
    p = predictor()
    with pytest.raises(ValueError): p.predict(Image.new('RGB',(10,10)), mode=mode, focus_box=box)
    assert p.encoder.calls == 0


def test_decode_orients_once_and_limits():
    mod = api()
    image = Image.new('RGB',(10,20)); exif = Image.Exif(); exif[274] = 6
    buffer = io.BytesIO(); image.save(buffer, format='JPEG', exif=exif)
    oriented = mod.decode_image(buffer.getvalue())
    assert oriented.size == (20,10) and oriented.getexif().get(274) is None
    assert mod.preprocess(oriented).shape == (1,3,280,280)
    with pytest.raises(ValueError): mod.decode_image(b'not an image')


def test_imports_are_lazy():
    api()
    code = "import sys; import experiments.leaf_refinement.runtime; assert 'torch' not in sys.modules"
    result = subprocess.run([sys.executable, '-B', '-c', code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
