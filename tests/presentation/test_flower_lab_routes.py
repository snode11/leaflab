"""Additive Flower Lab entry; no model owner or existing-entry replacement."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_new_flower_lab_static_files_are_admitted_without_removing_current_demo():
    spec = importlib.util.spec_from_file_location('flower_lab_routes', ROOT / 'tools/workshop/serve_counterexample_workshop.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for name in ('flower-lab.html', 'flower-lab.css', 'flower-lab.mjs', 'flower-lab-model.mjs',
                 'flower-lab-service.mjs', 'flower-lab-view.mjs', 'flower-lab-editor.mjs',
                 'workshop-capacity.mjs'):
        assert name in module.FILES
        assert (module.SOURCE / name).is_file()
    assert 'demo.html' in module.FILES and 'workshop.html' in module.FILES


def test_alternative_has_no_legacy_wrapper_or_automatic_inference():
    html = (ROOT / 'apps/decision-playground/flower-lab.html').read_text()
    assert '<iframe' not in html
    assert 'src="/flower-lab.mjs"' in html
    # /demo now opens Flower Lab; archive access must not loop back here.
    assert 'href="/workshop"' in html
    assert 'Earlier workbench' in html
    assert 'id="run"' in html and 'id="inspect"' in html and 'id="reel-strip"' in html
    assert 'demo.mjs' not in html
