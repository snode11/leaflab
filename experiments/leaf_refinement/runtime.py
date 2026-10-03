"""Local CPU predictor: automatic and explicit focus-as-new-input, no fusion."""
import copy
import io
import math
import time

from .assets import digest
from .model import LABELS, build_head, validate_tokens

PREPROCESS_IDENTITY = dict(schema_version=1, recipe='leaf_dino280_v1',
    orientation='EXIF-transpose-once-before-RGB', resize='PIL-bicubic-direct',
    image_size=280, mean=[.485, .456, .406], std=[.229, .224, .225],
    dtype='float32', patch_size=14, patch_count=400, token_dim=384,
    normalization_floor=1e-6, variance='population-centered-divisor400')


def decode_image(data):
    from PIL import Image, ImageOps
    if not isinstance(data, bytes) or not 0 < len(data) <= 8 * 2**20:
        raise ValueError('image must be at most 8 MiB')
    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.format not in ('JPEG', 'PNG', 'WEBP') or image.width * image.height > 20_000_000:
                raise ValueError('JPEG/PNG/WebP up to 20 MP required')
            image.load()
            return ImageOps.exif_transpose(image).convert('RGB')
    except Exception as exc:
        raise ValueError('invalid or oversized image') from exc


def preprocess(oriented_rgb):
    import numpy as np
    import torch
    from PIL import Image
    if (not isinstance(oriented_rgb, Image.Image) or oriented_rgb.mode != 'RGB'
            or min(oriented_rgb.size) < 1 or oriented_rgb.width * oriented_rgb.height > 20_000_000
            or oriented_rgb.getexif().get(274, 1) != 1):
        raise ValueError('bounded already-oriented RGB image required')
    image = oriented_rgb.resize((280, 280), Image.Resampling.BICUBIC)
    array = np.array(image, dtype=np.float32, copy=True) / 255.0
    tensor = torch.from_numpy(array).permute(2, 0, 1)
    mean = tensor.new_tensor(PREPROCESS_IDENTITY['mean'])[:, None, None]
    std = tensor.new_tensor(PREPROCESS_IDENTITY['std'])[:, None, None]
    return ((tensor - mean) / std).unsqueeze(0)


def _focus(image, mode, box):
    if mode == 'automatic' and box is None:
        return image
    if (mode != 'focus' or not isinstance(box, (list, tuple)) or len(box) != 4
            or any(type(v) not in (int, float) or not math.isfinite(v) for v in box)):
        raise ValueError('automatic without box or explicit normalized focus required')
    x0, y0, x1, y1 = box
    if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
        raise ValueError('nonempty focus box in [0,1] required')
    width, height = image.size
    return image.crop((math.floor(x0*width), math.floor(y0*height),
                       math.ceil(x1*width), math.ceil(y1*height)))


class Predictor:
    def __init__(self, encoder, head, encoder_identity, head_identity, *, engineering_only):
        if type(engineering_only) is not bool:
            raise ValueError('explicit engineering classification required')
        self.encoder = encoder.cpu().float().eval().requires_grad_(False)
        self.head = head.cpu().float().eval().requires_grad_(False)
        self._identity = dict(schema_version=1, method='leaf_spatial_moments_v1',
            encoder=copy.deepcopy(encoder_identity), head=copy.deepcopy(head_identity),
            labels=list(LABELS), preprocess_sha256=digest(PREPROCESS_IDENTITY))
        self.engineering_only = engineering_only

    def describe(self):
        return dict(schema_version=1, model_identity=copy.deepcopy(self._identity),
                    preprocess_identity=copy.deepcopy(PREPROCESS_IDENTITY),
                    labels=list(LABELS), engineering_only=self.engineering_only,
                    device='cpu', dtype='float32')

    def extract_tokens(self, oriented_rgb):
        import torch
        # Never enable training even if a caller toggled the shared module.
        self.encoder.eval()
        with torch.inference_mode():
            outputs = self.encoder.forward_features(preprocess(oriented_rgb))
            cls, patches = outputs['x_norm_clstoken'], outputs['x_norm_patchtokens']
            validate_tokens(cls, patches)
        return cls, patches

    def predict(self, oriented_rgb, *, mode='automatic', focus_box=None):
        import torch
        started = time.perf_counter()
        image = _focus(oriented_rgb, mode, focus_box)
        cls, patches = self.extract_tokens(image)
        with torch.inference_mode():
            scores = self.head(cls, patches).softmax(-1)[0]
        if not torch.isfinite(scores).all() or abs(float(scores.sum()) - 1) > 1e-5:
            raise ValueError('finite normalized scores required')
        result = self.describe()
        result.update(scores=scores.tolist(), predicted_label=LABELS[int(scores.argmax())],
                      mode=mode, timing_ms=(time.perf_counter()-started)*1000)
        return result

    def reference_features(self, oriented_rgb):
        import torch
        from .model import reference_features
        with torch.inference_mode():
            return reference_features(*self.extract_tokens(oriented_rgb))[0].tolist()


def engineering_predictor(encoder, encoder_identity, *, arm, seed=20260926):
    """Discarded initialized head. Every result stays marked engineering-only."""
    return Predictor(encoder, build_head(arm, seed), encoder_identity,
                     dict(arm=arm, initialization_seed=seed, status='untrained'),
                     engineering_only=True)


def load_predictor(admission_path, head_dir, *, allow_engineering=False):
    """Load an exact saved head and encoder, not an implicit deployment decision.

    The caller still owns source-gate/primary-seed selection and its admitted
    runtime manifest. Diagnostic/source-fold/engineering heads cannot become an
    ordinary interactive disease result through this loader.
    """
    from .assets import load_encoder
    from .train import load_head
    if type(allow_engineering) is not bool:
        raise ValueError('explicit engineering opt-in required')
    head, receipt = load_head(head_dir)
    engineering = receipt['engineering'] or receipt['fold'] is not None or receipt['arm'] == 'A'
    if engineering and not allow_engineering:
        raise ValueError('engineering/diagnostic head is not a production disease model')
    encoder, identity = load_encoder(admission_path)
    if receipt['encoder_identity'] != identity:
        raise ValueError('head belongs to a different encoder identity')
    head_identity = dict(arm=receipt['arm'], head_sha256=receipt['head_sha256'],
                         receipt_sha256=digest(receipt), base_seed=receipt['base_seed'],
                         status='engineering' if engineering else 'trained-final')
    return Predictor(encoder, head, identity, head_identity, engineering_only=engineering)
