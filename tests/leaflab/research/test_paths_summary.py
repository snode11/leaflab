import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))
from catalog_fixture import fixture, encoded
from leaflab.artifacts.catalog import CatalogError, Location, parse_catalog
from leaflab.artifacts.paths import locate, read_catalog
from leaflab.artifacts.summary import summarize

class PathsSummaryTests(unittest.TestCase):
    def test_presence_missing_external_root_and_bounded_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            roots = {"repo": root}
            path = root / "catalog.json"
            path.write_bytes(encoded(fixture()))
            self.assertEqual(read_catalog(roots, Location("repo", "catalog.json")).labels,
                             ("early_blight", "late_blight", "leaf_mold"))
            self.assertEqual(locate(roots, Location("repo", "missing.pt")), "missing")
            self.assertEqual(locate(roots, Location("external", "asset.pt")), "unknown_root")
            self.assertEqual(locate({"external": root}, Location("external", "catalog.json")), "present")
            path.write_bytes(b" " * (1048576 + 1))
            with self.assertRaises(CatalogError):
                read_catalog(roots, Location("repo", "catalog.json"))
            with self.assertRaises(CatalogError):
                read_catalog(roots, Location("repo", "weights.pt"))

    def test_escapes_and_symlinks_refuse(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "target").mkdir()
            (root / "alias").symlink_to(root / "target", target_is_directory=True)
            (root / "outside").symlink_to(root.parent, target_is_directory=True)
            os.mkfifo(root / "pipe")
            for relative in ("../escape", "/absolute", "alias/a", "outside/a", "pipe"):
                with self.subTest(relative=relative), self.assertRaises(CatalogError):
                    locate({"repo": root}, Location("repo", relative))
            with self.assertRaises(CatalogError):
                locate({"repo": root / "alias"}, Location("repo", "a"))

    def test_independent_axes_and_injected_age(self):
        catalog = parse_catalog(encoded(fixture()))
        now = datetime(2026, 9, 30, 6, tzinfo=timezone.utc)
        item = summarize(catalog, now=now)[0]
        states = item["states"]
        self.assertEqual(states["execution"]["value"], "completed")
        self.assertEqual(states["scientific"]["value"], "criteria_not_met")
        self.assertEqual(states["preservation"]["value"], "verified")
        self.assertEqual(states["provider"]["value"], "stop_requested")
        self.assertEqual(states["deployment"]["value"], "unknown")
        self.assertEqual(states["execution"]["age_seconds"], 86400)
        self.assertIsNone(states["scientific"]["age_seconds"])
        self.assertEqual(states["scientific"]["time_status"], "unknown_time")
        self.assertEqual(states["provider"]["evidence_status"], "recorded_not_live")
        self.assertEqual(states["execution"]["source"]["relative"], "receipts/result.json")
        self.assertEqual(summarize(catalog, now=now), summarize(catalog, now=now))
        with self.assertRaises(CatalogError):
            summarize(catalog, now=datetime(2026, 9, 28, tzinfo=timezone.utc))
        with self.assertRaises(CatalogError):
            summarize(catalog, now=datetime(2026, 9, 30))

if __name__ == "__main__":
    unittest.main()
