"""Small regression for the reviewed vector diagrams in the team reading guide."""
import importlib.util
import io
import inspect
from pathlib import Path
import unittest

from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('aligned', REPO/'tools/export_aligned_team_pdfs_20261102.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class DiagramTest(unittest.TestCase):
    def test_pdf_edition_can_change_without_changing_historical_defaults(self):
        parameters=inspect.signature(module.build).parameters
        self.assertIn('edition', parameters)
        self.assertEqual(parameters['edition'].default, 'ALIGNED TEAM EDITION')
        self.assertIn('footer', parameters)
        self.assertIn('subject', parameters)
        self.assertIn('proof_dir', parameters)
        self.assertIn('render_dir', parameters)

    def test_reviewed_svg_default_origin_rect_renders_all_labels(self):
        stream=io.BytesIO(); canvas=Canvas(stream)
        diagram=module.ReviewedSVG(module.OLD_DIAGRAMS/'05_fair_comparison.svg',500)
        try:
            diagram.drawOn(canvas,30,400); canvas.save()
        except KeyError as exc:
            self.fail(f'SVG background rectangles have a valid implicit origin: {exc}')
        text=PdfReader(io.BytesIO(stream.getvalue())).pages[0].extract_text()
        for label in diagram.labels:
            self.assertIn(label,text)

    def test_normalization_keeps_numbers_and_semantics(self):
        self.assertEqual(module.norm('**B minus A:** +4.40 pp'), 'BminusA:+4.40pp')
        self.assertNotEqual(module.norm('91.21%'),module.norm('91.21 pp'))

    def test_rehearsal_advice_precedes_script_without_losing_text(self):
        text='# Script\n\n## Your pacing\n\nTiming.\n\n## Your slides\n\n### 01\n\nSay.\n\n## Rehearse together\n\nAdvice.\n'
        ordered=module.script_reading_order(text)
        self.assertLess(ordered.index('## Rehearse together'),ordered.index('## Your slides'))
        self.assertEqual(sorted(text.split()),sorted(ordered.split()))


if __name__=='__main__': unittest.main()
