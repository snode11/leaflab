"""Add source-backed explanatory schematics without changing the original guide."""
from __future__ import annotations

import hashlib
import html
import json
from pathlib import Path
import subprocess

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from reportlab.pdfbase.pdfmetrics import stringWidth


ROOT = Path('/Users/virayatta/Library/Application Support/LeafLab-Team-Guide-20261031')
WORK = ROOT / 'illustrated'
ASSETS = WORK / 'assets'
ORIGINAL = ROOT / 'output/LeafLab_Complete_Project_Walkthrough_2026-10-31.docx'
NAME = 'LeafLab_Complete_Project_Walkthrough_Illustrated_2026-10-31'
BUILD = WORK / 'build' / (NAME + '.docx')
NODE = '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node'
SHARP = '/Users/virayatta/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/sharp'
ORIGINAL_SHA = '6b0a5baec40b423e6283f3ff3bdb1d529dfb691b86c88b5f215c1bcfe14e773c'
INK, MUTED, GREEN, LILAC, RUST = '#183F33', '#4E5C56', '#EAF1EB', '#F0EAF5', '#A84D34'


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Diagram:
    """All edge ends are calculated from real node borders, never guessed."""
    def __init__(self, identity, height):
        self.id, self.height = identity, height
        self.parts, self.nodes, self.edges, self.labels = [], {}, [], []

    def text(self, x, y, value, size=23, bold=False, color=INK, align='start'):
        assert size >= 22, 'Keep diagram labels readable at page width'
        self.labels.append(value)
        self.parts.append(
            f'<text x="{x}" y="{y}" font-family="Arial,Helvetica,sans-serif" '
            f'font-size="{size}" font-weight="{700 if bold else 400}" '
            f'fill="{color}" text-anchor="{align}">{html.escape(value)}</text>')

    @staticmethod
    def wrap(value, width, size, bold=False):
        font = 'Helvetica-Bold' if bold else 'Helvetica'
        lines = []
        for explicit in value.split('\n'):
            line = ''
            for word in explicit.split():
                candidate = (line + ' ' + word).strip()
                if line and stringWidth(candidate, font, size) > width:
                    lines.append(line)
                    line = word
                else:
                    line = candidate
            lines.append(line)
        assert all(stringWidth(line, font, size) <= width for line in lines), value
        return lines

    def node(self, identity, x, y, w, h, title, body='', fill=GREEN, border=INK):
        assert identity not in self.nodes
        assert x >= 0 and y >= 0 and x+w <= 1000 and y+h <= self.height
        titles = self.wrap(title, w-36, 26, True)
        bodies = self.wrap(body, w-36, 23) if body else []
        needed = 32 + 31*len(titles) + (10 if bodies else 0) + 28*len(bodies)
        assert needed <= h, (identity, needed, h)
        self.nodes[identity] = dict(x=x, y=y, w=w, h=h, title=title, body=body)
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
                          f'rx="10" fill="{fill}" stroke="{border}" stroke-width="2"/>')
        baseline = y+26+(h-needed)/2
        for line in titles:
            self.text(x+18, baseline, line, 26, True)
            baseline += 31
        if bodies:
            baseline += 10
        for line in bodies:
            self.text(x+18, baseline, line, 23)
            baseline += 28

    def port(self, identity, side):
        n = self.nodes[identity]
        return {'left': (n['x'], n['y']+n['h']/2),
                'right': (n['x']+n['w'], n['y']+n['h']/2),
                'top': (n['x']+n['w']/2, n['y']),
                'bottom': (n['x']+n['w']/2, n['y']+n['h'])}[side]

    def edge(self, source, target, start='right', end='left', via=(), dashed=False):
        points = [self.port(source, start), *via, self.port(target, end)]
        self.edges.append(dict(source=source, target=target, start=start, end=end,
                               points=points, dashed=dashed))
        path = 'M ' + ' L '.join(f'{x},{y}' for x, y in points)
        dash = ' stroke-dasharray="8 6"' if dashed else ''
        self.parts.append(f'<path d="{path}" fill="none" stroke="{INK}" '
                          f'stroke-width="2.8" stroke-linejoin="round" '
                          f'marker-end="url(#arrow)"{dash}/>')

    def validate(self):
        for edge in self.edges:
            assert edge['points'][0] == self.port(edge['source'], edge['start'])
            assert edge['points'][-1] == self.port(edge['target'], edge['end'])
            for point in edge['points']:
                assert 0 <= point[0] <= 1000 and 0 <= point[1] <= self.height
            for first, last in zip(edge['points'], edge['points'][1:]):
                for step in range(1, 100):
                    x = first[0] + (last[0]-first[0])*step/100
                    y = first[1] + (last[1]-first[1])*step/100
                    for identity, n in self.nodes.items():
                        if identity not in (edge['source'], edge['target']):
                            assert not (n['x']+.5 < x < n['x']+n['w']-.5 and
                                        n['y']+.5 < y < n['y']+n['h']-.5), (self.id, edge, identity)

    def save(self):
        self.validate()
        svg = ASSETS / (self.id + '.svg')
        svg.write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="{self.height}" '
            f'viewBox="0 0 1000 {self.height}"><rect width="1000" height="{self.height}" fill="white"/>'
            '<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" '
            'markerWidth="8" markerHeight="8" orient="auto-start-reverse">'
            f'<path d="M 0 0 L 10 5 L 0 10 Z" fill="{INK}"/></marker></defs>'
            + ''.join(self.parts) + '</svg>')
        return dict(id=self.id, height=self.height, nodes=self.nodes, edges=self.edges,
                    labels=self.labels, svg=str(svg), svgSha256=sha(svg.read_bytes()))


def make_diagrams():
    diagrams = []
    d = Diagram('01_training_and_prediction', 425)
    d.text(10, 27, 'TRAINING changes the learned weights', 26, True)
    for args in [
        ('targets', 10, 55, 280, 135, 'Teaching targets', 'True labels + saved\nteacher preferences'),
        ('compare', 360, 55, 280, 135, 'Compare answers', 'Student scores\nversus the targets'),
        ('update', 710, 55, 280, 135, 'Update weights', 'Optimizer changes\nthe compact student')]:
        d.node(*args)
    d.edge('targets', 'compare'); d.edge('compare', 'update')
    d.text(10, 240, 'PREDICTION keeps those weights fixed', 26, True)
    d.node('photo', 10, 270, 280, 135, 'New photograph', 'Or an explicitly\nsubmitted crop', fill='white')
    d.node('student', 360, 270, 280, 135, 'Trained Compact', 'The student runs alone', fill=LILAC)
    d.node('answer', 710, 270, 280, 135, 'Class scores', '102 choices in Flowers', fill='white')
    d.edge('photo', 'student'); d.edge('student', 'answer')
    diagrams.append(d)

    d = Diagram('02_early_decisions', 530)
    d.text(10, 28, 'WHAT WE OBSERVED', 26, True)
    d.text(550, 28, 'WHAT WE DECIDED', 26, True)
    rows = [
        ('exposed', 'flowers', 60, 'Tomato development', 'Repeatedly inspected photos',
         'Use a separate Flowers test', 'Keep Tomato as the application'),
        ('variants', 'keep', 220, 'Coverage and fusion variants', 'Did not pass their advance rules',
         'Keep the basic student', 'Try better teaching instead'),
        ('referrals', 'default', 380, 'Qwen referral study', '2 corrections and 5 new harms',
         'No automatic Qwen override', 'Keep the specialist default')]
    for a, b, y, title, body, decision, rationale in rows:
        d.node(a, 10, y, 440, 135, title, body, fill='white')
        d.node(b, 550, y, 440, 135, decision, rationale)
        d.edge(a, b)
    diagrams.append(d)

    d = Diagram('03_compact_model', 800)
    d.node('photo', 10, 15, 150, 140, 'Photo', 'One original', fill='white')
    d.node('views', 210, 15, 250, 140, 'Ten inputs', '1 overview + 9 crops\n224 x 224 each')
    d.node('encoder', 510, 15, 480, 140, 'One shared image encoder', 'The same weights read all ten views')
    d.edge('photo', 'views'); d.edge('views', 'encoder')
    d.node('overview', 10, 335, 370, 130, 'Overview branch', 'Class head, then softmax\n102 class probabilities', fill=LILAC)
    d.node('features', 510, 205, 480, 85, 'Nine detail feature vectors')
    d.node('logits', 510, 335, 225, 130, 'Class scores', 'Raw scores\nfor nine views', fill='white')
    d.node('weights', 765, 335, 225, 130, 'Attention', 'From features;\nweights per class', fill='white')
    d.node('pool', 510, 520, 480, 110, 'Weighted raw-score sum', 'Then apply softmax')
    d.node('mix', 215, 675, 570, 105, 'Final 102-class answer', '50% overview + 50% pooled details', fill=LILAC)
    # Same shared encoder; attention reads FEATURES, never the class logits.
    d.edge('encoder', 'features', 'bottom', 'top')
    d.edge('encoder', 'overview', 'bottom', 'top', via=((750,180),(195,180)))
    d.edge('features', 'logits', 'bottom', 'top', via=((750,312),(622.5,312)))
    d.edge('features', 'weights', 'bottom', 'top', via=((750,312),(877.5,312)))
    d.edge('logits', 'pool', 'bottom', 'top', via=((622.5,492),(750,492)))
    d.edge('weights', 'pool', 'bottom', 'top', via=((877.5,492),(750,492)))
    d.edge('overview', 'mix', 'bottom', 'left', via=((195,727.5),))
    d.edge('pool', 'mix', 'bottom', 'right', via=((750,650),(850,650),(850,727.5)))
    diagrams.append(d)

    d = Diagram('04_teaching_recipes', 470)
    d.node('A', 10, 25, 400, 130, 'A Ordinary', 'True labels + global\nteacher guidance')
    d.node('B', 10, 290, 400, 150, 'B View matched', 'All of A + matching teacher\nguidance for each view', fill=LILAC)
    d.node('C', 590, 25, 400, 170, 'C Relative', 'All of B + correct\noverview-to-detail pairing\nin an extra relative lesson', fill=LILAC)
    d.node('D', 590, 270, 400, 170, 'D Disrupted control', 'All of B stays correct.\nOnly the extra relative\npairing is disrupted.', fill='white', border=RUST)
    d.edge('A', 'B', 'bottom', 'top')
    d.text(225, 230, 'Add view guidance', 23)
    d.edge('B', 'C', via=((500,365),(500,110)))
    d.edge('B', 'D', via=((500,365),(500,355)))
    diagrams.append(d)

    d = Diagram('05_fair_comparison', 230)
    data = [
        ('train', 10, 'Training', '1,020 photos\nLearn weights'),
        ('val', 270, 'Validation', '1,020 photos\nSelect the epoch'),
        ('freeze', 530, 'Freeze', '12 selected\nmodels fixed'),
        ('test', 790, 'Official test', '6,149 photos\nScore every model')]
    for identity, x, title, body in data:
        d.node(identity, x, 15, 200, 165, title, body, fill=LILAC if identity=='freeze' else GREEN)
    for a, b in zip(data, data[1:]): d.edge(a[0], b[0])
    d.text(500, 218, '4 recipes x 3 seeds (17, 29, 43) = 12 separate fitted models', 23, align='middle')
    diagrams.append(d)

    d = Diagram('06_main_result_decisions', 530)
    d.text(10, 28, 'QUESTION', 26, True)
    d.text(550, 28, 'SUPPORTED DECISION', 26, True)
    rows = [
        ('ba', 'view', 60, 'B versus A', 'Does added view guidance help?',
         'Yes, for this complete recipe', 'Retain the view-guidance finding'),
        ('cb', 'relative', 220, 'C versus B', 'Does the relative lesson add more?',
         'A smaller extra gain', 'Keep the incremental claim modest'),
        ('cd', 'mechanism', 380, 'C versus D', 'Does correct relative pairing explain it?',
         'Still unresolved', 'Do not claim a confirmed mechanism')]
    for a, b, y, title, body, decision, rationale in rows:
        d.node(a, 10, y, 440, 135, title, body, fill='white')
        d.node(b, 550, y, 440, 135, decision, rationale, fill=LILAC if a=='cd' else GREEN)
        d.edge(a, b)
    diagrams.append(d)

    d = Diagram('07_followup_decisions', 530)
    d.text(10, 28, 'SEPARATE FOLLOW UP', 26, True)
    d.text(550, 28, 'OUR DECISION', 26, True)
    rows = [
        ('adaptive', 'a_decision', 60, 'Adaptive controller', 'Overall benefit requirements not met',
         'Do not promote it', 'Near-zero qualification is not accuracy'),
        ('bridge', 'b_decision', 220, 'Bridge teaching comparison', 'VM and REL exceed Nested on validation',
         'Retain as a supplement', 'REL versus VM remains uncertain'),
        ('feature', 'f_decision', 380, 'Feature transfer repair', 'F versus C is negative in all three seeds',
         'Do not promote or retry F', 'F adds features to B, not to C')]
    for a, b, y, title, body, decision, rationale in rows:
        d.node(a, 10, y, 440, 135, title, body, fill='white')
        d.node(b, 550, y, 440, 135, decision, rationale)
        d.edge(a, b)
    diagrams.append(d)

    d = Diagram('08_tomato_closed_set', 315)
    d.node('crop', 10, 35, 260, 200, 'Submitted crop', 'May contain healthy-looking\nleaf tissue or background', fill='white')
    d.node('model', 360, 35, 280, 200, 'Fixed Tomato model', 'Ranks its three classes\nand returns the top one')
    d.node('classes', 730, 35, 260, 200, 'Only three choices', 'Early blight\nLate blight\nLeaf mold', fill=LILAC)
    d.edge('crop', 'model'); d.edge('model', 'classes')
    d.text(500, 276, 'No validated Healthy, Background or Unknown exit', 26, True, align='middle')
    diagrams.append(d)

    # Semantic topology assertions catch the important easy-to-draw mistakes.
    model = diagrams[2]
    edges = {(e['source'], e['target']) for e in model.edges}
    assert ('features','weights') in edges and ('logits','weights') not in edges
    assert ('logits','pool') in edges and ('weights','pool') in edges
    assert sum(n=='encoder' for n in model.nodes)==1
    recipes = {(e['source'],e['target']) for e in diagrams[3].edges}
    assert recipes=={('A','B'),('B','C'),('B','D')}
    assert 'All of B stays correct.' in diagrams[3].nodes['D']['body']
    return diagrams


FIGURES = [
    dict(id='01_training_and_prediction', title='Training and using a model are different',
         anchor='The teacher and student are roles in training, not people operating the demo.',
         caption='Training compares student outputs with real labels and saved teacher targets, then changes student weights. Prediction runs the trained student alone. The training row summarizes learning; it is not a complete network forward diagram. Sources S5 and S7.',
         alt='Training uses labels and saved teacher targets, compares them with student scores, and updates student weights. Prediction sends a new photograph through the fixed compact student to get class scores. There is no teacher call during student prediction.'),
    dict(id='02_early_decisions', title='Why we kept some ideas and changed direction',
         anchor='The repeatedly inspected Tomato cohorts could not provide fresh confirmation',
         caption='Each arrow links an observed problem to the choice it motivated. This is a decision map, not a claim that all development followed one preplanned chronology. Flowers remains a separate task rather than a measured repair of Tomato. Sources S2, S4, S24 and S25.',
         alt='Repeated Tomato development exposure motivated a separate controlled Flowers study. Coverage and fusion variants did not pass their advance rules, so we retained the basic student and tried teaching. Qwen referral corrected two errors but introduced five harms in that source study, so we did not promote automatic override.'),
    dict(id='03_compact_model', title='How the ten view model produces one answer',
         anchor='7 How the compact recognizer makes one answer',
         caption='Read from the photograph at the top to the answer at the bottom. All ten inputs use one shared encoder. The attention head reads detail features, not class scores. Weighted raw detail scores are pooled before softmax; the final mixture averages the two branch probability vectors. Sources S5, S7 and S20.',
         alt='A photograph gives one overview and nine overlapping crops. One shared encoder reads all ten. The overview head produces probabilities. Detail features feed separate score and class-specific attention heads; weights pool the raw detail scores before softmax. The final answer averages overview and pooled-detail probabilities equally.'),
    dict(id='04_teaching_recipes', title='What A B C and D add during training',
         anchor='The shared global lesson uses 0.75 times the hard-label loss',
         caption='Arrows mean retain the earlier recipe and add a training lesson. C and D both retain all of B, including correctly matched view guidance. D changes only the pairing inside the extra relative lesson. All four still deploy the same ten-input student architecture. Sources S5 and S7.',
         alt='A uses labels and global teacher guidance. B adds matched teacher guidance for each view. C inherits B and adds correctly paired overview-to-detail relative guidance. D also inherits B but disrupts only that extra relative pairing. D does not remove matched-view guidance.'),
    dict(id='05_fair_comparison', title='How we kept training selection and testing separate',
         anchor='Three seeds expose some variation in fitting.',
         caption='Training learns weights; validation chooses a checkpoint using the same fixed rule for every fit. The twelve selected models are frozen before protected test outcomes are evaluated. Their means describe separate fits, not a voting ensemble. Sources S5 and S7.',
         alt='Use 1,020 training photos to fit, 1,020 validation photos to select an epoch, freeze all twelve selected models, and evaluate each on 6,149 official test photos. Twelve means four teaching recipes times seeds seventeen, twenty-nine and forty-three, not an ensemble.'),
    dict(id='06_main_result_decisions', title='How the main comparisons lead to different conclusions',
         anchor='Across three seeds, B corrects 1,182 A errors',
         caption='The B-versus-A result supports the complete view-guidance recipe. C-versus-B supports a smaller incremental result. C-versus-D leaves the intended pairing explanation unresolved; its interval includes zero. Keep gains, regressions and uncertainty together. Sources S6 and S7.',
         alt='B versus A supports a gain from the added view-guidance recipe. C versus B supports a smaller incremental benefit. C versus D does not confirm the intended pairing explanation. A recipe gain and a verified mechanism are different claims.'),
    dict(id='07_followup_decisions', title='Why the later studies did not replace the main result',
         anchor='Both follow-ups used exposed validation evidence, not a fresh official test.',
         caption='These are separate studies with their own controls and exposed validation populations. The Bridge supplement does not rescue the adaptive requirements. Feature transfer did not earn promotion. None of these arrows transfers a Flowers finding to Tomato. Sources S8, S9, S10 and S11.',
         alt='Adaptive teaching missed its overall requirements, so it was not promoted. The sixty-epoch Bridge study retained view-guided gains over Nested as a separate validation supplement, while REL versus VM remained uncertain. F is B plus features; its comparison with C was negative in all three seeds and was not promoted or retried.'),
    dict(id='08_tomato_closed_set', title='Why a background crop can still receive a disease label',
         anchor='The model also lacks a validated Healthy, Background or Unknown option.',
         caption='A closed-set classifier chooses among its available categories even when the crop is unsuitable. A high score is therefore not evidence that disease was detected in that region. A reliable refusal option would need its own data and validation. Sources S3 and S12.',
         alt='A healthy-looking leaf crop or background crop enters the fixed Tomato classifier. It ranks Early blight, Late blight and Leaf mold and returns the top category. It has no validated Healthy, Background or Unknown route, so the disease label is not proof of a detected lesion.'),
]


def append_figure(doc, anchor, number, specification):
    heading = doc.add_paragraph(f'Diagram {number} {specification["title"]}', style='Heading 2')
    heading.paragraph_format.space_before = Pt(8)
    picture = doc.add_paragraph()
    picture.alignment = WD_ALIGN_PARAGRAPH.CENTER
    picture.paragraph_format.space_after = Pt(4)
    picture.paragraph_format.keep_with_next = True
    shape = picture.add_run().add_picture(str(ASSETS/(specification['id']+'.png')), width=Inches(6.70))
    shape._inline.docPr.set('descr', specification['alt'])
    shape._inline.docPr.set('title', specification['title'])
    caption = doc.add_paragraph(specification['caption'])
    caption.paragraph_format.space_after = Pt(6)
    caption.paragraph_format.keep_with_next = False
    for run in caption.runs:
        run.font.size = Pt(10)
        run.font.color.rgb = RGBColor(0,0,0)
    previous = anchor._p
    for par in (heading, picture, caption):
        previous.addnext(par._p)
        previous = par._p


def main():
    assert sha(ORIGINAL.read_bytes())==ORIGINAL_SHA, 'Do not silently use a different source edition'
    ASSETS.mkdir(parents=True, exist_ok=True)
    BUILD.parent.mkdir(parents=True, exist_ok=True)
    diagram_objects = make_diagrams()
    records = [diagram.save() for diagram in diagram_objects]
    command = ('const fs=require("fs");const sharp=require(process.argv[1]);'
               'const base=process.argv[2];(async()=>{'
               'for(const name of fs.readdirSync(base).filter(n=>n.endsWith(".svg"))){'
               'await sharp(base+"/"+name,{density:220}).resize({width:2400}).png()'
               '.toFile(base+"/"+name.replace(/\\.svg$/,".png"));}})().catch(e=>{console.error(e);process.exit(1)});')
    subprocess.run([NODE, '-e', command, SHARP, str(ASSETS)], check=True)
    doc = Document(ORIGINAL)
    original_paragraphs = [p.text for p in doc.paragraphs]
    original_tables = [[[c.text for c in row.cells] for row in t.rows] for t in doc.tables]
    for n, specification in enumerate(FIGURES, 1):
        anchors = [p for p in doc.paragraphs if p.text.startswith(specification['anchor'])]
        assert len(anchors)==1, specification['anchor']
        append_figure(doc, anchors[0], n, specification)
    note = doc.add_paragraph('Illustrated edition with eight diagrams. Read each figure together with its caption; the surrounding text supplies the exact settings, values and limits.')
    note.paragraph_format.space_after = Pt(8)
    introduction = next(p for p in doc.paragraphs if p.text=='31 October 2026')
    introduction._p.addnext(note._p)
    # Keep compact comparisons intact and avoid isolated source/intro lines.
    for table in doc.tables:
        if len(table.rows) <= 5:
            for row in table.rows[:-1]:
                for cell in row.cells:
                    for paragraph in cell.paragraphs:
                        paragraph.paragraph_format.keep_with_next = True
    for paragraph in doc.paragraphs:
        if paragraph.text.startswith('Remember  '):
            paragraph.paragraph_format.keep_with_next = True
        if paragraph.text.startswith('Before the main teaching study, we tested whether'):
            paragraph.paragraph_format.keep_with_next = True
    doc.core_properties.subject = 'Illustrated team guide to the problem model teaching experiments decisions and demo'
    doc.save(BUILD)
    final = Document(BUILD)
    # Preserve every old native paragraph in its old order, including the cover.
    cursor = 0
    for text in [p.text for p in final.paragraphs]:
        if cursor < len(original_paragraphs) and text==original_paragraphs[cursor]:
            cursor += 1
    assert cursor==len(original_paragraphs), ('Original paragraph was changed or omitted', cursor)
    assert [[[c.text for c in row.cells] for row in t.rows] for t in final.tables]==original_tables
    assert len(final.inline_shapes)==8
    assert len([p for p in final.paragraphs if p.style.name=='Heading 1'])==22
    for n, specification in enumerate(FIGURES,1):
        assert sum(p.text==f'Diagram {n} {specification["title"]}' for p in final.paragraphs)==1
    manifest = dict(original=str(ORIGINAL), originalSha256=ORIGINAL_SHA,
                    candidate=str(BUILD), candidateSha256=sha(BUILD.read_bytes()),
                    originalParagraphsPreserved=len(original_paragraphs), originalTablesPreserved=len(original_tables),
                    nativeMainChaptersAndAppendices=22, diagrams=records, figureSpecifications=FIGURES,
                    textAndTablesUnchanged=True, originalDeliveryUnchanged=sha(ORIGINAL.read_bytes())==ORIGINAL_SHA,
                    diagramRepresentation='High-resolution inline images with alternative text; retained SVG source diagrams.',
                    topologyChecks=['All endpoints lie on their named nodes', 'No edge crosses an unrelated node',
                                    'One shared encoder', 'Attention uses features, not class scores',
                                    'Pool raw detail scores before softmax', 'C and D both inherit B'])
    (WORK/'build-verification.json').write_text(json.dumps(manifest, indent=2))
    print(json.dumps({k:v for k,v in manifest.items() if k not in ('diagrams','figureSpecifications')}))


if __name__=='__main__':
    main()
