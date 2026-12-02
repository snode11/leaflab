"""Read-only accepted small-metadata integration; no image/checkpoint reads."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from leaflab.evidence.decision import build_decision_evidence, render_decision_report

ROOT=Path('/Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification')


class DecisionTests(unittest.TestCase):
    def test_actual_numbers_keep_populations_selected_and_means_separate(self):
        snapshot=build_decision_evidence(ROOT)
        self.assertEqual(snapshot['status'],'available')
        self.assertEqual([(x['id'],x['n_images']) for x in snapshot['datasets']],
                         [('plantcity',842),('plantseg',39),('imtiaz',59)])
        rows={r['id']:r for r in snapshot['datasets'][0]['rows']}
        self.assertEqual(rows['compact_selected']['accuracy'],482/842)
        self.assertEqual(rows['dino_selected']['accuracy'],499/842)
        self.assertAlmostEqual(rows['cross_source_mean']['accuracy'],.5890736342042756)
        self.assertNotEqual(rows['compact_selected']['accuracy'],rows['cross_source_mean']['accuracy'])
        self.assertEqual(rows['qwen_pretrained']['accuracy'],320/842)
        self.assertEqual(rows['qwen_lora']['accuracy'],526/842)
        self.assertEqual(rows['qwen8b_pretrained']['accuracy'],325/842)
        self.assertEqual(rows['qwen8b_lora']['accuracy'],485/842)
        self.assertEqual(rows['compact_selected']['execution'],'local_cpu')
        self.assertEqual(rows['cross_source_mean']['execution'],'recorded_only')
        self.assertEqual(rows['qwen_lora']['execution'],'recorded_only')
        self.assertIsNone(rows['qwen_lora']['cpu_p95_ms'])
        self.assertIsNone(rows['qwen_lora']['checkpoint_bytes'])
        self.assertIsNone(rows['compact_selected']['accuracy_sd'])
        self.assertIsNone(rows['cross_source_mean']['seed'])
        self.assertEqual(len(rows['cross_source_mean']['seeds']),3)
        self.assertAlmostEqual(rows['compact_selected']['cpu_p95_ms'],107.34937500092201)
        self.assertTrue(all(r['evidence_refs'] for r in rows.values()))

    def test_missing_root_is_explicit_unavailable_not_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            s=build_decision_evidence(Path(tmp).resolve())
        self.assertEqual(s['status'],'unavailable')
        self.assertTrue(s['limitations'])
        self.assertEqual(s['datasets'],[])
        self.assertNotIn('0.0',json.dumps(s))

    def test_selected_export_escaped_selfcontained_and_private_refused(self):
        s=build_decision_evidence(ROOT)
        s['datasets'][0]['rows'][0]['name']='<script>alert(1)</script>'
        raw=render_decision_report(s,dataset_id='plantcity')
        self.assertIn(b'&lt;script&gt;',raw)
        self.assertNotIn(b'<script>',raw)
        self.assertNotIn(b'<img',raw)
        exported=json.loads(render_decision_report(s,dataset_id='plantseg',format='json'))
        self.assertEqual(len(exported['datasets']),1)
        self.assertEqual(exported['datasets'][0]['id'],'plantseg')
        self.assertNotIn(str(ROOT),raw.decode())
        with self.assertRaises(ValueError): render_decision_report(s,dataset_id='pooled')
        with self.assertRaises(ValueError): render_decision_report(s,dataset_id='plantseg',format='csv')
        s['datasets'][0]['rows'][0]['evidence_refs'][0]['path']='/Users/private/secret.json'
        with self.assertRaises(ValueError): render_decision_report(s,dataset_id='plantcity')

    def test_changed_bound_source_fails_closed_and_no_heavy_import(self):
        from leaflab.evidence import decision
        original=decision._read_document
        def changed(root,path,sha):
            value=original(root,path,sha)
            if path.endswith('comparison_audit.json'):
                value=copy.deepcopy(value)
                value['metrics']['B-20260926']['plantcity']['accuracy']=.99
            return value
        with patch.object(decision,'_read_document',side_effect=changed),patch('socket.socket',side_effect=AssertionError('network')):
            s=build_decision_evidence(ROOT)
        rows={r['id']:r for r in s['datasets'][0]['rows']}
        self.assertEqual(rows['dino_selected']['status'],'unavailable')
        self.assertIsNone(rows['dino_selected']['accuracy'])
        self.assertEqual(rows['compact_selected']['accuracy'],482/842)

    def test_repeated_output_is_deterministic(self):
        a=build_decision_evidence(ROOT);b=build_decision_evidence(ROOT)
        self.assertEqual(a,b)
        self.assertEqual(render_decision_report(a,dataset_id='imtiaz'),render_decision_report(b,dataset_id='imtiaz'))

    def test_malformed_or_symlinked_metadata_is_unavailable(self):
        from leaflab.evidence.decision import CORE
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            path=root/CORE;path.parent.mkdir(parents=True)
            path.write_text('{malformed')
            self.assertEqual(build_decision_evidence(root)['status'],'unavailable')
            path.unlink();path.symlink_to(ROOT/CORE)
            self.assertEqual(build_decision_evidence(root)['status'],'unavailable')
