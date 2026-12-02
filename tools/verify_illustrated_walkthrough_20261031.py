"""Read back the illustrated guide, deliver once, and remove regenerable QA copies."""
from pathlib import Path
import hashlib
import json
import re
import shutil
import sys
from zipfile import ZipFile

from docx import Document
import pdfplumber
from pypdf import PdfReader

ROOT=Path('/Users/virayatta/Library/Application Support/LeafLab-Team-Guide-20261031')
WORK=ROOT/'illustrated'
NAME='LeafLab_Complete_Project_Walkthrough_Illustrated_2026-10-31'
REPO=Path(__file__).resolve().parents[1]

def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()

def record(file):
    return dict(path=str(file),bytes=file.stat().st_size,sha256=digest(file))

def flatten_tables(doc):
    return [[[c.text for c in row.cells] for row in t.rows] for t in doc.tables]

build=json.loads((WORK/'build-verification.json').read_text())
source=Path(build['original'])
candidate=Path(build['candidate'])
render_pdf=WORK/'render-final'/(NAME+'.pdf')
assert digest(source)==build['originalSha256']
assert digest(candidate)==build['candidateSha256']
original=Document(source)
illustrated=Document(candidate)
assert len(illustrated.inline_shapes)==8
assert len(illustrated.tables)==8 and flatten_tables(illustrated)==flatten_tables(original)
original_paragraphs=[p.text for p in original.paragraphs]
cursor=0
for paragraph in illustrated.paragraphs:
    if cursor<len(original_paragraphs) and paragraph.text==original_paragraphs[cursor]:
        cursor+=1
assert cursor==366==len(original_paragraphs)
headings=[p.text for p in illustrated.paragraphs if p.style.name=='Heading 1']
assert len(headings)==22
assert [int(re.match(r'\d+',s).group()) for s in headings[:18]]==list(range(1,19))
for n,spec in enumerate(build['figureSpecifications'],1):
    assert sum(p.text==f'Diagram {n} {spec["title"]}' for p in illustrated.paragraphs)==1
    assert any(p.text==spec['caption'] for p in illustrated.paragraphs)
    assert illustrated.inline_shapes[n-1]._inline.docPr.get('descr')==spec['alt']
body='\n'.join(p.text for p in illustrated.paragraphs)
assert not re.search(r'\b(TODO|TBD|Lorem ipsum)\b|turn\d+(search|view)|codex-file-citation',body)
for phrase in ['D retains the correctly matched guidance from B',
               'F is B plus feature alignment, not C plus feature alignment',
               'not necessarily 1,182 distinct corrected photographs',
               'no denominator or percentage-unit defect',
               'no validated Healthy, Background or Unknown',
               'Reopening a measured trial or replaying its animation runs no model']:
    assert phrase in body,phrase

diagrams={r['id']:r for r in build['diagrams']}
model=diagrams['03_compact_model']
edges={(e['source'],e['target']) for e in model['edges']}
assert ('features','weights') in edges and ('logits','weights') not in edges
assert ('logits','pool') in edges and ('weights','pool') in edges
assert ('overview','mix') in edges and ('pool','mix') in edges
assert {(e['source'],e['target']) for e in diagrams['04_teaching_recipes']['edges']}=={
    ('A','B'),('B','C'),('B','D')}
assert len([n for n in model['nodes'] if n=='encoder'])==1
for r in diagrams.values():
    assert digest(Path(r['svg']))==r['svgSha256']
    assert Path(r['svg']).with_suffix('.png').is_file()

with ZipFile(candidate) as z:
    assert z.testzip() is None
    assert len([n for n in z.namelist() if n.startswith('word/media/')])==8
    document_xml=z.read('word/document.xml').decode()
    assert document_xml.count('<wp:inline')==8
    assert '<wp:anchor' not in document_xml
    assert '<w:trHeight' not in document_xml

snapshot=json.loads((ROOT/'source-and-content-check.json').read_text())
for r in snapshot['sources']:
    assert digest(REPO/r['path'])==r['sha256'],r['path']

page_records=[]
with pdfplumber.open(render_pdf) as pdf:
    assert len(pdf.pages)==26
    assert sum(len(p.images) for p in pdf.pages)==8
    texts=[p.extract_text() or '' for p in pdf.pages]
    text='\n'.join(texts)
    for value in ['86.8187%', '91.2143%', '91.6900%', '91.5136%',
                  '1,182', '417', '4.40', '-0.457516', 'S28']:
        assert value in text,value
    for n,p in enumerate(pdf.pages,1):
        assert len(p.chars)>300
        assert all(c['x0']>=0 and c['x1']<=p.width+.5 and
                   c['top']>=0 and c['bottom']<=p.height+.5 for c in p.chars)
        for image in p.images:
            assert 40<=image['x0']<image['x1']<=p.width-40
            assert 45<=image['top']<image['bottom']<=p.height-45
        page_records.append(dict(page=n,characters=len(p.chars),images=len(p.images),
                                 png=record(WORK/'render-final'/f'page-{n}.png')))
    for n,spec in enumerate(build['figureSpecifications'],1):
        pages=[i+1 for i,t in enumerate(texts) if f'Diagram {n} ' in t]
        assert len(pages)==1 and len(pdf.pages[pages[0]-1].images)==1
        caption=re.sub(r'\s+','',spec['caption'])
        assert caption in re.sub(r'\s+','',texts[pages[0]-1])
    data_page=next(t for t in texts if 'Population Photographs Job' in t)
    assert all(s in data_page for s in ['Training 1,020','Validation 1,020','Official test 6,149'])

reader=PdfReader(render_pdf,strict=True)
assert not reader.is_encrypted and len(reader.pages)==26
changed=[n for n in range(1,27) if digest(WORK/'render-final'/f'page-{n}.png')!=
         digest(WORK/'render-reviewed'/f'page-{n}.png')]
assert changed==[3,13]

dest_doc=ROOT/'output'/(NAME+'.docx')
dest_pdf=ROOT/'output'/(NAME+'.pdf')
if '--deliver' in sys.argv:
    assert not dest_doc.exists() and not dest_pdf.exists(),'Inspect an existing delivery before repeating'
    shutil.copyfile(candidate,dest_doc)
    shutil.copyfile(render_pdf,dest_pdf)
    assert digest(dest_doc)==digest(candidate) and digest(dest_pdf)==digest(render_pdf)
    with ZipFile(dest_doc) as z:
        assert z.testzip() is None
    assert len(PdfReader(dest_pdf,strict=True).pages)==26

report=dict(pages=26,diagrams=8,originalParagraphsPreserved=366,originalTablesPreserved=8,
            originalFilesUnchanged=True,originalWord=record(source),
            originalPdf=record(source.with_suffix('.pdf')),
            word=record(dest_doc if dest_doc.exists() else candidate),
            pdf=record(dest_pdf if dest_pdf.exists() else render_pdf),
            visualReview='All 26 pages inspected; final pages 3 and 13 inspected again after minor graphic polish; other 24 pages byte-identical to the fully inspected revision.',
            changedPagesSinceFullyReviewedRevision=changed,
            diagramsWithCaptionsAndAltText=True,topologyChecks=build['topologyChecks'],
            sourceSnapshotsVerified=len(snapshot['sources']),nativeEditableTextAndTables=True,
            diagramFormat='Embedded high-resolution schematics; SVG sources retained for editing.',
            allPageBoundsAndFigureCaptionChecks=True,pagesProof=page_records,
            limitations=['Native Microsoft Word editing and independent human comprehension have not been tested.',
                         'This documentation edit changes no demo, presentation, model or research result.'])
(WORK/'verification.json').write_text(json.dumps(report,indent=2))
print(json.dumps({k:v for k,v in report.items() if k not in ('pagesProof','topologyChecks')}))

if '--cleanup' in sys.argv:
    assert dest_doc.exists() and dest_pdf.exists()
    receipt=WORK/'cleanup.json'
    assert not receipt.exists(),'Inspect the existing cleanup rather than repeat it'
    files=[candidate]
    for folder,count in [('render',27),('render-reviewed',26),('render-final',26)]:
        files.extend(WORK/folder/f'page-{n}.png' for n in range(1,count+1))
        files.append(WORK/folder/(NAME+'.pdf'))
    files.extend(WORK/'assets'/(r['id']+'.png') for r in build['diagrams'])
    assert len(files)==91
    for file in files:
        assert file.is_file() and not file.is_symlink()
        assert file.resolve().is_relative_to(WORK.resolve())
    removal=[record(f) for f in files]
    cleanup=dict(status='inventory recorded',removed=removal,
                 files=len(files),bytes=sum(r['bytes'] for r in removal),
                 scope='Only this illustrated-guide task: temporary page PNGs, embedded-asset PNG copies, three render PDFs and duplicate build Word file.',
                 recovery='Regenerate from the original guide, retained SVGs and authoring helper.',
                 retained=[str(dest_doc),str(dest_pdf),str(WORK/'verification.json'),str(WORK/'build-verification.json')])
    receipt.write_text(json.dumps(cleanup,indent=2))
    for file in files:
        file.unlink()
    assert all(not f.exists() for f in files)
    assert digest(dest_doc)==report['word']['sha256'] and digest(dest_pdf)==report['pdf']['sha256']
    cleanup['status']='complete'
    receipt.write_text(json.dumps(cleanup,indent=2))
    print(json.dumps({'temporaryFilesRemoved':len(files),'bytesRemoved':cleanup['bytes'],
                      'finalFilesUnchanged':True}))
