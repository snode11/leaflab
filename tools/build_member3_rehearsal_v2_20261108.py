"""Corrected Member 3 narration bound to the screenshot's exact saved zoom plan."""
from pathlib import Path
import hashlib
import json
import shutil
import zipfile

from pypdf import PdfReader
import build_member3_rehearsal_20261108 as layout

PACK = Path('/Users/virayatta/Downloads/LeafLab_Member_3_Rehearsal_v2_2026-11-08')
OUT = Path(__file__).resolve().parents[1] / 'output/pdf/LeafLab_Member_3_Rehearsal_v2_2026-11-08'
OLD = Path('/Users/virayatta/Downloads/LeafLab_Member_3_Rehearsal_2026-11-08')
layout.PACK, layout.OUT = PACK, OUT

SCRIPT = {
    'slide29': 'These follow-up checks used validation photos we had already examined. They have a different role from our official test. The test is our main evidence. Now I’ll show how the two trained students respond when we change what they see.',
    'opening': 'The slide shows an earlier example. Here I’ll use our bird-of-paradise upload. A has ordinary teaching; B has view-matched teaching. We are inspecting their real saved responses. On the whole image, A says Purple Coneflower; B says Bird of Paradise. The teacher is not running.',
    'wide': 'At eighty percent, both say Bird of Paradise and score highly. A is actually slightly higher here. At sixty percent, both are still near ninety-nine. So B does not always give the larger score. Now let’s make the view tighter.',
    'drop': 'At forty percent, A drops from near ninety-nine to about fifty. B stays near ninety-nine. At twenty percent, A is still about fifty and B about ninety-six. Both still say Bird of Paradise. Fifty is a class score, not fifty-percent accuracy. Let’s inspect that same tight crop.',
    'inspect': 'This submitted crop is only eighty-nine pixels wide. Both students still receive one overview and nine overlapping details from it. The tile shows actual input pixels. For A, the overview favours Bird of Paradise, but the pooled details favour Wild Pansy. For B, both branches favour Bird of Paradise.',
    'calculate': 'With only the pooled details, A says Wild Pansy. With only the overview, A says Bird of Paradise. Resetting to fifty-fifty returns the recorded score near fifty. B returns near ninety-six. This explains the combination in this example. The slider does not rerun, retrain or repair either model.',
    'study': 'The upload illustrates different responses to tighter views. It does not prove general robustness or accuracy. Our overall result comes from the complete official test and three fitted seeds: view-matched teaching gained four point four percentage points in mean macro recall. It also introduced mistakes. We report both gains and harms.',
    'slide31': 'Our strongest result is the benefit of added view guidance. The relative-pairing explanation remains unresolved. This demonstration lets us inspect inputs and branch outputs; it does not explain every model decision. Model scores are not certainty, and unfamiliar-input rejection has not been validated.',
    'slide32': 'This water lily is a separate saved test example. Our main conclusion comes from the complete test: better teaching improved the same compact student. The teacher is needed during training, not deployment. Thank you.',
    'fallback': 'These screenshots show responses recorded earlier. With wider crops both students score highly. With tight crops A falls toward fifty while B remains above ninety. The branch view lets us inspect that difference. This is an example, not the evidence for our overall gain.',
    'optional': 'Here is a second photo. Both students keep the Passion Flower label when we cover different areas. A has the higher score in every recorded position. Higher scores do not establish higher accuracy. B does not need to have the higher score on every image.',
    'live': 'This is a new request. Both trained students will process the edited image on this laptop; the teacher is not involved. We are not training anything. I will wait for the completed input and both answers before discussing the result.',
}
layout.SCRIPT = SCRIPT
t, note, sub, steps, table, shot = layout.t, layout.note, layout.sub, layout.steps, layout.table, layout.shot
say = layout.say

SCRIPT_PAGES = [
    ('Your cue card: don’t skip the drop', 'MEMBER 3 / VERSION 2 / USE THIS INSTEAD OF THE PREVIOUS SCRIPT', [
        t('Your story is now: both score highly → A drops on tight crops → inspect that crop → return to the full test. Memory cues: COMPARE → ZOOM → BRANCHES → STUDY.'),
        table(['Total clock', 'Your part'], [
            ['13:30–14:00', 'Slide 29: distinguish follow-up checks from the official test.'],
            ['14:00–18:00', 'Slide 30 → browser: the four-minute demonstration below.'],
            ['18:00–18:30', 'Return to slide 31: bounded conclusions.'],
            ['18:30–19:00', 'Slide 32: compact deployment and thanks.'],
        ], [110,399]),
        table(['Demo clock', 'Visible action', 'What you must say'], [
            ['0:00–0:30', 'Whole-image control', 'Same photograph; different top labels.'],
            ['0:30–1:20', '80% → 60% → 40% → 20%', 'A starts near 99, then falls near 50; B remains above 90.'],
            ['1:20–2:10', 'Stay at 20%; Pull apart; Detail 5', 'A’s overview and pooled details favour different labels.'],
            ['2:10–3:00', 'Overview 0% → 100% → Reset 50/50', 'The displayed arithmetic reproduces the recorded combination.'],
            ['3:00–4:00', 'Whole study → PowerPoint slide 31', 'One upload illustrates; the complete test measures.'],
        ], [79,203,227]),
        note('Critical: do not return to the whole image before Pull apart. Keep request eea75958 / 89 × 89 px selected. The old instruction to inspect the whole frame is withdrawn.'),
        sub('Read the screen, not a memorised percentage'),
        t('Exact screenshot plan: 80% A 99.52%, B 98.00%; 20% A 50.11%, B 96.22%. Both crop labels remain Bird Of Paradise. A score of 50% is not 50% accuracy, a coin toss, or a wrong classification.'),
        note('The total 19:00 and browser 4:00 are targets, not measured human timing. If behind, skip the slider: explain the branch cards, show Whole study by demo 3:00, and return to slide 31 by 4:00. Do not use the under-21-minute buffer to add more tools.'),
    ]),
    ('Begin with the comparison', 'READ ONLY THE GREEN SAY BOXES ALOUD', [
        sub('Slide 29 / 13:30–14:00 / “Different evidence roles”'),
        say('slide29'),
        note('Point to the follow-up table. Advance to slide 30, then switch to the prepared browser tab. Slide 30 still shows the earlier Passion Flower photo; the next sentence makes the change explicit.'),
        sub('Demo 0:00–0:30 / “Same image, same two students”'),
        t('Check Whole-image PNG / 447 × 447 px / request 8ee02682. Point to the two labels, not just the percentages.'),
        say('opening'),
        sub('Demo 0:30–0:50 / “Both can score highly”'),
        t('Click 80% side crop, then 60%. Let each completed image and both answer cards update together. Do not redraw or change the saved focus.'),
        say('wide'),
        note('80%: A 99.52%, B 98.00%. 60%: A 99.71%, B 99.19%. Both labels are Bird Of Paradise. A has the higher top-class score at these two levels. Do not imply that B always scores higher.'),
    ]),
    ('Pause at the result that matters', 'DEMO 0:50–2:10 / KEEP THE TIGHT CROP SELECTED', [
        sub('Demo 0:50–1:20 / “The label hides a score change”'),
        t('Click 40%, then 20%. Pause at 20% and point to A 50.11% and B 96.22%. This is the main contrast, not a transition to rush through.'),
        say('drop'),
        note('A’s fall begins at 40%: 50.05%, with B 99.25%. At 20%, both top labels are still Bird Of Paradise. Do not say A changed to a wrong label or became 50% accurate. These are uncalibrated class scores.'),
        sub('Demo 1:20–2:10 / “Inspect the same input”'),
        t('Confirm 20% / 89 × 89 px / request eea75958. Click Pull apart this answer, then Detail 5 once. Point to the selected rectangle. Scroll down to the A17/B17 branch summaries.'),
        say('inspect'),
        note('You are inspecting the 20% crop, not the original photo. Detail 5 bounds are [22, 22, 67, 67] inside that 89 × 89 input. A tile click selects captured pixels and geometry; it does not produce a per-tile prediction.'),
    ]),
    ('Show the arithmetic, then the study', 'DEMO 2:10–4:00 / NO NEW MODEL REQUEST', [
        sub('Demo 2:10–3:00 / “Disagreement in the two branches”'),
        t('Move Overview weight fully left to 0%: point to A Wild Pansy. Move fully right to 100%: point to A Bird Of Paradise. Click Reset to deployed 50/50. Confirm A 50.11% and B 96.22% in the calculator.'),
        say('calculate'),
        note('Exact same-class check: A Bird Of Paradise = (98.50% overview + 1.72% pooled details) / 2 ≈ 50.11%. B = (99.64% + 92.79%) / 2 ≈ 96.22%. Calculations use unrounded saved values. The A detail card’s 35.60% belongs to Wild Pansy, not Bird Of Paradise: do not average those different-class scores.'),
        sub('Demo 3:00–4:00 / “This example is not the benchmark”'),
        t('Scroll back to the page header and click Whole study once. You do not need to close Pull apart first. Wait for the reveal, then point to +4.40 pp and both corrections and regressions. Switch back to PowerPoint at slide 30 and advance once to slide 31.'),
        say('study'),
        note('The study reports 1,182 corrections and 417 regressions across 18,447 seed-photo outcomes. These are 6,149 test photos repeated across three fixed fits, not 18,447 unique photographs. The four-minute slot includes the switch back to the slides.'),
    ]),
    ('Close with a clear research conclusion', 'SLIDES 31–32 / END AT ABOUT TOTAL 19:00', [
        sub('Slide 31 / 18:00–18:30'),
        say('slide31'),
        note('The branch calculation explains how saved scores are combined here. It does not prove which pixels caused them or that view matching caused this upload’s particular response.'),
        sub('Slide 32 / 18:30–19:00'),
        say('slide32'),
        note('The water lily on slide 32 is a separate saved official-test example. Do not describe it as the uploaded bird-of-paradise photo.'),
        sub('If the app or exact record is unavailable'),
        t('Use the Guide PDF screenshots on pages 3–8, then return to slides 31–32. Do not keep retrying on stage. Say explicitly that you are showing screenshots.'),
        say('fallback'),
        sub('Two answers to remember'),
        table(['Question', 'Short answer'], [
            ['Is 50% a wrong answer?', 'No. Bird Of Paradise is still A’s top class here. The number is a score, not accuracy or a verified diagnosis.'],
            ['Did the slider fix the model?', 'No. It is a stored-score what-if, not a new model or an evaluated alternative.'],
        ], [145,364]),
    ]),
]

GUIDE_PAGES = [
    ('The question your demo now answers', 'MEMBER 3 / CORRECTED VERSION 2 / 8 NOVEMBER 2026', [
        t('What happens when a view becomes too tight, and how do the two students combine their answers? This gives each action a reason. Do not skip from high scores directly to a method diagram.'),
        ('flow', ['COMPARE\nWhole photo', 'ZOOM\nHigh → A drop', 'BRANCHES\nInspect + recombine', 'STUDY\nFull-test evidence']),
        table(['Stage', 'Audience sees', 'You explain'], [
            ['Whole image', 'A Purple Coneflower; B Bird Of Paradise.', 'Two separately taught students, same image.'],
            ['80%, 60%', 'Both give Bird Of Paradise, near 99%. A is slightly higher.', 'B does not always have the higher score.'],
            ['40%, 20%', 'A falls near 50%; B stays above 90%. Labels hold.', 'A shared label can hide a large score difference.'],
            ['Pull apart at 20%', 'Actual captures and disagreeing A branches.', 'Inspect the same input that raised the question.'],
            ['0%, 100%, reset', 'The what-if changes; recorded answers stay fixed.', 'Branch arithmetic is inspectable, not a model repair.'],
            ['Whole study', 'Full-test gain and regressions.', 'The selected upload is illustrative, not a benchmark.'],
        ], [86,219,204]),
        sub('The handover is unchanged'),
        t('Member 3 begins slide 29 at total 13:30. Switch from slide 30 to the browser at 14:00; return to slide 31 at 18:00, and finish slide 32 around 19:00. Members 1 and 2 keep their current parts.'),
        note('This version supersedes the earlier script. The earlier narration underplayed A’s large fall and inspected the whole image instead of the tight crop. It also used a different, centred crop plan. This guide is bound to the exact saved plan in your screenshot.'),
    ]),
    ('Private setup: keep the exact saved plan', 'BEFORE THE AUDIENCE ARRIVES / NO UNSCRIPTED RUNS', [
        steps('Start the configured local app using Open LeafLab Flower Lab.command in Downloads. Use the prepared Flower Lab rehearsal tab or your current tab showing the screenshot’s Zoom Ladder. Keep all other tabs and drafts untouched.',
              'Check the orange Bird Of Paradise upload, not Random training photo. The whole input is 447 × 447. Keep Follow one class on Bird Of Paradise.',
              'Keep the existing saved focus. Do not press Centre focus or redraw during the presentation. A percentage alone does not identify a crop: moving the focus changes the pixels and results.',
              'If needed, use Load saved result only when the action says 0 new inputs. Wait until all five outcome cards show their actual numbers. Never press Run merely to reproduce this script.',
              'Verify the outcome prefixes in the table below. Then select Whole-image PNG control. Close the study and inspection sections and return to the top of the page.',
              'Keep PowerPoint ready at slide 30 and this Guide PDF ready at page 3. Rehearse the switch out and the return to slide 31. Read only the green SAY boxes aloud.'),
        table(['Input', 'Request prefix', 'A / B top scores'], [
            ['Whole', '8ee02682', '49.38% / 97.37%'],
            ['80%', '6d31342e', '99.52% / 98.00%'],
            ['60%', '44f114b6', '99.71% / 99.19%'],
            ['40%', '651e1b2c', '50.05% / 99.25%'],
            ['20%', 'eea75958', '50.11% / 96.22%'],
        ], [110,110,289]),
        note('If you lose the prepared tab, restore it privately, not on stage. Its focus is approximately x=218.1, y=236.1 in the 447 × 447 source (48.79% from the left, 52.82% from the top). After placing it, require 0 new inputs and the exact prefixes above. If the values do not match, use the PDF fallback; do not read these numbers over another crop.'),
        t('Local opening: http://127.0.0.1:53800/flower-lab . A new tab may start with a different saved focus. The URL alone does not encode the five crop records.'),
    ]),
    ('1 / Begin with two different answers', 'DEMO 0:00–0:30 / TOTAL 14:00–14:30', [
        shot('01-opening.png', 'Whole-image control selected. The stage and both answers belong to request 8ee02682.'),
        steps('Switch from slide 30 to the prepared browser.', 'Point to A17 and B17, then Purple Coneflower versus Bird Of Paradise. Do not describe the top scores as accuracy.'),
        say('opening'),
        note('447 × 447 / request 8ee02682. A’s 49.38% is for Purple Coneflower. A’s Bird Of Paradise score is 46.58%; B’s Bird Of Paradise score is 97.37%. Do not subtract different-class scores as if they described the same class.'),
    ]),
    ('2 / Establish the high-score views', 'DEMO 0:30–0:50 / TOTAL 14:30–14:50', [
        shot('02-zoom-80.png', '80% crop: both top labels agree; A’s score is actually higher than B’s.'),
        steps('Click 80% side crop. Check 358 × 358 / request 6d31342e.', 'Click 60% side crop. Both still say Bird Of Paradise. Keep all five outcomes in the strip, not only the strongest one.'),
        say('wide'),
        table(['View', 'A17', 'B17'], [['80%', '99.52%', '98.00%'], ['60%', '99.71%', '99.19%']], [169,170,170]),
        note('These percentages describe top-class scores; 80% and 60% describe crop side lengths. Neither is a measured accuracy value. A higher class score on one upload does not establish that A is the better recognizer.'),
    ]),
    ('3 / Pause: A falls toward fifty', 'DEMO 0:50–1:20 / TOTAL 14:50–15:20', [
        shot('03-zoom-20.png', '20% crop selected: A 50.11%, B 96.22%. The top label stays Bird Of Paradise for both.'),
        steps('Select 40% side crop first: A 50.05%, B 99.25%. A’s fall starts here, not only at 20%.', 'Select 20% side crop: 89 × 89 / request eea75958. Pause and point to both numbers. Do not rush away to another tool.'),
        say('drop'),
        note('From 80% to 20% in this exact run: A decreases by about 49.41 percentage points; B by about 1.78 points. That is an example-level score comparison, not an accuracy gain or a general robustness estimate. A still ranks Bird Of Paradise first; its next class is Wild Pansy at 17.80%, not an approximately 50/50 tie.'),
    ]),
    ('4 / Inspect the input that raised the question', 'DEMO 1:20–2:10 / TOTAL 15:20–16:10', [
        shot('04-pull-apart.png', 'Pull apart is open for the 89 × 89 crop. Detail 5 is selected, not a new model request.'),
        steps('Keep 20% selected. Confirm eea75958 before clicking Pull apart this answer.', 'Click Detail 5 once. Point to its rectangle. These controls select actual saved captures; do not drag them.', 'Scroll to the branch summaries. A’s overview favours Bird Of Paradise; its pooled details favour Wild Pansy. B’s two branches both favour Bird Of Paradise.'),
        say('inspect'),
        note('The crop is 89 × 89 before model preprocessing. Detail 5 uses [22,22,67,67] inside that crop and is resized to 224 × 224. Resizing does not create new original detail. The pooled-detail output combines all nine detail logits before Softmax; it is not the prediction of the selected tile.'),
    ]),
    ('5 / Make the branch disagreement visible', 'DEMO 2:10–3:00 / TOTAL 16:10–17:00', [
        shot('05-details-only.png', 'Overview 0%: the calculator uses only pooled details. A says Wild Pansy; B says Bird Of Paradise.'),
        steps('Move Overview weight fully left to 0%. Point to A Wild Pansy 35.60% and B Bird Of Paradise 92.79%.', 'Move fully right to 100%. Both calculator labels become Bird Of Paradise: A 98.50%, B 99.64%.', 'Click Reset to deployed 50/50. Confirm A 50.11%, B 96.22%. The main recorded answer cards remain unchanged throughout.'),
        say('calculate'),
        note('Do not average the A branch cards’ 98.50% and 35.60%: those are scores for different classes. For Bird Of Paradise specifically, A averages 98.504859% and 1.723342% to 50.114101%. B averages 99.638051% and 92.794943% to 96.216497%. This verifies the calculation, not why a particular visual feature produced the branch scores.'),
    ]),
    ('6 / Return to the complete study', 'DEMO 3:00–4:00 / TOTAL 17:00–18:00', [
        shot('07-whole-study.png', 'The complete official-test projection is separate from the uploaded crop experiment.'),
        steps('Scroll back to the page header. Click Whole study once; you do not have to close Pull apart first.', 'Wait for the reveal. Point to +4.40 pp, then to 1,182 corrections and 417 regressions. Do not read every table row.', 'Switch back to PowerPoint at slide 30 and advance once to slide 31. Follow the final page of the Script PDF, then end on slide 32.'),
        say('study'),
        note('86.82% versus 91.21% is mean macro recall across the full test and three fitted seeds. +4.40 pp is independently rounded from unrounded means. The 18,447 outcomes are the same 6,149 photos repeated across three fits. The upload does not re-estimate these values.'),
    ]),
    ('Exact results and the arithmetic', 'REFERENCE / SAME UPLOAD, SAME SAVED FOCUS, SAME PINNED STUDENTS', [
        table(['Input / source bounds', 'A17: top label / score', 'B17: top label / score'], [
            ['Whole, 447 × 447', 'Purple Coneflower / 49.38%', 'Bird Of Paradise / 97.37%'],
            ['80%: [39,57,397,415]', 'Bird Of Paradise / 99.52%', 'Bird Of Paradise / 98.00%'],
            ['60%: [84,102,352,370]', 'Bird Of Paradise / 99.71%', 'Bird Of Paradise / 99.19%'],
            ['40%: [129,147,308,326]', 'Bird Of Paradise / 50.05%', 'Bird Of Paradise / 99.25%'],
            ['20%: [174,192,263,281]', 'Bird Of Paradise / 50.11%', 'Bird Of Paradise / 96.22%'],
        ], [174,167,168]),
        sub('Twenty-percent crop: follow the same class'),
        table(['Bird Of Paradise score', 'A17', 'B17'], [
            ['Overview', '98.504859%', '99.638051%'],
            ['Pooled details', '1.723342%', '92.794943%'],
            ['Recorded 50/50 final (float32)', '50.114101%', '96.216500%'],
        ], [225,142,142]),
        note('The stored float32 values and averaging agree within floating-point precision. The interface rounds to two decimals. A’s pooled-detail top class is Wild Pansy (35.60%); this is a different quantity from its 1.72% Bird Of Paradise score.'),
        sub('What the scores do and do not show'),
        steps('At 20%, Bird Of Paradise remains A’s top class at 50.11%, followed by Wild Pansy 17.80% and Spring Crocus 17.06%. “Near fifty” is not a tie, a probability of correctness, or an error rate.', 'B’s class scores vary less across these particular saved crops. One selected upload cannot establish population robustness or prove which training component caused the response.', 'The older centred ladder is a different plan. Its 80%/20% A scores are 97.95%/54.19%, and B scores 99.13%/93.18%. Do not mix its records or screenshots with this plan.'),
    ]),
    ('Optional second photo: a contrasting outcome', 'AFTER THE MAIN TALK ONLY / OUTSIDE THE FOUR-MINUTE DEMO', [
        shot('08-optional-scanner.png', 'Previously verified Passion Flower scanner route, retained as an optional contrast.'),
        steps('Change photo → search images-3 → select the purple Passion Flower upload.', 'Open Region Scanner. Load only when it offers 0 new inputs. Set Follow one class to Passion Flower.', 'Select Row 2, column 2, then Row 3, column 2. The recorded top label stays Passion Flower for both models.'),
        say('optional'),
        note('Centre cover: A 91.29%, B 89.77%. Bottom-middle cover: A 52.35%, B 48.08%. All nine positions were browser-checked in the previous rehearsal; this revision rechecked the main screenshot-matched zoom route, not this optional scanner. Do not add this section if the talk is near its time limit.'),
    ]),
    ('If a judge asks for a fresh live run', 'OPTIONAL Q&A / OUTCOME IS NOT SCRIPTED', [
        t('The main route inspects real retained model responses. It is not fresh inference or training. If you want to demonstrate a new request, use a separate Q&A tab and keep the prepared tab intact.'),
        steps('Click Upload photo and choose a permitted JPEG/PNG up to 8 MiB. Keep private file-picker contents off the projector.', 'Check the new image and source title. A preview is not a completed response.', 'For a familiar image, draw a new crop of at least 32 × 32 pixels. Read the proposed action and its paired-input cost. Do not promise a particular label or score.', 'Click Run once only if A17 + B17 are named and you intend a new request. Load saved result means it already exists; describe it as a load.', 'Wait for the exact completed input and both answers. Old cards may remain attached to the previous input while the request runs. Interpret only the newly completed pair.'),
        say('live'),
        note('No new inference request was submitted during this corrected document review. The user’s screenshot-matched records already existed and were replayed in the actual app. If a new request is slow, do not submit it again; return to the prepared tab or the screenshots and recover the existing request after the talk.'),
        sub('If someone asks why CPU'),
        t('The trained compact students can run locally on CPU. A teacher model and rented GPU are not needed for deployment. Loading an existing response runs neither student; a new Run executes both.'),
    ]),
    ('Recovery and the final rehearsal', 'KEEP STATE, NUMBERS AND CLAIMS TOGETHER', [
        table(['Situation', 'What to do'], [
            ['The results do not match this guide', 'Check request prefixes and source bounds. A different focus creates different crops. Do not claim that the expected numbers are on screen. Restore the prepared tab or use the PDF fallback.'],
            ['New draft, old answers', 'Say “This is only the proposed input.” Load the exact saved plan, or Show completed input on the stage. Do not attribute old scores to the draft.'],
            ['A is near 50 but the label is unchanged', 'Explain exactly that: the top label holds while the score falls. It does not mean 50% accuracy or a wrong label.'],
            ['Selecting Detail 5 changes no scores', 'Expected. It selects actual pixels and geometry, not a per-tile prediction or inference run.'],
            ['Calculator and main cards differ', 'Expected away from 50/50. Reset to deployed 50/50. The recorded answers remain fixed.'],
            ['The exact saved plan is unavailable', 'Use Guide pages 3–8 as screenshots. Say that the responses were recorded earlier. Then return to slides 31–32.'],
            ['You are running late', 'Skip the slider, not the drop in A. Explain the branch cards, then Whole study. Be back on slide 31 by demo 4:00.'],
        ], [162,347]),
        sub('Three rehearsals, in order'),
        steps('Click-only: whole → 80 → 60 → 40 → 20 → Pull apart → Detail 5 → slider 0 → 100 → reset → Whole study.', 'Speak the SAY passages while making the same actions. Pause at A’s fall and let the audience see it.', 'Time the full team handover: slide 29 → slide 30 → browser → slide 31 → slide 32. Check the physical projector. Browser automation cannot measure your human pacing or projector readability.'),
        note('The 19-minute total leaves a two-minute margin below the requested 21-minute ceiling. This is a target, not a stopwatch-verified human performance. Do not extend the demo by touring every available tool.'),
    ]),
]


def main():
    PACK.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copy2(OLD/'Screenshots/07-optional-scanner.png', PACK/'Screenshots/08-optional-scanner.png')
    layout.setup_fonts()
    layout.styles()
    for name, pages, label in [
        ('Member_3_Script_v2', SCRIPT_PAGES, 'Member 3 - corrected script v2'),
        ('Member_3_Demo_Guide_v2', GUIDE_PAGES, 'Member 3 - corrected guide v2'),
    ]:
        target = OUT/(name+'.pdf')
        layout.build_pdf(target, pages, label)
        reader = PdfReader(target)
        assert len(reader.pages) == len(pages), (name, len(reader.pages), len(pages))
        assert all(page.extract_text().strip() for page in reader.pages)
        shutil.copy2(target, PACK/target.name)
        md = layout.markdown(pages, label)
        (PACK/(name+'.md')).write_text(md)
        (OUT/(name+'.md')).write_text(md)
    spoken = {k:layout.words(v) for k,v in SCRIPT.items() if k not in ['fallback','optional','live']}
    timing = {'target_total_minutes':19,'ceiling_minutes':21,'member3_clock':'13:30-19:00','demo_clock':'14:00-18:00','demo_seconds':240,'word_rate_basis':110,'words_by_passage':spoken,'spoken_words':sum(spoken.values()),'human_timing_measured':False}
    (PACK/'TIMING.json').write_text(json.dumps(timing, indent=2)+'\n')
    (PACK/'START_HERE.md').write_text('''# Member 3 - corrected version 2

Use this pack instead of the earlier 8 November Member 3 pack. Read **Member_3_Script_v2.pdf**, then follow **Member_3_Demo_Guide_v2.pdf** on the configured presentation laptop.

The corrected story explicitly includes A’s fall from approximately 99 to 50 on tight crops, while B remains above 90. It keeps the exact 20% crop selected for Pull apart and uses the recorded branch outputs to explain the 50/50 combination. It does not call 50% an accuracy, a tie, or a wrong answer.

The five saved records are the same focus as the user’s 8 November screenshot. The earlier centred ladder is a different crop plan. Do not mix its numbers with these screenshots, and do not press Centre focus in the prepared presentation tab. The guide includes exact request prefixes, source rectangles and an offline screenshot fallback.

Main route: whole → 80% → 60% → 40% → 20% → Pull apart → Detail 5 → overview weight 0% → 100% → reset 50/50 → Whole study. Switch out of PowerPoint at slide 30 and return to slide 31, then end on slide 32. The current presentation and app code are unchanged.

The corrected route was replayed in the actual local browser app using existing responses. This review submitted no new model requests and did no training. A new-live Q&A procedure is included separately and was not executed in this review. Optional scanner material is carried from the previous verified route. Scores remain uncalibrated and the upload has no independently verified reference label.

The ZIP includes two PDFs, editable Markdown, original browser screenshots, exact browser checks, timing targets and checksums. It contains no model checkpoints or duplicate caches. The PDFs are shareable; the local app still requires the configured laptop. Final human timing and projector checks remain necessary.
''')
    assert (PACK/'BROWSER_CHECKS.json').exists(), 'Browser checks must be recorded before packaging.'
    files = sorted(p for p in PACK.rglob('*') if p.is_file() and p.name not in ['MANIFEST.json','PACKAGE_VERIFICATION.json'])
    manifest = {'files':[{'path':p.relative_to(PACK).as_posix(),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in files]}
    (PACK/'MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
    archive = PACK.with_suffix('.zip')
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(PACK.rglob('*')):
            if p.is_file() and p.name!='PACKAGE_VERIFICATION.json':z.write(p,p.relative_to(PACK.parent))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for item in manifest['files']:
            data=z.read(PACK.name+'/'+item['path'])
            assert len(data)==item['bytes'] and hashlib.sha256(data).hexdigest()==item['sha256']
    result={'archive':archive.name,'bytes':archive.stat().st_size,'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'verified_payloads':len(files),'pdf_pages':{'script':len(SCRIPT_PAGES),'guide':len(GUIDE_PAGES)},'spoken_words':sum(spoken.values()),'visual_review':'pending final render check'}
    (PACK/'PACKAGE_VERIFICATION.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
