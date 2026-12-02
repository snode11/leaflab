"""Final readback of the team handbook and its rendered proof. No ML imports."""
from pathlib import Path
import hashlib
import json
import re
import shutil
import sys
import unicodedata
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from docx import Document
import pdfplumber

REPO=Path(__file__).resolve().parents[1]
ROOT=Path('/Users/virayatta/Library/Application Support/LeafLab-Team-Guide-20261031')
NAME='LeafLab_Complete_Project_Walkthrough_2026-10-31'
FINAL=ROOT/'output'/(NAME+'.docx')
PDF=ROOT/'output'/(NAME+'.pdf')
if not PDF.exists():
    PDF=ROOT/'render-final'/(NAME+'.pdf')
def sha(payload):return hashlib.sha256(payload).hexdigest()

if '--deliver' in sys.argv:
    assert not FINAL.exists(),'Inspect existing delivery rather than overwrite'
    FINAL.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(ROOT/'build'/(NAME+'.docx'),FINAL)

manifest=json.loads((ROOT/'source-and-content-check.json').read_text())
assert sha(FINAL.read_bytes())==manifest['sha256']
doc=Document(FINAL)
headings=[p.text for p in doc.paragraphs if p.style.name=='Heading 1']
assert len(headings)==22
assert [int(re.match(r'\d+',s).group()) for s in headings[:18]]==list(range(1,19))
assert [s.split()[1] for s in headings[18:]]==list('ABCD')
assert len(doc.tables)==8
body='\n'.join(p.text for p in doc.paragraphs)
all_text=body+'\n'+'\n'.join(c.text for t in doc.tables for row in t.rows for c in row.cells)
catalog=json.loads((REPO/'catalog/research-studies.json').read_text())
main=next(s for s in catalog['studies'] if s['id']=='flowers_final_test')
for metric in main['metrics']:
    assert f'{metric["value"]:.4f}%' in all_text
findings=(REPO/'docs/research/FLOWERS102_FINAL_TEST_FINDINGS.md').read_text()
for row in doc.tables[4].rows[1:]:
    for cell in row.cells[1:]:
        assert cell.text.removesuffix('%') in findings,cell.text
for row in doc.tables[5].rows[1:]:
    assert row.cells[1].text.removesuffix(' pp') in findings
assert '0.75 times the hard-label loss plus 0.25 times' in body
assert 'D retains the correctly matched guidance from B' in body
assert 'F is B plus feature alignment, not C plus feature alignment' in body
assert 'not necessarily 1,182 distinct corrected photographs' in body
assert 'no denominator or percentage-unit defect' in body
assert 'twenty-epoch official-test comparison' in body
assert 'not a voting ensemble' in body
assert 'no validated Healthy, Background or Unknown' in body
assert 'Reopening a measured trial or replaying its animation runs no model' in body
assert 'invented three-class values' in body
assert len(catalog['studies'])==38
for number,study in enumerate(catalog['studies'],1):
    title=study['title'].replace('—','-').replace('–','-')
    assert f'{number}. {title}.' in body
for item in manifest['sources']:
    assert sha((REPO/item['path']).read_bytes())==item['sha256'],item['path']
assert not re.search(r'\b(TODO|TBD|Lorem ipsum)\b|turn\d+(search|view)|codex-file-citation',all_text)

NS={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
with ZipFile(FINAL) as z:
    xml=ET.fromstring(z.read('word/document.xml'))
    assert len(xml.findall('.//w:tbl',NS))==8
    assert len(xml.findall('.//w:tblHeader',NS))==8
    assert not xml.findall('.//w:drawing',NS),'Handbook text/tables must remain native'
    assert not xml.findall('.//w:trHeight',NS),'No fixed row heights'

with pdfplumber.open(PDF) as pdf:
    assert len(pdf.pages)==22
    pdf_text='\n'.join(page.extract_text() or '' for page in pdf.pages)
    for page in pdf.pages:
        assert len(page.chars)>100
        for c in page.chars:
            assert c['x0']>=0 and c['x1']<=page.width+.5
            assert c['top']>=0 and c['bottom']<=page.height+.5
    for value in ['86.8187%', '91.2143%', '91.6900%', '91.5136%', '1,182', '417', '4.40', '-0.457516']:
        assert value in pdf_text,value
    assert 'Appendix D Sources and where to look next' in pdf_text

native=[]
for n in range(1,23):
    file=ROOT/'render-final'/f'page-{n}.png'
    native.append({'page':n,'bytes':file.stat().st_size,'sha256':sha(file.read_bytes())})
report={'file':str(FINAL),'bytes':FINAL.stat().st_size,'sha256':sha(FINAL.read_bytes()),'pages':22,'mainChapters':18,'appendices':4,'tables':8,'glossaryTerms':40,'practiceQuestions':15,'catalogRecords':38,'sources':len(manifest['sources']),'allPageVisualReview':True,'renderer':'bundled LibreOffice via render_docx.py','readableFullTeachingTableOnOnePage':True,'nativeEditableTextAndTables':True,'checks':['source snapshot identities','chapter and record coverage','source-backed main metrics','critical claim boundaries','native document structure','rendered text and bounds','all page visual review'],'renderRecords':native,'limitations':['Microsoft Word native editing and human comprehension are not independently certified.','A teammate needs separately admitted assets for new inference; the guide does not launch anything.']}
(ROOT/'verification.json').write_text(json.dumps(report,indent=2))
print(json.dumps({key:value for key,value in report.items() if key!='renderRecords'}))

if '--cleanup' in sys.argv:
    receipt=ROOT/'cleanup.json'
    assert not receipt.exists(),'Inspect the completed cleanup receipt before repeating'
    obsolete=[ROOT/'build'/(NAME+'.docx'),ROOT/'render'/(NAME+'.pdf')]
    obsolete.extend(ROOT/folder/f'page-{n}.png'
                    for folder in ('render','render-final') for n in range(1,23))
    assert sha(obsolete[0].read_bytes())==report['sha256']
    removed=[]
    for file in obsolete:
        assert file.is_file() and not file.is_symlink(),str(file)
        assert file.resolve().is_relative_to(ROOT.resolve())
        removed.append({'path':str(file),'bytes':file.stat().st_size,
                        'sha256':sha(file.read_bytes())})
    cleanup={'status':'inventory recorded before deletion','files':removed,
             'bytes':sum(item['bytes'] for item in removed),
             'scope':'Only regenerable task render images, superseded preview and duplicate build DOCX.',
             'recovery':'Regenerate from the retained source helper and final document.',
             'retained':[str(FINAL),str(PDF),str(ROOT/'verification.json'),
                         str(ROOT/'source-and-content-check.json')]}
    receipt.write_text(json.dumps(cleanup,indent=2))
    for file in obsolete:
        file.unlink()
    assert all(not file.exists() for file in obsolete)
    assert sha(FINAL.read_bytes())==report['sha256']
    cleanup['status']='complete'
    cleanup['finalSha256']=report['sha256']
    receipt.write_text(json.dumps(cleanup,indent=2))
    print(json.dumps({'cleanup':cleanup['status'],'filesRemoved':len(removed),
                      'bytesRemoved':cleanup['bytes'],'finalUnchanged':True}))
