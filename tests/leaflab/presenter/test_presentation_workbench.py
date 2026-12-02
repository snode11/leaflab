"""Generated source-only staging; no real bundle, model, browser or server use."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

from test_contact_static import bundle as contact_bundle
from test_presenter_assets import bundle as presenter_bundle, presenter
from test_unified_workbench import helper as composition_helper


ORIGINAL_NAMES = ("index.html", "app.js", "styles.css", "ten-view.css", "journey.css", "workbench.css",
    "crop-geometry.mjs", "ten-view-data.mjs", "journey.mjs", "ten-view.mjs", "presenter-view.mjs",
    "workbench.mjs", "presenter-session.mjs", "native-client.js")
ADDITIONS = ("presentation-trail.mjs", "presentation-mode.mjs", "presentation.css")
ENTRY = b'<html><head><link rel="stylesheet" href="styles.css"></head><body><script src="data/demo-data.js"></script><script type="module" src="app.js"></script></body></html>\n'


def stager():
    path = Path(__file__).resolve().parents[3] / "tools/presenter/stage_presentation_workbench.py"
    assert path.exists(), "Once-only presentation source stager is missing"
    spec = importlib.util.spec_from_file_location("leaflab_presentation_stager", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def inputs(tmp_path, monkeypatch):
    base, _, _ = presenter_bundle(tmp_path, monkeypatch)
    source = tmp_path / "authored-source"; source.mkdir()
    for name in ORIGINAL_NAMES:
        (source / name).write_bytes(ENTRY if name == "index.html" else ("/* generated " + name + " */\n").encode())
    parent = tmp_path / "contact-build"; parent.mkdir()
    contact, _ = contact_bundle(parent)
    composition = tmp_path / "composition-v3.json"
    old = composition_helper().prepare_workbench(base, source, contact, composition)
    assert len(old["source_files"]) == 14
    for name in ADDITIONS:
        (source / name).write_bytes(b"import './app.js';\n" if name == "presentation-mode.mjs" else b"/* generated additive presentation source */\n")
    (source / "data").mkdir(); (source / "data/never-copy.json").write_bytes(b"private fixture data")
    (source / "ignored-model.pt").write_bytes(b"not a real model; must not be read or copied")
    return base, source, contact, composition, old, tmp_path / "new-presentation"


def tree(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_stage_exact_frozen_fourteen_plus_three_without_changing_originals(tmp_path, monkeypatch):
    m = stager()
    base, source, contact, composition, old, output = inputs(tmp_path, monkeypatch)
    original = [tree(root) for root in (base, source, contact)]
    frozen = composition.read_bytes()
    receipt = m.stage_presentation_workbench(source, composition, output)
    assert [tree(root) for root in (base, source, contact)] == original and composition.read_bytes() == frozen
    staged = tree(output / "source")
    assert set(staged) == set(ORIGINAL_NAMES) | set(ADDITIONS)
    assert staged["index.html"] == ENTRY.replace(b'src="app.js"', b'src="presentation-mode.mjs"').replace(
        b"</head>", b'<link rel="stylesheet" href="presentation.css">\n</head>')
    for name in set(ORIGINAL_NAMES) - {"index.html"}:
        assert staged[name] == (source / name).read_bytes()
    new = presenter().read_workbench_manifest(output / "composition.json")
    assert new["source_root"] == str(output / "source") and len(new["source_files"]) == 17
    assert all(new[key] == value for key, value in old.items() if key not in {"source_root", "source_files", "source_bytes"})
    assert set(tree(output)) == {"source/" + name for name in staged} | {"composition.json"}
    assert sum(len(raw) for raw in tree(output).values()) <= m.MAX_WRITTEN_BYTES
    assert receipt["composition_path"] == str(output / "composition.json")
    assert receipt["source_files"] == 17 and receipt["input_composition_sha256"] == hashlib.sha256(frozen).hexdigest()
    assert output.stat().st_mode & 0o077 == 0
    assert all(path.stat().st_mode & 0o077 == 0 for path in output.rglob("*") if path.is_file())


@pytest.mark.parametrize("fault", ["original_drift", "original_missing", "original_symlink", "addon_missing", "addon_symlink",
    "source_root_alias", "source_root_mismatch", "composition_symlink", "original_count", "bad_entry", "duplicate_entry", "budget"])
def test_unsafe_missing_drifted_or_oversized_inputs_refuse_before_output(tmp_path, monkeypatch, fault):
    m = stager()
    base, source, contact, composition, old, output = inputs(tmp_path, monkeypatch)
    if fault == "original_drift": (source / "app.js").write_bytes(b"changed original")
    elif fault == "original_missing": (source / "app.js").unlink()
    elif fault == "original_symlink":
        (source / "app.js").unlink(); (source / "app.js").symlink_to(source / "workbench.mjs")
    elif fault == "addon_missing": (source / ADDITIONS[0]).unlink()
    elif fault == "addon_symlink":
        (source / ADDITIONS[0]).unlink(); (source / ADDITIONS[0]).symlink_to(source / "workbench.mjs")
    elif fault == "source_root_alias":
        link = tmp_path / "source-link"; link.symlink_to(source, target_is_directory=True); source = link
    elif fault == "source_root_mismatch":
        source = tmp_path / "wrong-source"; source.mkdir()
    elif fault == "composition_symlink":
        link = tmp_path / "composition-link.json"; link.symlink_to(composition); composition = link
    elif fault == "original_count":
        old["source_files"].pop(); old["source_bytes"] = sum(row["bytes"] for row in old["source_files"])
        composition.write_text(json.dumps(old))
    elif fault in {"bad_entry", "duplicate_entry"}:
        raw = ENTRY.replace(b'src="app.js"', b'src="other.js"') if fault == "bad_entry" else ENTRY + b'<script type="module" src="app.js"></script>'
        (source / "index.html").write_bytes(raw)
        row = next(row for row in old["source_files"] if row["path"] == "demo/index.html")
        row.update(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        old["source_bytes"] = sum(row["bytes"] for row in old["source_files"])
        composition.write_text(json.dumps(old))
    elif fault == "budget": monkeypatch.setattr(m, "MAX_WRITTEN_BYTES", 128)
    with pytest.raises((ValueError, RuntimeError, OSError)):
        m.stage_presentation_workbench(source, composition, output)
    assert not output.exists()


def test_existing_even_empty_destination_is_never_reused(tmp_path, monkeypatch):
    m = stager()
    _, source, _, composition, _, output = inputs(tmp_path, monkeypatch)
    output.mkdir()
    with pytest.raises(FileExistsError): m.stage_presentation_workbench(source, composition, output)
    assert list(output.iterdir()) == []


def test_fresh_teammate_composition_can_include_all_three_additions(tmp_path, monkeypatch):
    m = stager()
    base, source, contact, _, _, output = inputs(tmp_path, monkeypatch)
    composition = tmp_path / "fresh-teammate-composition.json"
    current = composition_helper().prepare_workbench(base, source, contact, composition)
    assert len(current["source_files"]) == 17
    before = [tree(root) for root in (base, source, contact)]
    receipt = m.stage_presentation_workbench(source, composition, output)
    assert receipt["source_files"] == 17
    assert [tree(root) for root in (base, source, contact)] == before
    assert b'src="presentation-mode.mjs"' in (output / "source/index.html").read_bytes()


@pytest.mark.parametrize("where", ["source", "base", "contact", "parent_alias", "dot_parent"])
def test_output_cannot_alias_or_write_inside_preserved_roots(tmp_path, monkeypatch, where):
    m = stager()
    base, source, contact, composition, _, _ = inputs(tmp_path, monkeypatch)
    roots = dict(source=source, base=base, contact=contact)
    if where in roots: output = roots[where] / "forbidden-new-output"
    elif where == "parent_alias":
        link = tmp_path / "output-parent-link"; link.symlink_to(source, target_is_directory=True)
        output = link / "forbidden-new-output"
    else:
        parent = tmp_path / "other-parent"; parent.mkdir()
        output = parent / ".." / source.name / "forbidden-new-output"
    with pytest.raises((ValueError, RuntimeError)): m.stage_presentation_workbench(source, composition, output)
    assert not output.exists()


def test_written_metadata_failure_leaves_owned_partial_root_not_a_retry(tmp_path, monkeypatch):
    m = stager()
    _, source, _, composition, _, output = inputs(tmp_path, monkeypatch)
    original = m.write_new_file
    def fail_metadata(path, raw):
        if path.name == "composition.json": raise OSError("generated interrupted publication")
        return original(path, raw)
    monkeypatch.setattr(m, "write_new_file", fail_metadata)
    with pytest.raises(OSError): m.stage_presentation_workbench(source, composition, output)
    assert output.is_dir() and not (output / "composition.json").exists()
    with pytest.raises(FileExistsError): m.stage_presentation_workbench(source, composition, output)
