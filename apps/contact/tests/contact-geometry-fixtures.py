"""Synthetic CONTACT geometry QA only; no inference. Run --test or --output DIR."""

import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parents[3]
TEMPLATE = ROOT / "outputs/contact_redesign/20261022/qa-exports/live-flowers.json"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def publish(path, data):
    """Never replace a different fixture accidentally."""
    if path.exists():
        if path.is_symlink() or path.read_bytes() != data:
            raise ValueError(f"fixture conflict: {path.name}")
    else:
        with path.open("xb") as output:
            output.write(data)


def generate(output):
    output.mkdir(parents=True, exist_ok=True)
    template_bytes = TEMPLATE.read_bytes()
    records = []
    for name, size, orientation in (
        ("landscape", (320, 192), 1),
        ("portrait", (192, 320), 1),
        ("exif6", (320, 192), 6),
    ):
        image = Image.new("RGB", size)
        draw = ImageDraw.Draw(image)
        width, height = size
        colors = ((220, 45, 45), (45, 180, 65), (40, 65, 220), (230, 190, 35))
        for quadrant, color in enumerate(colors):
            row, col = divmod(quadrant, 2)
            draw.rectangle((col * width // 2, row * height // 2,
                            (col + 1) * width // 2 - 1, (row + 1) * height // 2 - 1), fill=color)
            draw.text((col * width // 2 + 8, row * height // 2 + 8), str(quadrant + 1), fill="white")
        draw.rectangle((0, 0, width - 1, height - 1), outline="black", width=3)
        draw.text((8, height // 2 - 6), "SYNTHETIC QA", fill="white")
        encoded = io.BytesIO()
        if orientation == 6:
            exif = Image.Exif()
            exif[274] = 6
            image.save(encoded, "JPEG", quality=95, subsampling=0, exif=exif)
            suffix = ".jpg"
        else:
            image.save(encoded, "PNG", optimize=False)
            suffix = ".png"
        original_bytes = encoded.getvalue()
        original_name = name + suffix
        publish(output / original_name, original_bytes)
        with Image.open(io.BytesIO(original_bytes)) as original:
            oriented = ImageOps.exif_transpose(original).convert("RGB")
        width, height = oriented.size
        request_id = digest(("contact-synthetic-geometry:" + name).encode())[:32]
        result = json.loads(template_bytes)
        result["fixture"] = {
            "kind": "synthetic_geometry_ui_only", "actual_inference_calls": 0,
            "notice": "NOT empirical output. Runtime/model/execution fields are copied transport placeholders.",
        }
        result["request_id"] = request_id
        result["input"] = {"sha256": digest(original_bytes), "width": width, "height": height}
        probabilities = [1 / 102] * 102
        result["prediction"] = {"class_id": 0, "label": "class_0",
                                "display_name": "SYNTHETIC QA - NOT A PREDICTION",
                                "probabilities": probabilities}
        result["branches"] = {"overview_probabilities": probabilities,
                              "detail_probabilities": probabilities,
                              "overview_logits": [0.0] * 102, "detail_logits": [0.0] * 102,
                              "unavailable_reason": None}
        result["timing"] = {"total_seconds": 0.0, "scope": "Synthetic UI fixture; no model executed."}
        result["limitations"] = ["SYNTHETIC UI GEOMETRY ONLY. No inference or empirical prediction."]
        result["views"] = []
        for index in range(10):
            row, col = divmod(index - 1, 3)
            bounds = [0, 0, width, height] if index == 0 else [
                col * width // 4, row * height // 4,
                ((col + 2) * width + 3) // 4, ((row + 2) * height + 3) // 4]
            capture = oriented.crop(bounds).resize((224, 224), Image.Resampling.BILINEAR)
            png = io.BytesIO()
            capture.save(png, "PNG")
            result["views"].append({
                "id": f"{request_id}:{index}", "index": index,
                "kind": "overview" if index == 0 else "detail", "bounds": bounds,
                "width": 224, "height": 224, "mime": "image/png",
                "data_base64": base64.b64encode(png.getvalue()).decode("ascii"),
                "origin": "live_preprocessing", "rgb_sha256": digest(capture.tobytes()),
            })
        result_bytes = canonical(result)
        result_name = name + ".result.json"
        publish(output / result_name, result_bytes)
        records.append({"name": name, "original": original_name,
                        "original_sha256": digest(original_bytes), "original_bytes": len(original_bytes),
                        "encoded_size": list(size), "oriented_size": [width, height],
                        "exif_orientation": orientation, "request_id": request_id,
                        "result": result_name, "result_sha256": digest(result_bytes),
                        "result_bytes": len(result_bytes),
                        "bounds": [view["bounds"] for view in result["views"]]})
    manifest = {"schema": "contact_synthetic_geometry_v1", "actual_inference_calls": 0,
                "template": str(TEMPLATE.relative_to(ROOT)), "template_sha256": digest(template_bytes),
                "pillow_version": Image.__version__, "capture_resampling": "bilinear",
                "fixtures": records}
    publish(output / "manifest.json", canonical(manifest))
    return manifest


class GeometryTests(unittest.TestCase):
    def test_geometry_pixels_hashes_and_bounds(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = generate(root)
            self.assertEqual(len(manifest["fixtures"]), 3)
            for record in manifest["fixtures"]:
                original = root / record["original"]
                self.assertEqual(digest(original.read_bytes()), record["original_sha256"])
                with Image.open(original) as encoded:
                    self.assertEqual(list(encoded.size), record["encoded_size"])
                    self.assertEqual(encoded.getexif().get(274, 1), record["exif_orientation"])
                    oriented = ImageOps.exif_transpose(encoded).convert("RGB")
                self.assertEqual(list(oriented.size), record["oriented_size"])
                result = json.loads((root / record["result"]).read_text())
                self.assertEqual(result["input"]["sha256"], record["original_sha256"])
                self.assertEqual([result["input"]["width"], result["input"]["height"]], list(oriented.size))
                self.assertEqual(len(result["views"]), 10)
                width, height = oriented.size
                for index, view in enumerate(result["views"]):
                    row, col = divmod(index - 1, 3)
                    expected = [0, 0, width, height] if index == 0 else [
                        col * width // 4, row * height // 4,
                        ((col + 2) * width + 3) // 4, ((row + 2) * height + 3) // 4]
                    self.assertEqual(view["bounds"], expected)
                    left, top, right, bottom = expected
                    self.assertTrue(0 <= left < right <= width and 0 <= top < bottom <= height)
                    reference = oriented.crop(expected).resize((224, 224), Image.Resampling.BILINEAR)
                    with Image.open(io.BytesIO(base64.b64decode(view["data_base64"]))) as capture:
                        self.assertEqual(capture.tobytes(), reference.tobytes())
                        self.assertEqual(digest(capture.tobytes()), view["rgb_sha256"])
                if record["exif_orientation"] == 6:
                    self.assertEqual(record["encoded_size"], [320, 192])
                    self.assertEqual(record["oriented_size"], [192, 320])
                    # Clockwise orientation maps encoded bottom-left blue to top-left.
                    pixel = oriented.getpixel((24, 24))
                    self.assertGreater(pixel[2], pixel[0] + 80)

    def test_deterministic_bounded_and_explicitly_synthetic(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first = generate(root)
            before = {p.name: p.read_bytes() for p in root.iterdir()}
            self.assertEqual(generate(root), first)
            self.assertEqual(before, {p.name: p.read_bytes() for p in root.iterdir()})
            self.assertLess(sum(map(len, before.values())), 2 * 1024 * 1024)
            for record in first["fixtures"]:
                result = json.loads(before[record["result"]])
                self.assertEqual(result["fixture"]["actual_inference_calls"], 0)
                self.assertEqual(result["prediction"]["display_name"], "SYNTHETIC QA - NOT A PREDICTION")
                self.assertEqual(digest(before[record["result"]]), record["result_sha256"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.test:
        unittest.main(argv=[__file__])
    elif args.output:
        print(json.dumps(generate(args.output), indent=2))
    else:
        parser.error("choose --test or --output")
