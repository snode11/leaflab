"""Twelve-photo, frozen-CPU background sensitivity screen. Never trains/downloads."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
import math
import os
from pathlib import Path
import time

from PIL import Image, ImageChops, ImageDraw, ImageOps

LABELS = ("early_blight", "late_blight", "leaf_mold")
CONDITIONS = ("original", "light", "dark")
SOURCE = "outputs/leaf_reference/deployment_20260924/provenance/source.json"
CURATOR = "outputs/rental/tomato_image_pair_20260917/data/prepared_image_pair_v2/curator/source_rows.json"
SOURCE_SHA = "100c98efa6f0a5bdc928064e3f484945c971e8c4f0af4d94c689cb429be3a14f"


def select_cohort(items, originals):
    """Four ascending IDs per class, distinct existing groups; no predictions."""
    raw = {r["image_id"]: r for r in originals}
    selected = []
    for label in LABELS:
        groups = set()
        for item in sorted(items, key=lambda r: r["image_id"]):
            if item.get("dataset_id") != "plantvillage" or item["label_id"] != label:
                continue
            original = raw[item["image_id"]]
            if (original["label_id"] != label or original["group_id"] != item["group_id"]
                    or original["split"] != item["split"] or original.get("local_use_cleared") is not True):
                raise ValueError("Original/accepted source identity mismatch")
            if item["group_id"] in groups:
                continue
            groups.add(item["group_id"])
            selected.append(dict(image_id=item["image_id"], label_id=label,
                group_id=item["group_id"], split=item["split"],
                earlier_roles=original.get("historical_roles", []),
                original=dict(path=original["image_path"], sha256=original["image_sha256"]),
                prepared_model_input=dict(path=item["image_path"], sha256=item["image_sha256"])))
            if len(groups) == 4:
                break
        if len(groups) != 4:
            raise ValueError("Four distinct public image groups per class required")
    return selected


def outline_mask(size, polygon):
    width, height = size
    if not isinstance(polygon, list) or len(polygon) < 3:
        raise ValueError("At least three outline vertices required")
    points = []
    for point in polygon:
        if (not isinstance(point, (list, tuple)) or len(point) != 2
                or any(type(v) is not int for v in point)
                or not 0 <= point[0] < width or not 0 <= point[1] < height):
            raise ValueError("Integer in-image outline coordinates required")
        points.append(tuple(point))
    if points[-1] == points[0]:
        points.pop()
    if len(set(points)) != len(points) or len(points) < 3:
        raise ValueError("Distinct outline vertices required")

    def cross(a, b, c):
        return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])

    def on(a, b, c):
        return (cross(a,b,c) == 0 and min(a[0],b[0]) <= c[0] <= max(a[0],b[0])
                and min(a[1],b[1]) <= c[1] <= max(a[1],b[1]))

    n = len(points)
    area = sum(points[i][0]*points[(i+1)%n][1]-points[(i+1)%n][0]*points[i][1] for i in range(n))
    if area == 0:
        raise ValueError("Nonzero outline area required")
    for i in range(n):
        for j in range(i+1,n):
            if (i+1)%n == j or (j+1)%n == i:
                continue
            a,b,c,d = points[i],points[(i+1)%n],points[j],points[(j+1)%n]
            if ((cross(a,b,c)*cross(a,b,d) < 0 and cross(c,d,a)*cross(c,d,b) < 0)
                    or on(a,b,c) or on(a,b,d) or on(c,d,a) or on(c,d,b)):
                raise ValueError("Self-crossing/touching outline")
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).polygon(points, fill=255)
    if mask.getextrema() != (0,255):
        raise ValueError("Both foreground and changeable background required")
    return mask


def composite(original, mask, fill):
    if original.size != mask.size or mask.mode != "L" or mask.getextrema() != (0,255):
        raise ValueError("Matching binary outline required")
    rgb = original.convert("RGB")
    output = Image.composite(rgb, Image.new("RGB", rgb.size, (fill,)*3), mask)
    foreground_diff = ImageChops.multiply(ImageChops.difference(rgb,output), mask.convert("RGB"))
    if foreground_diff.getbbox() is not None:
        raise ValueError("Foreground pixels changed")
    return output


def png_bytes(image):
    stream = io.BytesIO()
    image.save(stream, format="PNG")
    return stream.getvalue()


def bind_outlines(records, document):
    annotations = document["records"]
    outlines = {r["image_id"]: r for r in annotations}
    if len(outlines) != len(annotations) or set(outlines) != {r["image_id"] for r in records}:
        raise ValueError("Exactly one outline per frozen image ID required")
    for record in records:
        outline = outlines[record["image_id"]]
        if (outline["original_sha256"] != record["original"]["sha256"]
                or outline.get("reviewed") is not True):
            raise ValueError("Reviewed source-matched outline required")
    return outlines


def load_original(root, record):
    root = Path(root).resolve()
    path = (root/record["original"]["path"]).resolve()
    if not path.is_relative_to(root):
        raise ValueError("Original path outside project")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != record["original"]["sha256"]:
        raise ValueError("Original JPEG bytes differ")
    with Image.open(io.BytesIO(raw)) as image:
        return ImageOps.exif_transpose(image).convert("RGB")


def summarise(rows):
    indexed = {}
    for row in rows:
        key = (row["image_id"],row["condition"])
        if key in indexed or row["condition"] not in CONDITIONS or row["predicted_label"] not in LABELS:
            raise ValueError("Repeated/invalid scored case")
        indexed[key] = row
    ids = {r["image_id"] for r in rows}
    if not ids or set(indexed) != {(i,c) for i in ids for c in CONDITIONS}:
        raise ValueError("Complete paired conditions required")
    result = {}
    for condition in CONDITIONS:
        part = [indexed[i,condition] for i in sorted(ids)]
        for r in part:
            if r["label_id"] != indexed[r["image_id"],"original"]["label_id"]:
                raise ValueError("Paired reference changed")
        counts = {label: sum(r["label_id"]==label for r in part) for label in LABELS}
        if not all(counts.values()):
            raise ValueError("Every reference class required")
        correct = sum(r["predicted_label"]==r["label_id"] for r in part)
        out = dict(photos=len(part), correct=correct, wrong=len(part)-correct,
            accuracy=correct/len(part), macro_recall=sum(
                sum(r["label_id"]==label and r["predicted_label"]==label for r in part)/counts[label]
                for label in LABELS)/3,
            by_class={label:dict(n=counts[label],correct=sum(r["label_id"]==label and r["predicted_label"]==label for r in part)) for label in LABELS},
            repairs=0, harms=0, flips=0, wrong_to_different_wrong=0)
        for row in part:
            old = indexed[row["image_id"],"original"]["predicted_label"]
            new, truth = row["predicted_label"], row["label_id"]
            out["flips"] += old != new
            out["repairs"] += old != truth and new == truth
            out["harms"] += old == truth and new != truth
            out["wrong_to_different_wrong"] += old != new and old != truth and new != truth
        result[condition] = out
    return result


def prepare(root, destination):
    source_bytes = (root/SOURCE).read_bytes()
    if hashlib.sha256(source_bytes).hexdigest() != SOURCE_SHA:
        raise ValueError("Frozen Tomato source manifest differs")
    source = json.loads(source_bytes)
    rows = select_cohort(source["items"], json.loads((root/CURATOR).read_text()))
    for record in rows:
        image = load_original(root,record)
        record["original"].update(width=image.width,height=image.height,
            bytes=(root/record["original"]["path"]).stat().st_size)
        image.close()
    document = dict(schema="leaflab_context_cohort_v1", records=rows,
        selection="First four PlantVillage IDs per current class, ascending, distinct recorded groups; no predictions.",
        exposure="Historical/exposed development photographs, not independent testing.",
        source_manifest_sha256=SOURCE_SHA, curator_sha256=hashlib.sha256((root/CURATOR).read_bytes()).hexdigest())
    destination.mkdir(parents=True,exist_ok=True)
    with (destination/"cohort.json").open("x") as output:
        json.dump(document,output,indent=2,allow_nan=False)
        output.write("\n")
    print(json.dumps(dict(prepared=True, photos=len(rows), path=str(destination/"cohort.json"))))


def score_records(root, cohort, outline_document, scorer, on_row=None):
    """Validate every input before the first call; one call per paired condition."""
    records = cohort["records"]
    if (len(records) != 12 or len({r["image_id"] for r in records}) != 12
            or len({r["group_id"] for r in records}) != 12
            or any(sum(r["label_id"]==label for r in records) != 4 for label in LABELS)):
        raise ValueError("Exactly twelve distinct cases/groups, four per label required")
    outlines = bind_outlines(records,outline_document)
    prepared = []
    for record in records:
        original = load_original(root,record)
        mask = outline_mask(original.size,outlines[record["image_id"]]["polygon"])
        images = {"original":original, "light":composite(original,mask,128),
                  "dark":composite(original,mask,32)}
        black = Image.new("RGB",original.size)
        foreground = Image.composite(original,black,mask).tobytes()
        for image in images.values():
            if Image.composite(image,black,mask).tobytes() != foreground:
                raise ValueError("Foreground RGB is not byte-identical")
        prepared.append((record,images,hashlib.sha256(foreground).hexdigest(),
                         hashlib.sha256(mask.tobytes()).hexdigest(),mask.histogram()[255]))
    rows = []
    for record,images,foreground_sha,mask_sha,foreground_pixels in prepared:
        for condition in CONDITIONS:
            image = images[condition]
            data = png_bytes(image)
            rgb_sha = hashlib.sha256(image.tobytes()).hexdigest()
            request_id = hashlib.sha256((record["image_id"]+":"+condition+":"+rgb_sha).encode()).hexdigest()[:32]
            started = time.perf_counter()
            result = scorer(data,request_id)
            elapsed = time.perf_counter()-started
            p = result["prediction"]["probabilities"]
            if (not isinstance(p,list) or len(p) != 3 or any(type(v) not in (int,float)
                    or not math.isfinite(v) or not 0 <= v <= 1 for v in p)
                    or abs(sum(p)-1) > 1e-5):
                raise ValueError("Invalid raw three-class score vector")
            predicted = LABELS[max(range(3),key=p.__getitem__)]
            if (result["prediction"]["label"] != predicted
                    or result["runtime"]["device"] != "cpu"
                    or result["runtime"]["dtype"] != "float32"
                    or result["runtime"]["threads"] != 2
                    or result["execution"] != dict(student_forward_calls=1,teacher_forward_calls=0,controller_calls=0)
                    or result["uncertainty"]["status"] != "not_calibrated"):
                raise ValueError("Frozen CPU/no-teacher result contract differs")
            row = dict(image_id=record["image_id"],label_id=record["label_id"],
                group_id=record["group_id"],split=record["split"],condition=condition,
                predicted_label=predicted,correct=predicted==record["label_id"],probabilities=p,
                seconds=elapsed,input_sha256=hashlib.sha256(data).hexdigest(),rgb_sha256=rgb_sha,
                foreground_rgb_sha256=foreground_sha,mask_sha256=mask_sha,
                foreground_pixels=foreground_pixels,total_pixels=image.width*image.height,
                model=result["model"],runtime=result["runtime"],execution=result["execution"],
                request_id=request_id)
            rows.append(row)
            if on_row is not None:
                on_row(row)
        for image in images.values():
            image.close()
    return rows


def execute(root, destination):
    from leaflab.demo.runtime import predict_demo
    cohort_raw = (destination/"cohort.json").read_bytes()
    outlines_raw = (destination/"outlines.json").read_bytes()
    cohort, outlines = json.loads(cohort_raw),json.loads(outlines_raw)
    source_raw = (root/SOURCE).read_bytes()
    if (hashlib.sha256(source_raw).hexdigest() != SOURCE_SHA
            or cohort["source_manifest_sha256"] != SOURCE_SHA
            or hashlib.sha256((root/CURATOR).read_bytes()).hexdigest() != cohort["curator_sha256"]):
        raise ValueError("Frozen cohort/source pins changed")
    expected = select_cohort(json.loads(source_raw)["items"],json.loads((root/CURATOR).read_text()))
    for actual, wanted in zip(cohort["records"],expected):
        for key in ("image_id","label_id","group_id","split","earlier_roles","prepared_model_input"):
            if actual[key] != wanted[key]:
                raise ValueError("Cohort selection changed")
        if any(actual["original"][k] != wanted["original"][k] for k in ("path","sha256")):
            raise ValueError("Cohort original changed")
    for name in ("execution-start.json","scores.jsonl","scores.csv","summary.json","report.md"):
        if (destination/name).exists():
            raise ValueError("Run output already exists: inspect before any repeat")
    started = time.perf_counter()
    receipt = dict(schema="leaflab_context_execution_v1",actual=True,
        started_utc=datetime.now(timezone.utc).isoformat(),pid=os.getpid(),
        authority="User explicitly requested the 12-photo CPU comparison now; no training/GPU rental.",
        planned_calls=36,cohort_sha256=hashlib.sha256(cohort_raw).hexdigest(),
        outlines_sha256=hashlib.sha256(outlines_raw).hexdigest(),source_sha256=SOURCE_SHA,
        runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        training=False,gpu_rental=False,new_downloads=False)
    with (destination/"execution-start.json").open("x") as file:
        json.dump(receipt,file,indent=2,allow_nan=False)
    count = [0]
    with (destination/"scores.jsonl").open("x") as log:
        def committed(row):
            log.write(json.dumps(row,allow_nan=False)+"\n")
            log.flush()
            count[0] += 1
            print(json.dumps(dict(completed=count[0],total=36,image_id=row["image_id"],condition=row["condition"])),flush=True)
        try:
            rows = score_records(root,cohort,outlines,
                lambda raw,request:predict_demo(root,"tomato",raw,request),committed)
        except Exception as error:
            with (destination/"failure.json").open("x") as file:
                json.dump(dict(actual=True,completed=count[0],error=repr(error),automatic_retry=False),file,indent=2)
            raise
    summary = dict(schema="leaflab_context_results_v1",actual=True,complete=True,
        photos=12,model_calls=len(rows),internal_views_per_call=10,
        student_forward_calls=sum(r["execution"]["student_forward_calls"] for r in rows),
        teacher_forward_calls=0,controller_calls=0,training=False,gpu_rental=False,
        elapsed_seconds=time.perf_counter()-started,conditions=summarise(rows),
        model=rows[0]["model"],runtime=rows[0]["runtime"],
        foreground_rgb_preserved=all(len({r["foreground_rgb_sha256"] for r in rows if r["image_id"]==case["image_id"]})==1 for case in cohort["records"]),
        cohort_sha256=receipt["cohort_sha256"],outlines_sha256=receipt["outlines_sha256"],
        limitations=["Twelve previously exposed public development photos; descriptive only, not independent field accuracy.",
            "Conservative manually traced regions, not pathology/groundtruth segmentation.",
            "Raw closed-set scores are not calibrated confidence; no new training or disease-reliability claim."])
    with (destination/"summary.json").open("x") as file:
        json.dump(summary,file,indent=2,allow_nan=False)
        file.write("\n")
    fields = ["image_id","label_id","group_id","split","condition","predicted_label","correct",
              "prob_early_blight","prob_late_blight","prob_leaf_mold","seconds","input_sha256","rgb_sha256","foreground_rgb_sha256","mask_sha256"]
    with (destination/"scores.csv").open("x",newline="") as file:
        writer = csv.DictWriter(file,fieldnames=fields)
        writer.writeheader()
        for row in rows:
            value = {k:row[k] for k in fields if k in row}
            value.update(zip(fields[7:10],row["probabilities"]))
            writer.writerow(value)
    lines = ["# Context Trial — actual 12-photo CPU comparison", "",
        "Previously exposed public development photos; same frozen model, no new training or GPU rental.","",
        "| Condition | Correct / 12 | Accuracy | Macro recall | Prediction flips | Repairs | Harms |",
        "|---|---:|---:|---:|---:|---:|---:|"]
    for condition in CONDITIONS:
        s = summary["conditions"][condition]
        lines.append(f"| {condition} | {s['correct']}/12 | {s['accuracy']:.2%} | {s['macro_recall']:.2%} | {s['flips']} | {s['repairs']} | {s['harms']} |")
    lines.extend(["", "Light/dark backgrounds are RGB128/RGB32; original foreground RGB is preserved exactly.",
        "Conservative outlines may retain a little adjacent background and are not expert segmentation labels.",
        "A stable or worse result is retained; no conditions or cases were replaced after scoring.","",
        f"36 actual student forwards / 0 teacher forwards / 0 controller calls; CPU wall {summary['elapsed_seconds']:.2f}s.","",
        "Exact predictions and unrounded three-class scores: [scores.csv](scores.csv), [scores.jsonl](scores.jsonl).",
        "Bindings and metrics: [summary.json](summary.json), [cohort.json](cohort.json), [outlines.json](outlines.json).","",
        "Rubric: controlled experiment, technical demonstration, reproducibility and critical interpretation.",
        "AI-assisted outlines/code/review; publisher labels unchanged. Not human/pathology approval or a field reliability result."])
    with (destination/"report.md").open("x") as file:
        file.write("\n".join(lines)+"\n")
    print(json.dumps(dict(complete=True,model_calls=len(rows),elapsed_seconds=summary["elapsed_seconds"],conditions=summary["conditions"])),flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare",action="store_true")
    mode.add_argument("--execute",action="store_true")
    parser.add_argument("--root",type=Path,default=Path.cwd())
    parser.add_argument("--output",type=Path,default=Path("outputs/context_trial/20261023/run12"))
    args = parser.parse_args()
    if args.prepare:
        prepare(args.root.resolve(),args.output)
    else:
        execute(args.root.resolve(),args.output)


if __name__ == "__main__":
    main()
