"""Authenticated missing-only bridge targets; no scientific imports at entry.

``prepare_targets`` accepts the closed request documented by ``REQUEST_KEYS``.
All path values are absolute, nonsymlink paths; ``s1_aligned`` alone may be None.
``population_file`` is the original S2 population JSON; ``input_inventory`` is
its pinned files inventory. ``pins`` has exactly ``PIN_KEYS``; population and
inventory hashes refer to raw files, not a recanonicalized representation.
``reused_teacher_seconds`` explicitly attributes prior required target supply;
new physical loading/audit/extraction is added, not multiplied by the six fits.
Generated fixtures must opt in and cannot become native cache identities.
"""

from collections import Counter, defaultdict
import copy
import hashlib
import io
import json
import math
import os
from pathlib import Path
import platform
import re
import sys
import time
import uuid

from .core import canonical_bytes, digest, validate_population


REQUEST_KEYS = frozenset(("schema", "generated", "inputs", "population_file", "input_inventory",
                          "s1_aligned", "s2_teacher", "output", "reused_teacher_seconds", "pins"))
PIN_KEYS = frozenset(("population_sha256", "input_inventory_sha256", "encoder_sha256", "head_sha256",
                     "class_order", "s1_journal_sha256", "s1_receipt_sha256", "s1_aggregate_sha256",
                     "s2_journal_sha256"))
ENCODER_SHA = "0b8b82f85de91b424aded121c7e1dcc2b7bc6d0adeea651bf73a13307fad8c73"
HEAD_SHA = "c979e1ee70ff87a0a2670ce05d5e1a19e41758c3a144adc84818f3fe4e4411ec"
POPULATION_SHA = "f9492cb8ce353947572b8052e2fcf2ad22aeddee1a03207ca4d929ad2ba241f2"
INVENTORY_SHA = "d9e8d25f3d23808c341a67314647f4ef5bd6278fae8cfa68481551c6bf951337"
S2_JOURNAL_SHA = "464bf6ed2566a99fb51825060183d76024b9e7e7c31aa4d5dbba1c4ea738d33f"
S1_PINS = {
    "s1_journal_sha256": "e38e66174a85a07243c4dd8cdb16625ab44672e4df34a04ccd4274221fb77c44",
    "s1_receipt_sha256": "67b2df4d6db5b55cf2900199b1687f5973051413f59a4f4f48ba16e65bdad6e2",
    "s1_aggregate_sha256": "64c6b66bc674426064061a418145e45f05f7a78494d9e1484d86b63f51b981e9",
}
S1_TASK = "leaflab_flowers102_view_transfer_v1"
ALIGNED_RECIPE = "EXIF_RGB_original_crop_direct_bilinear_square_ImageNet_no_second_crop"
S1_ENVIRONMENT = dict(OMP_NUM_THREADS="2", OPENBLAS_NUM_THREADS="2", MKL_NUM_THREADS="2",
                      CUBLAS_WORKSPACE_CONFIG=":4096:8", HF_HUB_OFFLINE="1", XFORMERS_DISABLED="1")
S1_ARITHMETIC_POLICY = dict(schema="s1-aligned-arithmetic-v1", torch_threads=2,
                            cuda_matmul_allow_tf32=False, cudnn_allow_tf32=False,
                            cudnn_benchmark=False, deterministic_algorithms=True,
                            environment=dict(S1_ENVIRONMENT))


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _path(value, *, directory=True, new=False):
    if type(value) is not str or not value or "\x00" in value:
        raise ValueError("absolute target path required")
    p = Path(value)
    if not p.is_absolute() or p.is_symlink() or p != p.resolve():
        raise ValueError("absolute nonsymlink target path required")
    if not new and not (p.is_dir() if directory else p.is_file()):
        raise ValueError("required target path is absent")
    return p


def _bound(root, name, expected, *, size=None):
    p = root / name
    if p.is_symlink() or not p.resolve().is_relative_to(root.resolve()) or not p.is_file():
        raise ValueError("target payload path identity differs")
    raw = p.read_bytes()
    if _sha(raw) != expected or (size is not None and len(raw) != size):
        raise ValueError("target payload SHA/size identity differs")
    return raw


def _request(rows, request):
    if type(request) is not dict or set(request) != REQUEST_KEYS:
        raise ValueError("closed target request required")
    if request["schema"] != "teaching-bridge-target-request-v1" or type(request["generated"]) is not bool:
        raise ValueError("target request schema/generated identity differs")
    if not request["generated"] and platform.system() != "Linux":
        raise RuntimeError("real target preparation requires admitted Linux/CUDA; no Mac fallback")
    pins = request["pins"]
    if type(pins) is not dict or set(pins) != PIN_KEYS:
        raise ValueError("closed target pins required")
    if request["generated"] and (len(rows) > 16 or pins.get("head_sha256") == HEAD_SHA
                                 or pins.get("encoder_sha256") == ENCODER_SHA
                                 or pins.get("population_sha256") == POPULATION_SHA):
        raise ValueError("generated targets require a small nonproduction fixture")
    if (pins["class_order"] != list(range(102))
            or any(type(i) is not int for i in pins["class_order"])):
        raise ValueError("exact ordered 102-class target vocabulary required")
    for key, value in pins.items():
        if key == "class_order":
            continue
        if key.startswith("s1_") and request["s1_aligned"] is None:
            if value is not None:
                raise ValueError("absent S1 supply must have absent pins")
        elif type(value) is not str or re.fullmatch("[a-f0-9]{64}", value) is None:
            raise ValueError("target SHA pin required")
    if not request["generated"] and any(pins[k] != expected for k, expected in (
            ("encoder_sha256", ENCODER_SHA), ("head_sha256", HEAD_SHA),
            ("population_sha256", POPULATION_SHA), ("input_inventory_sha256", INVENTORY_SHA),
            ("s2_journal_sha256", S2_JOURNAL_SHA))):
        raise ValueError("frozen native target/source identity differs")
    if (not request["generated"] and request["s1_aligned"] is not None
            and any(pins[k] != value for k, value in S1_PINS.items())):
        raise ValueError("frozen native S1 target identity differs")
    seconds = request["reused_teacher_seconds"]
    if type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds < 0:
        raise ValueError("finite nonnegative reused teacher cost required")
    roots = {k: _path(request[k], directory=k not in ("population_file", "input_inventory"),
                      new=k == "output") for k in
             ("inputs", "population_file", "input_inventory", "s2_teacher", "output")}
    roots["s1_aligned"] = None if request["s1_aligned"] is None else _path(request["s1_aligned"])
    if any(roots["output"] == roots[k] or roots["output"].is_relative_to(roots[k])
           or roots[k].is_relative_to(roots["output"])
           for k in ("inputs", "s2_teacher", "s1_aligned") if roots[k] is not None):
        raise ValueError("target output must be separate from immutable inputs")
    validate_population(rows, generated=request["generated"])
    for row in rows:
        if (not re.fullmatch("[1-9][0-9]*", row["image_id"]) or int(row["image_id"]) > 8189
                or type(row.get("width")) is not int or type(row.get("height")) is not int):
            raise ValueError("source image/dimension identity differs")
        _canonical_boxes(row["width"], row["height"])
    pop = roots["population_file"]
    if json.loads(_bound(pop.parent, pop.name, pins["population_sha256"])) != rows:
        raise ValueError("exact source population identity differs")
    inv = roots["input_inventory"]
    items = json.loads(_bound(inv.parent, inv.name, pins["input_inventory_sha256"]))["files"]
    inventory = {r["path"]: r for r in items}
    if len(inventory) != len(items):
        raise ValueError("duplicate input inventory path")
    for row in rows:
        entry = inventory.get(row["path"], {})
        if any(entry.get(k) != row[k] for k in ("sha256", "bytes")):
            raise ValueError("source input inventory identity differs")
    for name, pin in (("teacher/selected-head.npz", "head_sha256"),
                      ("dino/dinov2_vitb14_pretrain.pth", "encoder_sha256")):
        if inventory.get(name, {}).get("sha256") != pins[pin]:
            raise ValueError("teacher/head inventory identity differs")
    return roots, sorted((r for r in rows if r["split"] == "train"), key=lambda r: int(r["image_id"]))


def _canonical_boxes(width, height):
    """Whole image, then the original nine floor/ceil half-image rectangles."""
    if type(width) is not int or type(height) is not int or min(width, height) < 1:
        raise ValueError("positive integer oriented dimensions required")
    return [[0, 0, width, height]] + [
        [x * width // 4, y * height // 4,
         ((x + 2) * width + 3) // 4, ((y + 2) * height + 3) // 4]
        for y in range(3) for x in range(3)
    ]


def _canonical_crops(image, flip):
    """Crop the already EXIF-oriented RGB whole image, after its keyed flip."""
    if type(flip) is not bool:
        raise ValueError("flip must be boolean")
    from PIL import ImageOps

    if flip:
        image = ImageOps.mirror(image)
    boxes = _canonical_boxes(*image.size)
    return [image] + [image.crop(box) for box in boxes[1:]]


def _source_image(row, inputs):
    from experiments.teaching_pilot.images import decode
    raw = _bound(Path(inputs), row["path"], row["sha256"], size=row["bytes"])
    image = decode(raw, row)
    if image.size != (row["width"], row["height"]):
        raise ValueError("oriented source dimensions differ")
    return image


def _aligned_tensor(row, flip, inputs):
    # Re-enter the retained exact S1 normalization after whole-image mirroring.
    from experiments.flowers102.model import normalized_views
    image = _canonical_crops(_source_image(row, inputs), flip)[0]
    stream = io.BytesIO()
    image.save(stream, format="PNG")
    return normalized_views(stream.getvalue(), condition="compact", size=448)


def _teacher_input_hashes(row, flip, inputs):
    return [_sha(v.contiguous().numpy().tobytes()) for v in _aligned_tensor(row, flip, inputs)]


def _global_input_hash(row, flip, inputs):
    from PIL import ImageOps
    from experiments.flowers102_dino.native import normalized_image
    image = _source_image(row, inputs)
    if flip:
        image = ImageOps.mirror(image)
    stream = io.BytesIO()
    image.save(stream, format="PNG")
    return _sha(normalized_image(stream.getvalue()).contiguous().numpy().tobytes())


def _head_arrays(inputs, expected):
    import numpy as np
    raw = _bound(Path(inputs), "teacher/selected-head.npz", expected)
    with np.load(io.BytesIO(raw), allow_pickle=False) as doc:
        theta = doc["theta"].copy()
        if doc.files != ["theta"] or theta.shape != (102 * 769,) or theta.dtype != np.float64:
            raise ValueError("teacher head shape/precision differs")
    if not np.isfinite(theta).all():
        raise ValueError("nonfinite teacher head")
    return theta[:102 * 768].reshape(102, 768), theta[102 * 768:]


def _array(value, shape, dtype):
    import numpy as np
    if not isinstance(value, np.ndarray) or value.shape != shape or value.dtype != dtype or not np.isfinite(value).all():
        raise ValueError("target shape/precision/finite identity differs")
    return value


def _load_s2_payload(raw):
    import torch
    z = torch.load(io.BytesIO(raw), map_location="cpu", weights_only=True)
    if not isinstance(z, torch.Tensor) or z.dtype != torch.float32:
        raise ValueError("S2 target tensor precision differs")
    return z.detach().cpu().numpy()


def _globals(train, roots, pins, check):
    import numpy as np
    raw = _bound(roots["s2_teacher"], "journal.json", pins["s2_journal_sha256"])
    doc = json.loads(raw)
    identity = _sha((pins["encoder_sha256"] + pins["head_sha256"]).encode())
    if (doc.get("complete") is not True or doc.get("state_unchanged") is not True
            or doc.get("teacher_identity") != identity or doc.get("encoder_sha256") != pins["encoder_sha256"]
            or doc.get("head_sha256") != pins["head_sha256"]):
        raise ValueError("S2 global teacher identity differs")
    entries = doc.get("rows", [])
    by_id = {e.get("image_id"): e for e in entries}
    if len(by_id) != len(entries) or set(by_id) != {r["image_id"] for r in train}:
        raise ValueError("exact train-only S2 global inventory required")
    values = []
    for row in train:
        check()
        entry = by_id[row["image_id"]]
        if (entry.get("split") != "train" or entry.get("label") != row["label"]
                or entry.get("source_sha256") != row["sha256"] or entry.get("shape") != [2, 17, 102]):
            raise ValueError("S2 global source/class/order identity differs")
        hashes = entry.get("input_tensor_sha256")
        if (type(hashes) is not list or len(hashes) != 2
                or any(type(h) is not list or len(h) != 17 for h in hashes)):
            raise ValueError("S2 flip/input identity differs")
        for flip in (False, True):
            if hashes[int(flip)][0] != _global_input_hash(row, flip, roots["inputs"]):
                raise ValueError("S2 global flip/input tensor identity differs")
        payload = _bound(roots["s2_teacher"], f"logits-{row['image_id']}.pt", entry["logits_sha256"])
        z = _array(_load_s2_payload(payload), (2, 17, 102), np.float32)
        values.append(z[:, 0].copy())  # never candidate logits and never extra global extraction
    return np.stack(values)


def _s1_reuse(train, roots, pins, head, check):
    import numpy as np
    root = roots["s1_aligned"]
    if root is None:
        return {}
    journal = json.loads(_bound(root, "journal.json", pins["s1_journal_sha256"]))
    receipt = json.loads(_bound(root, "receipt.json", pins["s1_receipt_sha256"]))
    if (journal.get("task_id") != S1_TASK or journal.get("complete") is not True
            or any(journal.get(k) != pins[k] for k in ("head_sha256", "encoder_sha256"))
            or any(receipt.get(k) != v for k, v in dict(task_id=S1_TASK, images=len(train),
                views=len(train) * 10, validation_views=0, test_views=0,
                head_sha256=pins["head_sha256"], encoder_sha256=pins["encoder_sha256"],
                targets_sha256=pins["s1_aggregate_sha256"], journal_sha256=pins["s1_journal_sha256"]).items())):
        raise ValueError("S1 aligned teacher/receipt identity differs")
    entries = journal.get("rows", [])
    by_id = {str(e.get("image_id")): e for e in entries}
    if len(entries) != len(by_id) or set(by_id) != {r["image_id"] for r in train}:
        raise ValueError("exact S1 train-only journal required")
    with np.load(io.BytesIO(_bound(root, "view-targets.npz", pins["s1_aggregate_sha256"])), allow_pickle=False) as doc:
        if doc.files != ["image_ids", "logits"] or doc["image_ids"].dtype != np.int64:
            raise ValueError("S1 aggregate vocabulary/precision differs")
        ids, all_logits = doc["image_ids"].tolist(), doc["logits"].copy()
    _array(all_logits, (len(train), 10, 102), np.float64)
    if len(set(ids)) != len(ids) or set(ids) != {int(r["image_id"]) for r in train}:
        raise ValueError("S1 aggregate image order differs")
    aggregate = {str(i): all_logits[n] for n, i in enumerate(ids)}
    reused = {}
    w, b = head
    for row in train:
        check()
        i = row["image_id"]
        e = by_id[i]
        expected_meta = dict(oriented_size=[row["width"], row["height"]],
                             bounds=_canonical_boxes(row["width"], row["height"]), size=448, recipe=ALIGNED_RECIPE)
        if (type(e.get("image_id")) is not int or e["image_id"] != int(i)
                or any(e.get(k) != row[k] for k in ("label", "sha256", "split"))
                or e.get("path") != f"{int(i):05d}.npz" or e.get("geometry") != expected_meta
                or e.get("view_indices") != list(range(10))):
            raise ValueError("S1 source/label/view/geometry identity differs")
        hashes = _teacher_input_hashes(row, False, roots["inputs"])
        if e.get("input_tensor_sha256") != hashes:
            raise ValueError("S1 aligned input tensor identity differs")
        if not (root / e["path"]).exists():
            continue  # explicit partial availability; exact ten missing entries remain
        raw = _bound(root, e["path"], e["payload_sha256"])
        with np.load(io.BytesIO(raw), allow_pickle=False) as doc:
            if doc.files != ["features", "logits"]:
                raise ValueError("S1 shard fields differ")
            features, logits = doc["features"].copy(), doc["logits"].copy()
        _array(features, (10, 768), np.float32)
        _array(logits, (10, 102), np.float64)
        if not np.allclose(logits, features.astype(np.float64) @ w.T + b, rtol=1e-10, atol=1e-10):
            raise ValueError("S1 feature/head arithmetic differs")
        if not np.array_equal(logits, aggregate[i]):
            raise ValueError("S1 aggregate/shard identity differs")
        for v in range(10):
            reused[i, False, v] = dict(features=features[v], logits=logits[v], input_tensor_sha256=hashes[v])
    return reused


def _configure_teacher_policy():
    """Original S1 run.py flags and launcher environment, before the encoder.

    Main's launcher must set these environment values before scientific imports.
    In particular, changing CUBLAS configuration after CUDA initialization is
    not a valid repair: refuse that case instead of claiming it took effect.
    """
    if platform.system() != "Linux":
        raise RuntimeError("teacher arithmetic policy requires admitted Linux/CUDA")
    loaded = sys.modules.get("torch")
    if (loaded is not None and loaded.cuda.is_initialized()
            and os.environ.get("CUBLAS_WORKSPACE_CONFIG") != S1_ENVIRONMENT["CUBLAS_WORKSPACE_CONFIG"]):
        raise RuntimeError("set original CUBLAS_WORKSPACE_CONFIG before CUDA initialization")
    os.environ.update(S1_ENVIRONMENT)
    import torch
    if not torch.cuda.is_available():
        raise RuntimeError("aligned extraction requires admitted Linux/CUDA")
    torch.set_num_threads(2)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.backends.cudnn.benchmark = False
    torch.use_deterministic_algorithms(True)
    applied = dict(schema="s1-aligned-arithmetic-v1", torch_threads=torch.get_num_threads(),
                   cuda_matmul_allow_tf32=torch.backends.cuda.matmul.allow_tf32,
                   cudnn_allow_tf32=torch.backends.cudnn.allow_tf32,
                   cudnn_benchmark=torch.backends.cudnn.benchmark,
                   deterministic_algorithms=torch.are_deterministic_algorithms_enabled(),
                   environment={k: os.environ.get(k) for k in S1_ENVIRONMENT})
    if applied != S1_ARITHMETIC_POLICY:
        raise RuntimeError("original S1 teacher arithmetic policy was not applied")
    return applied


def _extract_missing(train, missing, inputs, check):
    """Admitted Linux only; one frozen teacher, exact S1 arithmetic, at most5/call."""
    policy = _configure_teacher_policy()
    import gc
    import numpy as np
    import torch
    from experiments.flowers102_dino.native import load_encoder
    from experiments.teaching_pilot.runner import parameter_sha
    w, b = _head_arrays(inputs, HEAD_SHA)
    teacher = load_encoder(Path(inputs) / "dino")
    before = parameter_sha(teacher)
    tw = torch.tensor(w, device="cuda", dtype=torch.float64)
    tb = torch.tensor(b, device="cuda", dtype=torch.float64)
    groups = defaultdict(list)
    for i, flip, v in missing:
        groups[i, flip].append(v)
    rows = {r["image_id"]: r for r in train}
    result, calls = {}, 0
    try:
        for (i, flip), indices in groups.items():
            check()
            x = _aligned_tensor(rows[i], flip, inputs)
            for start in range(0, len(indices), 5):
                check()
                selected = indices[start:start + 5]
                with torch.inference_mode():
                    f = teacher.forward_features(x[selected].to("cuda"))["x_norm_clstoken"]
                features = _array(f.cpu().numpy(), (len(selected), 768), np.float32)
                logits = features.astype(np.float64) @ w.T + b
                with torch.inference_mode():
                    crosscheck = (torch.tensor(features, device="cuda", dtype=torch.float64) @ tw.T + tb).cpu().numpy()
                np.testing.assert_allclose(logits, crosscheck, rtol=1e-10, atol=1e-10)
                for n, v in enumerate(selected):
                    result[i, flip, v] = dict(features=features[n].copy(), logits=logits[n].copy(),
                                              input_tensor_sha256=_sha(x[v].contiguous().numpy().tobytes()))
                calls += 1
        if parameter_sha(teacher) != before:
            raise ValueError("frozen aligned teacher state changed")
        torch.cuda.synchronize()
        return result, calls, policy
    finally:
        del teacher, tw, tb
        gc.collect()
        torch.cuda.empty_cache()


def _as_cpu_tensor(value):
    import numpy as np
    import torch
    return torch.from_numpy(np.array(value, dtype=np.float32, order="C", copy=True)).detach()


class TargetBank:
    def __init__(self, train, global_logits, view_logits, receipt, operation=None):
        import numpy as np
        self._rows = {r["image_id"]: dict(r) for r in train}
        self._index = {r["image_id"]: n for n, r in enumerate(train)}
        self._global = _array(global_logits, (len(train), 2, 102), np.float32).copy()
        _array(view_logits, (len(train), 2, 10, 102), np.float64)
        with np.errstate(over="ignore", invalid="ignore"):
            self._views = view_logits.astype(np.float32)
        if not np.isfinite(self._views).all():
            raise ValueError("aligned targets overflow float32")
        self._receipt = copy.deepcopy(receipt)
        self._operation = copy.deepcopy(operation or {})

    @property
    def receipt(self):
        """The original authenticated supply commitment, never a reload receipt."""
        return copy.deepcopy(self._receipt)

    @property
    def operation(self):
        """This call's work; only reload work is an additional common cost."""
        return copy.deepcopy(self._operation)

    def get(self, row, flip):
        if (type(row) is not dict or row != self._rows.get(row.get("image_id"))
                or row.get("split") != "train" or type(flip) is not bool):
            raise ValueError("stale/forbidden row or nonboolean flip target request")
        n = self._index[row["image_id"]]
        return dict(global_logits=_as_cpu_tensor(self._global[n, int(flip)]),
                    view_logits=_as_cpu_tensor(self._views[n, int(flip)]))


def _write_bytes(path, raw):
    with path.open("xb") as output:
        output.write(raw)
        output.flush()
        os.fsync(output.fileno())


def _fsync_directory(root):
    fd = os.open(root, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _operation_record(receipt, kind, elapsed):
    if kind not in ("initial_supply", "completed_bank_load") or not math.isfinite(elapsed) or elapsed < 0:
        raise ValueError("finite target operation duration required")
    reuse = kind == "completed_bank_load"
    operation = dict(schema="teaching-bridge-target-operation-v1", operation_id=str(uuid.uuid4()),
                     supply_identity_sha256=receipt["identity_sha256"], kind=kind,
                     physical_operation_seconds=elapsed, additional_physical_seconds=elapsed if reuse else 0.0,
                     new_teacher_observations=0 if reuse else receipt["new_teacher_observations"],
                     teacher_forward_calls=0 if reuse else receipt["teacher_forward_calls"])
    operation["identity_sha256"] = digest(operation)
    return operation


def _completed(root, train, request_identity, started):
    import numpy as np
    if (root / "complete.json").is_symlink():
        raise ValueError("target manifest symlink path is forbidden")
    if not (root / "complete.json").is_file():
        raise ValueError("incomplete target output refuses automatic retry")
    if {p.name for p in root.iterdir()} != {"complete.json", "bank.npz", "provenance.json"}:
        raise ValueError("changed target output inventory")
    doc = json.loads((root / "complete.json").read_bytes())
    if doc.get("schema") != "teaching-bridge-target-bank-v1" or doc.get("request_sha256") != request_identity:
        raise ValueError("completed target request identity differs")
    raw = _bound(root, "bank.npz", doc["bank_sha256"])
    _bound(root, "provenance.json", doc["provenance_sha256"])
    receipt = doc["receipt"]
    expected = digest(dict({k: v for k, v in doc.items() if k != "receipt"},
                           receipt={k: v for k, v in receipt.items() if k != "identity_sha256"}))
    if receipt.get("identity_sha256") != expected:
        raise ValueError("completed target receipt identity differs")
    if (receipt.get("new_teacher_observations", 0) > 0
            and doc.get("extraction_arithmetic_policy") != S1_ARITHMETIC_POLICY):
        raise ValueError("completed target extraction arithmetic policy is absent or differs")
    with np.load(io.BytesIO(raw), allow_pickle=False) as payload:
        if payload.files != ["global_logits", "view_logits", "features"]:
            raise ValueError("published target fields differ")
        _array(payload["features"], (len(train), 2, 10, 768), np.float32)
        global_logits, views = payload["global_logits"].copy(), payload["view_logits"].copy()
    operation = _operation_record(receipt, "completed_bank_load", time.perf_counter() - started)
    return TargetBank(train, global_logits, views, receipt, operation)


def prepare_targets(rows, request, check=lambda: None):
    """Authenticate exact reuse; extract only the ordered missing keys; publish last."""
    started = time.perf_counter()
    check()
    roots, train = _request(rows, request)
    identity = digest(dict(request=request, population=rows))
    out, pins = roots["output"], request["pins"]
    if out.exists():
        return _completed(out, train, identity, started)
    import numpy as np
    head = _head_arrays(roots["inputs"], pins["head_sha256"])
    globals_ = _globals(train, roots, pins, check)
    aligned = _s1_reuse(train, roots, pins, head, check)
    required = [(r["image_id"], flip, v) for r in train for flip in (False, True) for v in range(10)]
    missing = [key for key in required if key not in aligned]
    check()
    out.mkdir(mode=0o700)  # no overwrite/reset; failures remain explicitly incomplete
    new, calls, policy = _extract_missing(train, missing, roots["inputs"], check) if missing else ({}, 0, None)
    groups = Counter((i, flip) for i, flip, _ in missing)
    if set(new) != set(missing) or type(calls) is not int or calls != sum((n + 4) // 5 for n in groups.values()):
        raise ValueError("missing-only extraction work identity differs")
    if missing and policy != S1_ARITHMETIC_POLICY:
        raise ValueError("new target extraction arithmetic policy differs")
    aligned.update(new)
    features = np.empty((len(train), 2, 10, 768), dtype=np.float32)
    views = np.empty((len(train), 2, 10, 102), dtype=np.float64)
    provenance = []
    w, b = head
    for n, row in enumerate(train):
        for flip in (False, True):
            for v in range(10):
                check()
                key = row["image_id"], flip, v
                entry = aligned[key]
                f = _array(entry["features"], (768,), np.float32)
                z = _array(entry["logits"], (102,), np.float64)
                if (not np.allclose(z, f.astype(np.float64) @ w.T + b, rtol=1e-10, atol=1e-10)
                        or re.fullmatch("[a-f0-9]{64}", entry["input_tensor_sha256"]) is None):
                    raise ValueError("aligned feature/head/input identity differs")
                features[n, int(flip), v], views[n, int(flip), v] = f, z
                provenance.append(dict(image_id=key[0], flip=flip, view=v, label=row["label"],
                    source_sha256=row["sha256"], input_tensor_sha256=entry["input_tensor_sha256"],
                    origin="new_aligned" if key in new else "reused_s1_unflipped"))
    # Validate float32 handoff before marking anything complete.
    TargetBank(train, globals_, views, {})
    stream = io.BytesIO()
    np.savez(stream, global_logits=globals_, view_logits=views, features=features)
    bank_raw, provenance_raw = stream.getvalue(), canonical_bytes(provenance)
    _write_bytes(out / "bank.npz", bank_raw)
    _write_bytes(out / "provenance.json", provenance_raw)
    _fsync_directory(out)
    physical = time.perf_counter() - started
    doc = dict(schema="teaching-bridge-target-bank-v1", request_sha256=identity,
               bank_sha256=_sha(bank_raw), provenance_sha256=_sha(provenance_raw),
               train_ids=[r["image_id"] for r in train], class_order=list(range(102)),
               pins=dict(pins), generated=request["generated"], extraction_arithmetic_policy=policy)
    receipt = dict(physical_teacher_seconds=physical,
                   standalone_teacher_seconds=request["reused_teacher_seconds"] + physical,
                   new_teacher_observations=len(missing), teacher_forward_calls=calls,
                   reused_aligned_observations=len(required) - len(missing), reused_global_observations=len(train) * 2,
                   completed_cache_reused=False)
    receipt["identity_sha256"] = digest(dict(doc, receipt=receipt))
    check()
    _write_bytes(out / "complete.json", canonical_bytes(dict(doc, receipt=receipt)))
    _fsync_directory(out)
    operation = _operation_record(receipt, "initial_supply", time.perf_counter() - started)
    return TargetBank(train, globals_, views, receipt, operation)
