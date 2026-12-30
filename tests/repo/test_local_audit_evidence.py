"""Exercise the anonymous local audit in isolated copies of both paper generators."""
import inspect
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
import pytest

if not (Path(__file__).resolve().parents[2] / "paper").is_dir():
    pytest.skip("requires the local paper/ checkout", allow_module_level=True)

from experiments.ravd import single_stats
from experiments.ravd.local_audit import evaluation, plan
from tools import paper_analysis_tables as tables

REPO = tables.REPO
PAPER = Path("paper/ijcai2027")
EVIDENCE = PAPER / "evidence"
CLI = EVIDENCE / "reproduce_local_audit.py"
FIGURE = PAPER / "figures/generated_test/fig_recipe_neighborhood.pdf"


def read(path):
    return json.loads(path.read_bytes())


def run(root, *args, error=None):
    job = subprocess.run(args, cwd=root, env=dict(os.environ, PYTHON=sys.executable),
                         capture_output=True, text=True)
    if error:
        assert job.returncode != 0 and error in job.stderr, job.stdout + job.stderr
    else:
        assert job.returncode == 0, job.stdout + job.stderr
    return job.stdout


@pytest.fixture
def package(tmp_path, monkeypatch):
    dest = tmp_path / EVIDENCE
    shutil.copytree(REPO / EVIDENCE, dest, ignore=shutil.ignore_patterns(
        "__pycache__", "tables", "local_audit_outcomes.json", "local_audit_report.json"))
    monkeypatch.syspath_prepend(str(dest))
    # Import the scripts from this copy, and keep them out of other tests in the same process.
    names = {p.stem for p in dest.glob("*.py")}
    outside = {name: sys.modules.pop(name) for name in names & sys.modules.keys()}
    yield dest / "inputs"
    for name in names:
        sys.modules.pop(name, None)
    sys.modules.update(outside)


def _memoize_draws(compute):
    """Share only deterministic bootstrap grids between serial CLI calls in one sandbox."""
    import hashlib
    from pathlib import Path

    import numpy as np

    def cached(labels, hits, draws, root):
        key = hashlib.sha256(repr((draws, root)).encode())
        for array in (labels, hits):
            key.update(repr((array.shape, array.dtype.str)).encode())
            key.update(array.tobytes())
        path = Path(__file__).with_name(f"{key.hexdigest()}.npz")
        if not path.exists():
            denom, points, samples = compute(labels, hits, draws, root)
            np.savez(path, denom=denom, points=points, samples=samples)
            return denom, points, samples
        with np.load(path, allow_pickle=False) as grid:
            return grid["denom"].item(), grid["points"], grid["samples"]

    return cached


def generators(root):
    # Decorate only the private copy. Both layouts and the figure CLI still load
    # their inputs, check the reports and render their own outputs on every call.
    with (root / EVIDENCE / "reproduce_gcal.py").open("a") as module:
        module.write("\n" + inspect.getsource(_memoize_draws) + "\ngrid_draws = _memoize_draws(grid_draws)\n")
    (root / "tools").mkdir()
    for name in ("paper_analysis_tables.py", "paper_analysis_figures.py", "render_fig1_framework.py",
                 "render_quant_figures.py", "reproduce_local_audit.sh"):
        shutil.copyfile(REPO / "tools" / name, root / "tools" / name)
    for path in tables.REQUIRED_INPUTS:
        if path.parts[0] == "outputs":
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).symlink_to(REPO / path)
    assets = PAPER / "figures/assets"
    shutil.copytree(REPO / assets, root / assets)


def test_registration_and_missing_results(package, tmp_path):
    import reproduce_local_audit as replay

    assert (package / "local_audit_plan.json").read_bytes() == (plan.HERE / "plan.json").read_bytes()
    sources, spec = plan.load()
    archive = replay.archived(spec, package)
    mapping = read(package / "local_audit_reuse.json")
    assert len({r["name"] for src in sources.values() for ss in src["reuse"].values() for r in ss.values()}) == 70
    for d, src in sources.items():
        assert len(archive[d]["selections"]) == 35
        for a, seeds in src["reuse"].items():
            for s, row in seeds.items():
                ref = mapping[d][a][s]
                assert ref["epoch"] == row["epoch"]
                if "model_id" in row:
                    assert ref["model_id"] == row["model_id"]
    assert "70 archived selections verified" in run(tmp_path, sys.executable, CLI, "--check")
    run(tmp_path, sys.executable, CLI, "--require-results", error="missing local audit outcomes")
    (package / replay.REPORT).write_text("{}")
    run(tmp_path, sys.executable, CLI, "--check", error="missing local audit outcomes")
    with pytest.raises(ValueError, match="Incomplete local_audit"):
        tables.audit_names(tmp_path, local=True)


def test_incomplete_mapping_and_mr_mismatch(package):
    import reproduce_local_audit as replay

    spec = replay.registered(package)
    path = package / "local_audit_reuse.json"
    original = path.read_bytes()
    mapping = read(path)
    missing = mapping["aircraft"]["G"].pop("101")
    path.write_text(json.dumps(mapping))
    with pytest.raises(ValueError, match="reuse mapping"):
        replay.archived(spec, package)
    path.write_bytes(original)
    csv = package.parent / "correctness.csv"
    lines = csv.read_text().splitlines()
    i, = [i for i, line in enumerate(lines) if line.startswith(missing["model_id"] + ",")]
    lines[i] = lines[i][:-1] + ("1" if lines[i][-1] == "0" else "0")
    csv.write_text("\n".join(lines) + "\n")
    with pytest.raises(ValueError, match="archived MR"):
        replay.archived(spec, package)


def test_without_return_preserves_existing_bytes(package, tmp_path):
    generators(tmp_path)
    for script, dest in ((EVIDENCE / "generate_tables.py", EVIDENCE / "tables"),
                         ("tools/paper_analysis_tables.py", tables.TEST_TABLES_DIR)):
        run(tmp_path, sys.executable, script)
        expected = {p.name: p.read_bytes() for p in (REPO / dest).glob("*.tex")
                    if not p.name.startswith("tab_local_")}
        expected["paper_numbers.tex"] = expected["paper_numbers.tex"].split(rb"\newcommand{\LocalAuditAvailable}")[0]
        assert {p.name: p.read_bytes() for p in (tmp_path / dest).glob("*.tex")} == expected
    run(tmp_path, sys.executable, "tools/paper_analysis_figures.py")
    assert not (tmp_path / FIGURE).exists()
    for pdf in (REPO / FIGURE.parent).glob("*.pdf"):
        if pdf.name != FIGURE.name:
            assert (tmp_path / FIGURE.parent / pdf.name).read_bytes() == pdf.read_bytes()


def synthetic(package):
    import reproduce_local_audit as replay

    frozen = read(plan.HERE / "frozen.json")
    spec = frozen["plan"]
    archive = replay.archived(spec, package)
    rng = np.random.default_rng(101)
    datasets, runs = {}, {}
    for d, data in archive.items():
        y = np.asarray(data["labels"])
        ids = np.arange(len(y))
        runs[d] = {a: {} for a in spec["arms"]}
        rows = []
        initial = {}
        for r in frozen["runs"]:
            if r["dataset"] != d:
                continue
            if "initial_region" in r:
                initial[str(r["seed"])] = r["initial_region"]
            bits = "".join(map(str, (rng.random(len(y)) < .8).astype(int)))
            _, mr = replay.score(y, bits)
            rows.append(dict(arm=r["arm"], seed=r["seed"], epoch=r["epoch"], regional_loss=r["regional_loss"],
                             bits=bits, mr=float(mr)))
        for r in rows + data["selections"]:
            correct = np.frombuffer(r["bits"].encode(), dtype=np.uint8) == 49
            probs = np.zeros((len(y), int(y.max()) + 1), dtype=np.uint8)
            probs[ids, np.where(correct, y, (y+1) % probs.shape[1])] = 1
            runs[d][r["arm"]][r["seed"]] = single_stats.Predictions(ids, y, probs)
        datasets[d] = dict(labels=data["labels"], selections=rows, initial_region=initial,
                           entropy=frozen["precheck"]["entropy"][d])
    (package / replay.OUTCOMES).write_text(json.dumps(dict(plan=spec, datasets=datasets)))
    return evaluation.analyze(runs)


def test_synthetic_pipeline_matches_server_exactly(package, tmp_path):
    from local_audit_tables import NAMES
    from pypdf import PdfReader
    import reproduce_local_audit as replay

    generators(tmp_path)
    with (package.parent / "reproduce_audit.py").open("a") as module:
        module.write("\ndef verified_report(inputs):\n    return json.loads((inputs / REPORT.name).read_bytes())\n")
    expected = synthetic(package)
    server = tmp_path / "outputs/ravd/local_audit/analysis.json"
    server.parent.mkdir(parents=True)
    server.write_text(json.dumps(expected))
    run(tmp_path, "bash", "tools/reproduce_local_audit.sh")
    assert read(package / replay.REPORT) == expected
    anon, paper = package.parent / "tables", tmp_path / tables.TEST_TABLES_DIR
    for name in NAMES:
        assert (anon / name).read_bytes() == (paper / name).read_bytes()
    for name, count in zip(NAMES, (32, 14, 7, 18), strict=True):
        lines = (paper / name).read_text().splitlines()
        assert sum(line.count(" & ") == (10 if count in (32, 14) else 2) for line in lines) == count + 1

    def macros(folder):
        lines = (folder / "paper_numbers.tex").read_text().splitlines()
        return lines[lines.index(r"\newcommand{\LocalAuditAvailable}{}"):]

    new = macros(anon)
    assert new == macros(paper)
    assert all(line.startswith(r"\newcommand{\Local") for line in new)
    assert len({line.split("}")[0] for line in new}) == len(new) == 46 * 4 + 8 + 2 * 2 * 3 + 2 * 16
    page, = PdfReader(tmp_path / FIGURE).pages
    assert float(page.mediabox.height) <= 1.4 * 72 and float(page.mediabox.width) == 3.375 * 72
    expected["aircraft"]["supported"] += 1
    (package / replay.REPORT).write_text(json.dumps(expected))
    run(tmp_path, sys.executable, CLI, "--check", error="local audit report differs")
