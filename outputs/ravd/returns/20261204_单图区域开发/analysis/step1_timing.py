"""Median per-epoch wall seconds of the step-one fits, by method, from saved histories (shared-GPU wall time)."""
import json
from collections import defaultdict
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent.parent / "step1_raw" / "runs"
rows = defaultdict(list)
for h in sorted(ROOT.glob("single_image_*/cub_mnv3l_*/history.json")):
    name = h.parent.name.removeprefix("cub_mnv3l_").rsplit("_s", 1)[0].split("_x")[0]
    rows[name] += [e["wall_seconds"] for e in json.loads(h.read_text())]
print(json.dumps({k: {"epochs": len(v), "median_epoch_wall_seconds": round(median(v), 1),
                      "median_fit_hours": round(20 * median(v) / 3600, 2)} for k, v in sorted(rows.items())}, indent=1))
