import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))
from leaflab.artifacts.catalog import Location
from leaflab.artifacts.paths import read_catalog

class BoundaryTests(unittest.TestCase):
    def test_seed_contract(self):
        catalog = read_catalog({"repo": ROOT}, Location("repo", "catalog/leaflab-v2.json"))
        records = {r.id: r for r in catalog.records}
        self.assertEqual(set(records), {"compact_cross_source_20260926", "plain_dino_b_20260926",
            "leaf_cohort_20260922", "dino_base_admission", "patch_20260929",
            "patch_backup_20260929", "patch_closeout_20260929"})
        self.assertEqual(dict(records["compact_cross_source_20260926"].facts)["current_app_default"], "yes")
        self.assertEqual(dict(records["plain_dino_b_20260926"].facts)["current_app_default"], "no")
        cohort = dict(records["leaf_cohort_20260922"].facts)
        self.assertEqual([cohort[k] for k in ("source_train", "exposed_validation", "comparison")], [580, 138, 940])
        states = {o.axis: o.value for o in records["patch_20260929"].observations}
        self.assertEqual(states, {"execution": "completed", "scientific": "criteria_not_met",
            "preservation": "verified", "provider": "stopped_confirmed", "monitor": "deleted",
            "deployment": "research_only"})
        self.assertEqual(dict(records["patch_backup_20260929"].facts)["comparison_streams"], 0)

    def test_fresh_import_and_metadata_no_operation(self):
        script = r'''
import builtins, importlib.abc, os, pathlib, socket, sys
src, repo = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
sys.path.insert(0, str(src))
class Trap(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'torch', 'torchvision', 'transformers', 'PIL', 'numpy', 'open_clip', 'experiments'}:
            raise AssertionError('forbidden import: ' + fullname)
sys.meta_path.insert(0, Trap())
def forbidden(*args, **kwargs):
    raise AssertionError('network/model operation')
socket.socket = forbidden
socket.create_connection = forbidden
original_open = os.open
def guarded_open(path, flags, *args, **kwargs):
    name = os.fspath(path)
    if not flags & os.O_DIRECTORY and name != 'leaflab-v2.json':
        raise AssertionError('unexpected content open: ' + name)
    return original_open(path, flags, *args, **kwargs)
os.open = guarded_open
if original_open in os.supports_dir_fd:
    os.supports_dir_fd = os.supports_dir_fd | {guarded_open}
builtins.open = forbidden
pathlib.Path.open = forbidden
from datetime import datetime, timezone
from leaflab.artifacts import catalog, paths, summary
for module in (catalog, paths, summary):
    assert pathlib.Path(module.__file__).resolve().is_relative_to(src.resolve())
data = paths.read_catalog({'repo': repo}, catalog.Location('repo', 'catalog/leaflab-v2.json'))
rows = summary.summarize(data, now=datetime(2026, 9, 30, tzinfo=timezone.utc))
assert len(rows) == 7
for entry in data.records:
    if entry.location is not None:
        assert paths.locate({}, entry.location) == 'unknown_root'
assert not any(name.split('.')[0] in {'torch', 'transformers', 'PIL', 'open_clip', 'experiments'} for name in sys.modules)
print('metadata-only/source-origin PASS')
'''
        environment = os.environ.copy()
        environment.pop("PYTHONPATH", None)
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        completed = subprocess.run([sys.executable, "-I", "-B", "-c", script, str(SRC), str(ROOT)],
                                   cwd="/", env=environment, capture_output=True, text=True)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(completed.stdout.strip(), "metadata-only/source-origin PASS")

if __name__ == "__main__":
    unittest.main()
