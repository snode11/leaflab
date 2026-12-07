"""Sealed development overviews and cumulative BatchNorm statistics for E4."""
from __future__ import annotations

import torch
from torch.nn.modules.batchnorm import _BatchNorm

from .data.dataset import _ImageRows, _read_manifest, epoch_order, make_loader

BATCH = 12
ORDER_SEED = 17


def development_images(config, split):
    if split not in ("train", "val"):
        raise ValueError("BN diagnostics accept train and val only")
    manifest = _read_manifest(config)
    if manifest.get("scope") != "development" or manifest.get("test_sealed") is not True:
        raise ValueError("expected a sealed development manifest")
    if {r["split"] for r in manifest["records"]} != {"train", "val"}:
        raise ValueError("expected only training and validation records")
    rows = ((i, r) for i, r in enumerate(manifest["records"]) if r["split"] == split)
    return _ImageRows(manifest, config["image_root"], rows, input_resolution=config["input_resolution"])


@torch.no_grad()
def recalibrate(model, batches, expected_ids, device):
    model.requires_grad_(False).eval()
    layers = [m for m in model.modules() if isinstance(m, _BatchNorm)]
    if not layers or not all(m.track_running_stats for m in layers):
        raise ValueError("expected tracked BatchNorm layers")
    for layer in layers:
        layer.reset_running_stats()
        layer.momentum = None
        layer.train()
    if any(m.training for m in model.modules() if not isinstance(m, _BatchNorm)):
        raise ValueError("a non-BatchNorm module is in train mode")
    ids = []
    sizes = []
    for batch in batches:
        ids.extend(batch["image_ids"])
        sizes.append(len(batch["image_ids"]))
        model(batch["views"].to(device))
    used = len(expected_ids) // BATCH * BATCH
    if ids != expected_ids[:used] or not sizes or any(n != BATCH for n in sizes):
        raise ValueError("training coverage, batch size or sample order differs")
    if any(int(m.num_batches_tracked) != len(sizes) or
           not (torch.isfinite(m.running_mean).all() and torch.isfinite(m.running_var).all()) for m in layers):
        raise ValueError("invalid BN running statistics or update count")
    model.eval()
    return {"images": len(ids), "batches": len(sizes), "last_batch_size": sizes[-1],
            "bn_layers": len(layers), "updates_per_layer": len(sizes), "order_seed": ORDER_SEED,
            "order_epoch": 1, "drop_last": True, "available_images": len(expected_ids),
            "dropped_images": len(expected_ids) - used, "dropped_image_ids": expected_ids[used:],
            "all_included_ids_checked": True}


def recalibrate_overviews(model, config, device, num_workers, *, wrap_batches=iter,
                          dataset=None, order=None):
    if dataset is None:
        resolution = config.get("input_resolution", 352)
        dataset = development_images({**config, "input_resolution": resolution}, "train")
    if order is None:
        order = epoch_order(len(dataset), ORDER_SEED, 1)
    loader = make_loader(dataset, BATCH, order=order, drop_last=True, num_workers=num_workers)
    return recalibrate(model, wrap_batches(loader), [dataset.image_ids[i] for i in order], device)
