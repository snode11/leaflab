"""Unit tests for official analysis_v1 test-set table generation (pure stdlib unittest)."""
from __future__ import annotations

from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from tools import paper_analysis_tables as pat
from tools import paper_tables as pt


class PaperAnalysisTablesTest(unittest.TestCase):
    def test_build_and_check_roundtrip_on_repo_inputs(self):
        repo = pat.REPO
        for rel in (pat.ANALYSIS_REPORT, pat.BENCHMARK, pat.DECOMPOSITION):
            if not (repo / rel).is_file():
                self.skipTest(f"missing local return file: {rel}")
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for rel in (pat.ANALYSIS_REPORT, pat.BENCHMARK, pat.DECOMPOSITION):
                dst = root / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(repo / rel, dst)

            self.assertEqual(pt.main(["--analysis-test"], root=root), 0)
            self.assertEqual(pt.main(["--analysis-test", "--check"], root=root), 0)

            for name in pat.TABLE_NAMES:
                text = (root / pat.TEST_TABLES_DIR / name).read_text(encoding="utf-8")
                self.assertIn(r"\begin{table", text)
                self.assertIn(r"\end{table", text)
                self.assertNotIn(r"\pending", text)
                self.assertIn("% Source: ", text)

            # Mutating one table must be caught by --check without modifying it.
            target = root / pat.TEST_TABLES_DIR / pat.TABLE_NAMES[0]
            target.write_text("tampered\n", encoding="utf-8")
            self.assertEqual(pt.main(["--analysis-test", "--check"], root=root), 1)
            self.assertEqual(target.read_text(encoding="utf-8"), "tampered\n")

    def test_interval_preserves_tiny_negative_sign(self):
        self.assertEqual(pat._fmt_ci([-0.0009, 1.4731]), "$[-0.00, +1.47]$")
        self.assertEqual(pat._fmt_ci([-1e-16, 1.4731]), "$[+0.00, +1.47]$")


if __name__ == "__main__":
    unittest.main()
