"""Five distinct image experiments and their measured outcomes for Member 3."""
from pathlib import Path
import csv
import hashlib
import json
import shutil
import zipfile

from pypdf import PdfReader
import build_member3_rehearsal_20261108 as ui

REPO = Path(__file__).resolve().parents[1]
PACK = Path('/Users/virayatta/Downloads/LeafLab_Member_3_Images6_2026-11-09')
OUT = REPO/'output/pdf/LeafLab_Member_3_Images6_2026-11-09'
ui.PACK, ui.OUT, ui.DATE = PACK, OUT, '9 NOVEMBER 2026'
DATA = json.loads((PACK/'MEASUREMENTS.json').read_text())
ROWS = {r['id'][:8]:r for r in DATA['rows']}
SOURCE = 'e36323bbaf48d7d3cee5723ac01b4d2f225215c8e83fa6eafbd89147a58ef7d4'
def pct(v): return f'{v*100:.2f}%'
def top(prefix, arm):
    v=ROWS[prefix]['models'][arm]['top'][0]
    return v['label'].title()+' / '+pct(v['score'])
def bird(prefix,arm): return pct(ROWS[prefix]['models'][arm]['bird']['final'])

SCRIPTS = {
    'slide29': 'Those follow-up checks are separate from the official test. Now I’ll switch from the study averages to a practical inspection. We will change the pixels of one photograph and compare how the same two trained students respond.',
    'opening': 'This is our uploaded bird-of-paradise photo. A and B are already-trained compact recognizers with different teaching. I will show five different input experiments. I’ll load their completed measurements for the main walkthrough; none of these controls trains a model.',
    'zoom': 'First I change the framing. At eighty and sixty percent, A switches to Fire Lily while B keeps Bird of Paradise. At twenty percent both return Bird of Paradise. Tighter is not automatically better or worse; the exact visible region matters.',
    'window': 'Now I keep only this window, then hide the same window. Keeping it makes both students choose other flowers. Hiding it leaves other blooms visible, and both still name Bird of Paradise. Keeping a region is not the same as cropping and enlarging it.',
    'paint': 'A rectangle is not our only option. Here I manually painted over the purple patch at the bottom. I can wipe between the original and changed pixels. Both labels remain Bird of Paradise. We can then follow this edit into the actual model inputs.',
    'inside': 'Four of the ten captured views changed. Detail eight shows the actual before-and-after pixels. This is not an attention map. The slider only recombines saved branch answers. A switches between Fire Lily and Bird of Paradise. I reset to fifty-fifty; the trained models are unchanged.',
    'tiles': 'Next I rearrange the pieces. We compare with the matching intact grid. A changes to Fire Lily. B keeps Bird of Paradise, but its score falls from about ninety-nine to fifty-three. B is affected too. On the lower tracks, we follow the same flower class for both students.',
    'quality': 'Finally I blur the photo, then remove its colour. With blur, both still name Bird of Paradise. In black-and-white, neither does. This is a limitation worth showing. I’ll restore the original before returning to the full study.',
    'study': 'These are selected image experiments, not accuracy measurements. Our research claim comes from the complete official test: three fitted seeds, and a four point four percentage-point gain in mean macro recall. We show the corrections and the regressions. Now back to the conclusions.',
    'slide31': 'The strongest evidence supports added view-matched guidance. The relative-pairing explanation remains unresolved. The demo shows how we can inspect individual responses, including limitations. It does not prove general robustness. The class scores are not certainty, and unfamiliar-input rejection has not been validated.',
    'slide32': 'The water lily on this slide is a separate saved test example. Our conclusion comes from the complete test: better teaching improved the same compact student. The larger AI model helps during training; the small student is used for recognition. Thank you.',
    'fallback': 'These screenshots show the completed local measurements. Framing changes A’s label, masking exposes limitations, rearrangement affects both students, and colour removal changes both answers. These examples help us inspect behaviour; the complete test supports the overall research result.',
    'fresh': 'Choose one region and I will run both local models once. While it runs, the old cards still belong to the previous input. We discuss the new answers only when the completed image appears.',
}
ui.SCRIPT = SCRIPTS
t,note,sub,steps,table,shot,say = ui.t,ui.note,ui.sub,ui.steps,ui.table,ui.shot,ui.say

SCRIPT_PAGES = [
    ('One photo. Five different questions.', 'MEMBER 3 / NEW IMAGES-6 ROUTE / REPLACES THE ZOOM-ONLY SCRIPT', [
        t('Your job is to operate experiments, not tour unexplained buttons. Use images-6.jpeg throughout. Each tool changes a different property; the model weights stay fixed. Memory cues: FRAME → HIDE → REARRANGE → QUALITY.'),
        table(['Total talk clock','Member 3'], [
            ['13:30–14:00','Slide 29: hand over from study averages to image inspection.'],
            ['14:00–19:30','Slide 30 → browser: expanded 5:30 demonstration.'],
            ['19:30–20:00','Return to slide 31: what the evidence supports.'],
            ['20:00–20:30','Slide 32: final conclusion and thanks.'],
        ],[113,396]),
        table(['Demo clock','Do','Explain'], [
            ['0:00–0:30','Whole photo','Same image; same two fixed recognizers.'],
            ['0:30–1:15','Zoom Ladder','A changes labels at 80%/60%; both return Bird at 20%.'],
            ['1:15–2:00','Keep / Remove','Showing only a window differs from hiding it.'],
            ['2:00–3:35','Pixel Reveal → wipe → Pull apart → slider','Manual mask → actual changed inputs → stored-score arithmetic.'],
            ['3:35–4:20','Tile Lab','Arrangement matters; B’s score also falls.'],
            ['4:20–5:00','Blur → Black-and-white → original','Both models have limits; restore the normal photo.'],
            ['5:00–5:30','Whole study → slide 31','One upload illustrates; the full test measures.'],
        ],[83,199,227]),
        note('The main route uses five input tools plus Compare pixels, Pull apart, the calculator, the Reel and Whole study. Crop is available for a fresh Q&A request. Region Scanner is explained in the guide but has not been measured on this photo.'),
        note('The 20:30 total is a rehearsal target, not measured human timing. If behind, skip the calculator and blur, not the recorded limitations. Be back on slide 31 by demo 5:30; the requested ceiling remains 21 minutes.'),
    ]),
    ('Start, then change the frame', 'SAY ONLY THE GREEN BOXES / THE OTHER TEXT IS YOUR PRIVATE CUE', [
        sub('Slide 29 / total 13:30–14:00'),say('slide29'),
        note('Advance to slide 30, then switch to the prepared browser. Slide 30 has an older preview photograph; your next sentence introduces the new upload. Leave PowerPoint on slide 30 during the demo.'),
        sub('Demo 0:00–0:30 / “Same photo, two trained recognizers”'),
        t('Check images-6.jpeg / 679 × 452 / whole-image PNG request 46e60058. Set Follow one class to Bird Of Paradise. Point to A17 and B17.'),say('opening'),
        sub('Demo 0:30–1:15 / “Does framing change the answer?”'),
        t('Zoom Ladder → Centre focus → Load saved result, 0 new inputs. Select 80%, then 60%, then 20%. Keep all five outcomes visible; do not show only the strongest crop.'),say('zoom'),
        note('80%: A Fire Lily 50.48%, B Bird Of Paradise 95.69%. 60%: A Fire Lily 58.26%, B Bird Of Paradise 78.87%. 20%: both Bird Of Paradise, A 97.86%, B 99.49%. Do not use the old images-4 story in which A fell on the tightest crop.'),
    ]),
    ('Change what is visible', 'DEMO 1:15–2:40 / KEEP EVERY COMPARISON ON IMAGES-6', [
        sub('Demo 1:15–2:00 / “Keep versus hide”'),
        t('Keep / Remove → Load saved result. Select Keep only this window, then Remove this window. The recorded window is [170,113,509,339]. It stays on the full 679 × 452 canvas; this is not a resized crop.'),say('window'),
        note('Keep: A Fire Lily 54.77%; B Gazania 42.60%. Remove: both Bird Of Paradise, A 52.02%, B 84.79%. Other orange flowers remain outside the covered window. Do not claim a region is unnecessary or causal simply because the top label holds.'),
        sub('Demo 2:00–2:40 / “A free-shaped edit”'),
        t('Pixel Reveal → Load saved result. The exact saved Hide painted mask must be restored in preflight. Click Compare pixels and drag the divider, then Back to saved input. Do not Clear or draw a new mask during the timed recorded route.'),say('paint'),
        note('Request d805d25a: A Bird Of Paradise 68.01%, B Bird Of Paradise 99.29%. The grey patch replaces pixels; it does not remove only the purple flowers perfectly. It is manual, approximate and not an AI segmentation or heatmap.'),
    ]),
    ('Follow the edit, then rearrange', 'DEMO 2:40–4:20 / ACTUAL INPUTS AND DISTINCT CONTROLS', [
        sub('Demo 2:40–3:35 / “Show what the models actually received”'),
        t('On the painted input, Pull apart this answer → Detail 8. Point to before/after captures and “4 of 10”. Scroll to the calculator: Overview 0%, then 100%, then Reset to deployed 50/50. Close inspection.'),say('inside'),
        note('At 0% overview: A Fire Lily 58.24%; B Bird Of Paradise 98.63%. At 100%: A Bird Of Paradise 99.89%; B Bird Of Paradise 99.95%. Reset: A 68.01%, B 99.29%. The main recorded cards do not change when the slider moves.'),
        sub('Demo 3:35–4:20 / “Same pieces, different arrangement”'),
        t('Tile Lab → Restore layout → Scatter tiles → Load saved result, 0 new inputs. Select Intact tile control, then Your tile arrangement. Follow Bird Of Paradise on the lower tracks.'),say('tiles'),
        note('The matched intact grid is 678 × 450: one right-edge column and two bottom rows are omitted from both layouts. Its A/B Bird scores are 99.06%/99.05%. After scattering: A top label Fire Lily 68.94%, but its Bird score is 12.19%; B Bird score is 53.00%. Do not compare A’s Fire Lily score with B’s Bird score as if they were the same class.'),
    ]),
    ('Show a limit, then the complete evidence', 'DEMO 4:20–5:30 / RESTORE THE ORIGINAL BEFORE LEAVING', [
        sub('Demo 4:20–5:00 / “Do image quality and colour matter?”'),
        t('Stress test → Blur → Load saved result. Then Stress test → Black-and-white → Load saved result. Finally Stress test → Restore original → Load saved result. Confirm whole control 46e60058 again.'),say('quality'),
        note('Blur: both Bird Of Paradise, A 63.17%, B 94.64%. Black-and-white: A Bee Balm 43.79%; B Globe Thistle 41.75%. Neither returns Bird Of Paradise. Do not hide this or claim that view-matched teaching guarantees robustness to every transformation.'),
        sub('Demo 5:00–5:30 / “The whole test, not one upload”'),
        t('If visible, point briefly to the Reel: every recorded outcome stays there. Scroll to the header, click Whole study once, wait for the reveal. Point to +4.40 pp and both error counts. Switch back to slide 30 and advance once to slide 31.'),say('study'),
        note('Whole study: A 86.82%, B 91.21% mean macro recall; +4.40 pp independently rounded. 1,182 corrections and 417 regressions across 18,447 seed-photo outcomes, not unique photos. The upload is not part of this measurement.'),
        sub('If you are running late'),
        t('Use only black-and-white, not blur as well. If needed, explain the branch cards without moving the calculator. Do not add a new live request inside the 5:30 route.'),
    ]),
    ('Finish; keep live requests for questions', 'SLIDES 31–32 / TARGET TOTAL 20:30', [
        sub('Slide 31 / total 19:30–20:00'),say('slide31'),
        sub('Slide 32 / total 20:00–20:30'),say('slide32'),
        note('The water lily printed on slide 32 is a separate saved official-test example. It is not images-6. The larger AI training model is what “teacher” means; avoid the ambiguous phrase “the teacher is not running”.'),
        sub('Offline fallback / if the exact records are unavailable'),
        t('Open Guide page 4 and use the actual screenshots through page 11. Say that they are recorded measurements. Then return to slides 31–32.'),say('fallback'),
        sub('Optional Q&A: a genuinely new crop'),
        t('Only after the timed talk, draw one new valid crop in a separate tab. Read its Run/Load action and allowance first; submit at most once. Its result is not scripted. Use the fresh-run speaking passage on Guide page 14 and read the two completed labels rather than predicting them in advance.'),
    ]),
]

FEATURE_ROWS = [
    ['Crop','Draw one rectangle and enlarge it.','A new framing. Available for fresh Q&A.'],
    ['Zoom Ladder','Five crops at one focus.','Whether framing changes labels or scores. Main route.'],
    ['Keep / Remove','Keep a window or cover that same window.','Visibility with a fixed full-image canvas. Main route.'],
    ['Pixel Reveal','Paint an arbitrary area to keep/hide.','Manual local edit, not a heatmap. Main route.'],
    ['Region Scanner','Cover nine positions separately.','Position sensitivity; not measured on images-6 here.'],
    ['Tile Lab','Rearrange a fixed set of nine pieces.','Arrangement, using the matching intact-grid control. Main route.'],
    ['Stress test','Blur or remove colour; crop sweep is also available.','Responses to specified quality/framing changes. Main route uses blur and black-and-white.'],
    ['Pull apart + calculator','Inspect ten captures and recombine stored branch outputs.','What entered the calculation; no rerun, training or causal attribution.'],
    ['Reel + Whole study','Inspect all recorded cases; open complete-test evidence.','Keep examples separate from the formal evaluation.'],
]

OUTCOME_NAMES = [
    ('5e6e0000','Original JPEG'),('46e60058','Whole PNG control'),
    ('7d6f3af2','80% crop'),('ea783805','60% crop'),('a50dfe2e','40% crop'),('76eccf32','20% crop'),
    ('d25922cb','Keep centre window'),('aa19ca65','Hide centre window'),
    ('f3b91f7d','Intact tile control'),('9cb81b65','Scattered tiles'),
    ('d805d25a','Hide painted patch'),('f296e8c0','Blur, radius 4'),('1e027ea3','Black-and-white'),
]

GUIDE_PAGES = [
    ('A connected experiment tour, not one crop', 'MEMBER 3 / IMAGES-6 / 9 NOVEMBER 2026', [
        t('This version answers your request to use more features. One photograph stays fixed while five tool groups ask different questions. Each new tool starts from the original source, not from the previous edited result: these are separate comparisons, not a chain of accumulated edits.'),
        ('flow',['FRAME\nZoom crops','HIDE\nWindow + brush','REARRANGE\nNine pieces','QUALITY\nBlur + colour']),
        table(['Question','Tool / visible payoff'], [
            ['Can framing change the answer?','Zoom Ladder: A changes to Fire Lily at 80% and 60%, then returns Bird Of Paradise at 20%.'],
            ['What if we change what remains visible?','Keep / Remove: two complementary inputs. Pixel Reveal: an irregular manual patch and a before/after wipe.'],
            ['Did the edit reach the actual model inputs?','Pull apart: 4 of 10 captures changed; Detail 8 shows different pixels.'],
            ['Does arrangement matter?','Tile Lab: matched intact versus scattered pieces. B’s label holds, but its score also falls.'],
            ['What if quality or colour changes?','Stress test: blur preserves both labels; black-and-white changes both.'],
            ['Does one example prove the research claim?','No. Whole study supplies the complete-test gain and regressions.'],
        ],[169,340]),
        note('Slide 29 starts around total 13:30. Leave slide 30 for the browser at 14:00. Return to slide 31 at 19:30, then finish slide 32 at 20:30. These are rehearsal targets; human pacing and projector readability are not measured by the browser checks.'),
    ]),
    ('Private setup: use the new photo and saved edits', 'DO THIS BEFORE THE AUDIENCE ARRIVES', [
        steps('Start Open LeafLab Flower Lab.command from Downloads. Open http://127.0.0.1:53800/flower-lab in the prepared rehearsal tab. Do not refresh, navigate or overwrite other people’s tabs.',
              'Change photo → search images-6 → select images-6.jpeg. Verify the supplied orange-flower scene, 679 × 452 pixels. It is not the older images-4 opening. Do not upload it again if it is already registered.',
              'Set Follow one class to Bird Of Paradise. The default Pink Primrose selection shown in your screenshot would track the wrong class and can display meaningless near-zero values.',
              'Restore the exact brush mask: find Hide painted / d805d25a in the Reel or All records, open it, then click Edit this input. This restores the saved manual mask and default centre-window geometry. Do not Clear it.',
              'Zoom Ladder → Centre focus → Load saved result, 0 new inputs. Select Whole-image PNG control, request 46e60058. Confirm A 70.46%, B 99.69%, both Bird Of Paradise.',
              'Verify the centre window remains [170,113,509,339]. The saved mask and rectangle survive switching tools. For Tile Lab use Scatter tiles; for quality choose the exact Blur or Black-and-white setting.',
              'Keep this PDF at page 4 as the fallback. Leave PowerPoint on slide 30 for the browser handover. Rehearse the return and advance only once to slide 31.'),
        note('The correct main actions now say Load saved result with 0 new inputs because these experiments were actually run during preparation. Do not deliberately create new inputs to rehearse the fixed-number route. Seven new paired CPU tests were completed for this pack; seven of the current 160-input allowance remained afterwards.'),
        sub('If the action says Run instead of Load'),
        t('Your mask, rectangle, focus or layout does not match the prepared experiment. Do not read this guide’s numbers over that draft. Restore the exact record privately or use the screenshot fallback. A new Run has an unscripted result.'),
    ]),
    ('What the features actually do', 'USE THIS TO UNDERSTAND THE DEMO, NOT AS A SPOKEN TOOL LIST', [
        table(['Feature','You change / inspect','Question or role'],FEATURE_ROWS,[104,180,225]),
        note('Drawing, painting, rearranging or choosing a setting only creates a draft. Run executes a new request with A17 + B17. Load retrieves an exact completed response. Selecting a Reel record, capture tile or score class does not run a model.'),
        note('None of the editing tools automatically discovers the important region. Grey masks and shuffled pieces are artificial inputs. Their effects do not prove which original pixels caused a prediction or establish general robustness.'),
    ]),
    ('1 / Frame the same flower in different ways', 'DEMO 0:00–1:15 / WHOLE IMAGE AND ZOOM LADDER', [
        shot('02-zoom-80.png','80% crop: A names Fire Lily, while B keeps Bird Of Paradise. All five recorded outcomes remain available.'),
        steps('Whole control 46e60058: both Bird Of Paradise, A 70.46%, B 99.69%. Introduce A/B using the Script PDF.',
              'Zoom Ladder → Centre focus → Load saved result. Select 80%, 60%, then 20%; wait for each image and both cards to update.'),say('zoom'),
        table(['View','A17 top label / score','B17 top label / score'],[[x,top(p,'A'),top(p,'B')] for p,x in [('7d6f3af2','80%'),('ea783805','60%'),('76eccf32','20%')]], [83,213,213]),
    ]),
    ('2 / Keep the window, then hide it', 'DEMO 1:15–2:00 / SAME RECTANGLE, COMPLEMENTARY INPUTS', [
        shot('04-keep.png','Keep only the centre window. Both students choose other flower classes; the guide does not hide that result.'),
        steps('Keep / Remove → Load saved result. The recorded bounds are [170,113,509,339]. This is the default centre window, not a hand-picked lesion mask.',
              'Select Keep only this window, then Remove this window. Both retain the full 679 × 452 canvas with grey replacement. Do not confuse this with an enlarged crop.'),say('window'),
        table(['Input','A17','B17'],[['Keep window',top('d25922cb','A'),top('d25922cb','B')],['Hide window',top('aa19ca65','A'),top('aa19ca65','B')]],[113,198,198]),
        note('Several flowers remain visible outside the covered centre. Label retention after hiding it is not proof that the centre was irrelevant. Keeping a window also introduces a large grey surround and changes multiple captured inputs.'),
    ]),
    ('3 / Hide a free-shaped patch', 'DEMO 2:00–2:40 / PIXEL REVEAL AND COMPARE PIXELS', [
        shot('08-paint-result.png','Completed Hide painted input. The grey patch near the bottom is actually present in the submitted pixels.'),
        steps('Pixel Reveal → Load saved result. Confirm request d805d25a. Do not redraw the mask in the timed route.',
              'Click Compare pixels. Drag the divider left and right to reveal the original and edited versions. Scores stay fixed because this is an image comparison, not a new request.',
              'Click Back to saved input before opening Pull apart.'),say('paint'),
        note('Both top labels remain Bird Of Paradise: A 68.01%, B 99.29%. The stroke covers an approximate purple-flower/background patch; it also covers nearby pixels. It is a manual intervention, not an automatically detected flower mask or importance map.'),
    ]),
    ('4 / Follow the edit into the actual inputs', 'DEMO 2:40–3:05 / PULL APART ON THE SAME PAINTED RECORD', [
        shot('11-capture-before-after.png','Detail 8 before and after the edit. The images differ, and the input view is linked to its actual source rectangle.'),
        steps('Keep Hide painted / d805d25a selected. Click Pull apart this answer, then Detail 8.',
              'Point to 4 of 10 input views changed, then to the before/after pair. The same selected region is shown at 224 × 224 for both captures.'),
        t('Say the first part of the Script PDF’s inside passage: “Four of the ten captured views changed. Detail eight shows the actual before-and-after pixels. This is not an attention map.”'),
        note('Detail 8 bounds are [169,226,510,452] in the 679 × 452 submitted canvas. The changed captures are the overview and bottom three details. Both students receive the same captured pixels. Clicking a tile selects geometry; it does not produce a separate per-tile prediction.'),
    ]),
    ('5 / Make the two-branch calculation tangible', 'DEMO 3:05–3:35 / SAME PAINTED INPUT, NOT A DIFFERENT CROP', [
        shot('12-branch-calculator.png','Calculator reset to the deployed 50/50 balance. Recorded model cards remain unchanged throughout the what-if.'),
        steps('Scroll down. Move Overview weight fully left to 0%: A’s calculator label is Fire Lily; B’s is Bird Of Paradise.',
              'Move fully right to 100%: both calculator labels are Bird Of Paradise.',
              'Click Reset to deployed 50/50. Confirm A 68.01%, B 99.29%. Close inspection before going to Tile Lab.'),
        t('Finish the inside passage: “The slider only recombines saved branch answers. A switches between Fire Lily and Bird of Paradise. I reset to fifty-fifty; the trained models are unchanged.”'),
        table(['Overview weight','A17 what-if','B17 what-if'],[['0% / details only','Fire Lily / 58.24%','Bird Of Paradise / 98.63%'],['100% / overview only','Bird Of Paradise / 99.89%','Bird Of Paradise / 99.95%'],['50% / recorded balance','Bird Of Paradise / 68.01%','Bird Of Paradise / 99.29%']],[146,181,182]),
        note('A’s Bird Of Paradise calculation is (99.8874% overview + 36.1348% pooled details) / 2 ≈ 68.0111%. Do not average the different-class top scores 99.89% Bird and 58.24% Fire Lily. This verifies arithmetic, not a new model, improved test accuracy or causal visual explanation.'),
    ]),
    ('6 / Rearrange the pieces, not the weights', 'DEMO 3:35–4:20 / TILE LAB', [
        shot('06-tiles-scattered.png','Scattered layout: A selects Fire Lily; B keeps Bird Of Paradise, but its score falls to 53.00%.'),
        steps('Tile Lab → Restore layout → Scatter tiles. These alter the draft only. Load saved result, 0 new inputs.',
              'Select Intact tile control first, then Your tile arrangement. On the lower tracks, keep Follow one class on Bird Of Paradise.'),say('tiles'),
        note('Both arrangements use 678 × 450 pixels: one rightmost column and two bottom rows are omitted. Compare with the matching intact tile control, not the 679 × 452 whole-photo control. Intact Bird scores: A 99.06%, B 99.05%. Scattered Bird scores: A 12.19%, B 53.00%. A’s large top-card score 68.94% belongs to Fire Lily, a different class.'),
    ]),
    ('7 / Test blur and loss of colour', 'DEMO 4:20–5:00 / STRESS TEST AND RESTORE ORIGINAL', [
        shot('10-black-white.png','Black-and-white changes both top labels. This limitation is part of the demonstration, not removed from it.'),
        steps('Stress test → Change: Blur → Load saved result.',
              'Stress test → Change: Black-and-white → Load saved result. Read both changed labels.',
              'Restore colour: Stress test → Restore original → Load saved result. Verify whole control 46e60058.'),say('quality'),
        table(['Input','A17 top label / score','B17 top label / score'],[['Blur',top('f296e8c0','A'),top('f296e8c0','B')],['Black-and-white',top('1e027ea3','A'),top('1e027ea3','B')]],[100,204,205]),
        note('These edits are separate, not cumulative. Both labels change without colour here; one photo does not establish general robustness or accuracy.'),
    ]),
    ('8 / Return to the complete research evidence', 'DEMO 5:00–5:30 / THEN POWERPOINT SLIDES 31–32', [
        shot('13-whole-study.png','The full official-test results are separate from the selected upload and its artificial edits.'),
        steps('If convenient, point briefly to the Reel: the original, all zooms and all newly tested edits remain recorded. Do not start its full playback during the timed route.',
              'Scroll to the page header → Whole study. Wait for the reveal. Point to +4.40 pp and both corrections and regressions.',
              'Switch back to PowerPoint, still on slide 30. Advance once to slide 31, then finish slide 32 using the Script PDF.'),say('study'),
        note('Full study: 6,149 official-test photographs, 102 classes, three fitted seeds. A/B mean macro recall 86.82%/91.21%. The +4.40 pp gain is independently rounded. Counts: 1,182 corrections, 417 regressions across 18,447 seed-photo outcomes, not unique photographs. The demo only runs the seed-17 students and does not re-estimate those full-study values.'),
    ]),
    ('All thirteen recorded inputs', 'ANSWER KEY / DO NOT READ THE WHOLE TABLE ON STAGE', [
        table(['Input / request','A17 top label / score','B17 top label / score'],[[label+' / '+prefix,top(prefix,'A'),top(prefix,'B')] for prefix,label in OUTCOME_NAMES],[169,170,170]),
        note('All values above are top-class scores, not accuracy or calibrated confidence. Labels can differ between columns, so the two percentages are not always scores for the same class. Source rectangles, model pins, capture hashes and native execution receipts are in MEASUREMENTS.json; same-class values are in ALL_RESULTS.csv.'),
        t('Seven new paired local tests were completed for this pack: keep, hide, intact tiles, scattered tiles, painted hide, blur and black-and-white. The original/control and four zoom crops already existed and were reused. No new training or teacher forwards were performed.'),
    ]),
    ('Know what the numbers and model names mean', 'PRIVATE UNDERSTANDING / SIMPLE ANSWERS FOR QUESTIONS', [
        table(['Term','Meaning'],[
            ['A17 / B17','Two Compact102 students with different learned weights and teaching conditions. 17 is the training seed, not the number of classes or an epoch.'],
            ['Ordinary / view-matched teaching','A uses the ordinary teaching condition; B adds guidance matched to each input view. Both use the same student architecture and ten-view input procedure at recognition time.'],
            ['AI teacher','The larger training-time model, not your lecturer. It helps train the students; it is not required for this recognition demo.'],
            ['Top-class score','The largest of 102 model class scores. It is not a probability that the answer is correct. A high score can accompany a bad prediction.'],
            ['Follow one class','The lower tracks compare one named class on both models. Keep Bird Of Paradise selected for this route. Choosing Pink Primrose does not change the model answers; it changes which score you display.'],
            ['+ / − pp','Each model’s current selected-class score minus its own matched before-edit score, in percentage points. Not A minus B, and not an accuracy change.'],
            ['Whole-photo versus intact-grid control','Most edits compare to whole PNG. Tile edits compare to the matching intact grid because the edges are trimmed. Watch the baseline label.'],
            ['Recorded / draft / what-if','A recorded answer belongs to exact completed pixels. A draft is not yet measured. A what-if only changes stored-score arithmetic.'],
        ],[142,367]),
        sub('Which model is better?'),
        t('B’s teaching condition is better on average in the complete official-test study. A positive score delta is not a win, and a negative delta is not a loss. On a labelled image, correctness depends on the predicted class matching the reference. On this exploratory upload and its edits, do not invent an accuracy or a verified crop label.'),
    ]),
    ('Optional: make a genuinely new request', 'AFTER THE TIMED TALK / NOT A GUARANTEED OUTCOME', [
        t('The main demonstration manipulates drafts and loads completed measurements for predictable timing. If a judge wants fresh inference, a new local request is available. Keep the prepared presentation tab unchanged and use a separate tab.'),
        steps('Choose images-6.jpeg again. Set Follow one class to Bird Of Paradise. Open Crop and draw one new valid rectangle, at least 32 × 32 pixels. This is not a verified single-flower ground-truth region.',
              'Read the action: Run means a new request; Load means an exact saved input already exists. Read its remaining allowance and model names before clicking.',
              'Click once. Wait for the new exact completed image, request and both result cards. Old answers remain attached to their old input while waiting; do not interpret them as the new response.',
              'Read the actual A/B labels aloud. A response is not scripted to improve. Keep all outcomes, including unexpected labels or failures. Do not rerun to find a nicer result.'),say('fresh'),
        sub('What about Region Scanner?'),
        t('It covers nine positions independently, so a fresh scan needs nine paired inputs. It was not run on images-6 for this pack; seven allowance slots remained after the seven distinct preparation tests. Do not present a preview as nine measured results or promise a scan with insufficient allowance. A scanner demonstration can be scheduled separately without new training.'),
        note('Do click-only rehearsals with saved results. Each genuinely new crop uses allowance. Do not raise the cap, repeat a failed request, run training or rent a GPU merely to practise this script. If a request is slow, return to the prepared tab or PDF and recover that same request after the talk.'),
    ]),
    ('If something goes wrong, keep the story clear', 'RECOVERY / TIMING / FINAL PRACTICE', [
        table(['What happens','What you do'],[
            ['The photo or values differ from the guide','Stop reading the expected numbers. Check images-6, request prefix, source bounds and selected class. Restore the exact saved input or use the screenshot PDF.'],
            ['A tool offers Run instead of Load','The draft differs from the prepared case. Do not submit just to reproduce a fixed-number script. Restore the saved record; Edit this input recovers its exact mask or geometry.'],
            ['Scores look unchanged after editing','That is a draft. Old answers still belong to their old recorded input. A new answer appears only after Run/Load completes.'],
            ['A capture click changes no scores','Expected. It selects actual pixels and geometry, not a new per-view prediction.'],
            ['The calculator disagrees with the top cards','Expected away from 50/50. Reset to deployed 50/50. Neither the recorded answer nor trained model was changed.'],
            ['The app is unavailable','Use Guide pages 4–11 as actual screenshots. Say they are earlier measurements. Return to slides 31–32; do not debug on stage.'],
            ['The talk is running late','Skip the slider and blur; keep the five tool groups and the visible limitations. Restore the original and return to slide 31 by demo 5:30.'],
        ],[168,341]),
        sub('Practice in three passes'),
        steps('Clicks only: restore the brush mask, then walk Zoom → Keep/Remove → Pixel Reveal/wipe → Pull apart/slider → Tiles → quality → original → Whole study.',
              'Add the green SAY passages. Speak the questions and observations, not every decimal. Pause where a label changes or a high score falls.',
              'Time the complete team handover on the real presentation laptop and projector. The target is 20:30 total, leaving only 30 seconds below 21:00; cut optional details instead of rushing.'),
        note('Browser tests verify actions and result identity, not your speaking pace or physical projector readability. New inference was actually exercised during preparation; the main rehearsal then loaded those exact existing responses without further model calls.'),
    ]),
]


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    assert hashlib.sha256(Path('/Users/virayatta/Downloads/images-6.jpeg').read_bytes()).hexdigest()==SOURCE
    shutil.copy2('/Users/virayatta/Downloads/images-6.jpeg',PACK/'images-6.jpeg')
    ui.setup_fonts();ui.styles()
    for name,pages,label in [('Member_3_Script_Images6',SCRIPT_PAGES,'Member 3 - images-6 spoken script'),('Member_3_Guide_Images6',GUIDE_PAGES,'Member 3 - images-6 performance guide')]:
        path=OUT/(name+'.pdf');ui.build_pdf(path,pages,label)
        pdf=PdfReader(path);assert len(pdf.pages)==len(pages),(name,len(pdf.pages),len(pages))
        assert all(p.extract_text().strip() for p in pdf.pages)
        shutil.copy2(path,PACK/path.name)
        md=ui.markdown(pages,label).replace('8 November 2026.','9 November 2026.')
        (PACK/(name+'.md')).write_text(md);(OUT/(name+'.md')).write_text(md)
    with (PACK/'ALL_RESULTS.csv').open('w',newline='') as f:
        writer=csv.writer(f);writer.writerow(['input','request_id','kind','width','height','A_top_class','A_top_score_percent','B_top_class','B_top_score_percent','A_Bird_Of_Paradise_percent','B_Bird_Of_Paradise_percent','matched_control','A_Bird_delta_pp','B_Bird_delta_pp'])
        for prefix,label in OUTCOME_NAMES:
            r=ROWS[prefix];base=ROWS['f3b91f7d'] if r['request']['kind']=='tiles' else ROWS['46e60058']
            a,b=r['models']['A'],r['models']['B']
            writer.writerow([label,r['id'],r['request']['kind'],*r['dimensions'],a['top'][0]['label'],f"{a['top'][0]['score']*100:.6f}",b['top'][0]['label'],f"{b['top'][0]['score']*100:.6f}",f"{a['bird']['final']*100:.6f}",f"{b['bird']['final']*100:.6f}",base['id'],f"{(a['bird']['final']-base['models']['A']['bird']['final'])*100:.6f}",f"{(b['bird']['final']-base['models']['B']['bird']['final'])*100:.6f}"])
    demo_keys=['opening','zoom','window','paint','inside','tiles','quality','study']
    words={k:ui.words(v) for k,v in SCRIPTS.items() if k not in ['fallback','fresh']}
    timing={'overall_target_minutes':20.5,'overall_ceiling_minutes':21,'member3_clock':'13:30-20:30','main_demo_clock':'14:00-19:30','demo_target_seconds':330,'main_demo_words':sum(words[k] for k in demo_keys),'total_member3_words':sum(words.values()),'words_by_passage':words,'rate_basis_wpm':110,'human_timed_rehearsal_measured':False}
    (PACK/'TIMING.json').write_text(json.dumps(timing,indent=2)+'\n')
    (PACK/'START_HERE.md').write_text('''# Member 3 - images-6 multi-tool demonstration

9 November 2026. This replaces the earlier images-4 / zoom-only Member 3 scripts. Use **Member_3_Script_Images6.pdf** for speaking and **Member_3_Guide_Images6.pdf** for the private clicks, screenshots, numbers and recovery steps.

The main route uses one supplied image and five different input-tool groups: Zoom Ladder, Keep/Remove, Pixel Reveal, Tile Lab and Stress test. It also operates the pixel divider, actual-capture inspector and branch calculator, then returns to the complete study. Crop is available for a fresh Q&A request; Region Scanner is explained but not measured on this image in this pack.

Start at slide 29, switch from slide 30 to the browser, return to slide 31, and finish slide 32. Main browser target: 5:30. Team target: 20:30, below 21:00, but human pacing and the physical projector still require rehearsal. Optional live requests are outside that timed route.

The exact supplied images-6.jpeg is included. It is an exploratory upload, not an official-test image or independently verified crop label. The main demonstration loads real completed model measurements for stable timing. Seven new paired CPU tests were actually run in preparation: keep, hide, intact tiles, scattered tiles, manual painted hide, blur and black-and-white. Original/control and zoom results were reused. No new training, new teacher extraction or GPU rental was used. All outcomes, including unfavourable ones, remain in the local Reel.

MEASUREMENTS.json contains exact input/source/model bindings and scores. BROWSER_REHEARSAL.json records the browser checks. ALL_RESULTS.csv distinguishes top-class scores from same-class Bird Of Paradise comparisons and uses the correct intact-grid control for tile edits. No checkpoints, model weights or duplicate training caches are included.

Prepare the saved brush mask and set Follow one class to Bird Of Paradise before the audience arrives. The local URL requires the configured laptop; these files alone do not install the models. The source PPT and other members' parts are unchanged. Use this dated pack instead of earlier Member 3 material.
''')
    files=sorted(p for p in PACK.rglob('*') if p.is_file() and p.name not in ['MANIFEST.json','PACKAGE_VERIFICATION.json'])
    manifest={'files':[{'path':p.relative_to(PACK).as_posix(),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in files]}
    (PACK/'MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
    archive=PACK.with_suffix('.zip')
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(PACK.rglob('*')):
            if p.is_file() and p.name!='PACKAGE_VERIFICATION.json':z.write(p,p.relative_to(PACK.parent))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for row in manifest['files']:
            data=z.read(PACK.name+'/'+row['path']);assert len(data)==row['bytes'] and hashlib.sha256(data).hexdigest()==row['sha256']
    proof={'archive':archive.name,'bytes':archive.stat().st_size,'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'verified_payloads':len(files),'pages':{'script':len(SCRIPT_PAGES),'guide':len(GUIDE_PAGES)},'words':timing,'visual_review':'pending final render inspection'}
    (PACK/'PACKAGE_VERIFICATION.json').write_text(json.dumps(proof,indent=2)+'\n')
    print(json.dumps(proof,indent=2))


if __name__=='__main__':main()
