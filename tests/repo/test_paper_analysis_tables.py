"""Unit tests for official IJCAI-27 test-set table generation (pure stdlib unittest)."""
from __future__ import annotations

import copy
from inspect import signature
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

if not (Path(__file__).resolve().parents[2] / "paper").is_dir():
    raise unittest.SkipTest("requires the local paper/ checkout")

from tools import paper_analysis_tables as pat


class PaperAnalysisTablesTest(unittest.TestCase):
    def copy_inputs(self, generator, root):
        for rel in generator.REQUIRED_INPUTS:
            src = generator.REPO / rel
            if generator is pat and rel.is_relative_to(pat.RETURNS) and not src.is_file():
                self.skipTest(f"missing local return file: {rel}")
            dst = root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)

    def test_independent_generator_layouts(self):
        repo = Path(__file__).resolve().parents[2]
        evidence = (repo / "paper/ijcai2027/evidence").resolve()
        with patch.dict(sys.modules), patch.object(sys, "path", [str(evidence), *sys.path]):
            import generate_tables as standalone

        self.assertEqual(pat.REPO, repo)
        self.assertEqual(standalone.REPO, evidence)
        self.assertEqual(pat.EVIDENCE_INPUTS, Path("paper/ijcai2027/evidence/inputs"))
        self.assertEqual(standalone.EVIDENCE_INPUTS, Path("inputs"))
        self.assertTrue(pat.STAGE1_REPORT.is_relative_to(pat.RETURNS))
        self.assertEqual(standalone.STAGE1_REPORT, Path("inputs/stage1_report.json"))
        self.assertTrue(all(p.is_relative_to(pat.RETURNS) for p in pat.SWAP_CONFIGS.values()))
        self.assertTrue(all(p.is_relative_to("inputs") for p in standalone.SWAP_CONFIGS.values()))

        for generator, dest in ((pat, Path("paper/ijcai2027/tables/generated_test")),
                                (standalone, Path("tables"))):
            with self.subTest(dest=dest), TemporaryDirectory() as tmp:
                root = Path(tmp)
                self.assertEqual(signature(generator.main).parameters["root"].default, generator.REPO)
                self.assertEqual(generator.TEST_TABLES_DIR, dest)
                self.assertIn(generator.STAGE1_REPORT, generator.REQUIRED_INPUTS)
                self.assertIn(generator.EVIDENCE_INPUTS.parent / "comparisons.json", generator.REQUIRED_INPUTS)
                self.copy_inputs(generator, root)
                self.assertEqual(generator.main([], root=root), 0)
                for name in generator.TABLE_NAMES:
                    self.assertEqual((root / dest / name).read_bytes(),
                                     (generator.REPO / dest / name).read_bytes(), name)

    def test_build_and_check_roundtrip_on_repo_inputs(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.copy_inputs(pat, root)

            self.assertEqual(pat.main([], root=root), 0)
            self.assertEqual(pat.main(["--check"], root=root), 0)

            for name in pat.TABLE_NAMES:
                text = (root / pat.TEST_TABLES_DIR / name).read_text(encoding="utf-8")
                self.assertIn(r"\begin{table", text)
                self.assertIn(r"\end{table", text)
                self.assertNotIn(r"\pending", text)
                self.assertIn("% Source: ", text)

            # Mutating one table must be caught by --check without modifying it.
            target = root / pat.TEST_TABLES_DIR / pat.TABLE_NAMES[0]
            target.write_text("tampered\n", encoding="utf-8")
            self.assertEqual(pat.main(["--check"], root=root), 1)
            self.assertEqual(target.read_text(encoding="utf-8"), "tampered\n")

    def test_calibrated_main_rows_cover_six_pairs_and_reject_altered_reports(self):
        reports = [json.loads((pat.REPO / p).read_bytes()) for p in (
            pat.EVIDENCE_INPUTS / "audit_report.json", pat.NINE_REPORT, pat.SWINT_REPORT, pat.CARSCAL_REPORT)]
        rows = pat.calibrated_main_rows(*reports)
        self.assertEqual(len(rows), 18)
        for student in ("mnv3l", "swint"):
            for ds in pat.DATASET_KEYS:
                net, added, mean = (rows[student, ds, *c]["mean_pp"] for c in ("RG", "RM", "MG"))
                self.assertAlmostEqual(net, added + mean, places=9)

        altered = copy.deepcopy(reports)
        altered[0]["families"]["calibrated_mean"][0]["decision"] = "unresolved"
        with self.assertRaisesRegex(ValueError, "disagrees with q"):
            pat.calibrated_main_rows(*altered)
        missing = copy.deepcopy(reports)
        missing[3]["family"].pop()
        with self.assertRaisesRegex(ValueError, "three contrasts"):
            pat.calibrated_main_rows(*missing)

    def test_interval_preserves_tiny_negative_sign(self):
        self.assertEqual(pat._fmt_ci([-0.0009, 1.4731]), "$[-0.001, +1.47]$")
        self.assertEqual(pat._fmt_ci([-1e-16, 1.4731]), "$[+0.00, +1.47]$")


if __name__ == "__main__":
    unittest.main()
