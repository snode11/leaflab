"""Build the slide-design commission, without slides, model execution or expanded trees."""
from pathlib import Path, PurePosixPath
import csv
import hashlib
import html
import io
import json
import re
import stat
import zipfile
from urllib.parse import unquote, urlsplit
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
BRIEFS = Path(__file__).resolve().parent
DOWNLOADS = Path("/Users/virayatta/Downloads")
SOURCE = DOWNLOADS / "LeafLab_Image_First_Expert_Commission_2026-10-28.zip"
SOURCE_SHA = "fb167e54a403d1cb2b693395e81c6bc2b57221df7500ce6f8179a8522c8868dd"
NAME = "LeafLab_Slide_Design_Expert_Pack_2026-10-28"
DEST = DOWNLOADS / (NAME + ".zip")
PROMPT = DOWNLOADS / "LeafLab_Slide_Design_Expert_Prompt_2026-10-28.md"
RECEIPT = DOWNLOADS / (NAME + ".verification.json")
for p in (DEST, PROMPT, RECEIPT):
    assert not p.exists(), f"Refuse overwrite: {p}"
assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == SOURCE_SHA
payload, origins = {}, {}

def strict_load(data):
    def pairs(items):
        out = {}
        for k, v in items:
            if k in out:
                raise ValueError("Duplicate JSON key: " + k)
            out[k] = v
        return out
    def invalid(value):
        raise ValueError("Nonfinite JSON: " + value)
    return json.loads(data, object_pairs_hook=pairs, parse_constant=invalid)

def add(name, data, origin):
    path = PurePosixPath(name)
    assert not path.is_absolute() and ".." not in path.parts and name not in payload
    assert isinstance(data, bytes) and len(data) < 8 * 1024 * 1024, name
    assert not name.lower().endswith((".pt", ".pth", ".safetensors", ".npy", ".npz", ".zip", ".sqlite3", ".ppt", ".pptx"))
    payload[name] = data
    origins[name] = origin

def add_json(name, obj, origin):
    add(name, (json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode(), origin)

def add_csv(name, fieldnames, rows, origin):
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(rows)
    add(name, buf.getvalue().encode(), origin)

for p in sorted(BRIEFS.iterdir()):
    if p.suffix in (".md", ".json") and p.name != "DELIVERY.md":
        assert not p.is_symlink()
        add(p.name, p.read_bytes(), "Main-authored slide commission, 28 October 2026")

plan = strict_load(payload["SLIDE_PLAN.json"])
assert len(plan["slides"]) == 30
assert [s["number"] for s in plan["slides"]] == list(range(1, 31))
assert sum(s["narrative_seconds"] for s in plan["slides"]) == 1020
assert sum(s["narrative_word_cap"] for s in plan["slides"]) == 1870
assert sum(s["demo_seconds"] for s in plan["slides"]) == 300
assert 1020 + 300 + plan["handover_seconds"] == plan["target_seconds"] == 1380
assert all(s["narrative_word_cap"] == s["narrative_seconds"] * 110 / 60 for s in plan["slides"])
assert sum(s["kind"] == "backup" for s in plan["slides"]) == 6

copied_source = []
source_origin = "Unchanged member of verified image-first source packet SHA256 " + SOURCE_SHA
with zipfile.ZipFile(SOURCE) as old:
    prefix = "LeafLab_Image_First_Expert_Commission_2026-10-28/"
    manifest = strict_load(old.read(prefix + "MANIFEST.json"))
    source_pins = {r["path"]: r for r in manifest["files"]}
    selected_assets = {
        "assets/tomato/E01-original-input.jpg", "assets/tomato/E01-crop-input.png",
        "assets/tomato/E02-original-input.jpg", "assets/tomato/E02-crop-input.png",
        "assets/tomato/E02-earlier-crop-input.png", "assets/tomato/E02-identity-control-input.png",
        "assets/leaf.svg"
    }
    screenshots = {
        "screenshots/a092-teaching-main-1440.png",
        "screenshots/a092-inspector-1280.png",
        "screenshots/a090-tomato-reveal.png",
        "screenshots/a090-flowers-comparison.png"
    }
    projection_names = {
        "evidence/feature-transfer/analysis.json",
        "evidence/feature-transfer/feature-transfer-report.md",
        "evidence/source-pins/fixed-class-source.json",
        "evidence/ASSET_PINS.json", "evidence/ADAPTER_PROVENANCE.json",
        "evidence/PRIOR_ASSET_ATTRIBUTION_INDEX.csv"
    }
    for info in old.infolist():
        name = info.filename.removeprefix(prefix)
        wanted = (name.startswith(("evidence/frozen-source-data/", "evidence/reports/",
                                  "assets/flowers/", "assets/background/", "assets/public-diagnostic/",
                                  "assets/historical/", "assets/fonts/", "reference-videos/"))
                  or name in selected_assets or name in screenshots or name in projection_names)
        if not wanted:
            continue
        assert not stat.S_ISLNK(info.external_attr >> 16) and not info.flag_bits & 1
        data = old.read(info)
        pin = source_pins[name]
        assert len(data) == pin["bytes"] and hashlib.sha256(data).hexdigest() == pin["sha256"], name
        add(name, data, source_origin + " / " + name)
        copied_source.append(name)
    for before, after in (
        ("00_EXPERT_PROMPT.md", "reference/IMAGE_FIRST_EXPERT_PROMPT.md"),
        ("08_VIDEO_REVIEW_AND_RESET.md", "reference/VIDEO_REVIEW_AND_RESET.md")
    ):
        data = old.read(prefix + before)
        pin = source_pins[before]
        assert hashlib.sha256(data).hexdigest() == pin["sha256"]
        add(after, data, source_origin + " / " + before)
        copied_source.append(after)

# Direct arithmetic projection of existing measurements; no inference/bootstrap/training.
canon_path = "evidence/frozen-source-data/flowers/canonical_test_analysis.json"
canon = strict_load(payload[canon_path])
m = canon["metrics"]
assert m["images"] == 6149 and m["classes"] == 102
arm_rows, seed_rows, contrast_rows = [], [], []
for arm, row in m["arms"].items():
    arm_rows.append({"arm": arm, "mean_macro_recall_percent": row["macro_recall"]["mean"] * 100,
                     "mean_accuracy_percent": row["accuracy"]["mean"] * 100,
                     "population": "6149 official test photos / 102 classes / 3 fitted seeds",
                     "source": canon_path + "#metrics.arms." + arm})
    for i, seed in enumerate(row["seeds"]):
        seed_id = seed.get("seed", [17, 29, 43][i])
        seed_rows.append({"arm": arm, "seed": seed_id, "macro_recall_percent": seed["macro_recall"] * 100,
                          "accuracy_percent": seed["accuracy"] * 100,
                          "source": canon_path + "#metrics.arms." + arm + ".seeds"})
    assert abs(sum(r["macro_recall"] for r in row["seeds"]) / 3 - row["macro_recall"]["mean"]) < 1e-12
for name, row in m["contrasts"].items():
    interval = canon["uncertainty"]["contrasts"][name]["macro_recall"]
    assert interval["confidence"] == 0.9875
    counts = row["seed_photo_totals"]
    assert counts["corrections"] - counts["regressions"] == counts["net_correct"]
    assert abs(interval["point"] - row["mean_macro_difference"]) < 1e-12
    a, b = name.split("-")
    assert abs(m["arms"][a]["macro_recall"]["mean"] - m["arms"][b]["macro_recall"]["mean"] - interval["point"]) < 1e-12
    contrast_rows.append({"contrast": name, "macro_difference_pp": row["mean_macro_difference"] * 100,
                          "lower_pp": interval["bounds"][0] * 100, "upper_pp": interval["bounds"][1] * 100,
                          "confidence_percent": interval["confidence"] * 100,
                          "corrections_seed_photo_records": counts["corrections"],
                          "regressions_seed_photo_records": counts["regressions"],
                          "net_correct_seed_photo_records": counts["net_correct"],
                          "source": canon_path + "#metrics.contrasts." + name})
for name, rows in (("flowers_official_arms.csv", arm_rows), ("flowers_official_seeds.csv", seed_rows),
                   ("flowers_official_contrasts.csv", contrast_rows)):
    add_csv("chart-data/" + name, list(rows[0]), rows, "Direct unit-scaled projection from " + canon_path)
assert f'{(m["arms"]["B"]["macro_recall"]["mean"] - m["arms"]["A"]["macro_recall"]["mean"]) * 100:.2f}' == "4.40"

hist = strict_load(payload["evidence/frozen-source-data/tomato_historical/summary.json"])
assert hist["compact_full"]["correct"] == 133 and hist["qwen_full"]["43"]["correct"] == 121
paired = hist["paired_compact_vs_qwen43"]
assert sum(paired.values()) == 138 and paired["compact_only_correct"] == 14 and paired["qwen43_only_correct"] == 2
public = strict_load(payload["evidence/frozen-source-data/tomato_public/summary.json"])
assert public["photos"] == 10 and public["correct"] == 5 and public["by_class"]["late_blight"]["correct"] == 4
pub_rows = [{"class": k, "correct": v["correct"], "total": v["n"], "population": "small purposive public diagnostic, not field accuracy"} for k, v in public["by_class"].items()]
add_csv("chart-data/tomato_public_counts.csv", list(pub_rows[0]), pub_rows, "Direct selected counts from tomato_public/summary.json")
add_csv("chart-data/tomato_historical_paired.csv", ["paired_outcome", "count", "population"],
        [{"paired_outcome": k, "count": v, "population": "138 exposed development photographs"} for k, v in paired.items()],
        "Direct paired counts from tomato_historical/summary.json")

features_path = "evidence/feature-transfer/analysis.json"
features = strict_load(payload[features_path])
feature_rows = []
for row in features["comparisons"]:
    feature_rows.append({"contrast": row["contrast"], "endpoint": row["endpoint"],
                         "mean_macro_difference_pp": row["mean_difference_pp"],
                         "lower_95_pp": row["interval_95_pp"][0], "upper_95_pp": row["interval_95_pp"][1],
                         "population": "1020 exposed validation photographs / 3 seeds",
                         "source": features_path + "#comparisons"})
primary = next(r for r in feature_rows if r["contrast"] == "F-C" and r["endpoint"] == "selected")
assert abs(primary["mean_macro_difference_pp"] + 0.45751633986928103) < 1e-12
add_csv("chart-data/feature_transfer_contrasts.csv", list(feature_rows[0]), feature_rows, "Direct projection from " + features_path)

catalogue = strict_load(payload["evidence/frozen-source-data/research_inventory.json"])
assert len(catalogue["studies"]) == 38
catalogue_md = "# Retained study catalogue\n\n38 source records, not38 successful independent experiments. Preserve each study's population and status. Feature transfer is a separate later addendum. Historical source references may point outside this package.\n\n"
for study in catalogue["studies"]:
    catalogue_md += "## " + study["id"] + "\n\n" + study["title"] + "\n\n"
    for k in ("date", "task", "stage", "status", "population", "claim"):
        if k in study:
            catalogue_md += "**" + k.capitalize() + ":** " + str(study[k]) + "\n\n"
    for limit in study.get("limitations", []):
        catalogue_md += "- " + str(limit) + "\n"
    catalogue_md += "\n"
add("chart-data/study_catalogue.md", catalogue_md.encode(), "Readable projection of research_inventory.json, no new claims")
claim_index = strict_load(payload["EVIDENCE_INDEX.json"])
for key, paths in claim_index["sources"].items():
    assert all(p in payload for p in paths), key

styles = "body{max-width:1080px;margin:40px auto;padding:0 28px;color:#204b3d;background:#f4f1e8;font:18px/1.65 system-ui}h1,h2{font-family:Georgia,serif}a{color:#654988}table{border-collapse:collapse;width:100%}td,th{padding:10px;text-align:left;border-bottom:1px solid #ccd2c7}img,video{max-width:100%;height:auto}section{margin:32px 0}small{color:#566b5e}"
links = [
    ("00_EXPERT_PROMPT.md", "The ready-to-send commission"),
    ("01_TIMING_AND_SPEAKERS.md", "23-minute plan and three-speaker split"),
    ("02_SLIDE_STORYBOARD.md", "All30 slide starting points"),
    ("03_RESEARCH_EVIDENCE_MAP.md", "Research facts and source map"),
    ("04_VISUAL_AND_IMAGE_GENERATION_BRIEF.md", "Visual and image-generation rules"),
    ("05_DEMO_SLOT_AND_RESEARCH_PURPOSE.md", "Five-minute demo and fallback"),
    ("06_PER_SLIDE_SPEC_TEMPLATE_AND_DELIVERY.md", "Per-slide specification and output checklist"),
    ("07_ASSETS_SOURCES_AND_PACKAGE_USE.md", "Assets, rights and package use")
]
index = f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>LeafLab slide-design commission</title><style>{styles}</style><h1>LeafLab research presentation</h1><p>Expert commission ·28October2026</p><p><strong>Generate slide images and detailed specifications. Do not build a PowerPoint or other editable deck yet.</strong></p><p>About30 slides,3 members,110words/minute. Target23minutes including5minutes of presenter-led demo. Suggested24main slides plus6question-only backups.</p><ol>'+''.join(f'<li><a href="{p}">{html.escape(label)}</a></li>' for p,label in links)+'</ol><h2>The research story</h2><p>Show why image inputs and teacher guidance matter for compact recognition. Centre the controlled Flowers result and explain the Tomato application limits. Keep gains, harms and the unresolved control visible.</p><p><strong>86.82% to91.21% mean macro recall; +4.40percentage points.</strong>6,149official-test photos,102classes,three fitted seeds. This is not Tomato disease accuracy or a new live result.</p><h2>Supporting sources</h2><ul><li><a href="ASSET_GALLERY.html">Authentic assets and interface references</a></li><li><a href="chart-data/flowers_official_contrasts.csv">Exact contrast data</a></li><li><a href="chart-data/study_catalogue.md">Full38-stage catalogue</a></li><li><a href="EVIDENCE_INDEX.json">Source index</a></li><li><a href="SLIDE_PLAN.json">Machine-readable timing</a></li><li><a href="MANIFEST.json">File checksums</a></li></ul><h2>Interaction references</h2><p>These user-supplied walkthroughs are rejected workflow examples, not the intended presentation or a finished demo. The new direction is simple image interaction that visibly demonstrates the research.</p><video controls preload="metadata" src="reference-videos/LeafLab_Walkthrough.mp4"></video><video controls preload="metadata" src="reference-videos/LeafLab_Walkthrough_60s.mp4"></video><p><a href="reference/VIDEO_REVIEW_AND_RESET.md">What to move away from</a></p><small>This is a source/brief pack. No slide images, new model, training or app redesign were generated to build it.</small></html>'
add("START_HERE.html", index.encode(), "Authored offline commission index, not a slide renderer")

gallery_items = [
    ("assets/tomato/E02-original-input.jpg", "E02/T013 original: authentic retained source"),
    ("assets/tomato/E02-crop-input.png", "E02 close crop: authentic submitted input, not established repair"),
    ("assets/tomato/E01-original-input.jpg", "E01/T007 original: selected historical example"),
    ("assets/flowers/historical-B17-view-0.png", "Historical B/17 student overview: NOT an official-test pair"),
    ("assets/flowers/historical-B17-view-3.png", "Historical B/17 detail: no measured per-tile prediction supplied"),
    ("assets/public-diagnostic/eppo-3022.jpg", "Public diagnostic source image: retain its reference label/rights"),
    ("screenshots/a092-teaching-main-1440.png", "A-092 actual interface capture, not accepted presentation design"),
    ("screenshots/a090-tomato-reveal.png", "A-090 historical Tomato interface, not a new render")
]
gallery = f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Source asset gallery</title><style>{styles}</style><a href="START_HERE.html">Return to brief</a><h1>Authentic source assets</h1><p>Do not mistake these historical inputs for official-test case photographs or newly generated slides. Full file identities/hashes are in the manifest and original asset attribution.</p>'
for path, title in gallery_items:
    assert path in payload, path
    gallery += f'<section><h2>{html.escape(title)}</h2><img loading="lazy" src="{path}" alt="{html.escape(title)}"><p>{html.escape(path)}</p></section>'
gallery += "</html>"
add("ASSET_GALLERY.html", gallery.encode(), "Small authentic-asset viewer, no generated slides")
add_json("PROVENANCE.json", {"source_archive": SOURCE.name, "source_sha256": SOURCE_SHA,
                           "unchanged_source_members": copied_source, "origins": origins},
         "Per-member provenance and source identity")
assert sum(map(len,payload.values())) < 28 * 1024 * 1024
for name, b in payload.items():
    if name.endswith((".md",".json",".csv",".html")):
        assert not re.search(rb"-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----|\bsk-proj-[A-Za-z0-9_-]{20,}|\bghp_[A-Za-z0-9]{20,}", b), name
manifest = {"schema":"leaflab_slide_design_commission_v1","date":"2026-10-28","payload_files":len(payload),
            "payload_bytes":sum(map(len,payload.values())),"generated_slide_images":0,
            "files":[{"path":n,"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()} for n,b in sorted(payload.items())]}
with zipfile.ZipFile(DEST, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for name, data in sorted(payload.items()):
        z.writestr(NAME+"/"+name, data)
    z.writestr(NAME+"/MANIFEST.json", json.dumps(manifest,indent=2)+"\n")

images = strict_json = links_checked = 0
with zipfile.ZipFile(DEST) as z:
    assert z.testzip() is None
    assert len(z.namelist()) == len(set(z.namelist())) == len(payload)+1
    saved = strict_load(z.read(NAME+"/MANIFEST.json"))
    for item in saved["files"]:
        n = item["path"]
        b = z.read(NAME+"/"+n)
        assert len(b) == item["bytes"] and hashlib.sha256(b).hexdigest() == item["sha256"], n
        if n.endswith(".json"):
            strict_load(b); strict_json += 1
        if n.lower().endswith((".png",".jpg",".jpeg",".webp")):
            with Image.open(io.BytesIO(b)) as im:
                im.load()
            images += 1
        if n in ("START_HERE.html","ASSET_GALLERY.html") or re.match(r"^\d\d_.*\.md$",n):
            text = b.decode()
            targets = re.findall(r'(?:href|src)="([^"]+)"',text) if n.endswith(".html") else re.findall(r"\]\(([^)]+)\)",text)
            for target in targets:
                if urlsplit(target).scheme or target.startswith("#"):
                    continue
                ref = unquote(target).split("#")[0]
                assert ref in payload or ref == "MANIFEST.json", (n,target)
                links_checked += 1
    for name, b in payload.items():
        assert z.read(NAME+"/"+name) == b
assert DEST.stat().st_size < 24 * 1024 * 1024
receipt = {"archive":DEST.name,"archive_bytes":DEST.stat().st_size,
           "archive_sha256":hashlib.sha256(DEST.read_bytes()).hexdigest(),
           "payload_files":len(payload),"payload_bytes":manifest["payload_bytes"],
           "unchanged_source_members":len(copied_source),"source_archive_sha256":SOURCE_SHA,
           "strict_json_files":strict_json,"decoded_reference_images":images,"primary_links_checked":links_checked,
           "plan":{"slides":30,"main":24,"backup":6,"narrative_seconds":1020,"narrative_words_at_110_wpm":1870,
                   "demo_seconds":300,"demo_word_cap":275,"handover_seconds":60,"total_seconds":1380,
                   "speaker_total_seconds":[440,440,500]},
           "arithmetic_checks":"official means/seeds/contrasts, paired counts, key Tomato counts, primary feature result",
           "all_members_size_sha256_crc":"PASS","expanded_duplicate_tree":False,
           "generated_slides":0,"created_editable_presentation":False,"new_inference":False,"new_training":False,
           "demo_or_browser_modified":False}
with PROMPT.open("xb") as f:
    f.write(payload["00_EXPERT_PROMPT.md"])
with RECEIPT.open("x") as f:
    json.dump(receipt,f,indent=2); f.write("\n")
print(json.dumps(receipt,indent=2))
