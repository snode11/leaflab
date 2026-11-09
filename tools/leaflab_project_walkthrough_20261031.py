"""Plain-English team handbook. Reads small records only; never imports ML code."""
from pathlib import Path
import hashlib
import json
import re
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

REPO = Path(__file__).resolve().parents[1]
ROOT = Path('/Users/virayatta/Library/Application Support/LeafLab-Team-Guide-20261031')
BUILD = ROOT / 'build'
NAME = 'LeafLab_Complete_Project_Walkthrough_2026-10-31'
SOURCES = {
 'S1': ('Current project status', 'docs/project_status.md'),
 'S2': ('Historical Tomato research and routing decisions', 'docs/RESEARCH_PLAN.md'),
 'S3': ('Research record catalogue', 'catalog/research-studies.json'),
 'S4': ('Flowers research sequence', 'docs/research/FLOWERS102_RESEARCH_REVIEW.md'),
 'S5': ('Flowers view transfer methods', 'docs/research/FLOWERS102_VIEW_TRANSFER_METHODS.md'),
 'S6': ('Flowers final test findings', 'docs/research/FLOWERS102_FINAL_TEST_FINDINGS.md'),
 'S7': ('Flowers final test methods', 'docs/research/FLOWERS102_FINAL_TEST_METHODS.md'),
 'S8': ('Completed adaptive study', 'docs/research/PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md'),
 'S9': ('Adaptive measurement diagnosis', 'docs/research/ADAPTIVE_MEASUREMENT_DIAGNOSIS_20261026.md'),
 'S10': ('Bridge comparison', 'docs/research/FLOWERS_BRIDGE_VM_REL_RESULTS_20261021.md'),
 'S11': ('Feature transfer result and closeout', 'docs/research/FLOWERS_FEATURE_TRANSFER_FINAL_HANDOFF_20261027.md'),
 'S12': ('Tomato public screen and exact example boundaries', 'docs/expert_demo_handoff/2026-10-30-ambitious/02_RESEARCH_AND_EVIDENCE.md'),
 'S13': ('Current Keep and Remove experiment', 'docs/WORKSHOP_KEEP_REMOVE_20261031.md'),
 'S14': ('Region Scanner and Zoom Ladder', 'docs/WORKSHOP_SCAN_ZOOM_20261031.md'),
 'S15': ('Open image workshop', 'docs/WORKSHOP_OPEN_IMAGES_20261030.md'),
 'S16': ('Preserved tools and team setup', 'docs/UNIFIED_WORKBENCH_TEAM.md'),
 'S17': ('Member scripts and final presentation', 'docs/PRESENTATION_MEMBER_SCRIPTS_20261031.md'),
 'S18': ('Adaptive policy definition', 'docs/research/PHASE_II_TEACHING_POLICY_SPEC.md'),
 'S19': ('Nested and cubic policy correction', 'docs/research/PHASE_II_TEACHING_POLICY_V2_SPEC.md'),
 'S20': ('Compact model code with overview and detail paths', 'experiments/leaf_reference/cross_source_model.py'),
 'S21': ('Feature transfer implementation', 'experiments/flowers_feature_transfer/model.py'),
 'S22': ('Feature transfer objective', 'experiments/flowers_feature_transfer/objective.py'),
 'S23': ('Original Flowers baseline', 'docs/research/FLOWERS102_BASELINE_FINDINGS.md'),
 'S24': ('Coverage findings', 'docs/research/FLOWERS102_COVERAGE_FINDINGS.md'),
 'S25': ('Saved score fusion findings', 'docs/research/FLOWERS102_SOFT_FUSION_FINDINGS.md'),
 'S26': ('Frozen DINO teacher findings', 'docs/research/FLOWERS102_DINOV2_FINDINGS.md'),
 'S27': ('Ordinary distillation findings', 'docs/research/FLOWERS102_DISTILLATION_FINDINGS.md'),
 'S28': ('Repaired validation reproduction', 'docs/research/FLOWERS102_VALIDATION_REPLAY_V2_FINDINGS.md'),
}

doc = Document()
section = doc.sections[0]
section.page_width, section.page_height = Inches(8.27), Inches(11.69)
section.top_margin = section.bottom_margin = Inches(.72)
section.left_margin = section.right_margin = Inches(.76)
section.header_distance = section.footer_distance = Inches(.3)
for name in ('Normal', 'Body Text', 'List Bullet', 'List Number'):
    style = doc.styles[name]
    style.font.name = 'Arial'
    style.font.size = Pt(11)
    style.font.color.rgb = RGBColor(0, 0, 0)
    style.paragraph_format.space_after = Pt(6)
    style.paragraph_format.line_spacing = 1.10
    style.paragraph_format.widow_control = True
for name, size in (('Title', 29), ('Subtitle', 13), ('Heading 1', 18), ('Heading 2', 13), ('Heading 3', 11)):
    style = doc.styles[name]
    style.font.name = 'Arial'
    style.font.size = Pt(size)
    style.font.color.rgb = RGBColor(0, 0, 0)
    style.font.bold = name != 'Subtitle'
    style.paragraph_format.space_before = Pt(14 if name.startswith('Heading') else 0)
    style.paragraph_format.space_after = Pt(7)
    style.paragraph_format.keep_with_next = True
    # No inherited title rule, shading or theme colour.
    pp = style.element.find(qn('w:pPr'))
    if pp is not None:
        for tag in ('w:pBdr', 'w:shd'):
            for item in pp.findall(qn(tag)):
                pp.remove(item)
    rp = style.element.find(qn('w:rPr'))
    if rp is not None:
        color = rp.find(qn('w:color'))
        if color is not None:
            color.attrib.clear(); color.set(qn('w:val'), '000000')

doc.core_properties.title = 'LeafLab complete project walkthrough'
doc.core_properties.subject = 'Team understanding of the problem methods experiments decisions and demo'
doc.core_properties.author = 'LeafLab team'
doc.core_properties.keywords = 'LeafLab Tomato Flowers teaching team guide'
header = section.header.paragraphs[0]
header.text = 'LEAFLAB  /  TEAM WALKTHROUGH'
header.runs[0].font.size = Pt(8)
header.runs[0].font.color.rgb = RGBColor(0, 0, 0)
footer = section.footer.paragraphs[0]
footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
run = footer.add_run('Page '); run.font.size = Pt(9)
field = OxmlElement('w:fldSimple'); field.set(qn('w:instr'), 'PAGE')
footer._p.append(field)

def p(text, style=None):
    return doc.add_paragraph(text, style)

def h(text, level=1):
    return doc.add_heading(text, level)

def bullets(items):
    for item in items: p(item, 'List Bullet')

def steps(items):
    # Literal numerals keep each procedure's step count independent of Word's
    # global list continuation behaviour. All paragraphs remain editable.
    for i, item in enumerate(items, 1): p(f'{i}. {item}')

def remember(text):
    par = p('Remember  ' + text)
    par.runs[0].italic = True

def refs(*ids):
    par = p('Read more  ' + ', '.join(ids))
    for run in par.runs: run.font.size = Pt(9)

def table(headers, rows, widths, keep_together=False):
    t = doc.add_table(rows=1, cols=len(headers))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for column, width in zip(t.columns, widths): column.width = Inches(width)
    for cell, text, width in zip(t.rows[0].cells, headers, widths):
        cell.width = Inches(width); cell.text = text
        shading = OxmlElement('w:shd'); shading.set(qn('w:fill'), '303438')
        cell._tc.get_or_add_tcPr().append(shading)
        for run in cell.paragraphs[0].runs:
            run.bold = True; run.font.color.rgb = RGBColor(255, 255, 255)
    repeat = OxmlElement('w:tblHeader'); repeat.set(qn('w:val'), 'true')
    t.rows[0]._tr.get_or_add_trPr().append(repeat)
    for i, values in enumerate(rows):
        row = t.add_row()
        for j, (cell, text, width) in enumerate(zip(row.cells, values, widths)):
            cell.width = Inches(width); cell.text = str(text)
            if i % 2 == 1:
                shading = OxmlElement('w:shd'); shading.set(qn('w:fill'), 'F2F3F3')
                cell._tc.get_or_add_tcPr().append(shading)
            if j and len(str(text)) < 23:
                cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    for row in t.rows:
        cant_split = OxmlElement('w:cantSplit')
        row._tr.get_or_add_trPr().append(cant_split)
        for cell in row.cells:
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            cp = cell._tc.get_or_add_tcPr()
            borders = OxmlElement('w:tcBorders')
            for edge in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
                el = OxmlElement('w:' + edge)
                for key, value in (('val', 'single'), ('sz', '4'), ('color', 'D9D9D9')):
                    el.set(qn('w:' + key), value)
                borders.append(el)
            cp.append(borders)
            margins = OxmlElement('w:tcMar')
            for edge in ('top', 'bottom', 'left', 'right'):
                el = OxmlElement('w:' + edge); el.set(qn('w:w'), '85'); el.set(qn('w:type'), 'dxa'); margins.append(el)
            cp.append(margins)
            for par in cell.paragraphs:
                par.paragraph_format.space_after = Pt(3)
                par.paragraph_format.space_before = Pt(3)
                par.paragraph_format.line_spacing = 1.04
                for run in par.runs: run.font.size = Pt(9.5)
    if keep_together:
        for row in t.rows[:-1]:
            for cell in row.cells:
                for par in cell.paragraphs:
                    par.paragraph_format.keep_with_next = True
    p('')
    return t


p('LeafLab complete project walkthrough', 'Title')
p('A plain English guide for all three team members', 'Subtitle')
p('31 October 2026')
p('LeafLab studies how a compact image recognizer can learn from stronger guidance, then make predictions without running the large teacher. Tomato gives the practical leaf-recognition problem. Flowers gives the clearest controlled test of the teaching method. The image workbench helps us inspect what the models actually do.')
p('The main result is a Flowers improvement from 86.82% to 91.21% mean macro recall when we add guidance matched to each image view. A further relative term adds a smaller gain. Several other ideas did not meet their success rules. Tomato reliability remains a separate unfinished problem.')
p('Everyone should understand this whole story, even when speaking about only one part. Read the main walkthrough in order once. Then use the decision summary, glossary and questions for rehearsal. References such as S6 point to the source list at the end.')
h('Reading route', 2)
bullets([
 'Chapters 1 to 4 explain the purpose and why the project changed direction.',
 'Chapters 5 to 10 explain the recognizer, teacher and main experiment step by step.',
 'Chapters 11 to 14 explain the follow-ups, failures and decisions.',
 'Chapters 15 to 18 connect the research to the working demo and presentation.',
 'The appendices explain common terms, answer likely questions and index the retained research records.',
])
remember('Better Flowers learning is supported. Better Tomato diagnosis is not established.')
doc.add_page_break()

h('1 The project in simple words')
p('We want a useful small recognizer, rather than a system that must call a large vision or language model for every answer. The small recognizer is called Compact. A large pretrained vision model can act as a teacher during training. After training, the student makes its own predictions.')
p('We began with tomato leaf conditions and compared specialist models with vision language models. We found that extra model calls, selected regions and more complicated decision rules did not automatically improve the answer. The available Tomato development photographs had also been examined repeatedly. We therefore kept Tomato as an application track and used Flowers 102 for a more controlled teaching experiment.')
p('In Flowers, every student uses the same model design and the same ten image views. We change the guidance used to train it. Matching teacher guidance to each view improves the official-test result. An extra lesson about changes between views gives a smaller gain, but the disrupted control does not confirm the intended explanation.')
p('The demo lets us change input pixels, compare two trained students, and inspect the whole-picture and detail branches. Those interactions help explain behaviour. The complete benchmark, rather than the selected demonstration photographs, supports the recognition claim.')
remember('Application first, controlled test second, interactive inspection third.')
refs('S2', 'S4', 'S6', 'S12')

h('2 The problem we are trying to solve')
h('The practical problem', 2)
p('A leaf photograph can contain a large leaf, tiny marks, stems, soil and other background. A complete-image view keeps context but makes small features less visible. A tight crop enlarges detail but can remove the information needed to identify the subject. We want to study that trade-off without assuming that closer always means better.')
p('The Tomato model chooses among Early blight, Late blight and Leaf mold. It has no validated Healthy, Background or Unknown answer. This is a three-category recognition model, not a full disease detector. A confident label on a healthy-looking region or on background is possible because the model still has to choose one of its supported categories.')
h('The research problem', 2)
p('The main Flowers question is whether more specific teacher guidance can improve the same compact student. This is different from asking whether a larger model is more accurate, whether a crop contains a lesion, or whether a farmer should use a treatment. Keeping those questions separate prevents us from claiming more than we tested.')
h('What useful means here', 2)
p('For the research, usefulness means a supported improvement under a controlled comparison. For the software, it means that someone can trace a result to the actual image inputs and inspect failures. For real disease advice, we would need independent recognition and refusal testing that the current demo does not supply.')
refs('S4', 'S6', 'S12')

h('3 How training differs from using a model')
steps([
 'Training changes model weights. The student sees training photographs and labels. A loss measures how its outputs differ from the targets. The optimizer changes the trainable weights to reduce that loss.',
 'Validation helps choose a setting or checkpoint. A checkpoint is a saved model state. We use a fixed rule to select an epoch, rather than selecting whichever test result looks best.',
 'Final testing measures already selected models on the official test population. It does not train them again or choose a new best seed.',
 'Inference uses a fixed trained model on an input. Changing a crop changes the input pixels, not the learned weights. Running an image in the demo is inference.',
 'Saved replay opens a previously completed result. It makes no new prediction. A what-if mix recalculates a displayed combination of saved branch scores; it is not a retrained model.',
])
p('The teacher and student are roles in training, not people operating the demo. The Flowers teacher is DINOv2 with a Flowers classification head. Qwen is a different system used in the Tomato comparisons. Saying that the teacher is absent at deployment refers to DINOv2 teacher guidance in the compact student path.')
remember('Train changes weights. Run changes inputs. Replay reads results.')
refs('S5', 'S7', 'S13')

h('4 Why Tomato led to a separate Flowers study')
p('The earlier Tomato work explored specialists, vision language models, image regions, model combinations and referral policies. The historical records include different cohorts: a 940-row leaf comparison, a 580-image source-development study with 452 known groups, and a separate 138-photo development screen. These are not one interchangeable dataset.')
p('One question was whether Qwen could provide a useful second opinion when Compact was uncertain. In the source-development study, Compact matched 535 of 580 labels, while the fixed pretrained Qwen condition matched 105. At the 20% call ceiling, the full learned referral policy made 10 actual calls, corrected 2 errors and introduced 5 harms. It did not beat specialist-only. We therefore did not promote an automatic Qwen override. This is a result for that particular condition and exposed cohort, not a verdict on every vision language model.')
p('That referral study was exploratory: the cached expert training ancestry crossed the selector evaluation folds. Its held-selector diagnostics were not a fully independent, nested evaluation of the experts and router together.')
p('Other source-gated region, geometry and patch ideas also lacked the required benefit. Semantic filtering reduced some unsupported answers but increased supported errors at its measured operating point. Later Tomato crop augmentation, crop selection, balanced guidance and fixed voting did not establish a reliable overall improvement against their own controls. These studies matter because they explain why adding complexity was not treated as progress by itself.')
p('The repeatedly inspected Tomato cohorts could not provide fresh confirmation for every new idea. Flowers offered a defined 102-class task and official split roles. We used it to study teaching while retaining Tomato as a distinct practical application. We did not transfer the Flowers accuracy claim to Tomato.')
remember('A useful negative result tells us what not to promote.')
refs('S2', 'S3', 'S4')

h('5 The data used in the main Flowers experiment')
table(['Population', 'Photographs', 'Job'], [
 ('Training', '1,020', 'Teach the student and produce training teacher targets'),
 ('Validation', '1,020', 'Development and checkpoint selection'),
 ('Official test', '6,149', 'Evaluate the twelve frozen selected models'),
], [1.2, 1.05, 4.5])
p('There are 102 flower classes. Training and validation each contain ten images per class. Test classes have unequal numbers of images. We kept the official split roles and did not combine training and validation for a last refit.')
p('The visual encoders already had generic pretraining. Compact starts from ImageNet weights. The teacher starts from generic DINOv2 weights and uses a fitted Flowers linear head. Therefore ten labeled training photographs per class describes downstream task supervision, not all visual knowledge used to build these representations.')
p('Data integrity checks found known exact pairs and perceptual candidates. The final evaluation therefore kept the canonical 6,149-image result and two fixed sensitivity populations of 6,145 and 6,111 images. Those exclusions were not chosen after seeing favorable results. Candidate similarities were not automatically declared confirmed duplicates.')
p('The test photographs had previously been decoded for integrity checks. The accurate statement is that their model outcomes were held from method development, not that nobody had ever accessed their pixels. The statistical sensitivities address recorded overlaps; they cannot certify every unknown repeated plant or pretraining exposure.')
refs('S5', 'S7')

h('6 How one photograph becomes ten views')
steps([
 'Correct the image orientation and convert it to RGB.',
 'Keep one view of the complete photograph. This is the overview.',
 'Take nine fixed overlapping detail rectangles. Each rectangle covers half the original width and half the original height. Their starting positions use 0%, 25% and 50% of each dimension.',
 'Resize each complete rectangle directly to 224 by 224 pixels for Compact, then apply the recorded normalization.',
 'Send all ten views through the same image encoder. There are ten inputs, not ten separately trained encoders.',
])
p('The windows are fixed geometry. They are not detected petals, biological regions or lesion annotations. Direct square resizing can distort aspect ratio. A crop may contain mostly background or remove the identifying part. That is one reason the input inspector shows the exact captures rather than drawing a persuasive but invented heatmap.')
p('For aligned teacher targets, the corresponding source rectangle is resized to 448 by 448. Teacher and student see the same source region at different resolutions. Their processed pixels are not identical. The older global teacher target keeps its own original center-crop preprocessing.')
remember('Same photograph, one overview, nine fixed details.')
refs('S5', 'S7', 'S20')

h('7 How the compact recognizer makes one answer')
h('The overview branch', 2)
p('MobileNetV3 Small converts the overview into 576 features. Features are learned numerical descriptions of visual patterns. The overview classifier converts them into one score for each of the 102 flower classes.')
h('The detail branch', 2)
p('The same encoder reads each of the nine detail views. A projection produces the detail features. One head gives class scores. A separate attention head reads the features and assigns a contribution weight for each view and class. The class scores do not feed into the attention head.')
p('For each class, the nine attention weights add to one. The model uses them to combine the raw detail scores. Only after that pooling does it turn the combined detail scores into probabilities. Averaging each crop probability first would be a different computation.')
h('The final mixture', 2)
p('The final prediction gives equal weight to the overview probability vector and the pooled-detail probability vector. It selects the class with the highest final value. The main recorded results use this fixed half-and-half rule.')
table(['Illustration only', 'Flower X', 'Flower Y', 'Flower Z'], [
 ('Overview probabilities', '70%', '20%', '10%'),
 ('Pooled detail probabilities', '30%', '60%', '10%'),
 ('Equal final mixture', '50%', '40%', '10%'),
], [2.55, 1.4, 1.4, 1.4])
p('These invented three-class values explain the arithmetic only. They are not a LeafLab measurement. In the actual Flowers system there are 102 classes. Neither an attention weight nor a high output score is a verified explanation of the disease or the causal reason for a decision.')
p('The main Flowers student has 1,114,194 total parameters. All four final-test recipes use this same architecture and inference path. Their learned weights differ because their training differs.')
refs('S5', 'S7', 'S20')

h('8 Why we tried stronger teaching')
p('Before the main teaching study, we tested whether altering the small system itself would help on Flowers validation.')
table(['Development check', 'Observed result', 'Decision'], [
 ('Overview versus full Compact', '82.09% versus 87.12% mean validation accuracy', 'Keep the stronger full multi-view baseline'),
 ('Coverage weighting', '84.84% versus original 87.12%', 'Do not promote the coverage candidate'),
 ('Adaptive score fusion', '86.44% versus equal fusion 87.12%', 'Keep the fixed equal mixture'),
 ('Frozen DINOv2 plus linear head', '1,016 of 1,020 validation labels matched', 'Use it as a stronger training teacher'),
 ('Ordinary distillation', '88.43% versus freshly matched supervised 86.76%', 'Keep the selected ordinary teaching setting'),
], [1.7, 2.5, 2.55], keep_together=True)
p('These are different development studies. The earlier 87.12% baseline and later 86.76% freshly matched baseline are not interchangeable controls. We do not draw one smooth improvement curve by switching reference models between studies.')
p('The coverage and fusion findings changed our next choice: keep the basic student and try better supervision. They did not prove that representation quality was the only bottleneck. The DINO result showed that a stronger teacher was available under that validation protocol; it was not a new official-test score.')
refs('S4', 'S23', 'S24', 'S25', 'S26', 'S27')

h('9 What knowledge distillation means')
p('A hard label says which class is correct. A teacher gives a full set of class preferences. Distillation trains the student to learn from those preferences as well as the real label. For example, the teacher may place two similar flower classes close together even when one must be the final answer.')
p('A loss is a penalty used during training. The hard-label loss penalizes a wrong answer. The distillation loss penalizes disagreement with the teacher distribution. Temperature makes the teacher and student distributions softer for that comparison. In the selected ordinary setting, the temperature is four, with the recorded hard-label and distillation weights kept fixed.')
p('The teacher is a frozen DINOv2 ViT-B/14 encoder with a 102-class linear head. Frozen means its encoder weights are not updated in the student fits. Aligned targets were prepared for the ten views of each training photograph. The student then reads these saved targets during fitting; it does not need a new teacher forward for every repeated use of the same target.')
p('The teacher head was fitted with training labels; validation selected among seven regularization settings. The aligned target cache contains 10,200 training-view observations. A strong whole-photo teacher does not guarantee reliable answers for every detail crop.')
p('At deployment the compact student runs alone. The teacher caches and extra teaching losses are not required for each prediction. Fewer parameters and no teacher call help explain the intended deployment role, but they do not guarantee faster total latency on every machine. Preprocessing, image loading and software also affect speed. Historical same-host timing did not make Compact universally faster than DINO end to end.')
remember('The teacher helps the learning process. The student keeps the job at use time.')
refs('S5', 'S26', 'S27')

h('10 What changes between the four teaching recipes')
table(['Recipe', 'Plain meaning', 'What is added'], [
 ('A Ordinary', 'Labels plus global teacher guidance', 'Reference recipe already has a teacher and all ten student views'),
 ('B View matched', 'Keep A and teach each matching region', 'Teacher targets for overview and each corresponding detail'),
 ('C Relative', 'Keep B and teach changes between views', 'How class preferences change from overview to detail'),
 ('D Disrupted', 'Keep B but break the extra relative pairing', 'A control for the pairing inside C\'s extra lesson'),
], [1.05, 2.4, 3.3], keep_together=True)
p('B does not simply give the student more input views. A already uses all ten views. B adds more specific training targets for those views. The architecture, inputs at prediction time and equal fusion rule stay the same.')
p('C compares a detail with its own overview. The teacher forms a detail-minus-overview score change, and the student is trained to match that pattern. This is an extra relation between information already available through B. It does not introduce a new source of teacher knowledge.')
p('D retains the correctly matched guidance from B. It changes only which teacher detail is paired inside the relative term. It is incorrect to describe D as having no view matching, no teacher or completely random training.')
p('The shared global lesson uses 0.75 times the hard-label loss plus 0.25 times the global distillation loss. B adds 0.25 times the matched-view loss. C and D also add 0.10 times their relative loss. These are training-loss coefficients. They are separate from the fixed 50% overview and 50% detail mixture used to predict, and from learned attention weights across details.')
h('The comparisons answer different questions', 2)
bullets([
 'B minus A asks whether the complete added view-guidance recipe helps.',
 'C minus B asks whether the extra relative lesson adds more.',
 'C minus D asks whether the intended relative pairing explains a consistent advantage when view guidance is already present.',
])
p('A and B learn separate weights. When the demo switches between them, the input can stay identical while the model answer changes. The teaching illustration should show different guidance connections; duplicating a photograph alone does not explain what changed.')
refs('S5', 'S7')

h('11 How we kept the main comparison fair')
steps([
 'Fix one setting for each of A, B, C and D. Keep the coefficients and teacher targets recorded.',
 'Train each recipe at seeds 17, 29 and 43. Within each seed, match the initial shared parameters and training order across recipes.',
 'Use the same 1,020 training photographs, twenty epochs, batch size twelve and 1,700 optimizer updates per fit. Keep the student architecture and view procedure fixed.',
 'Use the same validation selection rule for every fit: the earliest epoch attaining the highest validation accuracy. Preserve selected and last checkpoints for audit.',
 'Freeze the twelve selected models. Reproduce their earlier validation outputs before admitting the final test.',
 'Predict all official test photographs, seal the prediction set, then score it with the labels. Do not change checkpoints, coefficients or seeds after seeing those scores.',
])
p('This produces twelve models: four recipes times three seeds. Their reported mean describes separate trained models, not a voting ensemble. The final evaluation did not add a new training phase. The teacher, earlier original supervised baseline and rejected variants were not extra final-test arms.')
p('A17 means recipe A trained with seed 17. B17 means recipe B trained with seed 17. The suffix identifies a fitted run, not a class or an extra model component.')
p('Three seeds expose some variation in fitting. They do not cover every possible training run. Pairing the models on the same photograph makes their comparison clearer, but it does not turn repeated seed-photo outcomes into independent photographs.')
remember('Change the teaching objective while keeping the comparison conditions matched.')
refs('S5', 'S7')

h('12 What the main result actually says')
table(['Official test mean over three seeds', 'Macro recall', 'Overall accuracy'], [
 ('A Ordinary', '86.8187%', '84.8322%'),
 ('B View matched', '91.2143%', '88.9792%'),
 ('C Relative', '91.6900%', '89.4292%'),
 ('D Disrupted', '91.5136%', '89.3804%'),
], [3.15, 1.8, 1.8])
p('Accuracy asks what share of all photographs were correct. Macro recall first calculates recall within each class, then gives all 102 classes equal weight. Test classes have unequal support, so 91.21% macro recall does not mean 91.21% overall accuracy. On balanced validation, the two metrics coincide.')
table(['Contrast', 'Mean macro difference', 'Adjusted conditional interval'], [
 ('B minus A', '+4.3956 pp', '+3.6805 to +5.1030 pp'),
 ('C minus A', '+4.8712 pp', '+4.1566 to +5.5825 pp'),
 ('C minus B', '+0.4756 pp', '+0.1001 to +0.8439 pp'),
 ('C minus D', '+0.1764 pp', '-0.0692 to +0.4194 pp'),
], [1.45, 2.15, 3.15])
p('The displayed B versus A story is 86.82% to 91.21%, with a separately rounded gain of 4.40 percentage points. We calculate the difference before rounding. Subtracting the two displayed percentages gives 4.39 because those inputs have already been rounded.')
p('B improves on A in all three fitted seeds. C adds a smaller supported increment beyond B. The C minus D interval includes zero, so the planned pairing explanation remains unresolved. This does not prove C and D equivalent or show that view matching is unnecessary. D still has view matching.')
p('The primary intervals are 98.75% individual intervals adjusted for the four planned comparisons. They are conditional on the chosen trained models and recorded population. In simple language, they summarize uncertainty from resampling the measured photographs under that analysis. They are not a promise about every future dataset or training run.')
h('We count harms as well as gains', 2)
p('Across three seeds, B corrects 1,182 A errors but introduces 417 regressions, for a net gain of 765 correct seed-photo decisions. Those are repeated records on 6,149 photographs, not necessarily 1,182 distinct corrected photographs. Across mean per-class recall, 86 classes improve, 11 stay unchanged and 5 decline. We keep the regressions and worse classes visible.')
remember('The recipe gain is supported. The full explanation is still open.')
refs('S6', 'S7')

h('13 What the later studies tested')
h('Adaptive teaching selected guidance during training', 2)
p('The adaptive study asked whether a controller should choose which teaching views to use. In a feedback episode it considered sets of four views from a pool of sixteen. Temporary optimizer steps and probe losses estimated the usefulness of different sets. The normal ten-view recognition path stayed separate from that teaching-view choice.')
p('The compared policies were Random, Additive, Nested and Cubic. Additive predicts utility using per-view summaries. Nested adds a restricted interaction term. Cubic is a size-matched additive control with extra polynomial terms. These names belong to a separate study: its A means Additive and C means Cubic, not Ordinary and Relative from the main A/B/C/D experiment.')
p('All twelve fixed trajectories completed sixty epochs and 5,100 real updates each. Extra Random continuations supplied the original time-matched controls. On exposed validation, the fixed means were Random 90.980%, Additive 90.686%, Nested 90.654% and Cubic 90.850%. The overall measurement, selection, fixed-recognition and matched-cost benefit requirements were not met. We did not promote the adaptive candidate.')
h('Why the near zero measurement result is not accuracy', 2)
p('The values 1 out of 756, 0 out of 1,020 and 0 out of 1,020 count episodes passing an interaction-qualification rule. They do not count correctly recognized flower photographs. The actual recognition scores were around 91%, not zero. The study also required at least 20% qualifying episodes in each stage and thirty distinct qualifying anchors. Only one anchor qualified.')
p('A later saved-data audit reproduced the measurement arithmetic and found no denominator or percentage-unit defect. It identified a weak assay: trained-on probe losses had become very small, and the comparison observed only one temporary update after varying part of a batch. That is a limited diagnosis, not proof that no interaction can exist. Lowering thresholds after seeing the outcome would not establish the original claim.')
refs('S8', 'S9', 'S18', 'S19')

h('14 Why the follow ups did not replace the main result')
h('The teaching bridge', 2)
p('The bridge added six fixed sixty-epoch fits for view-matched teaching and relative teaching, using the three existing seeds. It reused the twelve Random, Additive, Nested and Cubic endpoints instead of training them again. Here VM means View Matched; it does not mean Virtual Machine.')
p('On the same exposed 1,020-image validation population, Nested averaged 90.654%, VM 92.647% and REL 92.712%. Both view-guided recipes exceeded Nested under the paired primary comparisons. REL minus VM was only +0.065 pp with an interval spanning zero. This supplement did not rescue the adaptive measurement or cost requirements. Its sixty-epoch protocol cannot be merged with the earlier twenty-epoch official-test comparison.')
h('Feature transfer', 2)
p('The later repair idea asked the student to match the teacher features as well as the output guidance. Features are the internal numerical representation before the final class scores. A training-only projection maps student features into the teacher feature space. The feature control uses same-class features from another photograph, to check whether exact image correspondence matters.')
p('The twelve fits were B, C, F and F_shuffle across three seeds. F is B plus feature alignment, not C plus feature alignment. All were fresh matched controls in this separate experiment. F minus C averaged -0.457516 pp, with a 95% interval from -1.111111 to +0.196078 pp. All three observed seed differences were negative. The candidate was not promoted or retried.')
p('Both follow-ups used exposed validation evidence, not a fresh official test. They do not cancel the main Flowers finding, and their negative or uncertain outcomes do not prove that every adaptive or feature-transfer method must fail.')
remember('A later experiment answers its own question with its own matched controls.')
refs('S10', 'S11', 'S21', 'S22')

h('15 What still needs fixing in Tomato')
p('The historical 138-photo development screen records Compact matching 133 labels and Qwen A43 matching 121. The source mix is 119 PlantVillage and 19 PlantSeg photographs. The models used different input pipelines and the images were exposed during development. This is useful historical application evidence, but not a controlled proof that Compact architecture wins on all field photographs.')
p('A separate purposively sourced public-photo screen matched 5 of 10 publisher or source labels across seven known groups. Late blight matched 4 of 7 source labels in that screen. Ten photographs with related groups are too small and selective to estimate general field accuracy. Public availability also cannot guarantee that a pretrained model never saw a related image.')
p('A separate background check used twelve exposed photographs under three saved conditions. It recorded no label flips. That means the category stayed fixed in those conditions, even if scores moved. It does not establish that background never matters or that the model found the diseased tissue.')
p('The model also lacks a validated Healthy, Background or Unknown option. A crop from a healthy-looking patch or unrelated background can still produce a disease category with a high score. The score expresses preference among available classes. It is not diagnostic certainty. The whole-photo source label is not verified truth for every crop.')
h('What a real repair would require', 2)
p('We need a defined failure target before more training. For weak late-blight recognition, use a properly labeled independent evaluation set, check class mapping and preprocessing, review the confusion pattern, then decide whether a data or training change is warranted. For unsuitable-image refusal, define suitable and unsuitable populations and validate a refusal rule. Adding a button called Unknown or lowering a score threshold without testing does not solve that problem.')
p('The completed background and crop demonstrations can explain input sensitivity now. They cannot replace recognition or refusal validation. No new training is required merely to rehearse the existing demo. Claiming better Tomato reliability would require new evidence and may require new data or training after diagnosis.')
refs('S3', 'S12')

h('16 Why engineering checks matter to the research')
p('A successful program exit is different from a successful scientific claim. We need both correct execution and meaningful evidence. The project therefore records exact model, image and preprocessing identities alongside outputs. A request receipt links the displayed result to the actual submitted pixels and checkpoint.')
p('The first final-evaluation attempt matched all validation labels but failed two internal score comparisons. We preserved it as a failed attempt and stopped before protected test evaluation. The correction preserved the original constructor parameter flags and evaluation contract. The later full replay reproduced all 12,240 validation labels and 3,745,440 compared score values before final-test release. We did not relax the threshold or replace old references to force a pass.')
p('The adaptive work also had telemetry-related interrupted attempts. A telemetry failure is an execution problem, not evidence that the model has zero accuracy. Completed endpoints were retained when compatible, partial work was recorded separately, and full learner, optimizer and random-state checks governed recovery. A loop counter or lifecycle sequence number was not reported as real training updates.')
p('Temporary adaptive steps needed special care: changing an optimizer moment, random stream or running buffer by accident could change later training. State restoration checks protect the real learner. They do not prove the adaptive idea is scientifically useful.')
p('Useful results were backed up and verified before rented compute was stopped. Slow downloads and storage management are operational work, not extra training. We keep unique evidence and required model assets, exclude large weights and caches from Git, and remove regenerable duplicates after checking them. Generated software tests verify mechanics; native measurements supply the real model outcomes. Neither is independent human scientific approval.')
refs('S7', 'S8', 'S11', 'S28')

h('17 How the final demo connects to the research')
p('The core presentation flow is Tomato, Flowers, then Pull apart. They share a workbench, but they keep separate model identities, class maps and claims. The audience should see what changed and what stayed fixed in every interaction.')
table(['Tool', 'What the presenter changes', 'What the result can show'], [
 ('Tomato view comparison', 'Whole photograph versus a submitted or saved crop', 'Input sensitivity of the same fixed model'),
 ('Flowers A and B comparison', 'Ordinary versus view-matched student on the same input', 'How two differently taught models answer this photograph'),
 ('Pull apart', 'Overview, pooled details and recorded equal mixture', 'The actual captures and branch scores behind an answer'),
 ('Keep and Remove', 'Keep one rectangle or remove that same rectangle', 'Responses to complementary same-canvas inputs'),
 ('Region Scanner', 'Select one of nine measured covered regions', 'A linked map of measured score changes'),
 ('Zoom Ladder', 'Scrub the measured nested crops', 'How responses vary with context and crop size'),
], [1.25, 2.55, 2.95])
p('The additional workshop offers a library of 204 reference photographs, uploads, crop and cover tools, blur and grayscale tests, a difference lens, all 102 class scores and a comparison tray. Reference library photographs are not an unseen test set. The fixed Flowers model will still name a flower for an unsuitable upload unless a separately validated refusal system is added.')
p('A selected region is a draft until an explicit run completes. Moving it must not silently relabel an old result as the answer for the new draft. Reopening a measured trial or replaying its animation runs no model. A new run executes the existing frozen student checkpoints; it does not train or call the teacher.')
p('For the five-minute route, show a Tomato changed view, the Flowers74 correction, the two measured Keep and Remove rounds, actual branch captures, the Flowers4 regression, and the complete study. Keep the original input beside the transformed input and the two model identities visible. The member scripts contain the timed operator actions.')
p('Flowers74 is a selected favorable example: A17 names Hard-leaved pocket orchid while B17 matches the Passion flower reference. Flowers4 is a selected regression: A17 matches Passion flower while B17 names Great masterwort. These examples make the behaviour understandable. The all-class, three-seed test is the basis of the aggregate gain. Neither example is presented as randomly selected proof.')
p('A covered-region map is an intervention-response map, not an attention map. A score shift is not a causal explanation. Selecting a tile shows its captured pixels, not an invented per-tile prediction. An optional custom branch mix is a labeled what-if and does not replace the fixed equal-mixture study result.')
refs('S12', 'S13', 'S14', 'S15', 'S16', 'S17')

h('18 Decisions the whole team should be able to explain')
table(['Decision', 'Evidence or constraint', 'What we kept'], [
 ('Do not automatically refer to Qwen', 'No realized nonzero-budget policy beat specialist-only in that source study', 'Specialist default and complete routing failures'),
 ('Use Flowers for the teaching question', 'Tomato development exposure limited new confirmation', 'Tomato as a distinct application track'),
 ('Keep the full Compact baseline', 'Whole multi-view system beat overview-only on validation', 'One shared encoder with overview and details'),
 ('Keep equal fusion', 'New fusion candidates did not pass the advance rule', 'Original fixed half-and-half prediction'),
 ('Add matched-view teaching', 'B exceeded A in all three seeds on the official test', 'Supported recipe result with harms retained'),
 ('Limit the relative explanation', 'C beat B modestly, but C minus D remained unresolved', 'Incremental benefit without a mechanism claim'),
 ('Do not promote adaptive or feature repair', 'Their own success requirements were not met', 'Negative findings and matched controls'),
 ('Build image experiments rather than more slides', 'The presenter needs to operate pixels and inspect real responses', 'Connected tools with saved versus new results explicit'),
], [1.7, 2.9, 2.15])
p('This is the reasoned decision path supported by the recorded studies. It is not a claim that every earlier prototype was part of one preplanned experiment. The project evolved. Rejected ideas, interrupted executions and valid negative findings remain part of its record.')
h('What each member must know', 2)
bullets([
 'Member 1 explains the application, the ten-view recognizer and why the large teacher stays out of deployment. Know why an input score is not disease certainty.',
 'Member 2 explains A, B, C and D, the fair comparison and the complete results. Know why the main gain is view guidance and why the pairing explanation remains open.',
 'Member 3 explains the follow-ups and Tomato limits, operates the image experiments, shows the unfavorable example and returns to the complete study.',
 'Everyone must explain the overall question, the data split roles, the difference between macro recall and accuracy, and the difference between a selected demo case and a benchmark.',
])
h('A simple rehearsal exercise', 2)
steps([
 'Close the script. Explain the project to a teammate in one minute using Chapter 1.',
 'Use one photograph to explain overview, details and equal fusion without saying any equations.',
 'Ask another member to describe exactly what B adds and what D disrupts.',
 'Point to the headline result, then name one harm and one unresolved question.',
 'Operate one saved experiment and say whether it is replay, a new model run or a what-if calculation.',
 'Rehearse the three-person presentation once with a clock. Adjust natural pauses and pointing; do not add fake loading or repeated clicks to fill time.',
])
remember('We built the system, tested the choices, kept the failures and bounded the conclusion.')
refs('S6', 'S17')

doc.add_page_break()
h('Appendix A Plain English glossary')
glossary = [
 ('Architecture', 'The model design and how its parts connect. A and B share the design but learn different weights.'),
 ('Weights', 'The numerical values learned during training. They stay fixed during ordinary demo inference.'),
 ('Encoder', 'The image reader that converts pixels into numerical features.'),
 ('Feature', 'A learned numerical description inside a model, before the final class answer.'),
 ('Classifier head', 'The part that turns features into a score for each class.'),
 ('Logit', 'A raw class score before softmax. It is not a probability.'),
 ('Softmax', 'A calculation that turns class scores into nonnegative values that add to one.'),
 ('Uncalibrated score', 'A model output that has not been validated as a frequency of being correct.'),
 ('Attention', 'Learned contribution weights. Here the detail weights add to one across views separately for each class.'),
 ('Pooling', 'Combining several feature or score values into one representation or score vector.'),
 ('Fusion', 'Combining the overview and detail branch outputs. The recorded main rule gives each half the weight.'),
 ('Teacher', 'A stronger model supplying guidance during student training. Here the Flowers teacher is DINOv2 plus a head.'),
 ('Student', 'The compact model that learns from labels and teacher targets, then runs without the teacher.'),
 ('Distillation', 'Training a student to match teacher output preferences as well as the real class labels.'),
 ('Loss', 'The training penalty that the optimizer tries to reduce. Lower loss is not automatically higher accuracy.'),
 ('Temperature', 'A distillation setting that softens score distributions for comparison. It is not physical heat.'),
 ('Optimizer', 'The update rule and its stored state used to change trainable weights.'),
 ('Batch', 'The group of training photographs used in one optimizer update.'),
 ('Epoch', 'One pass through the declared training photograph set.'),
 ('Seed', 'A setting governing random choices. The three seeds give three fitted versions, not three new datasets.'),
 ('Checkpoint', 'A saved model state. The selected checkpoint follows the fixed validation rule.'),
 ('Trainable', 'Allowed to change in training. A frozen component does not receive those updates.'),
 ('Validation', 'Development data used for declared setting or checkpoint selection.'),
 ('Held test', 'A population held from model-outcome development until the final frozen evaluation.'),
 ('Accuracy', 'Correct photographs divided by all evaluated photographs.'),
 ('Recall', 'Correctly recognized photographs of a class divided by all reference photographs of that class.'),
 ('Macro recall', 'The mean of the class recalls, giving each class equal weight.'),
 ('Percentage point', 'The difference between two percentages. A change from 80% to 85% is five percentage points.'),
 ('Correction', 'The new model is correct on a photo where its paired reference model was wrong.'),
 ('Regression', 'The new model is wrong on a photo where its paired reference model was correct.'),
 ('Ablation or control', 'A comparison that removes or disrupts a chosen component to examine its role.'),
 ('Bootstrap interval', 'A range estimated by repeatedly resampling the measured units under the declared analysis.'),
 ('Conditional interval', 'An interval whose meaning depends on fixed trained models and stated sampling assumptions.'),
 ('Data leakage', 'Information from evaluation or future outcomes improperly influencing learning or selection.'),
 ('Distribution shift', 'The inputs differ from the conditions where the model was trained or assessed.'),
 ('Closed set', 'The model must choose among its supported classes, even when the input does not belong to them.'),
 ('Abstention', 'A rule allowing a system to refuse an answer. LeafLab has no validated general refusal rule for this demo.'),
 ('Provenance', 'The recorded origin and identity of data, checkpoints, settings and outputs.'),
 ('Replay', 'Reading or animating a completed recorded result without running the model again.'),
 ('What if', 'A clearly labeled calculation or hypothetical change, not a new measured training benefit.'),
]
for term, meaning in glossary:
    par = p('')
    par.add_run(term + '. ').bold = True
    par.add_run(meaning)

doc.add_page_break()
h('Appendix B Questions everyone should practise')
questions = [
 ('What did we actually contribute', 'A working compact recognition pipeline, controlled teaching comparisons, complete gains and harms, reproducible records and an inspectable image demo. Existing architectures and distillation ideas keep their original attribution. We do not claim that every component is a new invention.'),
 ('Why not use DINO directly if it is stronger', 'That is a valid system option. Our research asks what guidance can transfer into the small deployed student. It does not establish that the student beats DINO, and the teacher was not a fifth final-test arm.'),
 ('Why use Flowers in a plant disease project', 'Tomato supplies the practical application. Flowers supplies the fixed, larger teaching benchmark after repeated Tomato development. We explicitly keep flower recognition and disease recognition conclusions separate.'),
 ('Does A have no teacher', 'A already uses labels and global teacher guidance. B adds matched-view guidance. All four main recipes already use the same ten student views.'),
 ('What is the difference between B and C', 'B matches each teacher view. C also matches how class scores change from overview to detail. The extra term gives a smaller gain than B\'s main contribution.'),
 ('Why is the disrupted control still so good', 'D keeps B\'s correctly matched guidance and disrupts only the extra relative pairing. The small C minus D difference leaves that pairing explanation unresolved. It does not make B\'s result disappear.'),
 ('Does ninety one percent mean overall accuracy', 'Our headline is mean macro recall on the official Flowers test. B\'s overall accuracy is 88.9792%. Test class sizes differ, so the two metrics answer different questions.'),
 ('Why is the gain four point four instead of four point three nine', 'We calculate the exact difference first and round afterward. The two displayed endpoint percentages have already been rounded.'),
 ('Did the adaptive model get zero correct', 'No. The near-zero number counts interaction-qualified episodes. Fixed recognition means were around 91%. The adaptive claim failed because its measurement and benefit requirements were not met.'),
 ('Did the feature transfer repair work', 'It did not establish an improvement over C in its separate exposed-validation experiment. F was B plus features, and its three paired seed differences against C were negative. We did not replace the demo model.'),
 ('Why can background predict a disease', 'The Tomato classifier has only three disease choices and no validated rejection path. Background or an uninformative crop can still receive one of those labels. A high score does not certify that the input is suitable.'),
 ('Does a changed crop prove the model saw the sick part', 'No. It shows sensitivity to changed pixels. Crop-level truth is generally unknown, and cropping can alter background, scale and context together.'),
 ('Are the favorable demo examples cherry picked', 'The two main Flowers examples are deliberately selected to show a correction and a regression. We identify them as examples and return to the complete test, all classes and all three seeds for the research claim. Arbitrary reference-library selection broadens the demonstration, not the benchmark.'),
 ('Are the visual maps explanations of attention', 'No. Scanner measures responses after covering inputs. The input inspector shows actual captures. The interface does not invent attention weights or per-tile predictions that were not retained.'),
 ('Do we need more training before presenting', 'Not to present the existing studies and operate completed results. New claims about independent Tomato reliability, refusal or a successor teaching method need separately designed evidence. Training should follow a diagnosed problem, not a wish for a more flattering chart.'),
]
for question, answer in questions:
    h(question, 2); p(answer)

doc.add_page_break()
h('Appendix C Research record index')
p('The retained catalogue has 38 entries. Its order is a navigation order, not a claim that every record is a separate experiment or a strict chronological timeline. Some entries describe analyses, runtime checks or failed executions. Completed means work finished; it does not mean the scientific hypothesis succeeded. S3 is the index authority.')
catalog = json.loads((REPO / SOURCES['S3'][1]).read_text())
assert len(catalog['studies']) == 38
status_words = {
 'completed_descriptive':'Completed descriptive record',
 'completed_negative':'Completed negative finding',
 'completed_mixed':'Completed mixed finding',
 'completed_positive':'Completed positive finding',
 'failed_attempt':'Failed execution preserved',
 'resolved':'Engineering mismatch resolved',
}
for n, study in enumerate(catalog['studies'], 1):
    # Keep register identities in plain language while avoiding confusing label
    # reuse in the teaching explanation. Original catalogue bytes are not edited.
    title = study['title'].replace('—', '-').replace('–', '-')
    par = p('')
    par.add_run(f'{n}. {title}. ').bold = True
    par.add_run(status_words[study['status']] + '. ' + study['claim'].replace('—','-').replace('–','-'))
h('Later or separately recorded work', 2)
bullets([
 'The feature-transfer experiment completed after this 38-entry catalogue and is recorded separately in S11. It did not demonstrate the proposed repair over C.',
 'The small public Tomato screen and twelve-photo background demonstration are separate evidence populations summarized in S12. They are not extra independent confirmation of the historical 138-photo result.',
 'The current Keep and Remove, Scanner and Zoom workshop work is documented in S13 and S14. Those are measured input-sensitivity tools and software checks, not new training gains.',
 'The fifty-slide presentation and three simple member scripts are documented in S17. They communicate the research; they do not add experiments.',
])

doc.add_page_break()
h('Appendix D Sources and where to look next')
p('The paths below are relative to the LeafLab repository. Use the named report for exact settings, all seed values, original limitations and the linked retained evidence. Older setup and historical reports describe their own dated build, not automatic availability on a teammate\'s machine. The current project status and unified team guide identify the newer demo paths. Model weights, private sessions and large result archives stay outside Git.')
for sid, (label, filename) in SOURCES.items():
    par = p(f'{sid}  {label}')
    par.runs[0].bold = True
    par.paragraph_format.keep_with_next = True
    par = p(filename)
    par.paragraph_format.space_after = Pt(7)
    for run in par.runs: run.font.size = Pt(9)
p('For a first team discussion, use Chapters 1, 7, 10, 12 and 17. If a member can explain those without reading, then answer the questions in Appendix B. The remaining chapters explain why the project took this path and prevent misleading shortcuts during the presentation.')


def main():
    BUILD.mkdir(parents=True, exist_ok=True)
    output = BUILD / (NAME + '.docx')
    doc.save(output)
    texts = [par.text for par in doc.paragraphs]
    for t in doc.tables:
        texts.extend(cell.text for row in t.rows for cell in row.cells)
    all_text = '\n'.join(texts)
    for value in ['86.8187%', '91.2143%', '91.6900%', '91.5136%', '1,182', '417', '1,020', '6,149', '-0.457516']:
        assert value in all_text, value
    assert len([par for par in doc.paragraphs if par.style.name == 'Heading 1']) == 22
    assert all(not re.search(r'\b(TODO|TBD|Lorem ipsum)\b', text) for text in texts)
    source_records=[]
    for sid, (label, filename) in SOURCES.items():
        source = REPO / filename
        payload = source.read_bytes()
        source_records.append({'id':sid, 'label':label, 'path':filename, 'bytes':len(payload), 'sha256':hashlib.sha256(payload).hexdigest()})
    manifest = {'date':'2026-10-31','title':doc.core_properties.title,'candidate':str(output),'bytes':output.stat().st_size,'sha256':hashlib.sha256(output.read_bytes()).hexdigest(),'words':len(all_text.split()),'mainChapters':18,'appendices':4,'catalogRecords':38,'tables':len(doc.tables),'sources':source_records,'scope':'Documentation only. No demo, slides, model, dataset, result, training, inference, service, provider, Git publication or browser state changed.'}
    (ROOT / 'source-and-content-check.json').write_text(json.dumps(manifest, indent=2))
    print(json.dumps({key:value for key,value in manifest.items() if key!='sources'}))

if __name__ == '__main__': main()
