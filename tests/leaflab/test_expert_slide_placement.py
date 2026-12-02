"""Synthetic PDF drawing placement; no deck or real source writes."""
import importlib.util
from pathlib import Path
import unittest


class PlacementTests(unittest.TestCase):
    def test_placement_uses_image_draw_transform_not_the_initial_identity_matrix(self):
        path=Path(__file__).resolve().parents[2]/'tools'/'prepare_exact_expert_slides_20261029.py'
        spec=importlib.util.spec_from_file_location('expert_slide_placement',path)
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertTrue(hasattr(module,'image_frame'),'Missing exact image-draw placement parser')
        content='1 0 0 1 0 0 cm BT /F1 12 Tf ET\nq\n959.4899 0 0 540 .255048 0 cm\n/FormXob.original Do\nQ'
        frame=module.image_frame(content)
        self.assertEqual(frame,dict(left=.255048*4/3,top=0,width=959.4899*4/3,height=720))
        alternate=module.image_frame('q\n960 0 0 539.7129 0 .143541 cm\n/FormXob.original Do\nQ')
        self.assertAlmostEqual(alternate['top'],(540-.143541-539.7129)*4/3)
        self.assertEqual(alternate['width'],1280)
