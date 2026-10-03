"""Untrained synthetic CPU timing only. Main runs the named-laptop benchmark once."""
import argparse
import importlib.metadata
import json
from pathlib import Path
import platform
import resource
import sys
import time

import numpy as np
from PIL import Image

from .models import build_model
from .transforms import MODES, prepare_inputs, transform_config


def benchmark(*, repeats=20, warmup=3, image_size=224, seed=20260921, threads=1, machine_label=None):
    if (type(repeats) is not int or not 3 <= repeats <= 100 or type(warmup) is not int
            or not 1 <= warmup <= 20 or type(threads) is not int or not 1 <= threads <= 16):
        raise ValueError("invalid bounded CPU benchmark configuration")
    started = time.perf_counter()
    import torch
    import_seconds = time.perf_counter() - started
    old_threads = torch.get_num_threads()
    torch.set_num_threads(threads)
    torch.manual_seed(seed)
    image = Image.fromarray(np.random.default_rng(seed).integers(0, 256, (448, 448, 3), dtype=np.uint8))
    concern, reference = [0, 0, .5, 1], [.5, 0, 1, 1]
    records = []
    try:
        for mode in MODES:
            cold_start = time.perf_counter()
            model = build_model(mode).cpu().eval()
            def step():
                values = prepare_inputs(image, concern, reference, mode, image_size)
                with torch.inference_mode():
                    output = model(torch.from_numpy(values).unsqueeze(0))
                if not torch.isfinite(output).all():
                    raise ValueError("nonfinite benchmark output")
            step()
            cold = time.perf_counter() - cold_start
            for _ in range(warmup):
                step()
            timings = []
            for _ in range(repeats):
                start = time.perf_counter()
                step()
                timings.append(time.perf_counter() - start)
            records.append(dict(mode=mode, cold_start_seconds=cold, warm_seconds=timings,
                warm_p50_seconds=float(np.percentile(timings, 50)),
                warm_p95_seconds=float(np.percentile(timings, 95)),
                parameter_count=sum(p.numel() for p in model.parameters()),
                parameter_bytes=sum(p.numel() * p.element_size() for p in model.parameters())))
            del model
    finally:
        torch.set_num_threads(old_threads)
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return dict(schema_version=1, device="cpu", trained=False, synthetic=True,
                machine=machine_label or f"{platform.system()} {platform.machine()} {platform.processor()}",
                python=platform.python_version(), repeats=repeats, warmup=warmup, seed=seed, threads=threads,
                input_size=image_size, transform_config=transform_config(), modes=records,
                torch_import_seconds=import_seconds, warm_p95_seconds=max(r["warm_p95_seconds"] for r in records),
                peak_rss_bytes=int(rss if sys.platform == "darwin" else rss * 1024),
                rss_scope="whole-process high-water mark; includes earlier modes/imports",
                parameter_bytes_scope="parameters only; not total deployment/runtime storage",
                versions={name: importlib.metadata.version(name) for name in ("torch", "torchvision", "numpy", "Pillow")})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=20)
    parser.add_argument("--warmup", type=int, default=3)
    parser.add_argument("--size", type=int, default=224)
    parser.add_argument("--threads", type=int, default=1)
    parser.add_argument("--machine-label")
    args = parser.parse_args()
    report = benchmark(repeats=args.repeats, warmup=args.warmup, image_size=args.size,
                       threads=args.threads, machine_label=args.machine_label)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: report[k] for k in ("device", "trained", "warm_p95_seconds", "peak_rss_bytes")}))


if __name__ == "__main__":
    main()
