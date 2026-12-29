"""Development history, epoch-1 native verification and checkpoint integrity."""
from __future__ import annotations

import math

from .. import train
from ..cars_calibrated.checks import checkpoint, history_summary, persist
from ..gcal_plan import check

__all__ = ["checkpoint", "compare_epoch1", "epoch1_summary", "history_summary", "persist"]


def epoch1_summary(history: list, c: dict) -> dict:
    check(isinstance(history, list) and len(history) >= 1, f"{c['run_name']} empty history")
    h = history[0]
    n = 4994
    steps = n // c["batch_size"]
    expected_order = train.order_sha256(train.epoch_order(n, c["seed"], 1))
    check(h.get("epoch") == 1 and "nonfinite" not in h
          and h.get("steps") == steps and h.get("samples") == steps * c["batch_size"]
          and h.get("order_sha256") == expected_order,
          f"{c['run_name']} invalid epoch 1 order or step count")
    losses = h.get("loss_components")
    check(isinstance(losses, dict) and losses
          and all(type(v) in (int, float) and math.isfinite(v) for v in losses.values()),
          f"{c['run_name']} invalid epoch 1 loss_components")
    keys = ["val_metrics", "val_metrics_raw"] if c.get("val_bn_recal") else ["val_metrics"]
    check(("val_metrics_raw" in h) == bool(c.get("val_bn_recal")),
          f"{c['run_name']} unexpected val_metrics_raw presence")
    for k in keys:
        m = h.get(k)
        check(isinstance(m, dict) and set(m) == {"macro_recall", "accuracy", "nll"}
              and 0 <= m["macro_recall"] <= 1 and 0 <= m["accuracy"] <= 1 and m["nll"] >= 0,
              f"{c['run_name']} invalid epoch 1 {k}")
    out = dict(
        epoch=1,
        order_sha256=h["order_sha256"],
        steps=h["steps"],
        samples=h["samples"],
        loss_components=losses,
        val_metrics=h["val_metrics"],
    )
    if c.get("val_bn_recal"):
        out["val_metrics_raw"] = h["val_metrics_raw"]
    for lr_key in ("lr_head", "lr_encoder"):
        if lr_key in h:
            val = h[lr_key]
            check(type(val) in (int, float) and math.isfinite(val) and val >= 0,
                  f"{c['run_name']} invalid {lr_key}")
            out[lr_key] = val
    train._json_sha256(out)
    return out


def compare_epoch1(name: str, c: dict, actual_init: str, actual_ep1: dict,
                   ref_init: str, ref_ep1: dict) -> dict:
    """Compare epoch-1 rerun against the archived history, noting any field absent in the archive."""
    check(actual_init == ref_init, f"{name} initial_state_sha256 mismatch")
    checked, skipped = ["initial_state_sha256"], []
    for key in ("order_sha256", "steps", "samples", "lr_head", "lr_encoder",
                "loss_components", "val_metrics", "val_metrics_raw"):
        if key == "val_metrics_raw" and not c.get("val_bn_recal"):
            skipped.append("val_metrics_raw (val_bn_recal is False for raw Swin-T selection)")
            continue
        if key not in ref_ep1:
            skipped.append(f"{key} (absent from archived history)")
            continue
        check(key in actual_ep1 and actual_ep1[key] == ref_ep1[key],
              f"{name} epoch 1 {key} differs from archive")
        checked.append(key)
    return dict(checked_fields=checked, skipped_fields=skipped)
