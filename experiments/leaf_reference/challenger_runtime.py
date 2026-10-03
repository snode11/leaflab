"""CPU file-image inference for unchanged Challenger heads; no fitting or downloads.

This is a single-caller demo interface, not a governed benchmark producer.
All nine original-resolution crops are encoded once; exclusions reuse embeddings.
"""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import warnings

MAX_PIXELS = 40_000_000
MAX_FILE_BYTES = 20 * 1024**2
LIMITATIONS = ('Assumes a tomato leaf with one of three known disease classes. '
    'No healthy, unknown-disease or nonleaf rejection classifier is provided. '
    'Scores are not calibrated confidence or clinical/farmer-ready advice. '
    'Manual crop exclusions are sensitivity analysis, not automatic benchmark results; '
    'the gate was trained on full-nine crops and masked inputs are unvalidated. '
    'Fixed-feature heads only; no causal lesion explanation or accuracy guarantee.')


@contextmanager
def _cpu_threads():
    import torch
    previous = torch.get_num_threads()
    try:
        torch.set_num_threads(2)
        yield
    finally:
        torch.set_num_threads(previous)


def encode_image(encoder, image, *, image_size):
    # Lazy seam delegates directly to the unchanged cache producer.
    from .challenger_features import encode_image as encode
    return encode(encoder, image, image_size=image_size)


def _decode(source):
    from PIL import Image
    from .investigator import _oriented

    def checked(image):
        if (min(image.size) < 1 or image.width * image.height > MAX_PIXELS
                or getattr(image, 'n_frames', 1) != 1):
            raise ValueError('one static image within the 40-million-pixel bound required')
        image.load()
        # Work on a copy; existing EXIF/RGB helper leaves the caller unchanged.
        return _oriented(image.copy())

    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            if isinstance(source, Image.Image):
                return checked(source)
            if not isinstance(source, (str, Path)):
                raise ValueError('local image path or PIL image required')
            path = Path(source).absolute()
            if path.resolve() != path or not path.is_file() or not 0 < path.stat().st_size <= MAX_FILE_BYTES:
                raise ValueError('real local image file within the 20-MiB bound required')
            with path.open('rb') as stream, Image.open(stream) as image:
                return checked(image)
    except (OSError, SyntaxError, Image.DecompressionBombWarning, Image.DecompressionBombError):
        raise ValueError('invalid or oversized local image') from None


class PreparedImage:
    """One in-memory feature pair; no photo/cache file is written automatically."""
    def __init__(self, engine, overview, regions):
        self._engine = engine
        self._overview = overview.detach().clone()
        self._regions = regions.detach().clone()

    def predict(self, excluded_regions=()):
        import torch
        from .challenger import CONDITIONS, decide
        from .data import LABELS
        try:
            excluded = tuple(excluded_regions)
        except TypeError:
            raise ValueError('excluded regions must be a sequence of IDs') from None
        if (any(type(i) is not int or not 0 <= i < 9 for i in excluded)
                or len(set(excluded)) != len(excluded)):
            raise ValueError('unique built-in region IDs in 0..8 required')
        excluded = sorted(excluded)
        with _cpu_threads(), torch.inference_mode():
            mask = torch.ones(1, 9, dtype=torch.bool)
            mask[:, excluded] = False
            model = self._engine._model
            outputs = model(self._overview[None], self._regions[None], mask)
            decision = decide(outputs, model.gate(outputs['gate_features']), threshold=0.)
            conditions = {condition: dict(
                predicted_label=LABELS[int(decision[condition]['predictions'][0])],
                probabilities=decision[condition]['scores'][0].tolist()) for condition in CONDITIONS}
            result = dict(schema_version=1, interface='leaf_challenger_file_inference_v1',
                synthetic=self._engine._metadata['synthetic'], device='cpu', threads=2,
                labels=list(LABELS), conditions=conditions, excluded_regions=excluded,
                mode='manual_sensitivity' if excluded else 'automatic_full_nine',
                detail_available=bool(decision['detail_available'][0]),
                action='fusion' if bool(decision['actions'][0]) else 'preview',
                gate_value=float(decision['gate_values'][0]), threshold=0.,
                attention=outputs['attention'][0].tolist(),
                checkpoint_sha256=self._engine._metadata['checkpoint_sha256'],
                encoder_sha256=self._engine._metadata['encoder_sha256'],
                governed_benchmark_receipt=False, limitations=LIMITATIONS)
            json.dumps(result, allow_nan=False)  # Refuse any nonfinite output.
            return result


class Engine:
    def __init__(self, model, encoder, metadata):
        self._model = model
        self._encoder = encoder
        self._metadata = dict(metadata)

    def prepare(self, image):
        import torch
        with _cpu_threads(), torch.inference_mode():
            decoded = _decode(image)
            overview, regions = encode_image(self._encoder, decoded,
                                             image_size=self._metadata['image_size'])
            if (overview.shape != (576,) or regions.shape != (9, 576)
                    or any(v.dtype != torch.float32 or v.device.type != 'cpu'
                           or not torch.isfinite(v).all() for v in (overview, regions))):
                raise ValueError('finite CPU float32 encoder features required')
            return PreparedImage(self, overview, regions)


def load_engine(checkpoint_path, encoder_weights, *, synthetic=False):
    """Load strict selected heads and matching local encoder on CPU only.

    Synthetic=True permits deterministic random encoder weights only when the
    synthetic checkpoint declares no initializer. It never bypasses real pins.
    """
    if type(synthetic) is not bool:
        raise ValueError('exact boolean synthetic flag required')
    from .challenger_train import load_challenger
    from .challenger_features import build_feature_encoder, code_hashes
    from .investigator import ENCODER_SHA256
    with _cpu_threads():
        path = Path(checkpoint_path).absolute()
        if path.resolve() != path or not path.is_file():
            raise ValueError('real local selected checkpoint required')
        model, metadata = load_challenger(path)
        if (metadata['synthetic'] is not synthetic or metadata['feature_dim'] != 576
                or metadata['feature_code_sha256s'] != code_hashes()
                or type(metadata['image_size']) is not int
                or not 64 <= metadata['image_size'] <= 512
                or (not synthetic and metadata['image_size'] != 224)):
            raise ValueError('checkpoint feature/preprocessing/synthetic identity mismatch')
        expected = metadata['encoder_sha256']
        if ((expected is None and (not synthetic or encoder_weights is not None))
                or (expected is not None and (expected != ENCODER_SHA256 or encoder_weights is None))):
            raise ValueError('checkpoint and encoder initializer identity differ')
        encoder = build_feature_encoder(encoder_weights, synthetic=synthetic)
        model.cpu().eval().requires_grad_(False)
        encoder.cpu().eval().requires_grad_(False)
        return Engine(model, encoder, metadata)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkpoint', required=True, type=Path)
    parser.add_argument('--encoder-weights', type=Path)
    parser.add_argument('--image', required=True, type=Path)
    parser.add_argument('--exclude', nargs='*', type=int, default=[])
    parser.add_argument('--synthetic', action='store_true')
    args = parser.parse_args(argv)
    try:
        engine = load_engine(args.checkpoint, args.encoder_weights, synthetic=args.synthetic)
        result = engine.prepare(args.image).predict(excluded_regions=args.exclude)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == '__main__':
    main()
