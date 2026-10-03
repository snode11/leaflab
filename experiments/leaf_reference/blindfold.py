"""Disease hypotheses scored only against withheld pixels; no medical claims."""
import hashlib
import json
import random

import numpy as np
from PIL import Image, ImageOps

from .regions import oriented_rgb

METHOD_ID = "blindfold_leaf_v1"
CONDITIONS = ("whole_ce", "tile_ce", "blindfold_reconstruction", "blindfold_discriminative", "blindfold_combined")
RECONSTRUCTION_CONDITIONS = CONDITIONS[2:]
ENCODER_SHA256 = "047dcff4addef86ea5bc2eff13c9614dc11f47ab1160d0a71a25e7db994f4e1f"


def method_config():
    return dict(schema_version=1, method_id=METHOD_ID, image_size=224, grid=4, tile_size=56,
                center=[14, 42], target_size=16, target_resize="torch_area", fill=.5,
                image_resize="pil_bilinear_direct", orientation="exif_transpose_rgb",
                mean=[.485, .456, .406], std=[.229, .224, .225], flip_probability=.5,
                rng="sha256_json_seed_image_id_epoch_python_random_v1", score_scale=.05,
                discrimination_weight=.1, context_shift=1, context_error_threshold=.001,
                context_label_threshold=.05, decoder_hidden=128, class_embedding=8,
                reconstruction_parameter_cap=3_000_000, class_order=["early_blight", "late_blight", "leaf_mold"])


def prepare_image(image, *, seed, image_id, epoch, training):
    if (type(seed) is not int or seed < 0 or type(epoch) is not int or epoch < 0
            or type(image_id) is not str or not image_id or type(training) is not bool):
        raise ValueError("invalid blindfold transform identity")
    image = oriented_rgb(image).resize((224, 224), Image.Resampling.BILINEAR)
    if training:
        payload = json.dumps([seed, image_id, epoch], separators=(",", ":"), ensure_ascii=True).encode()
        rng = random.Random(int.from_bytes(hashlib.sha256(payload).digest(), "big"))
        if rng.random() < .5:
            image = ImageOps.mirror(image)
    return np.ascontiguousarray(np.asarray(image, dtype=np.float32).transpose(2, 0, 1) / 255)


def _rgb_tensor(value, shape):
    import torch
    if (not isinstance(value, torch.Tensor) or value.ndim != len(shape) or value.shape[0] < 1
            or tuple(value.shape[1:]) != shape[1:] or not value.is_floating_point()
            or not torch.isfinite(value).all() or (value < 0).any() or (value > 1).any()):
        raise ValueError("expected finite RGB tensor in [0,1] with frozen shape")


def split_tiles(rgb):
    """Row-major, nonoverlapping tiles; no content-dependent selection."""
    _rgb_tensor(rgb, (0, 3, 224, 224))
    return rgb.reshape(-1, 3, 4, 56, 4, 56).permute(0, 2, 4, 1, 3, 5).reshape(-1, 16, 3, 56, 56)


def mask_and_targets(rgb):
    from torch.nn import functional as F
    tiles = split_tiles(rgb)
    centers = tiles[:, :, :, 14:42, 14:42]
    targets = F.interpolate(centers.reshape(-1, 3, 28, 28), size=(16, 16), mode="area")
    masked = tiles.clone()
    masked[:, :, :, 14:42, 14:42] = .5
    return masked, targets.reshape(-1, 16, 3, 16, 16)


def score_patches(predictions, targets):
    """The complete classification rule; no additional class head or weighting."""
    _rgb_tensor(predictions, (0, 16, 3, 3, 16, 16))
    _rgb_tensor(targets, (0, 16, 3, 16, 16))
    if predictions.shape[0] != targets.shape[0] or predictions.device != targets.device:
        raise ValueError("prediction/target batch mismatch")
    tile_errors = (predictions - targets[:, :, None]).abs().mean(dim=(3, 4, 5))
    class_errors = tile_errors.mean(1)
    return dict(logits=-class_errors / .05, class_errors=class_errors, tile_errors=tile_errors)


def validate_output(output, *, condition, batch_size):
    import torch
    if condition not in CONDITIONS or not isinstance(output, dict) or set(output) != {"logits", "class_errors", "tile_errors"}:
        raise ValueError("invalid blindfold model output")
    logits = output["logits"]
    if (not isinstance(logits, torch.Tensor) or logits.shape != (batch_size, 3)
            or not logits.is_floating_point() or not torch.isfinite(logits).all()):
        raise ValueError("invalid or nonfinite model logits")
    if condition in RECONSTRUCTION_CONDITIONS:
        ce, te = output["class_errors"], output["tile_errors"]
        if (not isinstance(ce, torch.Tensor) or not isinstance(te, torch.Tensor)
                or ce.shape != (batch_size, 3) or te.shape != (batch_size, 16, 3)
                or ce.device != logits.device or te.device != logits.device
                or not torch.isfinite(ce).all() or not torch.isfinite(te).all()
                or (ce < 0).any() or (ce > 1).any() or (te < 0).any() or (te > 1).any()
                or not torch.allclose(ce, te.mean(1), atol=1e-6, rtol=1e-5)
                or not torch.allclose(logits, -ce / .05, atol=1e-6, rtol=1e-5)):
            raise ValueError("reconstruction error must entirely determine logits")
    elif output["class_errors"] is not None or output["tile_errors"] is not None:
        raise ValueError("CE controls cannot supply reconstruction errors")


def classification_loss(output, labels, *, condition):
    import torch
    from torch.nn import functional as F
    if (not isinstance(labels, torch.Tensor) or labels.ndim != 1 or labels.dtype != torch.long
            or (labels < 0).any() or (labels >= 3).any()):
        raise ValueError("invalid class targets")
    validate_output(output, condition=condition, batch_size=len(labels))
    if labels.device != output["logits"].device:
        raise ValueError("target device mismatch")
    if condition not in RECONSTRUCTION_CONDITIONS:
        return F.cross_entropy(output["logits"], labels)
    errors = output["class_errors"]
    correct = errors.gather(1, labels[:, None]).mean()
    discrimination = F.cross_entropy(-errors / .05, labels)
    if condition == "blindfold_reconstruction":
        return correct
    if condition == "blindfold_discriminative":
        return discrimination
    return correct + .1 * discrimination


def build_blindfold_model(condition, *, encoder_weights=None):
    if condition not in CONDITIONS:
        raise ValueError("unknown blindfold condition")
    if encoder_weights is not None:
        from .train import _sha
        if _sha(encoder_weights) != ENCODER_SHA256:
            raise ValueError("initializer differs from frozen MobileNet ImageNet weights")
    import torch
    from torch import nn
    from torchvision.models import mobilenet_v3_small

    class BlindfoldModel(nn.Module):
        def __init__(self):
            super().__init__()
            self.condition = condition
            self.encoder = mobilenet_v3_small(weights=None).features
            self.pool = nn.AdaptiveAvgPool2d(1)
            self.register_buffer("mean", torch.tensor([.485, .456, .406])[None, :, None, None])
            self.register_buffer("std", torch.tensor([.229, .224, .225])[None, :, None, None])
            if condition in RECONSTRUCTION_CONDITIONS:
                self.class_embedding = nn.Embedding(3, 8)
                self.decoder = nn.Sequential(nn.Linear(584, 128), nn.Hardswish(),
                                             nn.Linear(128, 3 * 16 * 16), nn.Sigmoid())
            else:
                self.head = nn.Sequential(nn.Linear(576, 1024), nn.Hardswish(), nn.Dropout(.2), nn.Linear(1024, 3))

        def features(self, rgb):
            return self.pool(self.encoder((rgb - self.mean) / self.std)).flatten(1)

        def predict_patches(self, masked_tiles):
            if self.condition not in RECONSTRUCTION_CONDITIONS:
                raise ValueError("CE control has no patch decoder")
            _rgb_tensor(masked_tiles, (0, 16, 3, 56, 56))
            if not (masked_tiles[:, :, :, 14:42, 14:42] == .5).all():
                raise ValueError("decoder input must have every target centre masked")
            features = self.features(masked_tiles.reshape(-1, 3, 56, 56))
            expanded = features[:, None, :].expand(-1, 3, -1)
            embeddings = self.class_embedding.weight[None].expand(len(features), -1, -1)
            predictions = self.decoder(torch.cat((expanded, embeddings), dim=2))
            return predictions.reshape(-1, 16, 3, 3, 16, 16)

        def forward(self, rgb, *, context_shift=False):
            _rgb_tensor(rgb, (0, 3, 224, 224))
            if type(context_shift) is not bool:
                raise ValueError("context_shift must be boolean")
            if self.condition in RECONSTRUCTION_CONDITIONS:
                masked, target = mask_and_targets(rgb)
                if context_shift:
                    masked = masked.roll(1, dims=1)
                return score_patches(self.predict_patches(masked), target)
            if context_shift:
                raise ValueError("context diagnostic requires a reconstruction condition")
            inputs = rgb if self.condition == "whole_ce" else split_tiles(rgb).reshape(-1, 3, 56, 56)
            logits = self.head(self.features(inputs))
            if self.condition == "tile_ce":
                logits = logits.reshape(len(rgb), 16, 3).mean(1)
            return dict(logits=logits, class_errors=None, tile_errors=None)

    model = BlindfoldModel()
    if condition in RECONSTRUCTION_CONDITIONS and sum(p.numel() for p in model.parameters()) >= 3_000_000:
        raise ValueError("reconstruction model exceeds parameter budget")
    if encoder_weights is not None:
        from .train import _initialize_encoder
        _initialize_encoder(model, encoder_weights)
    return model
