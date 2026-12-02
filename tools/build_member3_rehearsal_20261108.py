"""Member 3 only: browser-verified rehearsal documents, no app/model/deck writes."""
from pathlib import Path
from html import escape
import hashlib
import json
import re
import shutil
import zipfile

from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (
    BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer, Table, TableStyle,
    Image, PageBreak, KeepTogether,
)
from PIL import Image as PILImage
from pypdf import PdfReader

REPO = Path(__file__).resolve().parents[1]
PACK = Path('/Users/virayatta/Downloads/LeafLab_Member_3_Rehearsal_2026-11-08')
OUT = REPO / 'output/pdf/LeafLab_Member_3_Rehearsal_2026-11-08'
FONTS = Path('/Users/virayatta/Downloads/LeafLab_Final_Team_Pack_2026-11-06/Fonts')
URL = 'http://127.0.0.1:53800/flower-lab#opening'
DATE = '8 NOVEMBER 2026'
INK, PAPER, GREEN, PURPLE, RUST = map(colors.HexColor, ['#173F33', '#FAF9F4', '#E6EDE3', '#EDE5F3', '#AD5138'])
LINE = colors.HexColor('#CCD5C8')
MUTED = colors.HexColor('#53675E')
W, H = A4
MARGIN = 43
CONTENT_W = W - 2 * MARGIN

SCRIPT = {
    'slide29': "These follow-up checks used validation photos we had already examined. They have a different role from our official test. The test is our main evidence. Now I’ll show how the two trained students respond when we change what they see.",
    'opening': "The slide shows an earlier example. Here I’ll use our bird-of-paradise upload. A has ordinary teaching; B has view-matched teaching. These are real saved responses from our trained models. A says Purple Coneflower; B says Bird of Paradise. The teacher is not running.",
    'zoom': "I’ll compare saved views at the same centre. At eighty percent, A changes its label, and both say Bird of Paradise. At twenty percent, the labels stay the same, but B’s score falls. Closer is not always better. These are model scores, not certainty.",
    'inspect': "Now I’ll return to the whole image and pull apart its answer. Both students received one overview and nine detail crops. Selecting a tile shows its exact location, not a new prediction. For A, the overview and pooled details disagree. For B, they give the same top label.",
    'calculate': "This slider only recombines saved branch scores. At one hundred percent overview, A changes to Bird of Paradise. I haven’t retrained or rerun the model. I’ll reset to fifty-fifty, the real model setting. This helps us inspect the calculation; it does not prove a better model.",
    'study': "This selected photo is an illustration, not our test result. Across the full test and three training seeds, view-matched teaching gained four point four percentage points in mean macro recall. It also introduced some mistakes. That is why we show both gains and harms. Let’s return to our conclusions.",
    'slide31': "Our strongest result is the benefit of added view guidance. The relative-pairing explanation is still unresolved. The demo helps us inspect responses, but it cannot measure accuracy from one photo. The scores are not certainty, and unfamiliar-input rejection has not been validated.",
    'slide32': "This water lily is a separate saved test example. Our main conclusion comes from the complete test: better teaching improved the same compact student. The teacher is needed during training, not deployment. Thank you.",
    'fallback': "These screenshots show responses recorded earlier. Changing the crop changes the scores, and A’s top label changes in this example. The branch view shows what each part returned. This is an illustration. The complete test, not this selected photo, supports our research conclusion.",
    'optional': "Here is a second photo. Both students keep the Passion Flower label when we cover different areas. A has the higher score in every recorded position. A higher score does not prove better accuracy. This example reminds us that B does not have to score higher on every image.",
    'live': "This is a new request, so both trained students will process the edited image on this laptop. The teacher is not involved. We are not training anything. I’ll wait for the completed image and both answers before interpreting the result.",
}

def words(text):
    return len(re.findall(r"\b[\w]+(?:[’'-][\w]+)*\b", text))

def t(text): return ('body', text)
def note(text): return ('note', text)
def say(key): return ('say', SCRIPT[key])
def sub(text): return ('sub', text)
def steps(*items): return ('steps', list(items))
def table(head, rows, widths=None): return ('table', (head, rows, widths))
def shot(name, caption): return ('image', (name, caption))

SCRIPT_PAGES = [
    ('Your one-page cue card', 'MEMBER 3 / KEEP THIS BESIDE THE LAPTOP', [
        t('Your job: connect the measured study to a visible image experiment, then close the talk. Do not tour every tool. Four memory cues: COMPARE → CHANGE → PULL APART → STUDY.'),
        table(['Total talk clock', 'Your action'], [
            ['13:30–14:00', 'Slide 29: separate follow-ups from the official test.'],
            ['14:00–18:00', 'Slide 30 → Flower Lab → finish the four-minute demo.'],
            ['18:00–18:30', 'Return to slide 31: what the evidence supports.'],
            ['18:30–19:00', 'Slide 32: compact deployment. Thank the audience.'],
        ], [112, 397]),
        note('These are rehearsal targets, not a timed human performance. The team target remains 19:00, leaving two minutes below 21:00. Do not use that buffer to add a second demo.'),
        sub('The five moves inside the demo'),
        table(['Demo clock', 'Move', 'Remember'], [
            ['0:00–0:35', 'Whole image', 'A and B give different labels.'],
            ['0:35–1:25', '80%, then 20%', 'Scores change; closer is not always better.'],
            ['1:25–2:15', 'Whole → Pull apart → Detail 5', 'Actual pixels; overview versus pooled details.'],
            ['2:15–3:05', 'Overview 100% → Reset 50/50', 'What-if arithmetic, not a repaired model.'],
            ['3:05–4:00', 'Whole study → slide 31', 'One example illustrates; the full test measures.'],
        ], [83, 199, 227]),
        sub('Before you start'),
        t('Preload the centred Zoom Ladder, then select Whole-image PNG control. Check 447 × 447 px, request 8ee02682, A Purple Coneflower 49.38%, B Bird Of Paradise 97.37%. Keep the browser and slide 30 ready. Read the Guide once before rehearsing.'),
        note('If late: skip the calculator at demo 2:30 (total 16:30). At demo 3:05 go to Whole study. At demo 4:00 return to slide 31 even if an action is unfinished. A shorter clear demo is better than rushing.'),
    ]),
    ('Begin, then change the view', 'READ ONLY THE GREEN “SAY” BOXES ALOUD', [
        sub('Slide 29 / 13:30–14:00 / “Separate evidence”'),
        say('slide29'),
        note('Point to the follow-up table, but do not explain each earlier study again. Advance to slide 30.'),
        sub('Slide 30 + demo 0:00–0:35 / “Same two students”'),
        t('Switch to the prepared browser. Slide 30 uses the earlier Passion Flower example; your first sentence explains why the app shows a different photo. Point to A17 and B17, then their top labels.'),
        say('opening'),
        sub('Demo 0:35–1:25 / “Closer is not always better”'),
        t('In Zoom Ladder outcomes, select 80% side crop. Let the image and both answers settle. Then select 20% side crop. If the card is off-screen, scroll the strip horizontally. Keep Follow one class set to Bird Of Paradise.'),
        say('zoom'),
        note('Expected: 80% gives A 97.95%, B 99.13%; 20% gives A 54.19%, B 93.18%, all for Bird Of Paradise. Do not read every decimal. Say “about 99 to 93” for B if useful. The 80% and 20% labels describe crop side length, not confidence.'),
    ]),
    ('Show the calculation, then the evidence', 'DEMO CONTINUES / NO NEW MODEL RUNS', [
        sub('Demo 1:25–2:15 / “Where did the answer come from?”'),
        t('Select Whole-image PNG control before opening Pull apart this answer. Click Detail 5 once. Point at the linked rectangle. Scroll to the two branch summaries.'),
        say('inspect'),
        sub('Demo 2:15–3:05 / “What-if, not a new model”'),
        t('Scroll to What if the overview had more say? Drag the slider fully right to Overview 100%. Show A changing in the calculator. Then click Reset to deployed 50/50. Do not leave the slider at 100%.'),
        say('calculate'),
        sub('Demo 3:05–4:00 / “Whole study, not one photo”'),
        t('Scroll back to the page header and click Whole study once. You do not need to close Pull apart first. Wait for the section to appear, then point to +4.40 pp and both error counts. Return to PowerPoint at slide 30 and advance once to slide 31.'),
        say('study'),
        note('The whole-study counts are 1,182 corrections and 417 regressions across 18,447 seed-photo outcomes: the same 6,149 photos repeated across three fitted seeds. They are not counts of unique corrected photographs.'),
    ]),
    ('Close clearly, without overclaiming', 'SLIDES 31–32 / FINISH AT ABOUT 19:00', [
        sub('Slide 31 / 18:00–18:30 / “What we can claim”'),
        say('slide31'),
        note('Point to the evidence table. Do not say the calculator fixed A or that the live photo proves the overall gain. The complete test supports B versus A; C versus D leaves the pairing explanation unresolved.'),
        sub('Slide 32 / 18:30–19:00 / “Better teaching, compact deployment”'),
        say('slide32'),
        note('The water lily is the separate saved official-test example actually printed on slide 32. Do not describe it as your uploaded bird-of-paradise photo.'),
        sub('If the app or exact saved record is unavailable'),
        t('Do not troubleshoot on stage. Open the Step-by-Step Guide PDF at page 3, use the screenshots on pages 3–7, then return to slides 31–32. Say explicitly that these are screenshots.'),
        say('fallback'),
        sub('Three short answers worth remembering'),
        table(['Question', 'Answer'], [
            ['Are these real models?', 'Yes. Two trained Compact102 students, A17 and B17. The main route loads their previously completed CPU responses.'],
            ['Did the slider run a model?', 'No. It only recombines stored overview and pooled-detail scores.'],
            ['Why not use this photo as proof?', 'It is a selected example with no independently verified reference label. The official test supplies the research evidence.'],
        ], [135, 374]),
    ]),
]

GUIDE_PAGES = [
    ('The route you will actually perform', 'MEMBER 3 / STEP-BY-STEP DEMO GUIDE', [
        t('One photo, two trained students, three useful interactions. The demo shows how changed input and branch combination affect individual answers. The full test establishes the average teaching benefit. Keep those two jobs separate.'),
        ('flow', ['COMPARE\nWhole image', 'CHANGE\n80% → 20%', 'PULL APART\nInputs + branches', 'STUDY\nAll test results']),
        table(['Cue', 'What the audience learns', 'Your visible action'], [
            ['Compare', 'The same input can produce different answers after different teaching.', 'Point to A17 and B17.'],
            ['Change', 'Cropping can change a label or score. Tighter is not automatically better.', 'Select two saved zoom levels.'],
            ['Pull apart', 'The recognizer combines an overview with pooled details.', 'Select Detail 5; move and reset the calculator.'],
            ['Study', 'A selected example cannot establish general improvement.', 'Show the complete study and its regressions.'],
        ], [77, 257, 175]),
        sub('Where you enter and leave the presentation'),
        t('You begin at slide 29. Slide 30 is the switch to the browser, not the end of the slides. Return to slide 31 and finish on slide 32. Members 1 and 2 keep their current parts.'),
        table(['Total clock', 'Member 3'], [['13:30', 'Slide 29 begins'], ['14:00', 'Slide 30 and four-minute demonstration begin'], ['18:00', 'Return to slide 31'], ['19:00', 'Finish slide 32 and the talk']], [110,399]),
        note('This guide replaces the older Member 3 Passion Flower-only route. Slide 30 itself is unchanged and still shows that earlier example. Say the transition in the script; do not pretend the slide photo and uploaded photo are identical.'),
    ]),
    ('Prepare privately before the audience arrives', 'SETUP / DO NOT SPEND YOUR DEMO TIME HERE', [
        steps(
            'On the configured presentation Mac, open “Open LeafLab Flower Lab.command” from Downloads. Let its readiness check finish. Then open the exact opening link below in your rehearsal tab.',
            'Check the source is Bird Of Paradise, with the orange flower photograph. Do not use Random training photo. Keep all other browser tabs and their drafts untouched.',
            'Click Zoom Ladder, then Centre focus. This is a draft, not a new prediction. The action should say Load saved result with 0 new inputs. If it says Run, stop and recheck the source and centre rather than submitting.',
            'Click Load saved result once. Wait for “Exact saved comparison loaded. 0 new inputs; no models ran.” Loading selects the last 20% crop; that is expected.',
            'In Zoom Ladder outcomes, select Whole-image PNG control. Check request 8ee02682 and 447 × 447 px. Confirm A Purple Coneflower 49.38% and B Bird Of Paradise 97.37%.',
            'Set Follow one class to Bird Of Paradise. Confirm all five outcomes are present. Close Pull apart and Whole study if open. Start at the photo and answer cards, not a draft.',
            'Preopen this Guide PDF at page 3 as the fallback. Leave PowerPoint ready at slide 30. Practise switching to the browser and returning to the same slide; advance only once to slide 31.',
        ),
        ('link', URL),
        sub('Three screen states you must distinguish'),
        table(['What you see', 'What it means'], [
            ['Draft / Run … A + B', 'Edited pixels have not been measured. Old answers are still attached to their old input.'],
            ['Load saved result / 0 new inputs', 'An exact completed response already exists. Loading does not run the models.'],
            ['Completed input / Recorded CPU result', 'The stage image and answers belong to that recorded request. This is the state to explain.'],
        ], [183,326]),
        note('Use 100% browser zoom first. If text is too small on the projector, enlarge it and rehearse again; do not shrink the whole interface merely to show more controls. Horizontal scrolling within the outcome strip is intentional. This local link and launcher require the configured laptop; the ZIP is not a portable model installation.'),
    ]),
    ('1 / Compare the whole photograph', 'DEMO 0:00–0:35 / TOTAL 14:00–14:35', [
        shot('01-opening.png', 'The prepared opening: actual completed pixels on the left; both recorded answers on the right.'),
        steps('At slide 30, switch to the prepared browser.', 'Point to Ordinary teaching · A17, then View-matched teaching · B17. Point to the two labels before discussing their scores.'),
        say('opening'),
        note('Check: Whole-image PNG / 447 × 447 px / request 8ee02682. A: Purple Coneflower 49.38%; B: Bird Of Paradise 97.37%. These top scores refer to different classes. The same-class Bird Of Paradise scores below are A 46.58% and B 97.37%. Do not call either score confidence or accuracy.'),
    ]),
    ('2 / Change the view, not the weights', 'DEMO 0:35–1:25 / TOTAL 14:35–15:25', [
        shot('02-zoom-80.png', '80% crop selected. The exact crop, request and both model answers are linked.'),
        steps('In Zoom Ladder outcomes under the photo, click 80% side crop. Wait for both answer cards to update.', 'Then click 20% side crop. Scroll the outcome strip sideways if necessary. The image becomes a much tighter crop; both labels remain Bird Of Paradise.'),
        say('zoom'),
        table(['View', 'A17: Bird Of Paradise', 'B17: Bird Of Paradise'], [['80% side crop', '97.95%', '99.13%'], ['20% side crop', '54.19%', '93.18%']], [169,170,170]),
        note('The screenshot shows the 80% step. The 20% screenshot is included separately in Screenshots/03-zoom-20.png. Eighty percent means side length, not area or certainty. No new response is requested by selecting a measured outcome.'),
    ]),
    ('3 / Follow the pixels into the answer', 'DEMO 1:25–2:15 / TOTAL 15:25–16:15', [
        shot('04-pull-apart.png', 'Detail 5 is selected: the centre tile and its exact rectangle are visibly linked.'),
        steps('First select Whole-image PNG control in the outcome strip. Confirm request 8ee02682. Otherwise you would inspect the tight crop instead of the whole image.', 'Click Pull apart this answer. Click Detail 5 once. Do not drag the tiles; this control selects a recorded input.', 'Point to the rectangle, then scroll down to the A17 and B17 branch summaries.'),
        say('inspect'),
        note('Detail 5 bounds: [111, 111, 336, 336] on the 447 × 447 whole input. The actual model capture is resized to 224 × 224. There is one overview plus nine details. The nine detail logits are learned-weight pooled before Softmax; they are not nine independent displayed predictions.'),
    ]),
    ('4 / Make the combination visible', 'DEMO 2:15–3:05 / TOTAL 16:15–17:05', [
        shot('05-what-if-overview.png', 'Overview 100% is a clearly labelled stored-score calculation, not the deployed result.'),
        steps('Scroll to What if the overview had more say? Drag the slider fully right until Overview reads 100% and Pooled details reads 0%.', 'Point to A changing from Purple Coneflower to Bird Of Paradise inside the calculator.', 'Click Reset to deployed 50/50. Confirm the calculator returns to A Purple Coneflower 49.38% and B Bird Of Paradise 97.37%.'),
        say('calculate'),
        note('At 100%, calculator scores are A 92.89% and B 95.11%, both Bird Of Paradise. The main recorded cards stay A Purple Coneflower 49.38% and B Bird Of Paradise 97.37%. This intentional difference is not a bug: one is a what-if calculation and the other is the measured deployment result. Do not call it a model fix.'),
    ]),
    ('5 / Return to the complete evidence', 'DEMO 3:05–4:00 / TOTAL 17:05–18:00', [
        shot('06-whole-study.png', 'Complete test results, including both corrections and regressions. This is separate from the uploaded photo.'),
        steps('Scroll back to the page header and click Whole study once. You do not need to close Pull apart first.', 'Wait for the reveal to settle. Point first to +4.40 pp, then to corrections and regressions. Do not read every row.', 'Switch back to PowerPoint. You left it on slide 30; advance once to slide 31. Finish with slide 32 using the Script PDF.'),
        say('study'),
        note('86.82% and 91.21% are three-seed mean macro recall, not this photo’s scores. +4.40 pp is independently rounded from unrounded means. Counts: 1,182 corrections, 417 regressions; 18,447 seed-photo outcomes from 6,149 photos × 3 fitted seeds. No new gain was measured in this demonstration.'),
    ]),
    ('Your complete result answer key', 'REFERENCE / DO NOT READ THIS WHOLE PAGE ALOUD', [
        t('The opening was deliberately selected because its two answers differ clearly. All five centred zoom outcomes stay visible; do not present only the strongest crop. A selected demo example is not an unbiased evaluation.'),
        table(['Input', 'A17 top label / score', 'B17 top label / score'], [
            ['Whole, 447 × 447', 'Purple Coneflower / 49.38%', 'Bird Of Paradise / 97.37%'],
            ['80%, 358 × 358', 'Bird Of Paradise / 97.95%', 'Bird Of Paradise / 99.13%'],
            ['60%, 268 × 268', 'Bird Of Paradise / 99.99%', 'Bird Of Paradise / 99.54%'],
            ['40%, 179 × 179', 'Bird Of Paradise / 54.13%', 'Bird Of Paradise / 99.21%'],
            ['20%, 89 × 89', 'Bird Of Paradise / 54.19%', 'Bird Of Paradise / 93.18%'],
        ], [132,189,188]),
        note('These are raw class scores expressed as percentages. The app has no independently verified reference label for this upload or its crops. “B is correct” is therefore stronger than this record supports. Say “B predicts Bird Of Paradise.”'),
        sub('Whole-image branch outputs'),
        table(['Stored branch', 'A17', 'B17'], [
            ['Overview', 'Bird Of Paradise / 92.89%', 'Bird Of Paradise / 95.11%'],
            ['Pooled details', 'Purple Coneflower / 98.74%', 'Bird Of Paradise / 99.62%'],
            ['Deployed 50/50', 'Purple Coneflower / 49.38%', 'Bird Of Paradise / 97.37%'],
        ], [132,189,188]),
        sub('Useful distinctions'),
        steps('A17 and B17 are two fixed Compact102 / MobileNetV3 Small students. “17” is the training seed, not a model version or 17-class task. They use the same 102-class map and ten-view input procedure, with separately learned weights.', 'DINOv2 supplied training guidance. It does not run during this demo. The main route loads existing CPU responses; it does not train or rerun either student.', 'Selecting Detail 5 displays a capture and geometry. Moving the branch slider changes arithmetic. Neither operation establishes a causal explanation or better test accuracy.'),
    ]),
    ('Optional second photo: position, not scale', 'ONLY AFTER SLIDE 32 / NOT INSIDE THE FOUR-MINUTE ROUTE', [
        shot('07-optional-scanner.png', 'Your images-3.jpeg upload. The centre window is covered; the model still chooses among 102 classes.'),
        steps('Click Change photo. Search images-3. Select images-3.jpeg, the purple Passion Flower photo.', 'Click Region Scanner. Verify Load saved result and 0 new inputs, then load. All nine recorded positions appear.', 'Set Follow one class to Passion Flower. It may initially show Pink Primrose after changing photos; that is just the selected comparison class, not the prediction.', 'Select Row 2, column 2, then Row 3, column 2. If useful, click Compare pixels and move its divider; click Back to saved input when finished.'),
        say('optional'),
        note('Centre window: A 91.29%, B 89.77%. Bottom-middle window: A 52.35%, B 48.08%. Both top labels are Passion Flower in all nine positions. This contrasts with the opening without claiming either model is universally better. Do not add this path when the talk is already near 21 minutes.'),
    ]),
    ('If asked for a new live image experiment', 'OPTIONAL Q&A / OUTCOMES ARE NOT SCRIPTED', [
        t('The timed route is transparent saved-response inspection. If a judge asks whether the local models really run, use a separate Q&A tab on the configured laptop. Keep the prepared presentation tab intact. Do not promise a particular answer or latency.'),
        steps('Click Upload photo. Choose a JPEG or PNG up to 8 MiB that you have permission to display. Keep the private file picker off the projected screen.', 'Wait for the uploaded photo. Check the title and pixels. A preview alone is not a completed result.', 'For a new whole photo, read the action and number of new paired inputs. The system may also establish an original/control record. For a familiar photo, use Crop to draw one new valid region, at least 32 × 32 pixels.', 'Only click Run if you intend a new request and both A + B are named. If it says Load saved result, that exact response already exists; describe it as a load.', 'Click once. While running, old answers still belong to their prior input. Wait until the new exact completed input and both model answers appear.', 'Interpret what actually appears. Do not force a label change, repeat requests to find a nicer answer, or call an unknown upload a verified test example.'),
        say('live'),
        sub('If it does not finish promptly'),
        t('Say: “This request is still running, so I will keep its result separate and return to our completed example.” Do not resubmit the same request. Use the prepared tab or the PDF; resolve the existing request after the talk.'),
        note('This new-live Q&A procedure was not executed during this Member 3 document review. The browser rehearsal used existing responses only. Main-route reproduction does not require spare paired-test allowance or a fresh inference request.'),
    ]),
    ('Recovery, questions and final rehearsal', 'KEEP YOUR EXPLANATION SHORT AND YOUR STATE CLEAR', [
        table(['What happens', 'What you do and say'], [
            ['The crop changes but scores do not', 'You are probably editing a draft. Say “This is only the proposed input.” Use Show completed input on the stage, or deliberately Load the exact saved plan.'],
            ['The result looks wrong for the large image', 'Stop interpreting. Check request, dimensions and the completed-input thumbnail. Return to Whole-image PNG control / 8ee02682. Never treat stale answers as a new result.'],
            ['An outcome card is off-screen', 'Scroll the horizontal strip beneath the image. Do not click a different tool to find it.'],
            ['A tile click does not change the score', 'That is expected: Detail 5 selects input geometry, not a separate prediction. Explain the rectangle.'],
            ['The calculator differs from the main answer', 'That is expected at a non-50/50 balance. It is labelled what-if. Reset to deployed 50/50.'],
            ['Whole study fades briefly', 'Wait for the short reveal to settle before pointing or taking a screenshot. Click once, not repeatedly.'],
            ['Missing record / unavailable app', 'Switch to this Guide PDF, page 3. Say “These screenshots show responses recorded earlier.” Continue through pages 3–7, then slides 31–32.'],
        ], [157,352]),
        sub('Questions you may hear'),
        t('<b>Why CPU?</b> The compact students can run locally on CPU; no rented GPU or teacher is needed for this demonstration. Loading a saved response runs neither model.'),
        t('<b>Why choose this example?</b> It makes the difference easy to inspect. We disclose that selection, show the other zoom outcomes, and use the complete official test for general claims.'),
        t('<b>Does a 99% score mean 99% accuracy?</b> No. It is an uncalibrated model class score. Accuracy and macro recall need labelled evaluation data.'),
        t('<b>Did the slider repair the model?</b> No. It is a stored-score what-if. We have not validated that alternative on the full test.'),
        note('Final practice: do three complete runs with your own stopwatch. First rehearse the clicks silently, then add the Say passages, then practise the slide-30 switch and slide-31 return with the team. The browser checks cannot replace a physical projector test or measured human rehearsal.'),
    ]),
]


def setup_fonts():
    for name, filename in [('Body','InstrumentSans-Regular.ttf'),('Bold','InstrumentSans-Bold.ttf'),('Head','InstrumentSerif-Regular.ttf')]:
        pdfmetrics.registerFont(TTFont(name, str(FONTS / filename)))
    pdfmetrics.registerFontFamily('Body',normal='Body',bold='Bold',italic='Body',boldItalic='Bold')

STYLE = {}
def styles():
    for name, font, size, leading, color in [
        ('body','Body',11,15,INK),('note','Body',9.5,13,MUTED),
        ('say','Body',14,19,INK),('sub','Bold',12.3,16,INK),
        ('title','Head',31,33,INK),('kicker','Bold',8.5,11,MUTED),
        ('table','Body',9.6,12.5,INK),('thead','Bold',9.6,12.5,INK),
        ('flow','Bold',10.5,14,INK),
    ]:
        STYLE[name] = ParagraphStyle(name,fontName=font,fontSize=size,leading=leading,textColor=color,spaceAfter=8)

def para(text, style='body'):
    # Only intentional <b> tags survive; supplied prose never contains raw HTML URLs.
    text = text.replace('–','-').replace('—','-').replace('‑','-')
    # The supplied Instrument Sans lacks these arrow glyphs. Use readable text,
    # not missing-glyph squares; screenshots retain the actual interface icons.
    text = text.replace('→',' > ').replace('↗','').replace('↑','').replace('↔',' / ')
    safe = escape(text).replace('&lt;b&gt;','<b>').replace('&lt;/b&gt;','</b>')
    return Paragraph(safe.replace('\n','<br/>'),STYLE[style])

def panel(text, kind='note'):
    content=[]
    if kind=='say': content.append(para('SAY','kicker'))
    content.append(para(text,kind))
    box=Table([[content]],colWidths=[CONTENT_W])
    box.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),GREEN if kind=='say' else colors.HexColor('#F0F0E8')),
      ('BOX',(0,0),(-1,-1),.4,LINE),('LEFTPADDING',(0,0),(-1,-1),11),('RIGHTPADDING',(0,0),(-1,-1),11),
      ('TOPPADDING',(0,0),(-1,-1),9),('BOTTOMPADDING',(0,0),(-1,-1),3)]))
    return [box,Spacer(1,10)]

def make_table(payload):
    headers,rows,widths=payload
    widths=[w*CONTENT_W/sum(widths) for w in widths] if widths else [CONTENT_W/len(headers)]*len(headers)
    data=[[para(x,'thead') for x in headers]]+[[para(str(x),'table') for x in r] for r in rows]
    tab=Table(data,colWidths=widths,repeatRows=1,hAlign='LEFT')
    tab.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),GREEN),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,PAPER]),
       ('LINEBELOW',(0,0),(-1,0),.8,INK),('LINEBELOW',(0,1),(-1,-1),.35,LINE),('VALIGN',(0,0),(-1,-1),'TOP'),
       ('LEFTPADDING',(0,0),(-1,-1),8),('RIGHTPADDING',(0,0),(-1,-1),8),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),3)]))
    return [tab,Spacer(1,10)]

class Doc(BaseDocTemplate):
    def afterFlowable(self,f):
        if getattr(f,'is_page_title',False):
            self.canv.bookmarkPage(f.key)
            self.canv.addOutlineEntry(f.plain_title,f.key,level=0,closed=False)

def page_frame(c,doc):
    c.saveState();c.setFillColor(PAPER);c.rect(0,0,W,H,fill=1,stroke=0)
    c.setStrokeColor(LINE);c.setLineWidth(.6);c.line(MARGIN,H-34,W-MARGIN,H-34)
    c.setFont('Bold',8);c.setFillColor(INK);c.drawString(MARGIN,H-25,'LEAFLAB  /  MEMBER 3')
    c.setFont('Body',8);c.drawRightString(W-MARGIN,H-25,DATE)
    c.line(MARGIN,34,W-MARGIN,34);c.setFillColor(MUTED)
    c.drawString(MARGIN,22,doc.footer_label)
    c.drawRightString(W-MARGIN,22,f'{doc.page}')
    c.restoreState()

def build_pdf(path,pages,label):
    story=[]
    for n,(title,kicker,blocks) in enumerate(pages):
        while story and isinstance(story[-1],Spacer): story.pop()
        if n:story.append(PageBreak())
        story.append(para(kicker,'kicker'))
        heading=para(title,'title');heading.is_page_title=True;heading.key='page'+str(n+1);heading.plain_title=title
        story.extend([heading,Spacer(1,7)])
        for kind,value in blocks:
            if kind in ['body','sub']:story.append(para(value,kind))
            elif kind in ['note','say']:story.extend(panel(value,kind))
            elif kind=='steps':
                for i,item in enumerate(value,1):story.append(para(f'<b>{i}.</b> {item}'))
            elif kind=='table':story.extend(make_table(value))
            elif kind=='image':
                name,caption=value;file=PACK/'Screenshots'/name
                with PILImage.open(file) as im:iw,ih=im.size
                story.extend([Image(str(file),width=CONTENT_W,height=CONTENT_W*ih/iw),Spacer(1,5),para(caption,'note')])
            elif kind=='link':
                story.append(Paragraph(f'<link href="{escape(value,quote=True)}" color="#173F33"><u>{escape(value)}</u></link>',STYLE['body']))
            elif kind=='flow':
                cells=[]
                for i,item in enumerate(value):
                    if i: cells.append(para('→','flow'))
                    cells.append(para(item,'flow'))
                widths=[(CONTENT_W-48)/4 if i%2==0 else 16 for i in range(7)]
                tab=Table([cells],colWidths=widths)
                settings=[('VALIGN',(0,0),(-1,-1),'MIDDLE'),('TOPPADDING',(0,0),(-1,-1),12),('BOTTOMPADDING',(0,0),(-1,-1),10)]
                for i in [0,2,4,6]:settings.append(('BACKGROUND',(i,0),(i,0),PURPLE if i==4 else GREEN))
                tab.setStyle(TableStyle(settings));story.extend([tab,Spacer(1,14)])
    while story and isinstance(story[-1],Spacer): story.pop()
    doc=Doc(str(path),pagesize=A4,title=label,author='LeafLab',subject='Browser-verified Member 3 rehearsal; existing results only')
    doc.footer_label=label
    frame=Frame(MARGIN,43,CONTENT_W,H-93,leftPadding=0,bottomPadding=0,rightPadding=0,topPadding=0)
    doc.addPageTemplates(PageTemplate(id='main',frames=[frame],onPage=page_frame))
    doc.build(story)

def markdown(pages,label):
    lines=[f'# {label}','', '8 November 2026. Member 3 only. Current 32-slide presentation unchanged. Read SAY aloud; actions and checks are private cues.','']
    for n,(title,kicker,blocks) in enumerate(pages,1):
        lines.extend([f'## Page {n} - {title}','',kicker,''])
        for kind,value in blocks:
            if kind=='say':lines.extend(['**Say:** '+value,''])
            elif kind=='note':lines.extend(['**Check / remember:** '+value,''])
            elif kind=='sub':lines.extend(['### '+value,''])
            elif kind=='steps':lines.extend([f'{i}. {x}' for i,x in enumerate(value,1)]+[''])
            elif kind=='image':lines.extend([f'![{value[1]}](Screenshots/{value[0]})',''])
            elif kind=='table':
                head,rows,_=value;lines.extend(['| '+' | '.join(head)+' |','| '+' | '.join(['---']*len(head))+' |']+['| '+' | '.join(r)+' |' for r in rows]+[''])
            elif kind=='flow':lines.extend([' → '.join(x.replace('\n',': ') for x in value),''])
            else:lines.extend([value.replace('<b>','**').replace('</b>','**'),''])
    return '\n'.join(lines)

def main():
    PACK.mkdir(parents=True,exist_ok=True);OUT.mkdir(parents=True,exist_ok=True)
    setup_fonts();styles()
    for name,pages,label in [('Member_3_Script',SCRIPT_PAGES,'Member 3 - spoken script'),('Member_3_Step_by_Step_Guide',GUIDE_PAGES,'Member 3 - demo guide')]:
        pdf=OUT/(name+'.pdf');build_pdf(pdf,pages,label)
        r=PdfReader(pdf)
        if len(r.pages)!=len(pages):raise AssertionError(f'{name}: expected {len(pages)} designed pages, found {len(r.pages)}. Fix overflow before delivery.')
        for i,p in enumerate(r.pages):
            if not p.extract_text().strip():raise AssertionError(f'Blank PDF page {i+1}')
        shutil.copy2(pdf,PACK/pdf.name)
        md=markdown(pages,label)
        (PACK/(name+'.md')).write_text(md)
        (OUT/(name+'.md')).write_text(md)
    primary=[k for k in SCRIPT if k not in ['fallback','optional','live']]
    timing={'scope':'Member 3; current 32-slide deck unchanged','overall_target_minutes':19,'ceiling_minutes':21,'member3_total_clock':'13:30-19:00','browser_demo_total_clock':'14:00-18:00','browser_target_seconds':240,'speaking_rate_wpm':110,'main_script_words':sum(words(SCRIPT[k]) for k in primary),'main_words_by_block':{k:words(SCRIPT[k]) for k in primary},'human_rehearsal_measured':False,'new_training':False,'new_model_requests_in_this_review':0}
    (PACK/'TIMING.json').write_text(json.dumps(timing,indent=2)+'\n')
    (PACK/'START_HERE.md').write_text('''# Member 3 - use this version\n\n8 November 2026. This replaces the older Member 3 script and demonstration route, not the presentation or the other members’ work.\n\n1. Read **Member_3_Step_by_Step_Guide.pdf** once and follow the private setup on page 2.\n2. Practise with **Member_3_Script.pdf**. Read only the SAY boxes. Its first page is your cue card.\n3. Keep the Guide PDF open at page 3 as the offline fallback. Original screenshots are in Screenshots/.\n4. Switch out of PowerPoint at slide 30 and return to slide 31. Finish on slide 32. Target: 19 minutes for the team, including this four-minute demo.\n\nThe default route now uses the bird-of-paradise upload. Slide 30 still shows the earlier Passion Flower case; the script explicitly introduces the different photo. All five centred zoom outcomes remain visible. The optional second photo and new-live Q&A procedure are outside the timed talk.\n\nThe browser route was checked against actual saved model responses. Loading, selecting captures and using the branch calculator do not run a model. No app code, presentation, model or saved result is changed by this pack. It contains no checkpoints or duplicate caches. The PDFs and screenshots can be shared; the local demo URL requires the configured presentation laptop.\n\nThe PDF scripts are selectable text with embedded fonts. Markdown copies are editable. Physical-projector readability and an actual timed human rehearsal still need your final practice.\n''')
    checks=PACK/'BROWSER_CHECKS.json'
    if not checks.exists():raise AssertionError('Browser verification record is required before packaging.')
    files=[p for p in PACK.rglob('*') if p.is_file() and p.name not in ['MANIFEST.json','PACKAGE_VERIFICATION.json']]
    manifest={'files':[{'path':p.relative_to(PACK).as_posix(),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(files)]}
    (PACK/'MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
    archive=PACK.with_suffix('.zip')
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(PACK.rglob('*')):
            if p.is_file() and p.name!='PACKAGE_VERIFICATION.json':z.write(p,p.relative_to(PACK.parent))
    with zipfile.ZipFile(archive) as z:
        if z.testzip():raise AssertionError('ZIP integrity failure')
        for row in manifest['files']:
            data=z.read(PACK.name+'/'+row['path'])
            assert len(data)==row['bytes'] and hashlib.sha256(data).hexdigest()==row['sha256']
    proof={'archive':archive.name,'bytes':archive.stat().st_size,'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'payload_verified':len(manifest['files']),'pdf_pages':{'script':len(SCRIPT_PAGES),'guide':len(GUIDE_PAGES)},'main_script_words':timing['main_script_words'],'pdf_render_visual_review':'required separately before handoff'}
    (PACK/'PACKAGE_VERIFICATION.json').write_text(json.dumps(proof,indent=2)+'\n')
    print(json.dumps(proof,indent=2))

if __name__=='__main__':main()
