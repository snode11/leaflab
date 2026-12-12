"""Check the four frozen CUB failures, optionally replaying one development epoch.

Pass --frozen, --runs and --release for a read-only provenance check. For one
diagnostic on an allocated GPU, also pass --replay RUN_NAME --out NEW_DIRECTORY.
The release is the original training tree. No test images or test predictions
are used. Eligibility alone does not authorize a full training run.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
from unittest.mock import patch

import torch


FROZEN = "79f26af85e2ccfb7fe6677dad8d6549cdef4eceb4bc9bf6c1dde92d889eaa1fe"
RELEASE = "2bc02df414f206889e4d84147bd4b0aa22713143"
# Digests cover config.json, history.json and run_record.json in that order.
RECORDS = {
    "tail_a_cub_oof_dinov2_mnv3l_region_uniform_vfixed_s307":
        "04cab328b78bd64a6ffc469feae2eb66febc799f0d8fd1eb1c34116725f7020a",
    "w2_tauswap_cub_t2p85_dinov2_mnv3l_region_uniform_donor_s101":
        "0166efa8b1eef56b7469e833d3c32eba4e205402d3c4de3cc8699dc535f7b25f",
    "w2_tauswap_cub_t2p85_dinov2_mnv3l_region_uniform_s101":
        "4cb660f2ad87089eb4e949194e6c39e170563be5661d3023a89e8b788b0f37bf",
    "w2_tauswap_cub_t2p85_dinov2_mnv3l_region_uniform_vfixed_s101":
        "22b2d1440f857f4a0e9fab9774f5ed608a9b5ffd1bbec2baeb333ea8b8f6ef72",
}


def inventory(frozen, runs, release):
    raw = frozen.read_bytes()
    if sha256(raw).hexdigest() != FROZEN:
        raise ValueError("unexpected Stage 2 freeze")
    plan = json.loads(raw)
    code = release / "experiments/ravd"
    hashes = {p.relative_to(code).as_posix(): sha256(p.read_bytes()).hexdigest()
              for p in code.rglob("*.py")}
    entries = {}
    for job in plan["missing_development"]:
        name = job["run_name"]
        directory, = runs.glob("*/" + name)
        files = [(directory / f).read_bytes() for f in ("config.json", "history.json", "run_record.json")]
        if sha256(b"".join(files)).hexdigest() != RECORDS[name]:
            raise ValueError(f"changed failure evidence for {name}")
        cfg, (epoch,), record = map(json.loads, files)
        if hashes != record["code_files_sha256"]:
            raise ValueError(f"expected the frozen RAVD sources at {RELEASE}")
        if (cfg["run_name"] != name or cfg["seed"] != job["seed"] or cfg["dataset"] != "cub"
                or record["status"] != "nan" or epoch["epoch"] != 1
                or epoch["nonfinite"] != ["val_fused_probs_or_nll"]):
            raise ValueError(f"unexpected failure for {name}")
        entries[name] = (cfg, epoch, record)
    if entries.keys() != RECORDS.keys():
        raise ValueError("incomplete failure inventory")
    return entries


def probabilities(ids, labels, a, b, fused):
    """Use float64 only to establish that a zero has a finite log probability."""
    n = len(ids)
    if (len(set(ids)) != n or not n or labels.shape != (n,) or a.shape != b.shape
            or a.shape != fused.shape or a.shape[0] != n or fused.dtype != torch.float32):
        raise ValueError("invalid validation rows")
    rows = torch.arange(n)
    truth = fused[rows, labels]
    zeros = truth == 0
    logp = torch.logaddexp(a.double().log_softmax(-1)[rows, labels],
                          b.double().log_softmax(-1)[rows, labels]) - math.log(2)
    finite = bool(a.isfinite().all() and b.isfinite().all())
    valid = bool(fused.isfinite().all() and (fused >= 0).all() and (fused <= 1).all())
    support = torch.bincount(labels)
    hits = torch.bincount(labels[fused.argmax(1) == labels], minlength=len(support))
    recalls = [Fraction(int(x), int(y)) for x, y in zip(hits, support) if y]
    return dict(images=n, logits_finite=finite, probabilities_valid=valid,
                logp64_finite=bool(logp.isfinite().all()),
                zero_true={ids[i]: float(logp[i]) if logp[i].isfinite() else None
                           for i in zeros.nonzero().flatten().tolist()},
                macro_recall=float(sum(recalls) / len(recalls)) if finite and valid else None)


@torch.no_grad()
def scan(model, loader, device, fuse):
    model.eval()
    params = [k for k, v in model.named_parameters() if not v.isfinite().all()]
    buffers = [k for k, v in model.named_buffers() if not v.isfinite().all()]
    ids, labels, a, b, fused = [], [], [], [], []
    for batch in loader:
        out = model(batch["views"].to(device))
        ids.extend(batch["image_ids"])
        labels.append(batch["y"])
        a.append(out["s_over"].cpu())
        b.append(out["pooled"].cpu())
        fused.append(fuse(out).cpu())
    report = probabilities(ids, torch.cat(labels), torch.cat(a), torch.cat(b), torch.cat(fused))
    return dict(nonfinite_parameters=params, nonfinite_buffers=buffers, **report)


def decide(evidence):
    if not all(evidence[k] for k in ("same_inputs", "loss_bit_equal", "order_equal", "same_failure")):
        return "unverified"
    if not evidence.get("trigger_finite") or "recal_error" in evidence:
        return "retain_missing"
    if not all(math.isfinite(x) for x in evidence["loss"].values()):
        return "retain_missing"
    for view in ("raw", "recal"):
        row = evidence.get(view)
        if row is None or row["images"] != 1000:
            return "unverified"
        if (row["nonfinite_parameters"] or row["nonfinite_buffers"] or not row["logits_finite"]
                or not row["probabilities_valid"] or not row["logp64_finite"]):
            return "retain_missing"
    trigger = evidence.get("trigger_view")
    if trigger not in ("raw", "recal") or not evidence.get("trigger_ids"):
        return "unverified"
    if not set(evidence["trigger_ids"]).issubset(evidence[trigger]["zero_true"]):
        return "unverified"
    return "eligible_underflow"


def replay(entry, release, dest):
    sys.path.insert(0, str(release.resolve()))
    from experiments.ravd import bn_recal, evaluate, students, train
    from experiments.ravd.data.dataset import RAVDDataset, make_loader

    for module in (bn_recal, evaluate, students, train):
        if not Path(module.__file__).resolve().is_relative_to(release.resolve()):
            raise ValueError("mixed training releases")
    cfg, old, record = entry
    if train.config_sha256(cfg) != record["config_sha256"]:
        raise ValueError("config mismatch")
    inputs = train._provenance(cfg, torch.device("cpu"))
    if inputs["input_sha256"] != record["input_sha256"] or inputs["code_sha256"] != record["code_sha256"]:
        raise ValueError("development inputs or source mismatch")
    if any(dest.resolve().is_relative_to(p.resolve()) for p in (release, Path(cfg["output_dir"]))):
        raise ValueError("use a separate replay directory")
    dest.mkdir(parents=True, exist_ok=False)
    evidence = dict(run_name=cfg["run_name"], seed=cfg["seed"], epoch=old["epoch"],
                    release=RELEASE, original_loss=old["loss_components"])
    raw_model = None

    def capture(model, loader, device):
        nonlocal raw_model
        if raw_model is None:
            raw_model = model
        try:
            return evaluate.evaluate_model(model, loader, device)
        except FloatingPointError as exc:
            # Read the exact failing batch from the frozen validator before scanning both views.
            tb = exc.__traceback__
            while tb.tb_next:
                tb = tb.tb_next
            frame = tb.tb_frame.f_locals
            if str(exc) != "non-finite fused probability or NLL" or "probs" not in frame:
                raise
            probs, y = frame["probs"], frame["y"]
            trigger = probs.gather(1, y[:, None]).flatten() == 0
            evidence["trigger_ids"] = [frame["batch"]["image_ids"][i]
                                       for i in trigger.nonzero().flatten().tolist()]
            evidence["trigger_view"] = "raw" if model is raw_model else "recal"
            evidence["trigger_finite"] = bool(probs.isfinite().all() and (probs >= 0).all()
                                              and frame["s_over"].isfinite().all()
                                              and frame["detail"].isfinite().all())
            val = make_loader(RAVDDataset(cfg, "val"), cfg["batch_size"], num_workers=4)
            evidence["raw"] = scan(raw_model, val, device, students.fused_probs)
            if model is raw_model:
                model = deepcopy(raw_model)
                try:
                    bn_recal.recalibrate_overviews(model, cfg, device, 4)
                except ValueError as error:
                    if str(error) != "invalid BN running statistics or update count":
                        raise
                    evidence["recal_error"] = str(error)
                    raise exc
            evidence["recal"] = scan(model, val, device, students.fused_probs)
            raise

    with patch.object(train, "evaluate_model", capture):
        rec = train.run_training(cfg, run_root=dest, num_workers=4, device="cuda:0", through_epoch=1)
    epoch, = json.loads((dest / cfg["run_name"] / "history.json").read_bytes())
    loss = epoch["loss_components"]
    original = old["loss_components"]
    evidence.update(loss=loss, same_failure=rec["status"] == "nan" and epoch.get("nonfinite") == old["nonfinite"],
                    same_inputs=all(rec[k] == record[k] for k in
                                    ("input_sha256", "initial_state_sha256", "config_sha256", "code_sha256")),
                    order_equal=epoch["order_sha256"] == old["order_sha256"],
                    loss_bit_equal=loss.keys() == original.keys() and all(
                        float(v).hex() == float(original[k]).hex() for k, v in loss.items()))
    evidence["decision"] = decide(evidence)
    evidence["loss"] = {k: v if math.isfinite(v) else None for k, v in loss.items()}
    with (dest / "diagnostic.json").open("x") as fp:
        json.dump(evidence, fp, indent=2, allow_nan=False)
    return evidence["decision"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("frozen", "runs", "release"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--replay", choices=sorted(RECORDS))
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if bool(args.replay) != bool(args.out):
        parser.error("--replay and --out must be supplied together")
    entries = inventory(args.frozen, args.runs, args.release)
    if args.replay:
        print(replay(entries[args.replay], args.release, args.out))
    else:
        print(json.dumps(sorted(entries), indent=2))


if __name__ == "__main__":
    main()
