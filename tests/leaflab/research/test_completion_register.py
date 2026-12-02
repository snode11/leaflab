"""Metadata-only finishing import checks; never import ML or open model files."""
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts/leaflab_completion_register.py"


class CompletionRegisterTests(unittest.TestCase):
    def builder(self):
        self.assertTrue(SCRIPT.is_file(), "finishing register builder not implemented")
        spec = importlib.util.spec_from_file_location("completion_register", SCRIPT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_rejects_duplicate_and_nonfinite_json(self):
        builder = self.builder()
        for raw in ('{"x":1,"x":2}', '{"x":NaN}', '{"x":Infinity}', '{"x":1e999}'):
            with self.assertRaises(ValueError):
                builder.strict_json(raw)

    def test_recounts_accuracy_and_macro_separately(self):
        builder = self.builder()
        # Unequal supports: 8/10 accuracy, (1 + 0)/2 macro recall.
        result = builder.class_metrics([
            {"label": 0, "support": 8, "correct": 8},
            {"label": 1, "support": 2, "correct": 0},
        ], expected_images=10, expected_classes=2)
        self.assertEqual(result["accuracy"], .8)
        self.assertEqual(result["macro_recall"], .5)
        with self.assertRaises(ValueError):
            builder.class_metrics([{"label": 0, "support": 2, "correct": 3}],
                                  expected_images=2, expected_classes=1)
        with self.assertRaises(ValueError):
            builder.class_metrics([{"label": 0, "support": 8, "correct": 8}],
                                  expected_images=10, expected_classes=1)

    def test_retained_import_preserves_scientific_boundaries(self):
        register = self.builder().build(ROOT)
        sections = {s["id"]: s for s in register["studies"]}
        self.assertEqual(set(sections), {"tomato_case", "flowers_fixed", "flowers_adaptive"})
        fixed = sections["flowers_fixed"]
        adaptive = sections["flowers_adaptive"]
        self.assertEqual(fixed["populations"]["canonical"]["images"], 6149)
        self.assertEqual(adaptive["population"]["images"], 1020)
        self.assertEqual(fixed["arms"]["C"]["condition"], "relative")
        self.assertEqual(adaptive["arms"]["C"]["condition"], "cubic")
        self.assertNotEqual(fixed["arms"]["C"]["id"], adaptive["arms"]["C"]["id"])
        self.assertEqual(len(adaptive["runs"]), 12)
        self.assertEqual(len(adaptive["continuations"]), 3)
        self.assertFalse(adaptive["gates"]["all_hurdles_passed"])
        self.assertFalse(adaptive["gates"]["selection"]["passed"])
        self.assertTrue(adaptive["gates"]["selection"]["contrasts"]["additive"]["passed"])
        self.assertFalse(fixed["decisions"]["C-D"]["directionally_supported"])
        interval = fixed["populations"]["canonical"]["contrasts"]["C-B"]["macro_interval"]
        self.assertEqual(interval["confidence"], .9875)
        self.assertAlmostEqual(interval["point"] * 100, .475621429477809)
        self.assertEqual(sections["tomato_case"]["runs"][-1]["metrics"]["correct"], 133)
        self.assertFalse(register["live_inference"])
        self.assertFalse(register["native_execution"])
        self.assertEqual(register["bridge_new_fits"], 0)
        self.assertEqual(json.loads(json.dumps(register, allow_nan=False)), register)


if __name__ == "__main__":
    unittest.main()
