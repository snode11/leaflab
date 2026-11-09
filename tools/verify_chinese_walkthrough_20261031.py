"""Verify the Chinese translation and final render; publish private copies once."""
from pathlib import Path
from zipfile import ZipFile
from collections import Counter
import hashlib
import json
import re
import shutil
import sys
import xml.etree.ElementTree as ET

from docx import Document
from docx.oxml.ns import qn
import pdfplumber
from pypdf import PdfReader

from build_chinese_walkthrough_20261031 import ROOT, WORK, BUILD, NAME, SOURCE, SOURCE_SHA
from walkthrough_zh_text_20261031 import DIAGRAM_ALT, DIAGRAM_LINES, TABLES


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def file_record(path):
    return dict(path=str(path), bytes=path.stat().st_size, sha256=digest(path))


def normalized(text):
    return re.sub(r'\s+', '', text)


def check():
    mapping = json.loads((WORK/'translation-map-and-check.json').read_text())
    assert digest(SOURCE) == SOURCE_SHA
    assert digest(BUILD) == mapping['wordSha256']
    original = Document(SOURCE)
    doc = Document(BUILD)
    assert len(doc.paragraphs) == len(original.paragraphs) == 391
    assert len(doc.tables) == len(TABLES) == 8
    assert len(doc.inline_shapes) == 8
    for row in mapping['paragraphs']:
        assert doc.paragraphs[row['index']].text == row['translation']
    for ti, (table, expected) in enumerate(zip(doc.tables, TABLES)):
        assert [[cell.text for cell in row.cells] for row in table.rows] == expected
        assert table.rows[0]._tr.trPr.find(qn('w:tblHeader')) is not None, ti
    headings = [p.text for p in doc.paragraphs if p.style.name == 'Heading 1']
    assert len(headings) == 22
    assert [int(re.match(r'\d+', h).group()) for h in headings[:18]] == list(range(1, 19))
    assert sum('：' in doc.paragraphs[i].text for i in range(213, 253)) == 40
    assert len([i for i in range(255, 285, 2) if doc.paragraphs[i].text]) == 15
    assert [int(re.match(r'\d+', doc.paragraphs[i].text).group()) for i in range(288, 326)] == list(range(1, 39))
    assert [p.text for p in original.paragraphs if p.text.startswith(('docs/', 'catalog/', 'experiments/'))] == [
        p.text for p in doc.paragraphs if p.text.startswith(('docs/', 'catalog/', 'experiments/'))]
    assert len([p for p in doc.paragraphs if p.text.startswith(('docs/', 'catalog/', 'experiments/'))]) == 28
    for n, shape in enumerate(doc.inline_shapes):
        assert shape._inline.docPr.get('descr') == DIAGRAM_ALT[n]
    for figure in mapping['diagrams']:
        assert digest(Path(figure['svg'])) == figure['sha256']
        labels = ET.parse(figure['svg']).getroot().findall('{http://www.w3.org/2000/svg}text')
        assert [label.text for label in labels] == DIAGRAM_LINES[figure['id']]
        assert figure['geometryUnchanged']
    english_geometry = json.loads((ROOT/'illustrated/build-verification.json').read_text())
    model = next(d for d in english_geometry['diagrams'] if d['id'] == '03_compact_model')
    edges = {(e['source'], e['target']) for e in model['edges']}
    assert ('features', 'weights') in edges and ('logits', 'weights') not in edges
    assert {('logits', 'pool'), ('weights', 'pool'), ('overview', 'mix'), ('pool', 'mix')} <= edges
    recipe = next(d for d in english_geometry['diagrams'] if d['id'] == '04_teaching_recipes')
    assert {(e['source'], e['target']) for e in recipe['edges']} == {('A', 'B'), ('B', 'C'), ('B', 'D')}
    with ZipFile(BUILD) as z:
        assert z.testzip() is None
        xml = z.read('word/document.xml').decode()
        assert xml.count('<wp:inline') == 8 and '<wp:anchor' not in xml
        assert '<w:ins ' not in xml and '<w:del ' not in xml
        assert len([n for n in z.namelist() if n.startswith('word/media/')]) == 8
    assert not re.search(r'\b(TODO|TBD|Lorem ipsum)\b|turn\d+(search|view)|codex-file-citation',
                         '\n'.join(p.text for p in doc.paragraphs))

    pdf_path = WORK/'render-delivery'/(NAME+'.pdf')
    reader = PdfReader(pdf_path, strict=True)
    assert not reader.is_encrypted and len(reader.pages) == 26
    cjk_fonts = set()
    for page in reader.pages:
        for reference in page['/Resources']['/Font'].values():
            font = reference.get_object()
            if 'STHeiti' not in str(font.get('/BaseFont')):
                continue
            descendants = font.get('/DescendantFonts')
            child = descendants[0].get_object() if descendants else font
            descriptor = child['/FontDescriptor']
            assert any(k in descriptor for k in ('/FontFile', '/FontFile2', '/FontFile3'))
            assert '/ToUnicode' in font
            cjk_fonts.add(str(font['/BaseFont']))
    assert cjk_fonts

    page_proofs = []
    with pdfplumber.open(pdf_path) as pdf:
        assert len(pdf.pages) == 26
        assert sum(len(page.images) for page in pdf.pages) == 8
        texts = []
        tables = []
        for n, page in enumerate(pdf.pages, 1):
            text = page.extract_text() or ''
            assert 'LEAFLAB / 团队项目解读' in text
            assert re.search(rf'第\s*{n}\s*页', text)
            assert len(page.chars) > 250, n
            assert all(c['x0'] >= 0 and c['x1'] <= page.width + .5 and
                       c['top'] >= 0 and c['bottom'] <= page.height + .5 for c in page.chars)
            assert all('STHeiti' in c['fontname'] for c in page.chars if re.search(r'[\u3400-\u9fff]', c['text']))
            for image in page.images:
                assert 40 <= image['x0'] < image['x1'] <= page.width - 40
                assert 45 <= image['top'] < image['bottom'] <= page.height - 45
            for table in page.find_tables():
                tables.append([[normalized(cell or '') for cell in row] for row in table.extract()])
            cleaned = re.sub(r'第\s*\d+\s*页', '', text.replace('LEAFLAB / 团队项目解读', ''))
            texts.append(cleaned)
            page_proofs.append(dict(page=n, characters=len(page.chars), images=len(page.images),
                                    png=file_record(WORK/'render-delivery'/f'page-{n}.png')))
        assert tables == [[[normalized(cell) for cell in row] for row in table] for table in TABLES]
        whole_text = normalized('\n'.join(texts))
        rendered_lines = '\n'.join(texts)
        assert not re.search(r'\d[.,]\s*\n\s*\d', rendered_lines), 'A numeric value broke across lines'
        # Count every rendered numeric literal, including suffixes in model/run
        # names. PDF layout may insert or remove spaces at Latin/CJK boundaries;
        # an English-word boundary would incorrectly discard those numbers.
        number_pattern = r'[-+]?\d+(?:,\d{3})*(?:\.\d+)?%?'
        expected_numbers = Counter(re.findall(number_pattern,
            '\n'.join(r['translation'] for r in mapping['paragraphs']) + '\n' +
            '\n'.join(r['translation'] for r in mapping['tables'])))
        actual_numbers = Counter(re.findall(number_pattern, rendered_lines))
        assert not expected_numbers - actual_numbers, expected_numbers - actual_numbers
        for row in mapping['paragraphs']:
            assert normalized(row['translation']) in whole_text, row['index']
        for title_i, caption_i in [(38,40), (49,51), (72,74), (106,108), (125,127), (139,141), (161,163), (171,173)]:
            pages = [i for i, text in enumerate(texts) if normalized(doc.paragraphs[title_i].text) in normalized(text)]
            assert len(pages) == 1
            assert len(pdf.pages[pages[0]].images) == 1
            assert normalized(doc.paragraphs[caption_i].text) in normalized(texts[pages[0]])
        for value in ['86.8187%', '91.2143%', '91.6900%', '91.5136%', '88.9792%',
                      '1,182', '417', '4.40', '-0.457516', '-1.111111', '+0.196078']:
            assert value in whole_text, value

    a11y = json.loads((WORK/'a11y.json').read_text())
    assert not a11y['findings'] and all(value == 0 for value in a11y['counts'].values())
    changed = [n for n in range(1, 27) if digest(WORK/'render-final'/f'page-{n}.png') !=
               digest(WORK/'render-delivery'/f'page-{n}.png')]
    assert changed == [1, 13, 16, 17, 20], changed
    return dict(pages=26, chapters=18, appendices=4, tables=8, diagrams=8,
                glossaryTerms=40, practiceQuestions=15, catalogueEntries=38, sourcePaths=28,
                originalEnglishUnchanged=True, source=file_record(SOURCE),
                word=file_record(BUILD), pdf=file_record(pdf_path),
                fullParagraphAndNativeTableCoverage=True, numericValuesPreserved=True,
                searchableChinesePdf=True, chineseFontsEmbedded=True,
                diagramTopologyUnchanged=True, captionsKeptWithFigures=True,
                accessibilityReport=a11y, pageProofs=page_proofs,
                changedPagesSinceFirstCompleteVisualReview=changed,
                visualReview='All 26 pages inspected. Final pages 1, 13, 16, 17 and 20 inspected directly; remaining 21 pages match the inspected revision byte-for-byte.',
                renderingFontConfiguration=str(WORK/'fontconfig.conf'),
                limitations=['Native Microsoft Word editing and independent teammate comprehension have not been tested.',
                             'The diagram images have editable SVG sources, not native Word drawing objects.',
                             'This translation changes no demo, PPT, model, result, inference or training.'])


if __name__ == '__main__':
    report = check()
    dest_doc = ROOT/'output'/(NAME+'.docx')
    dest_pdf = ROOT/'output'/(NAME+'.pdf')
    if '--deliver' in sys.argv:
        assert not dest_doc.exists() and not dest_pdf.exists(), 'Inspect an existing delivery before repeating it'
        for source, dest in [(BUILD, dest_doc), (Path(report['pdf']['path']), dest_pdf)]:
            shutil.copyfile(source, dest)
            assert digest(source) == digest(dest)
        with ZipFile(dest_doc) as z:
            assert z.testzip() is None
        assert len(PdfReader(dest_pdf, strict=True).pages) == 26
    if dest_doc.exists() or dest_pdf.exists():
        assert dest_doc.is_file() and dest_pdf.is_file(), 'Inspect a partial delivery'
        assert digest(dest_doc) == report['word']['sha256']
        assert digest(dest_pdf) == report['pdf']['sha256']
        report['word'] = file_record(dest_doc)
        report['pdf'] = file_record(dest_pdf)
    (WORK/'verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(json.dumps({k: v for k, v in report.items() if k not in ('pageProofs', 'accessibilityReport')}, ensure_ascii=False))

    if '--cleanup' in sys.argv:
        assert dest_doc.is_file() and dest_pdf.is_file()
        assert report['word']['sha256'] == digest(dest_doc) and report['pdf']['sha256'] == digest(dest_pdf)
        receipt = WORK/'cleanup.json'
        assert not receipt.exists(), 'Inspect an existing cleanup before repeating it'
        files = [BUILD]
        for folder in ['render', 'render-font-check', 'render-final', 'render-checked', 'render-delivery']:
            files.extend((WORK/folder).glob('page-*.png'))
            files.append(WORK/folder/(NAME+'.pdf'))
        files.extend(WORK/'assets'/(d+'.png') for d in DIAGRAM_LINES)
        files.extend(path for path in (WORK/'font-cache').rglob('*') if path.is_file() or path.is_symlink())
        for path in files:
            if path.is_symlink():
                # fontconfig creates version aliases to its own cache files.
                # Unlink only aliases whose directory and target are task-local.
                assert path.parent.resolve() == (WORK/'font-cache').resolve()
                assert path.resolve(strict=True).parent == (WORK/'font-cache').resolve()
            else:
                assert path.is_file()
            assert path.resolve().is_relative_to(WORK.resolve())
        removal_records = [dict(path=str(path), type='symlink', target=str(path.readlink()),
                                bytes=path.lstat().st_size) if path.is_symlink()
                           else file_record(path) for path in files]
        cleanup = dict(status='inventory recorded', removed=removal_records,
                       files=len(files), bytes=sum(r['bytes'] for r in removal_records),
                       recovery='Regenerate these previews from the retained translation map, SVGs and authoring helper; use the retained fontconfig for rendering.',
                       scope='Chinese-guide temporary renders, embedded PNG copies, task-local font caches and duplicate build file only.')
        receipt.write_text(json.dumps(cleanup, ensure_ascii=False, indent=2))
        for path in files:
            path.unlink()
        assert all(not path.exists() and not path.is_symlink() for path in files)
        assert digest(dest_doc) == report['word']['sha256'] and digest(dest_pdf) == report['pdf']['sha256']
        cleanup['status'] = 'complete'
        receipt.write_text(json.dumps(cleanup, ensure_ascii=False, indent=2))
        print(json.dumps(dict(temporaryFilesRemoved=len(files), bytesRemoved=cleanup['bytes'], finalFilesUnchanged=True)))
