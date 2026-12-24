"""Development history and selection integrity."""
from .. import train
from ..gcal_plan import check
from ..target_audit.references import order_digest


def history_summary(history, c):
    train._json_sha256(history)
    n = {"cars": 7164, "cub": 4994}[c["dataset"]]
    keys = ["val_metrics", "val_metrics_raw"] if c["val_bn_recal"] else ["val_metrics"]
    order = order_digest(history)
    for h in history:
        check("nonfinite" not in h and h["loss_components"] and h["steps"] == n // c["batch_size"]
              and h["samples"] == h["steps"] * c["batch_size"]
              and h["order_sha256"] == train.order_sha256(train.epoch_order(n, c["seed"], h["epoch"]))
              and ("val_metrics_raw" in h) == c["val_bn_recal"]
              and all(set(h[k]) == {"macro_recall", "accuracy", "nll"} and 0 <= h[k]["macro_recall"] <= 1
                      and 0 <= h[k]["accuracy"] <= 1 and h[k]["nll"] >= 0 for k in keys),
              f"{c['run_name']} invalid epoch {h['epoch']}")
    best = max(history, key=lambda h: h["val_metrics"]["macro_recall"])
    return dict(epoch=best["epoch"], val_mr=best["val_metrics"]["macro_recall"], order=order,
                validation=train._json_sha256([[h[k] for k in keys] for h in history]))


def checkpoint(path, epoch, expected=None):
    import torch
    digest = train.file_sha256(path)
    check(expected is None or digest == expected, f"{path} identity")
    state = torch.load(path, map_location="cpu", weights_only=True)
    weights = state["model_state_dict"]
    check(state["epoch"] == epoch and weights and all(torch.isfinite(t).all() for t in weights.values()),
          f"{path} selection or nonfinite state")
    return digest


def persist(path, data):
    from ..evaluate import write_json
    from ..gcal_plan import read
    path.parent.mkdir(exist_ok=True, parents=True)
    if path.exists():
        check(train._json_sha256(read(path)) == train._json_sha256(data), f"refuse to replace {path}")
    else:
        write_json(path, data)
