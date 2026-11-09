"""Read-only numerical, package and rendered-page checks for the images-6 guide."""
from pathlib import Path
import csv
import hashlib
import json
import zipfile

from PIL import Image
import pdfplumber
from pypdf import PdfReader

REPO = Path(__file__).resolve().parents[1]
PACK = Path('/Users/virayatta/Downloads/LeafLab_Member_3_Images6_2026-11-09')
SOURCE = 'e36323bbaf48d7d3cee5723ac01b4d2f225215c8e83fa6eafbd89147a58ef7d4'
PINS = {
    'A': ('flowers_fixed:ordinary:17', '4567916acdc75fb71ab650c79a5c12a4d83fd786c342664f59e88c40b548d41e'),
    'B': ('flowers_fixed:view_matched:17', 'b61d25a51d2f803040626f876c0a39963330d623939f2016fb82bc7a7fde5cfd'),
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def strict(path):
    def pairs(items):
        d = {}
        for k, v in items:
            assert k not in d, (path, 'duplicate JSON key', k)
            d[k] = v
        return d
    def constant(value):
        raise AssertionError((path, 'nonfinite JSON value', value))
    return json.loads(path.read_text(), object_pairs_hook=pairs, parse_constant=constant)


def main():
    data = strict(PACK/'MEASUREMENTS.json')
    browser = strict(PACK/'BROWSER_REHEARSAL.json')
    assert sha(PACK/'images-6.jpeg') == sha(Path('/Users/virayatta/Downloads/images-6.jpeg')) == SOURCE
    assert data['source']['image']['sha256'] == SOURCE
    assert data['source']['reference'] is None
    assert data['state']['used'] == 153 and data['state']['remaining'] == 7
    rows = {r['id']: r for r in data['rows']}
    assert len(rows) == len(data['rows']) == 13
    max_error = 0
    for r in rows.values():
        assert r['status'] == 'completed' and r['source_sha256'] == SOURCE
        assert r['request']['case_id'] == data['source']['id']
        assert r['execution'] == {'student_forward_calls': 2, 'teacher_forward_calls': 0, 'controller_calls': 0}
        for arm, (identity, checkpoint) in PINS.items():
            m = r['models'][arm]
            assert m['model']['id'] == identity and m['model']['checkpoint_sha256'] == checkpoint
            assert m['model']['class_map_sha256'] == 'ab5a01c306ee34c15a8b197b40a46f3964972275aba7ec9d7ec55569d19c36a9'
            assert m['model']['preprocessing_id'] == 'flowers102_original_ten224_v1'
            assert len(m['views']) == 10
            assert all(v['width'] == v['height'] == 224 for v in m['views'])
            assert m['fusionError'] < 1e-6
            max_error = max(max_error, m['fusionError'])
            assert abs(m['bird']['final'] - (m['bird']['overview'] + m['bird']['details'])/2) < 1e-6
        assert r['models']['A']['views'] == r['models']['B']['views']
    before = rows['46e60058f31d4757bf71a12132bd4d38']
    paint = rows['d805d25a497447bdb886b2856b396500']
    changed = [i for i, (a, b) in enumerate(zip(before['models']['A']['views'], paint['models']['A']['views'])) if a['rgb_sha256'] != b['rgb_sha256']]
    assert changed == [0, 7, 8, 9]
    assert paint['models']['A']['views'][8]['bounds'] == [169, 226, 510, 452]
    assert len(browser['uiRecords']) == 13
    for u in browser['uiRecords']:
        r = rows[u['id']]
        assert u['stage'].endswith(u['id']) and u['dimensions'] == r['dimensions']
        assert u['lensClass'] == '7' and u['overflow'] is False
        for arm in ['A', 'B']:
            assert f"{r['models'][arm]['top'][0]['score']*100:.2f}%" in u['cards']
            assert r['models'][arm]['top'][0]['label'].title() in u['cards']
    assert len(browser['newPairedInputIds']) == len(set(browser['newPairedInputIds'])) == 7
    assert all(i in rows for i in browser['newPairedInputIds'])
    assert browser['newStudentForwards'] == 14 and browser['newTeacherForwards'] == 0
    assert not browser['newTraining'] and not browser['after']['pending']
    assert browser['after']['used'] - browser['baseline']['used'] == 7
    for phase in browser['fullFlow']:
        assert phase['source'] == 'images-6.jpeg'
        assert phase['tracked'] == '7' and not phase['overflow']
    csv_rows = list(csv.DictReader((PACK/'ALL_RESULTS.csv').open()))
    assert len(csv_rows) == 13
    for row in csv_rows:
        r = rows[row['request_id']]
        expected_control = 'f3b91f7dd68444c291579cc0c2dc4a01' if r['request']['kind'] == 'tiles' else before['id']
        assert row['matched_control'] == expected_control
        control = rows[expected_control]
        assert [int(row['width']), int(row['height'])] == r['dimensions']
        for arm in ['A', 'B']:
            assert row[arm+'_top_class'] == r['models'][arm]['top'][0]['label']
            assert abs(float(row[arm+'_top_score_percent']) - 100*r['models'][arm]['top'][0]['score']) < 1e-6
            assert abs(float(row[arm+'_Bird_Of_Paradise_percent']) - 100*r['models'][arm]['bird']['final']) < 1e-6
            delta = 100*(r['models'][arm]['bird']['final']-control['models'][arm]['bird']['final'])
            assert abs(float(row[arm+'_Bird_delta_pp'])-delta) < 1e-6
    page_counts = {}
    rendered_pages_available = 0
    for name, count, prefix in [('Script', 6, 'script'), ('Guide', 15, 'guide')]:
        path = PACK/f'Member_3_{name}_Images6.pdf'
        reader = PdfReader(path)
        assert len(reader.pages) == count
        page_counts[name.lower()] = count
        with pdfplumber.open(path) as pdf:
            for n, page in enumerate(pdf.pages, 1):
                text = page.extract_text()
                assert text and '\ufffd' not in text and 'LEAFLAB' in text
                assert all(c['x0'] >= 30 and c['x1'] <= page.width-30 and c['top'] >= 10 and c['bottom'] <= page.height-10 for c in page.chars), (path.name, n, 'page bounds')
                render = REPO/'tmp/pdfs/member3-images6-20261109'/f'{prefix}-{n:02d}.png'
                if name == 'Script':
                    render = render.with_name(f'script-{n}.png')
                if render.exists():
                    with Image.open(render) as im:
                        im.load()
                        assert im.width > 800 and im.height > 1100
                    rendered_pages_available += 1
        for font in reader.pages[0]['/Resources']['/Font'].values():
            obj = font.get_object()
            if obj.get('/Subtype') == '/TrueType':
                assert '/FontFile2' in obj['/FontDescriptor']
    pngs = list((PACK/'Screenshots').glob('*.png'))
    assert len(pngs) == 13
    for path in pngs:
        with Image.open(path) as im:
            im.load()
            assert im.size == (1294, 853)
    strict_count = 0
    for path in PACK.rglob('*.json'):
        strict(path)
        strict_count += 1
    manifest = strict(PACK/'MANIFEST.json')
    archive = PACK.with_suffix('.zip')
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        assert len(z.namelist()) == len(set(z.namelist())) == len(manifest['files'])+1
        for member in z.namelist():
            assert member.startswith(PACK.name+'/') and '..' not in Path(member).parts
        for item in manifest['files']:
            path = PACK/item['path']
            assert path.stat().st_size == item['bytes'] and sha(path) == item['sha256']
            payload = z.read(PACK.name+'/'+item['path'])
            assert len(payload) == item['bytes'] and hashlib.sha256(payload).hexdigest() == item['sha256']
    deck = Path('/Users/virayatta/Downloads/LeafLab_Final_Team_Pack_2026-11-06/Presentation/LeafLab_Final_Defense_2026-11-05.pptx')
    assert sha(deck) == 'c8606cb857b326c2ae9d1c33cf72f306dee00ceeac225399cb85d17b46682cf6'
    assert sha(deck.with_suffix('.pdf')) == '5447effc96bdac201764f36077af9f16f9a0a0a50d560e4d072e1849b8ab6bac'
    print(json.dumps({'result':'PASS', 'completed_inputs':13, 'ui_records':13, 'new_paired_tests':7, 'new_student_forwards':14, 'teacher_forwards':0, 'max_102_class_fusion_error':max_error, 'paint_changed_views':changed, 'pages':page_counts, 'temporary_rendered_pages_available':rendered_pages_available, 'screenshots_decoded':13, 'strict_json_files':strict_count, 'verified_payloads':len(manifest['files']), 'zip_bytes':archive.stat().st_size, 'zip_sha256':sha(archive), 'ppt_and_pdf_unchanged':True}, indent=2))


if __name__ == '__main__':
    main()
