import hashlib
import io
import json
import unittest
import zipfile
from PIL import Image
from pathlib import Path, PurePosixPath


PACKET = Path('/Users/virayatta/Downloads/LeafLab_Real_PowerPoint_Template_Expert_Pack_2026-10-29.zip')
PREFIX = 'LeafLab_Real_Template_Expert_Pack/'


class TemplatePacketTests(unittest.TestCase):
    def test_complete_reviewable_packet(self):
        self.assertTrue(PACKET.is_file(), 'The real-template expert packet has not been built')
        with zipfile.ZipFile(PACKET) as z:
            names = z.namelist()
            self.assertEqual(len(names), len(set(names)))
            self.assertIsNone(z.testzip())
            for name in names:
                p = PurePosixPath(name)
                self.assertFalse(p.is_absolute())
                self.assertNotIn('..', p.parts)
                self.assertTrue(name.startswith(PREFIX))
            for i in range(1, 41):
                for path in [f'reference/page-{i:02d}.webp', f'current/slide-{i:02d}.png', f'content/slide-specs/{i:02d}.md']:
                    self.assertIn(PREFIX + path, names)
            prompt = z.read(PREFIX + '00_SEND_TO_EXPERT.md').decode()
            self.assertIn('`.potx`', prompt)
            self.assertIn('`.pptx`', prompt)
            self.assertIn('Do not put one screenshot on each', prompt)
            brief = z.read(PREFIX + '01_TEMPLATE_BRIEF.md').decode()
            self.assertIn('REJECTED', brief)
            self.assertIn('export timed out', brief)
            saved = json.loads(z.read(PREFIX + 'content/ACTUAL_SAVED_DECK.json'))
            self.assertEqual(len(saved), 40)
            self.assertEqual(sum(len(s['tables']) for s in saved), 11)
            self.assertEqual(sum(len(s['charts']) for s in saved), 1)
            asset_map = json.loads(z.read(PREFIX + 'content/PHOTO_ASSET_MAP.json')) if PREFIX + 'content/PHOTO_ASSET_MAP.json' in names else None
            self.assertIsNotNone(asset_map, 'Authentic reusable photograph bytes and slide/rights map are missing')
            self.assertEqual(len(asset_map['slide_bindings']), 40)
            self.assertEqual(sum(len(s['images']) for s in asset_map['slide_bindings']), 44)
            self.assertEqual(len(asset_map['assets']), 15)
            for row in asset_map['assets']:
                data = z.read(PREFIX + row['path'])
                self.assertEqual(hashlib.sha256(data).hexdigest(), row['sha256'])
                self.assertTrue(row['rights'])
                with Image.open(io.BytesIO(data)) as image:
                    image.load()
            manifest = json.loads(z.read(PREFIX + 'MANIFEST.json'))
            self.assertEqual(set(names), {PREFIX + row['path'] for row in manifest['payloads']} | {PREFIX + 'MANIFEST.json'})
            for row in manifest['payloads']:
                payload = z.read(PREFIX + row['path'])
                self.assertEqual(len(payload), row['bytes'])
                self.assertEqual(hashlib.sha256(payload).hexdigest(), row['sha256'])


if __name__ == '__main__':
    unittest.main()
