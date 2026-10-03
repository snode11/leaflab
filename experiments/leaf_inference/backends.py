"""Thin adapters around accepted originals; no downloads or default selection."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path


def decode_input(model, data):
    """Keep each accepted model's original image boundary before runtime calls."""
    if model == 'compact':
        import base64
        from experiments.leaf_reference.investigator_app import decode_image
        return decode_image(base64.b64encode(data).decode('ascii'))
    if model == 'dino':
        from experiments.leaf_refinement.runtime import decode_image
        return decode_image(data)
    raise ValueError('explicit dino or compact model required')


class DinoBackend:
    def __init__(self, root):
        from experiments.leaf_dino_core import PlainDinoCore, CHECKPOINT_SHA256
        self.core = PlainDinoCore(
            root/'outputs/leaf_refinement/assets/dinov2_vits14/admission.json',
            root/'outputs/leaf_adaptation/followup_laptop_b_20260926/final-20260926-B',
            expected_checkpoint_sha256=CHECKPOINT_SHA256)
        # Snapshot the identity already authenticated by the unchanged strict core.
        self.identity = deepcopy(self.core._identity)

    def predict_bytes(self, data):
        return self.core.predict_bytes(data)


def _pinned_file(path, expected, *, document=False):
    from experiments.leaf_refinement.assets import read_bytes
    data = read_bytes(path)
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError('accepted compact asset identity mismatch')
    return json.loads(data) if document else None


class CompactBackend:
    def __init__(self, root):
        from experiments.leaf_interactive import incumbent as pins
        checkpoint = root/'outputs/leaf_reference/deployment_20260924/model/selected.pt'
        selection = _pinned_file(root/'outputs/research_notes/2026-09-24_deployment_selection.json',
                                 pins.SELECTION_SHA256, document=True)
        expected = dict(selected_arm='cross_source', primary_seed=20260926,
                        checkpoint_sha256=pins.CHECKPOINT_SHA256,
                        source_manifest_sha256=pins.SOURCE_SHA256,
                        receipt_sha256=pins.ARCHIVE_RECEIPT_SHA256)
        if any(selection.get(key) != value for key, value in expected.items()):
            raise ValueError('accepted compact primary selection required')
        _pinned_file(checkpoint, pins.CHECKPOINT_SHA256)
        _pinned_file(checkpoint.parent/'receipt.json', pins.CHECKPOINT_RECEIPT_SHA256)
        source = _pinned_file(root/'outputs/leaf_reference/deployment_20260924/provenance/source.json',
                              pins.SOURCE_SHA256, document=True)
        if (source.get('schema_version') != 1 or source.get('synthetic') is not False
                or source.get('labels') != list(pins.LABELS)):
            raise ValueError('accepted real source metadata required')
        # Never call incumbent._inputs: it also constructs unrelated retrieval authority.
        from experiments.leaf_reference.cross_source_train import load_cross_source
        self.model, self.metadata = load_cross_source(checkpoint, device='cpu')
        pins._metadata(self.metadata)
        import torch
        parameters = list(self.model.parameters())
        if (not parameters or any(p.device.type != 'cpu' or p.dtype != torch.float32
                                  or not torch.isfinite(p).all() for p in parameters)):
            raise ValueError('finite CPU FP32 compact model required')
        self.model.eval()
        self.identity = dict(checkpoint_sha256=pins.CHECKPOINT_SHA256,
                             checkpoint_receipt_sha256=pins.CHECKPOINT_RECEIPT_SHA256,
                             selection_sha256=pins.SELECTION_SHA256,
                             source_manifest_sha256=pins.SOURCE_SHA256,
                             arm='cross_source', primary_seed=20260926,
                             preprocess_identity=deepcopy(pins.RECIPE), device='cpu', dtype='float32')

    def predict_bytes(self, data):
        from experiments.leaf_reference.deployment_app import predict_image
        result = predict_image(self.model, self.metadata, decode_input('compact', data))
        # Original preprocessing/fusion remains intact; discard display-only views/timings.
        return dict(labels=result['labels'], probabilities=result['scores'],
                    predicted_label=result['predicted_label'])


def create_backend(model, root):
    root = Path(root).resolve()
    if model == 'dino':
        return DinoBackend(root)
    if model == 'compact':
        return CompactBackend(root)
    raise ValueError('explicit dino or compact model required; no fallback')
