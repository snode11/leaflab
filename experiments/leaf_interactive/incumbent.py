"""Accepted ten-view classifier; independent DINO retrieval, never a DINO head."""

from copy import deepcopy
import hashlib
import io
from pathlib import Path

from .adapter import LABELS, ModelAdapter, crop_image, image_uri

CHECKPOINT_SHA256 = 'cf9f5767562bd2bebb16b0c7315a21b63b4d18c95cd72d7b6f3c88273f7043ad'
SELECTION_SHA256 = '75e573d1d69b7f04109823abc720775e16492b517b111e073da081a2ba364c08'
SOURCE_SHA256 = '100c98efa6f0a5bdc928064e3f484945c971e8c4f0af4d94c689cb429be3a14f'
# Selection names the archive receipt; its member table pins the distinct
# final model receipt. Both are raw-byte identities, not canonical JSON hashes.
ARCHIVE_RECEIPT_SHA256 = '1d1c0729d6d025cdcb827349197495c348f1fd67058809862c7a5d4755f7803c'
CHECKPOINT_RECEIPT_SHA256 = 'c81c32c284dbcba3999aa82e55f816cf9adf8103ca0489ab7d7a49f98da91f7b'
RECIPE = dict(schema_version=1, recipe='leaf_cross_source_ten224_v1', image_size=224,
              view_count=10, views='original overview plus nine fixed overlapping tiles',
              normalization='ImageNet mean/std', fusion='equal overview/detail probabilities',
              source='experiments.leaf_reference.cross_source_data.image_views')


def _metadata(metadata):
    if (type(metadata) is not dict or metadata.get('method_id') != 'leaf_cross_source_fit_v1'
            or metadata.get('synthetic') is not False or metadata.get('arm') != 'cross_source'
            or metadata.get('fold') is not None or metadata.get('labels') != list(LABELS)
            or metadata.get('checkpoint_sha256') != CHECKPOINT_SHA256
            or metadata.get('source_manifest_sha256') != SOURCE_SHA256
            or metadata.get('config', {}).get('seed') != 20260926
            or metadata.get('config', {}).get('image_size') != 224):
        raise ValueError('Exact accepted primary-seed incumbent metadata required.')


class _IncumbentPredictor:
    def __init__(self, model, metadata, retrieval):
        _metadata(metadata)
        self.model, self.metadata, self.retrieval = model, deepcopy(metadata), retrieval

    def describe(self):
        return dict(schema_version=1, labels=list(LABELS), device='cpu', dtype='float32',
            engineering_only=False, preprocess_identity=deepcopy(RECIPE),
            model_identity=dict(schema_version=1, method='accepted_cross_source_ten_view_v1',
                labels=list(LABELS), checkpoint_sha256=CHECKPOINT_SHA256,
                selection_sha256=SELECTION_SHA256, source_manifest_sha256=SOURCE_SHA256,
                arm='cross_source', primary_seed=20260926),
            reference_identity=deepcopy(self.retrieval.identity),
            reference_relationship='Illustrative references use a separate frozen DINOv2 encoder, not the classifier; no score fusion.')

    def predict(self, image, *, mode='automatic', focus_box=None):
        from experiments.leaf_reference.deployment_app import predict_image
        selected = crop_image(image, focus_box) if mode == 'focus' else image
        result = predict_image(self.model, self.metadata, selected)
        return dict(self.describe(), scores=result['scores'], predicted_label=result['predicted_label'],
                    mode=mode, timing_ms=result['elapsed_seconds'] * 1000)

    def reference_features(self, image):
        return self.retrieval.reference_features(image)


class IncumbentAdapter(ModelAdapter):
    recipe = RECIPE['recipe']
    image_size = 224

    def __init__(self, model, metadata, retrieval):
        super().__init__(_IncumbentPredictor(model, metadata, retrieval))

    def input_views(self, image):
        """Reproduce original deterministic input preparation, without forwarding."""
        import torch
        from PIL import Image
        from experiments.leaf_reference.cross_source_data import image_views
        from experiments.leaf_reference.investigator import BOXES
        stream = io.BytesIO()
        image.save(stream, format='PNG')
        views = image_views(io.BytesIO(stream.getvalue()), image_size=224)
        mean = views.new_tensor([.485, .456, .406])[None, :, None, None]
        std = views.new_tensor([.229, .224, .225])[None, :, None, None]
        pixels = ((views * std + mean).clamp(0, 1) * 255).round().to(torch.uint8)
        result = []
        for index, value in enumerate(pixels):
            tile = Image.fromarray(value.permute(1, 2, 0).numpy())
            result.append(dict(kind='overview' if index == 0 else 'fixed_tile',
                region_id=None if index == 0 else index - 1,
                box=[0, 0, 1, 1] if index == 0 else list(BOXES[index - 1]),
                width=224, height=224, pixel_sha256=hashlib.sha256(tile.tobytes()).hexdigest(),
                tensor_sha256=hashlib.sha256(views[index].numpy().astype('<f4').tobytes()).hexdigest(),
                tensor_encoding='little-endian float32 CHW ImageNet-normalized',
                image_data_url=image_uri(tile)))
        return result


def _file(path):
    from experiments.leaf_refinement.assets import local_path, read_bytes
    path = local_path(path)
    return dict(path=str(path), sha256=hashlib.sha256(read_bytes(path)).hexdigest())


def _inputs(selection_path, checkpoint_path, source_manifest, dino_admission):
    from .references import _document
    from experiments.leaf_refinement.assets import _admit
    selection = _document(selection_path, SELECTION_SHA256)
    expected = dict(selected_arm='cross_source', primary_seed=20260926,
                    checkpoint_sha256=CHECKPOINT_SHA256, source_manifest_sha256=SOURCE_SHA256,
                    receipt_sha256=ARCHIVE_RECEIPT_SHA256)
    if any(selection.get(k) != v for k, v in expected.items()):
        raise ValueError('Accepted incumbent selection differs.')
    checkpoint = _file(checkpoint_path)
    receipt = _file(Path(checkpoint_path).parent / 'receipt.json')
    if checkpoint['sha256'] != CHECKPOINT_SHA256 or receipt['sha256'] != CHECKPOINT_RECEIPT_SHA256:
        raise ValueError('Accepted incumbent checkpoint/receipt differs.')
    source = _document(source_manifest, SOURCE_SHA256)
    if (source.get('schema_version') != 1 or source.get('synthetic') is not False
            or source.get('labels') != list(LABELS)):
        raise ValueError('Accepted real source required.')
    training = sorted((r for r in source['items'] if r['split'] == 'train'), key=lambda r:r['image_id'])
    if len(training) != 580 or len({r['image_id'] for r in training}) != 580:
        raise ValueError('Exact source training population required.')
    _, weights, identity = _admit(dino_admission)
    del weights  # Authenticate canonical asset once; never copy it into outputs.
    return training, identity


def prepare_incumbent(selection_path, checkpoint_path, source_manifest, image_root,
                      dino_admission, cache_root, output_root):
    """Explicit cache-only preparation: two new JSON files, no inference/fits."""
    from experiments.leaf_refinement.assets import local_path, json_bytes, write_new, digest
    from experiments.leaf_refinement.cache import FeatureCache
    from experiments.leaf_refinement.model import reference_features
    from experiments.leaf_refinement.runtime import PREPROCESS_IDENTITY
    from .references import load_reference_bank
    output = local_path(output_root)
    if output.exists():
        raise ValueError('Fresh preparation output directory required.')
    image_root = local_path(image_root)
    if not image_root.is_dir():
        raise ValueError('Existing source image root required.')
    cache_root = local_path(cache_root)
    training, encoder = _inputs(selection_path, checkpoint_path, source_manifest, dino_admission)
    cache_identity = dict(schema_version=1, encoder_identity=encoder, preprocess_identity=PREPROCESS_IDENTITY)
    cache = FeatureCache(cache_root, cache_identity)
    import torch
    previous = torch.get_num_threads()
    torch.set_num_threads(2)
    try:
        embeddings = {}
        with torch.inference_mode():
            for row in training:
                cls, patches = cache.get(row)  # Missing/corrupt cache refuses; no extraction fallback.
                embeddings[row['image_id']] = reference_features(cls[None], patches[None])[0].tolist()
    finally:
        torch.set_num_threads(previous)
    index = dict(schema_version=1, source_manifest_sha256=SOURCE_SHA256,
        encoder_identity=encoder, preprocess_identity=PREPROCESS_IDENTITY,
        embedding_recipe='normalized-cls-and-mean-patch-v1', embeddings=embeddings)
    output.mkdir(parents=True, exist_ok=False)
    index_path = output / 'references.json'
    write_new(index_path, json_bytes(index))
    index_pin = _file(index_path)
    load_reference_bank(source_manifest, index_path, source_sha256=SOURCE_SHA256,
                        index_sha256=index_pin['sha256'], encoder_identity=encoder,
                        preprocess_identity=PREPROCESS_IDENTITY)
    manifest = dict(schema_version=1, kind='accepted_incumbent_interactive_v1', labels=list(LABELS),
        classifier=dict(selection=_file(selection_path), checkpoint=_file(checkpoint_path),
                        receipt=_file(Path(checkpoint_path).parent / 'receipt.json'),
                        arm='cross_source', primary_seed=20260926, preprocess_identity=deepcopy(RECIPE)),
        source_manifest=_file(source_manifest), image_root=str(image_root),
        reference=dict(classifier_shared=False, admission=_file(dino_admission),
            encoder_identity=encoder, preprocess_identity=PREPROCESS_IDENTITY,
            cache_root=str(cache_root), cache_identity_sha256=digest(cache_identity), index=index_pin,
            embedding_recipe='normalized-cls-and-mean-patch-v1'))
    path = output / 'manifest.json'
    # Manifest last; all selected originals are rechecked before publishing.
    _inputs(selection_path, checkpoint_path, source_manifest, dino_admission)
    write_new(path, json_bytes(manifest))
    return dict(manifest_path=str(path), manifest_sha256=_file(path)['sha256'])


def validate_incumbent_manifest(manifest_path, *, expected_sha256):
    """Authenticate explicit incumbent route; never admits a failed DINO head."""
    from .references import _document, load_reference_bank
    from experiments.leaf_refinement.assets import local_path, digest
    from experiments.leaf_refinement.runtime import PREPROCESS_IDENTITY
    manifest = _document(manifest_path, expected_sha256)
    if (set(manifest) != {'schema_version','kind','labels','classifier','source_manifest','image_root','reference'}
            or manifest['schema_version'] != 1 or manifest['kind'] != 'accepted_incumbent_interactive_v1'
            or manifest['labels'] != list(LABELS)):
        raise ValueError('Explicit incumbent manifest required.')
    classifier, reference = manifest['classifier'], manifest['reference']
    if (set(classifier) != {'selection','checkpoint','receipt','arm','primary_seed','preprocess_identity'}
            or classifier['arm'] != 'cross_source' or classifier['primary_seed'] != 20260926
            or classifier['preprocess_identity'] != RECIPE or reference.get('classifier_shared') is not False):
        raise ValueError('Classifier and illustrative reference identities differ.')
    for pin in (classifier['selection'], classifier['checkpoint'], classifier['receipt'],
                manifest['source_manifest'], reference['admission'], reference['index']):
        if type(pin) is not dict or set(pin) != {'path','sha256'} or _file(pin['path']) != pin:
            raise ValueError('Manifest file binding differs.')
    _, encoder = _inputs(classifier['selection']['path'], classifier['checkpoint']['path'],
                         manifest['source_manifest']['path'], reference['admission']['path'])
    if (classifier['receipt']['path'] != str(Path(classifier['checkpoint']['path']).parent/'receipt.json')
            or reference['encoder_identity'] != encoder or reference['preprocess_identity'] != PREPROCESS_IDENTITY
            or reference['embedding_recipe'] != 'normalized-cls-and-mean-patch-v1'
            or reference['cache_identity_sha256'] != digest(dict(schema_version=1,
                encoder_identity=encoder, preprocess_identity=PREPROCESS_IDENTITY))):
        raise ValueError('Reference source/encoder/recipe binding differs.')
    if not local_path(manifest['image_root']).is_dir():
        raise ValueError('Local image root unavailable.')
    local_path(reference['cache_root'])
    load_reference_bank(manifest['source_manifest']['path'], reference['index']['path'],
        source_sha256=SOURCE_SHA256, index_sha256=reference['index']['sha256'],
        encoder_identity=encoder, preprocess_identity=PREPROCESS_IDENTITY)
    return manifest


class DinoReferences:
    """Frozen feature-only encoder. No learned or initialized DINO disease head."""
    def __init__(self, encoder, encoder_identity):
        from experiments.leaf_refinement.runtime import PREPROCESS_IDENTITY
        self.encoder = encoder
        self.identity = dict(schema_version=1, encoder_identity=deepcopy(encoder_identity),
                             preprocess_identity=deepcopy(PREPROCESS_IDENTITY),
                             embedding_recipe='normalized-cls-and-mean-patch-v1')

    def reference_features(self, image):
        import torch
        from experiments.leaf_refinement.runtime import preprocess
        from experiments.leaf_refinement.model import reference_features
        self.encoder.eval()
        with torch.inference_mode():
            outputs = self.encoder.forward_features(preprocess(image))
            return reference_features(outputs['x_norm_clstoken'], outputs['x_norm_patchtokens'])[0].tolist()


def main(argv=None):
    import argparse
    import json
    parser = argparse.ArgumentParser(description='Prepare fresh incumbent manifest/index from existing accepted assets and cache only.')
    for flag in ('selection-path','checkpoint-path','source-manifest','image-root','dino-admission','cache-root','output-root'):
        parser.add_argument('--' + flag, required=True)
    args = parser.parse_args(argv)
    print(json.dumps(prepare_incumbent(**vars(args)), sort_keys=True))


if __name__ == '__main__':
    main()
