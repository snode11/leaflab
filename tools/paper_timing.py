"""Extract anonymous timing observations for the paper from archived development runs."""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RETURNS = ROOT / "outputs/ravd/returns"
EVIDENCE = ROOT / "paper/ijcai2027/evidence"
HISTORIES = {
    "modern_ft_mnv3l_bnfix": ("20261208_E4_BN修正重跑/runs",),
    "modern_ft_mnv3l_mech": ("20261209_E4机制对照结果/runs",),
    "W3": ("20261210_补充实验汇总/runs/w3_reg_baselines",),
    "W4": ("20261210_补充实验汇总/runs/w4_naive_bn",),
    "tenview_dinov2_mnv3s": ("20261203_CUB开发/runs", "20261204_确认与复现/runs"),
    "tenview_dinov2_rn18": ("20261204_确认与复现/runs",),
    "p1_equal_macs_sv": ("20261204_确认与复现/runs",),
}


def extract():
    cache = {}
    for ds in ("cub", "aircraft"):
        logs = RETURNS / "20261203_教师缓存_GPU/logs"
        status = json.loads((logs / f"{ds}.json").read_bytes())
        if status["teacher_rc"] or status["status"] != "completed":
            raise ValueError(ds)
        entries = [json.loads(line.removeprefix("PROGRESS "))
                   for line in (logs / f"{ds}.log").read_text().splitlines() if line.startswith("PROGRESS ")]
        cache[ds] = {}
        for split in ("train", "val"):
            final, = (e for e in entries if e["action"] == "extract" and
                      e["split"] == split and e["done"] == e["total"])
            cache[ds][split] = final["seconds"]

    training = []
    with (EVIDENCE / "models.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            group, ds, arm = (row[k] for k in ("group", "dataset", "arm"))
            if group not in HISTORIES or row["selected_view"] != "1":
                continue
            short = group.startswith(("tenview_", "p1_"))
            if short and (ds != "cub" or arm not in ("B_a1", "sv_mnv3l", "sv_effb0")):
                continue
            candidates = [RETURNS / folder / row["run_name"] / "history.json"
                          for folder in HISTORIES[group]]
            history, = [p for p in candidates if p.is_file()]
            entries = json.loads(history.read_bytes())
            epochs = 20 if short else 60
            if [e["epoch"] for e in entries] != list(range(1, epochs + 1)):
                raise ValueError(row["run_name"])
            training.append(dict(model_id=row["model_id"], dataset=ds, group=group, arm=arm,
                                 seed=int(row["seed"]), epochs=epochs,
                                 train_seconds=sum(e["train_seconds"] for e in entries)))
    cars = json.loads((RETURNS / "W8_Cars_开发集/validation_summary.json").read_bytes())["pool_and_smoke"]
    swin = (RETURNS / "W8_SwinT_开发集/REPORT.md").read_text(encoding="utf-8")
    elapsed, = re.findall(r"墙钟耗时 (\d+) 小时 (\d+) 分 (\d+) 秒", swin)
    hours, minutes, seconds = map(int, elapsed)
    jobs, = re.findall(r"(\d+) 个作业共完成", swin)
    return dict(extraction_seconds=cache, training=training,
                swin_pool=dict(jobs=int(jobs), wall_seconds=hours*3600 + minutes*60 + seconds),
                cars_pool={k: cars[k] for k in ("jobs", "epochs_per_job", "wall_seconds")})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    path = EVIDENCE / "inputs/timing.json"
    data = extract()
    if args.check:
        if json.loads(path.read_bytes()) != data:
            raise SystemExit("Timing extract differs from archived records")
    else:
        path.write_text(json.dumps(data, allow_nan=False, indent=2) + "\n")
    print(len(data["training"]), "complete training histories", data["extraction_seconds"])
