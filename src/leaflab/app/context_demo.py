"""Authenticated saved-result projection. No model calls, fitting or image cache."""
import hashlib
import io
import json
import math
from pathlib import Path
import re
import struct

from leaflab.storage import StorageError
from leaflab.storage.files import read_bytes, regular

SCHEMA = "leaflab_context_demo_v1"
RESULT_PATH = "outputs/context_trial/20261023/run12"
INPUT_IMAGES = "outputs/team_demo/context_inputs"
LABELS = ("early_blight", "late_blight", "leaf_mold")
NAMES = ("Early blight", "Late blight", "Leaf mold")
CONDITIONS = ("original", "light", "dark")
PINS = {
    "cohort.json": "7184de6dfbfdeb80ff11a2d88f1bccdc69966d8f40f0cd8e0324c53eee0ab628",
    "outlines.json": "f71afe39a9062a2eb4e138cdd9ca2ad39f7530ea5b28897621ee89ca188dd550",
    "scores.jsonl": "8bae3279090fb86a8d221d20e520abd6f11547c695864b6bd4ef5cb2ad89a332",
    "summary.json": "3bcc60b7285be084b9c8f9d66c834c243c89d9efd3f6a554cb590605033174bf",
    "scores.csv": "233241edb8704b16e22e191fcd0eaff76828e13f7aec271023cc08a00856ad34",
}


class ContextTrialError(ValueError):
    def __init__(self, message="Saved background comparison unavailable.", status=503):
        super().__init__(message)
        self.status = status


def require(condition):
    if not condition:
        raise ContextTrialError("The recorded comparison failed its source check.")


def strict_json(raw):
    def pairs(values):
        result = {}
        for key, value in values:
            require(key not in result)
            result[key] = value
        return result
    def constant(_):
        raise ContextTrialError("Non-finite saved value.")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)


def preserved_region_projection(case, outline):
    """Project the pinned manual ROI, never a lesion mask or inferred attention."""
    require(isinstance(case, dict) and isinstance(outline, dict))
    original = case.get("original")
    require(isinstance(original, dict))
    width, height, digest = (original.get(k) for k in ("width", "height", "sha256"))
    require(type(width) is int and type(height) is int and width == height == 256)
    require(isinstance(digest, str) and re.fullmatch(r"[a-f0-9]{64}", digest))
    require(outline.get("image_id") == case.get("image_id")
            and outline.get("original_sha256") == digest and outline.get("reviewed") is True)
    polygon = outline.get("polygon")
    require(isinstance(polygon, list) and 3 <= len(polygon) <= 2048)
    require(all(isinstance(p, list) and len(p) == 2
                and type(p[0]) is int and type(p[1]) is int
                and 0 <= p[0] < width and 0 <= p[1] < height for p in polygon))
    require(len({tuple(p) for p in polygon}) >= 3)
    require(sum(p[0] * q[1] - q[0] * p[1]
                for p, q in zip(polygon, polygon[1:] + polygon[:1])) != 0)
    return dict(width=width, height=height, original_sha256=digest,
                polygon=[p[:] for p in polygon], approximate=True, reviewed=True)


class ContextTrialService:
    def __init__(self, root):
        self.root = Path(root).absolute()

    def _sources(self):
        """Cheap pinned readback on each request; no stale mutable file cache."""
        try:
            raw = {name: read_bytes(self.root / RESULT_PATH / name, 256 * 1024, expected=pin)
                   for name, pin in PINS.items()}
            cohort = strict_json(raw["cohort.json"])["records"]
            outlines = strict_json(raw["outlines.json"])["records"]
            rows = [strict_json(line) for line in raw["scores.jsonl"].splitlines()]
            summary = strict_json(raw["summary.json"])
            require(len(cohort) == len(outlines) == 12 and len(rows) == 36)
            require(len({r["image_id"] for r in cohort}) == len({r["group_id"] for r in cohort}) == 12)
            require(all(sum(r["label_id"] == label for r in cohort) == 4 for label in LABELS))
            indexed = {(r["image_id"], r["condition"]): r for r in rows}
            masks = {r["image_id"]: r for r in outlines}
            require(len(indexed) == 36 and len(masks) == 12)
            require(set(indexed) == {(r["image_id"], c) for r in cohort for c in CONDITIONS})
            require(set(masks) == {r["image_id"] for r in cohort})
            require(summary["actual"] is True and summary["complete"] is True)
            require(summary["model_calls"] == summary["student_forward_calls"] == 36)
            require(summary["teacher_forward_calls"] == summary["controller_calls"] == 0)
            require(summary["training"] is False and summary["gpu_rental"] is False)
            require(summary["model"]["id"] == "tomato_compact:cross_source:20260926")
            require(summary["cohort_sha256"] == PINS["cohort.json"]
                    and summary["outlines_sha256"] == PINS["outlines.json"])
            for case in cohort:
                require(masks[case["image_id"]]["original_sha256"] == case["original"]["sha256"])
                require(masks[case["image_id"]]["reviewed"] is True)
                preserved_region_projection(case, masks[case["image_id"]])
                for condition in CONDITIONS:
                    row = indexed[case["image_id"], condition]
                    require(all(row[k] == case[k] for k in ("label_id", "group_id", "split")))
                    require(row["model"] == summary["model"] and row["runtime"] == summary["runtime"])
                    require(row["execution"] == dict(student_forward_calls=1, teacher_forward_calls=0, controller_calls=0))
                    scores = row["probabilities"]
                    require(len(scores) == 3 and all(type(v) in (float, int) and math.isfinite(v)
                                                    and 0 <= v <= 1 for v in scores))
                    require(abs(sum(scores) - 1) < 1e-5)
                    require(row["predicted_label"] == LABELS[max(range(3), key=scores.__getitem__)])
                    require(row["correct"] is True and row["predicted_label"] == case["label_id"])
            return raw, cohort, masks, indexed, rows, summary
        except (OSError, StorageError, ValueError, TypeError, KeyError) as exc:
            if isinstance(exc, ContextTrialError):
                raise
            raise ContextTrialError() from exc

    def read(self):
        _, cohort, masks, indexed, _, summary = self._sources()
        cases = []
        for number, case in enumerate(cohort, 1):
            identifier = f"{number:02}"
            cases.append(dict(id=identifier, image_id=case["image_id"],
                label_id=case["label_id"], display_name=NAMES[LABELS.index(case["label_id"])],
                group_id=case["group_id"], split=case["split"],
                preserved_region=preserved_region_projection(case, masks[case["image_id"]]),
                conditions={condition: dict(
                    image_url=f"/api/context-trial/images/{identifier}/{condition}.png",
                    predicted_label=indexed[case["image_id"], condition]["predicted_label"],
                    probabilities=indexed[case["image_id"], condition]["probabilities"],
                    input_sha256=indexed[case["image_id"], condition]["input_sha256"])
                    for condition in CONDITIONS}))
        return dict(schema=SCHEMA, status="complete", origin="saved", live_inference=False,
            default_case_id="05", classes=[dict(id=label, display_name=name) for label, name in zip(LABELS, NAMES)],
            conditions=[dict(id="original", label="Original", background_rgb=None),
                        dict(id="light", label="Light gray", background_rgb=[128, 128, 128]),
                        dict(id="dark", label="Dark gray", background_rgb=[32, 32, 32])],
            cases=cases, summary=dict(photos=12, model_calls=36, elapsed_seconds=summary["elapsed_seconds"],
                correct_by_condition={c: summary["conditions"][c]["correct"] for c in CONDITIONS}, label_flips=0),
            model=summary["model"], source=dict(result_path=RESULT_PATH,
                cohort_sha256=PINS["cohort.json"], outlines_sha256=PINS["outlines.json"],
                scores_sha256=PINS["scores.jsonl"], summary_sha256=PINS["summary.json"]),
            limitations=summary["limitations"], exports=dict(
                csv="/api/context-trial/export?format=csv", json="/api/context-trial/export?format=json"))

    def _image(self, case_id, condition):
        """Read the exact scored PNG, or reconstruct only when it is absent."""
        _, cohort, masks, indexed, _, _ = self._sources()
        case = cohort[int(case_id) - 1]
        row = indexed[case["image_id"], condition]
        try:
            prepared = self.root / INPUT_IMAGES / f"{case_id}-{condition}.png"
            try:
                regular(prepared)
            except FileNotFoundError:
                pass  # Corrupt, linked or nonregular files must not reconstruct.
            else:
                encoded = read_bytes(prepared, 1024 * 1024, expected=row["input_sha256"])
                require(len(encoded) >= 33 and encoded.startswith(b"\x89PNG\r\n\x1a\n")
                        and encoded[8:16] == b"\x00\x00\x00\rIHDR"
                        and struct.unpack(">II", encoded[16:24])
                        == (case["original"]["width"], case["original"]["height"]) == (256, 256)
                        and row["total_pixels"] == 256 * 256)
                return encoded
            from PIL import Image, ImageDraw, ImageOps
            relative = Path(case["original"]["path"])
            require(not relative.is_absolute() and ".." not in relative.parts)
            raw = read_bytes(self.root / relative, 1024 * 1024, expected=case["original"]["sha256"])
            with Image.open(io.BytesIO(raw)) as source:
                require(source.size == (case["original"]["width"], case["original"]["height"]) == (256, 256))
                original = ImageOps.exif_transpose(source).convert("RGB")
            mask = Image.new("L", original.size, 0)
            ImageDraw.Draw(mask).polygon([tuple(p) for p in masks[case["image_id"]]["polygon"]], fill=255)
            image = original if condition == "original" else Image.composite(original,
                Image.new("RGB", original.size, (128,)*3 if condition == "light" else (32,)*3), mask)
            foreground = Image.composite(image, Image.new("RGB", original.size), mask)
            require(hashlib.sha256(foreground.tobytes()).hexdigest() == row["foreground_rgb_sha256"])
            require(hashlib.sha256(mask.tobytes()).hexdigest() == row["mask_sha256"])
            require(hashlib.sha256(image.tobytes()).hexdigest() == row["rgb_sha256"])
            output = io.BytesIO()
            image.save(output, format="PNG")
            encoded = output.getvalue()
            require(len(encoded) <= 1024 * 1024 and hashlib.sha256(encoded).hexdigest() == row["input_sha256"])
            return encoded
        except (OSError, StorageError, ValueError, TypeError, KeyError, ImportError) as exc:
            if isinstance(exc, ContextTrialError):
                raise
            raise ContextTrialError("Exact recorded input unavailable; no replacement image was used.") from exc

    def handle(self, method, path, query, body):
        if method != "GET":
            raise ContextTrialError("Saved comparison is read-only.", 405)
        if body is not None:
            raise ContextTrialError("Saved comparison GET has no body.", 400)
        if path == "/api/context-trial":
            if query:
                raise ContextTrialError("Unexpected comparison query.", 400)
            return 200, self.read(), "application/json", {}
        if path == "/api/context-trial/export":
            if set(query) != {"format"} or query["format"] not in ("csv", "json"):
                raise ContextTrialError("Choose CSV or JSON.", 400)
            raw, _, _, _, rows, summary = self._sources()
            fmt = query["format"]
            extra = {"Content-Disposition": f'attachment; filename="leaflab-context-trial.{fmt}"'}
            if fmt == "csv":
                return 200, raw["scores.csv"], "text/csv; charset=utf-8", extra
            return 200, dict(schema="leaflab_context_export_v1", origin="saved", live_inference=False,
                source=self.read()["source"], summary=summary, records=rows), "application/json", extra
        match = re.fullmatch(r"/api/context-trial/images/(0[1-9]|1[0-2])/(original|light|dark)\.png", path)
        if match:
            if query:
                raise ContextTrialError("Unexpected image query.", 400)
            return 200, self._image(*match.groups()), "image/png", {}
        raise ContextTrialError("Saved comparison route not found.", 404)
