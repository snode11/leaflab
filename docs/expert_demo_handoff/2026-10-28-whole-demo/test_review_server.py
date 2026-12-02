import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location('review', Path(__file__).with_name('RUN_REVIEW.py'))
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


class ReviewTests(unittest.TestCase):
    def test_canonical_query(self):
        self.assertEqual(review.route_key('/api/x?b=2&a=1'), '/api/x?a=1&b=2')

    def test_safe_file(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertIsNone(review.safe_file(Path(root), '../secret'))
            self.assertIsNone(review.safe_file(Path(root), '/etc/passwd'))
            self.assertEqual(review.safe_file(Path(root), 'build/a.js'), Path(root).resolve()/'build/a.js')

    def test_pagination_and_seed_do_not_change_counts(self):
        raw = {'records': [{'id': str(i), 'seed': 17 if i < 30 else 29} for i in range(38)],
               'counts': {'corrections': 38, 'regressions': 4, 'net': 34},
               'selection': {'contrast': 'b-a', 'outcome': 'correction', 'seed': 'all', 'page': 0},
               'export_scope': 'all_matching_seed_photograph_records', 'page_size': 25}
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)/'replay'/'teaching'; path.mkdir(parents=True)
            (path/'b-a-correction.json').write_text(json.dumps(raw))
            out = review.teaching_response(Path(root), '/api/teaching-cases?contrast=b-a&outcome=correction&seed=17&page=1')
            self.assertEqual(out['records'], raw['records'][25:30])
            self.assertEqual(out['total_selected'], 30)
            self.assertEqual(out['pages'], 2)
            self.assertEqual(out['counts'], raw['counts'])
            self.assertNotIn('export_scope', out)
            full = review.teaching_response(Path(root), '/api/teaching-cases/export?contrast=b-a&outcome=correction&seed=29')
            self.assertEqual(full['records'], raw['records'][30:])
            self.assertEqual(full['selection']['page'], 0)
            with self.assertRaises(ValueError):
                review.teaching_response(Path(root), '/api/teaching-cases?contrast=../../x&outcome=correction')
            with self.assertRaises(ValueError):
                review.teaching_response(Path(root), '/api/teaching-cases?contrast=b-a&outcome=correction&seed=17&page=99')

if __name__ == '__main__':
    unittest.main()
