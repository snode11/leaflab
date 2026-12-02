import copy
import sys
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[3] / "src"
sys.path.insert(0, str(SRC))
from catalog_fixture import fixture, encoded
from leaflab.artifacts.catalog import CatalogError, parse_catalog

class CatalogTests(unittest.TestCase):
    def test_frozen_copy_and_exact_labels(self):
        raw = fixture()
        parsed = parse_catalog(encoded(raw))
        raw["records"][0]["labels"].reverse()
        self.assertEqual(parsed.records[0].labels,
                         ("early_blight", "late_blight", "leaf_mold"))
        self.assertEqual(parsed.records[0].facts, (("fits", 18),))

    def test_invalid_schema_matrix(self):
        cases = []
        for version in (True, 1, "2"):
            value = fixture(); value["schema_version"] = version; cases.append(value)
        value = fixture(); value["labels"].reverse(); cases.append(value)
        value = fixture(); value["records"] *= 2; cases.append(value)
        value = fixture(); value["records"][0]["id"] = "receipt"; cases.append(value)
        value = fixture(); value["records"][0]["id"] = "../bad"; cases.append(value)
        value = fixture(); value["records"][0]["labels"].reverse(); cases.append(value)
        value = fixture(); value["records"][0]["facts"]["fits"] = True; cases.append(value)
        value = fixture(); value["records"][0]["recorded_sha256"] = "A" * 64; cases.append(value)
        value = fixture(); value["records"][0]["module"] = "evil.run"; cases.append(value)
        value = fixture(); value["records"][0]["evidence_ids"] = ["missing"]; cases.append(value)
        value = fixture(); value["records"][0]["references"] = [{"id": "missing", "kind": "model"}]; cases.append(value)
        value = fixture()
        target = copy.deepcopy(value["records"][0]); target["id"] = "other"
        value["records"].append(target)
        value["records"][0]["references"] = [{"id": "other", "kind": "model"}]
        cases.append(value)
        for path in ("/tmp/a", "../a", "a/../b", "a//b", "a\\b", "a\n", "C:/a"):
            value = fixture(); value["records"][0]["location"]["relative"] = path; cases.append(value)
        for stamp in ("yesterday", "2026-09-29T06:00:00", "2026-09-29T06:00:00+08:00"):
            value = fixture(); value["records"][0]["observations"][0]["observed_at"] = stamp; cases.append(value)
        value = fixture(); value["records"][0]["observations"] *= 2; cases.append(value)
        value = fixture(); value["records"][0]["observations"][0]["value"] = "approved_release"; cases.append(value)
        for value in cases:
            with self.subTest(value=value), self.assertRaises(CatalogError):
                parse_catalog(encoded(value))

    def test_bounded_json_and_duplicate_keys(self):
        for raw in (b'{"schema_version":2,"schema_version":2}',
                    b'{"x":NaN}', b'\xff', b'[]', b' ' * (1048576 + 1)):
            with self.subTest(raw=raw[:50]), self.assertRaises(CatalogError):
                parse_catalog(raw)

if __name__ == "__main__":
    unittest.main()
