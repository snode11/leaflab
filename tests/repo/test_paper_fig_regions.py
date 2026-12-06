import hashlib
import json

import numpy as np
import pytest
from scipy.special import softmax

from experiments.ravd import single_targets, views
from experiments.ravd.single_comparisons import EDGE_PAIRS
from tools import paper_fig_regions as regions


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_cache(directory, order):
    """Known score ties span percentile ranks, and OOF and formal overviews disagree."""
    directory.mkdir()
    n, classes = len(order), 6
    ids = np.array([f"scene-{i:02d}" for i in range(n)])
    names = [f"species {i}" for i in range(classes)]
    labels = np.arange(n) % classes
    folds = np.arange(n) % 5
    fold_tau = np.arange(5) + 2.0
    rows = np.arange(n)
    rng = np.random.default_rng(83)
    oof = rng.normal(size=(n, 10, classes))
    oof[rows, 1:, labels] += 1.15
    oof[:, 0] = 0
    oof[rows, 0, labels] = 5
    nominated = np.where(labels == 0, 1, 0)
    formal = rng.normal(size=(n, 10, classes))
    formal[:, 0] = [2, 3, 0, 8, 8, 5]
    amplitude = ((n - 1 - rows) // 4 + 1)[:, None]
    pattern = np.array([-0.5, -0.5, 0.5, 0, 0.25, -0.25, 0.5, 0.25, -0.5])
    formal[rows, 1:, labels] = amplitude * pattern
    formal[rows, 1:, nominated] = 0

    records = [{"split": "train", "image_id": str(ids[i]), "label": int(labels[i]), "fold": int(folds[i])}
               for i in order]
    manifest = directory / "manifest.json"
    manifest.write_text(json.dumps({"dataset": "cub", "scope": "development", "test_sealed": True,
                                    "class_names": names, "records": records}))
    order_hash = hashlib.sha256(json.dumps(names, separators=(",", ":")).encode()).hexdigest()
    metadata = {"dataset": "cub", "split": "train", "split_manifest_sha256": digest(manifest),
                "class_order_sha256": order_hash, "image_ids": ids[order].tolist(),
                "labels": labels[order].tolist(), "oriented_sizes": [[39, 33]] * n,
                "view_boxes": [views.grid_boxes(39, 33)] * n}
    (directory / "train_views.json").write_text(json.dumps({"meta": metadata}))
    np.savez(directory / "formal_view_logits.npz", image_ids=ids[order], logits=formal[order])
    np.savez(directory / "oof_view_logits.npz", image_ids=ids[order], logits=oof[order],
             folds=folds[order], tau_per_image=fold_tau[folds[order]])
    artifacts = {key: digest(directory / key) for key in
                 ("formal_view_logits.npz", "oof_view_logits.npz", "train_views.json")}
    (directory / "teacher_report.json").write_text(json.dumps({
        "split_manifest_sha256": digest(manifest), "tau": fold_tau.tolist(), "artifact_sha256": artifacts}))
    return manifest


@pytest.fixture
def pair(tmp_path):
    directory = tmp_path / "returned"
    manifest = make_cache(directory, np.random.default_rng(14).permutation(21))
    selection, positions = regions.build_pair(manifest, directory, "DINOv2")
    return directory, manifest, selection, positions


def test_percentiles_order_statistics_and_ties(pair, tmp_path):
    directory, manifest, panel, _ = pair
    reordered = make_cache(tmp_path / "reordered", np.arange(21)[::-1])
    other, _ = regions.build_pair(reordered, reordered.parent, "DINOv2")
    for result in (panel, other):
        assert [(s["percentile"], s["rank"], s["image_id"], s["margin_range"]) for s in result["samples"]] == [
            (50, 11, "scene-11", 3), (75, 16, "scene-08", 4), (90, 19, "scene-03", 5)]
    assert regions.build_pair(manifest, directory, "DINOv2")[0] == panel


def test_edges_and_probabilities_match_training_pipeline(pair, tmp_path):
    directory, manifest, panel, positions = pair
    edges_path, crop_path = tmp_path / "reference_edges.npz", tmp_path / "reference_crop.npz"
    single_targets.edge_targets(manifest, directory, edges_path)
    single_targets.crop_targets(manifest, directory, crop_path)
    with (np.load(edges_path) as edges, np.load(crop_path) as crop,
          np.load(directory / "formal_view_logits.npz") as formal,
          np.load(directory / "oof_view_logits.npz") as oof):
        ids, labels, logits = edges["image_ids"].tolist(), edges["labels"], formal["logits"]
        for sample in panel["samples"]:
            i = ids.index(sample["image_id"])
            y, c = sample["true_class"]["index"], sample["confuser"]["index"]
            assert y == labels[i] and c == edges["confusers"][i] == (1 if y == 0 else 0)
            np.testing.assert_array_equal(sample["region_margins"], logits[i, 1:, y] - logits[i, 1:, c])
            assert [(e["j"] - 1, e["k"] - 1) for e in sample["edges"]] == list(EDGE_PAIRS)
            np.testing.assert_array_equal([e["b_jk"] for e in sample["edges"]], edges["edge_targets"][i])
            np.testing.assert_array_equal([e["valid"] for e in sample["edges"]], edges["valid_edges"][i])
            assert {e["b_jk"] for e in sample["edges"]} == {0, 0.5, 1}
            assert sample["tau_local"] == crop["tau"][i]
            probs = softmax(logits[i, 1:] / (regions.TEMPERATURE * crop["tau"][i]), axis=-1)
            for key, label in (("p_true", y), ("p_confuser", c)):
                np.testing.assert_array_equal(sample[key], probs[:, label])
                np.testing.assert_array_equal(np.asarray(sample[key], dtype="f4"), crop["region_targets"][i, :, label])
            overview = softmax(logits[i, 0] / (regions.TEMPERATURE * oof["tau_per_image"][i]))
            assert [r["index"] for r in sample["overview_top5"]] == [3, 4, 5, 1, 0]
            np.testing.assert_array_equal([r["probability"] for r in sample["overview_top5"]], overview[[3, 4, 5, 1, 0]])
        hits = (logits[:, 1:].argmax(-1) == labels[:, None]).sum(0).reshape(3, 3)
        np.testing.assert_array_equal(positions["correct"], hits)
        np.testing.assert_array_equal(positions["accuracy"], hits / len(ids))


def test_json_matches_figures_sent_to_pdf(pair, tmp_path, monkeypatch):
    directory, manifest, panel, positions = pair
    monkeypatch.setenv("MPLCONFIGDIR", str(tmp_path / "mpl"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "xdg"))
    from matplotlib.patches import ArrowStyle
    from matplotlib.text import Annotation

    figures = {}
    save = regions.save_pdf

    def capture(figure, path, sources):
        figures[path.name] = figure
        save(figure, path, sources)

    monkeypatch.setattr(regions, "save_pdf", capture)
    regions.write_figures(tmp_path, [panel], [positions])
    selection = json.loads((tmp_path / "regions_selection.json").read_bytes())
    summary = json.loads((tmp_path / "regions_position_accuracy.json").read_bytes())
    plotted, = selection["panels"]
    assert selection["selection_rule"]["percentiles"] == [50, 75, 90]
    assert plotted == panel and summary["panels"] == [positions]
    assert set(plotted["sources"].values()) == {
        str(manifest), *(str(directory / name) for name in (
            "train_views.json", "teacher_report.json", "formal_view_logits.npz", "oof_view_logits.npz"))}
    fig = figures[plotted["pdf"]]
    colorbar = fig.axes[-1]._colorbar
    assert colorbar.mappable.get_clim() == (-plotted["margin_color_limit"], plotted["margin_color_limit"])
    for i, sample in enumerate(plotted["samples"]):
        grid, bars = fig.axes[i * 2:i * 2 + 2]
        assert bars.get_xlim() == (0, plotted["overview_axis_max_percent"] / 100)
        cells = {(t.get_position(), t.get_text()) for t in grid.texts if not isinstance(t, Annotation)}
        for v, tile in enumerate(grid.patches):
            r, c = divmod(v, 3)
            assert ((c, r - 0.15), regions.percent(sample["p_true"][v], soft=True)) in cells
            assert ((c, r + 0.15), regions.percent(sample["p_confuser"][v], soft=True)) in cells
            assert tile.get_facecolor() == colorbar.mappable.to_rgba(sample["region_margins"][v])
        assert len(cells) == 18
        arrows = [t for t in grid.texts if isinstance(t, Annotation)]
        for arrow, edge in zip(arrows, sample["edges"], strict=True):
            j, k = (np.array(divmod(edge[key] - 1, 3)[::-1]) for key in ("j", "k"))
            tail, head = np.array(arrow.get_position()), arrow.xy
            np.testing.assert_array_equal((head + tail) / 2, (j + k) / 2)
            if edge["b_jk"] == 0.5:
                assert isinstance(arrow.arrow_patch.get_arrowstyle(), ArrowStyle.CurveAB)
            else:
                assert isinstance(arrow.arrow_patch.get_arrowstyle(), ArrowStyle.CurveFilledB)
                assert ((head - tail) @ (k - j) > 0) == (edge["b_jk"] == 0)
        entries = sample["overview_top5"]
        np.testing.assert_array_equal([bar.get_width() for bar in bars.patches], [r["probability"] for r in entries])
        assert [t.get_text() for t in bars.texts] == [regions.percent(r["probability"], soft=True) for r in entries]
        assert [t.get_text() for t in bars.get_yticklabels()] == [r["name"] for r in entries]

    summary_fig = figures[summary["pdf"]]
    ax = summary_fig.axes[0]
    values = np.asarray(summary["panels"][0]["accuracy"]).ravel()
    assert [t.get_text() for t in ax.texts if t.get_text() != "DINOv2"] == [regions.percent(p) for p in values]
    np.testing.assert_array_equal([r.get_facecolor() for r in ax.patches], summary_fig.axes[-1]._colorbar.mappable.to_rgba(values))
    for name in figures:
        pdf = (tmp_path / name).read_bytes()
        assert pdf.startswith(b"%PDF") and b"/FontFile2" in pdf and b"/Subtype /Image" not in pdf
