"""Create the project-linked Member 3 rehearsal guide from verified screens."""
from pathlib import Path
import hashlib
import json
import re
import shutil
import zipfile

from pypdf import PdfReader
from reportlab.pdfgen import canvas
import build_member3_illustrated_20261110 as base

REPO = Path(__file__).resolve().parents[1]
PACK = Path('/Users/virayatta/Downloads/LeafLab_Aligned_Presentation_2026-11-11/Member_3')
OUT = REPO / 'output/pdf/LeafLab_Aligned_Presentation_2026-11-11'
base.DECK = PACK.parent / 'Presentation/LeafLab_Final_Defense_41_Slides_2026-11-11.pptx'
base.SHOTS = PACK / 'Screenshots'
W, H = 960, 860
para, shot, sha = base.para, base.screenshot, base.sha


def card(title, clock, image, action, point, say, next_, check, why, browser=True, crop=None):
    return dict(title=title, clock=clock, image=image, action=action, point=point,
                say=say, next=next_, check=check, why=why, browser=browser, crop=crop)


CARDS = [
    card('Introduce what we built.', 'SLIDE 37 / TALK 14:00-14:30', 'slide-37.png',
         'Advance through silent divider 36. Show slide 37 briefly.',
         'The follow-ups did not replace the main A/B comparison.',
         "My part connects those experiments to the working system. Adaptive teaching and feature transfer did not justify replacing the main recipe. The separate bridge study scored higher, but used examined validation data. Our strongest recognition evidence remains the complete official test. Now let's inspect the two trained students.",
         'Advance to slide 38. Have the prepared browser ready.',
         'F is B plus feature guidance, compared with C. It is not C plus feature guidance.',
         'Connect the completed experiments to a working recognizer, not a second results slideshow.', False),
    card('Open the browser on this cue.', 'SLIDE 38 / SWITCH AT 14:30', 'slide-38.png',
         'Switch to Flower Lab. The slide and browser show the same uploaded photograph.',
         'The browser route uses images-6.jpeg, the 679 x 452 bird photograph.', '',
         'Start the next passage when the whole photo and both answers are visible.',
         'Slide 38 opens the browser. Return through silent divider 39 to 40, then conclude on 41.',
         'One continuous case keeps the methodology, controls and answers connected.', False),
    card('Two trained students, one input.', 'BROWSER 0:00-0:30', '01-whole.png',
         'Select Whole-image PNG control. Keep Follow one class set to Bird Of Paradise.',
         'Whole input: A17 Bird 70.46%; B17 Bird 99.69%.',
         "These are two real, trained flower recognizers. A already learned from a teacher; B also received guidance matched to each view. Their architecture is the same. I'm using recorded runs here so we can inspect the exact inputs and answers.",
         'Select 80% side crop.',
         'Request 46e60058. Uploaded photo: no independently verified class label. This action loads, not runs.',
         'This is the implemented A/B comparison from the methods section, not two unrelated AI products.'),
    card('Framing changes the model inputs.', 'BROWSER 0:30-0:50', '02-zoom80.png',
         'Click 80% side crop. Point to the different labels, not just the larger score.',
         'A17 Fire Lily 50.48%; B17 Bird 95.69%. Crop: 543 x 362.',
         "Changing the frame rebuilds the overview and nine details. A now chooses Fire Lily. That matters because a photograph's framing changes the evidence our recognizer actually receives.",
         'Select 20% side crop. Keep the same centre focus.',
         "Request 7d6f3af2. A's Bird score is 49.45%; 50.48% belongs to Fire Lily.",
         'The ten-view recipe acts on the submitted image. Zooming is not simply magnifying an unchanged internal feature.'),
    card('Read the complete response, not one crop.', 'BROWSER 0:50-1:10', '03-zoom20.png',
         'Click 20% side crop. Point across all five measured positions.',
         'A17 Bird 97.86%; B17 Bird 99.49%. B was 78.87% at 60%.',
         "A returns to Bird of Paradise here. B keeps that label throughout, but its score also falls and recovers. The lesson is not 'zoom more'; it is to check the whole response, not one impressive crop.",
         'Pixel Reveal > Load saved result for the prepared patch.',
         'Request 76eccf32; 136 x 90. This is not the older square upload with different 20% scores.',
         'The tool tests sensitivity to framing. It does not prove that a tighter crop improves accuracy.'),
    card('Ask what the final label hides.', 'BROWSER 1:10-1:25', '04-patch.png',
         'Pixel Reveal > Load saved result. Then Pull apart this answer.',
         'The real submitted image contains the grey patch. Both final labels are Bird.',
         "Now I'll hide a small part without changing the canvas. Both final labels agree. Does that mean they reached the answer in the same way?",
         'Read the overview, pooled details and final columns.',
         'Saved Hide painted request d805d25a. A17 68.01%; B17 99.29%. Do not redraw a different patch.',
         'A controlled input edit can reveal disagreement that a single top label conceals.'),
    card('Trace the actual branch computation.', 'BROWSER 1:25-1:55', '05-branches.png',
         'Read A across the table; then B. Compare branches within each student.',
         'A: Bird overview / Fire Lily details / Bird final. B: Bird in both branches.',
         "Not here. A's overview prefers Bird of Paradise, but its detail branch prefers Fire Lily. B's branches agree. This is why we inspect the computation: the winning label alone hides how the model combined conflicting evidence.",
         'Try the branch balance > Overview only.',
         'A Bird: (99.89% + 36.13%) / 2 = about 68.01%. Do not average Bird 99.89% with Fire Lily 58.24%.',
         'This turns the two-branch diagram and fusion formula into an inspectable implemented calculation.', crop=(0,0,1600,760)),
    card('Isolate the overview contribution.', 'BROWSER 1:55-2:10', '06-overview-only.png',
         'Click Overview only. No model is rerun.',
         'Calculated answers: both Bird; A17 99.89%, B17 99.95%.',
         'This control uses the saved branch scores. With only the overview, both select Bird of Paradise.',
         'Click Details only.',
         'Saved-score what-if. The stored deployed responses are not changed.',
         'An intervention on the fusion calculation isolates a branch; it is not a new trained model.', crop=(50,80,1500,630)),
    card('Now isolate the pooled details.', 'BROWSER 2:10-2:20', '07-details-only.png',
         'Click Details only. Point to A changing category.',
         'Calculated answers: A17 Fire Lily 58.24%; B17 Bird 98.63%.',
         'With only the details, A switches to Fire Lily. Its overview therefore matters to the deployed answer.',
         'Click Deployed 50/50.',
         'Details means the pooled branch, not an individual crop prediction.',
         'For this stored response, the overview changes the winning class of the fused answer.', crop=(50,80,1500,630)),
    card('Restore and explain the actual rule.', 'BROWSER 2:20-2:40', '08-restored.png',
         'Click Deployed 50/50. Confirm both stored final answers are recovered.',
         'A17 Bird 68.01%; B17 Bird 99.29%.',
         "Restoring fifty-fifty brings A back. We average the score for each same class, not the two winning percentages. This is the prediction rule from our methodology, working on an actual response.",
         'Inspect the actual input views > Detail 8 - pixels changed.',
         'Only the calculator changed. No weights, recorded probabilities or saved outputs were modified.',
         'The audience can connect the result to the formula, instead of treating the app as an unexplained classifier.', crop=(50,80,1500,630)),
    card('Connect the patch to the ten views.', 'BROWSER 2:40-3:05', '09-detail8.png',
         'Select Detail 8. Point from its source bounds to the actual before/after captures.',
         '4 of 10 inputs changed: overview and Details 7, 8, 9.',
         "Here are the actual model inputs. The patch reached four overlapping views. These are the kinds of views that B received matching guidance for during training. This shows the implementation, not proof of why B improved overall.",
         'Back to image > Tile Lab > Restore layout > Scatter tiles > Load saved result.',
         'Detail 8: [169,226,510,452], captured at 224 x 224. Captures are not saliency or teacher images.',
         'This demonstrates what a view means in view-matched teaching. It does not invent a causal explanation.'),
    card('Use the right arrangement control.', 'BROWSER 3:05-3:20', '10-intact.png',
         'Load the prepared tile experiment, then select Intact tile control.',
         'Both Bird: A17 99.06%; B17 99.05%. The shared grid is 678 x 450.',
         "Finally, keep the tile pixels but change their arrangement. We compare with the intact grid, so the control has the same pixels.",
         'Select Your tile arrangement.',
         'Intact request f3b91f7d. Both grid versions omit the same edge pixels; do not use the 679 x 452 original as this control.',
         'A matched control makes the manipulation interpretable rather than a random visual effect.'),
    card('Do not hide the weaker response.', 'BROWSER 3:20-3:50', '11-shuffled.png',
         'Click Your tile arrangement. Show the changed label and the score drop.',
         'A17 Fire Lily 68.94%; B17 Bird 53.00%, down from 99.05%.',
         'A changes category. B keeps Bird of Paradise, but falls to fifty-three percent. So B was affected too. This is a useful stress test, not evidence that B is always robust.',
         'Open Whole study.',
         'Request 9cb81b65. B loses about 46.05 percentage points. Scores are not calibrated confidence.',
         'Inspecting failures is useful for understanding the deployed recognizer and choosing future reliability tests.'),
    card('Separate the demonstration from the test.', 'BROWSER 3:50-4:15 / RETURN BY 4:30', '12-study.png',
         'Whole study: point to the gain, then both corrections and regressions.',
         '+4.40 pp mean macro recall; 1,182 corrections and 417 regressions.',
         'Our demo explains the recognizer and exposes failure modes. Overall improvement comes from the complete test: four point four percentage points, with corrections and regressions both counted.',
         'Switch back to PowerPoint. Pass silent divider 39 and stop at slide 40.',
         '6,149 unique test photos x 3 fitted seeds = 18,447 seed-photo outcomes, not unique photos.',
         'The working tool supports inspection; the complete test supports the research performance claim.'),
    card('Say exactly what remains unresolved.', 'SLIDE 40 / TALK 19:00-19:30', 'slide-40.png',
         'Show slide 40. Do not reopen the browser during this passage.',
         'A measured recipe benefit is not a guarantee or a confirmed pairing mechanism.',
         'The result supports adding view guidance under our tested conditions. It does not guarantee a better answer for every photograph, and the relative-pairing explanation is still unresolved. New photographs and a reliable rejection option are the next practical checks.',
         'Advance to slide 41.',
         'An interval crossing zero does not prove that C and D are equivalent.',
         'State a specific next research need, instead of ending with a generic disclaimer.', False),
    card('Close on the actual contribution.', 'SLIDE 41 / TALK 19:30-20:00', 'slide-41.png',
         'Finish on slide 41. Point to Built, Tested and Inspectable: these are the three project outputs.',
         'Working recognizer + controlled teaching comparison + inspectable computation.',
         "We built a compact recognizer, compared four teaching methods, and made the responses inspectable. Matching-view guidance improved average recall by four point four percentage points without enlarging the architecture. The relative term added less; its pairing explanation remains unresolved. The teacher is used during training, not recognition. Thank you.",
         'End the timed presentation. Take questions.',
         'Keep the metric as mean macro recall across the three fitted seeds. Do not claim a new architecture or universal robustness.',
         'The conclusion combines what was built, what was measured and the practical deployment implication.', False),
]


def frame(c, number, total, section):
    c.setFillColor(base.PAPER); c.rect(0,0,W,H,fill=1,stroke=0)
    c.setFillColor(base.INK); c.setFont('Bold',10)
    c.drawString(30,H-25,'LEAFLAB / MEMBER 3 / '+section)
    c.setFillColor(base.MUTE); c.setFont('Body',9)
    c.drawRightString(W-30,15,f'11 NOV 2026 | {number} / {total}')
    c.setStrokeColor(base.LINE); c.line(30,32,W-30,32)


def preparation(c,total):
    frame(c,1,total,'PREPARE')
    para(c,'Show the system. Explain the research.',30,810,900,33,39,'Head')
    para(c,'Read only SAY aloud. WHY and CHECK are private reminders. Screens are genuine recorded model responses, not illustrative scores.',30,754,900,13,18)
    shot(c,'00-orientation.png',(30,350,900,370),None)
    para(c,'Prepare this exact route before the talk',30,328,900,23,28,'Head')
    lines=[
        ('1 / Photo','Change photo > images-6.jpeg (679 x 452). Set Follow one class to Bird Of Paradise.'),
        ('2 / Patch','All records > Hide painted d805d25a > Open > Close records > Edit this input. Restore the saved mask, not a newly drawn approximation.'),
        ('3 / Ladder','Zoom Ladder > Centre focus > Load saved result. Verify 0 new inputs, five measured positions and both scores on every card. Select Whole-image PNG control.'),
        ('4 / Windows','Slide 38 shows this same photo and opens the browser. Return through silent divider 39 to 40; conclude on 41. Use the matching November 11 deck and fresh PDF.'),
    ]
    y=291
    for label,text in lines:
        para(c,label,30,y,110,12,16,'Bold')
        h=para(c,text,150,y,780,12,16,max_h=34);y-=h+15
    para(c,'If Run appears instead of Load saved result, the draft does not match the saved input. Restore the exact record. A new request would require a fresh result and a fresh explanation.',30,98,900,11,15,color=base.MUTE,max_h=31)
    para(c,'Team target 20:00; ceiling 21:00. Browser budget 4:30. Practise with a stopwatch: these are allocations, not measured human speaking times.',30,56,900,10,13,color=base.MUTE,max_h=26)


def purpose_page(c,total):
    frame(c,2,total,'UNDERSTAND')
    para(c,'Three things this demo must establish.',30,810,900,33,39,'Head')
    y=750
    blocks=[
        ('1 / A working recognizer','The input is converted to one overview and nine actual detail views. Two separately trained Compact102 students produce real branch scores and a final answer. The teacher is absent at deployment.'),
        ('2 / An inspectable decision','A shared final label can hide branch disagreement. The saved-score calculator reproduces the deployed 50/50 rule and can isolate each branch. It explains how this response was computed, not why all learned weights developed.'),
        ('3 / A tested teaching change','The complete official test supports the average +4.40 pp benefit. This selected uploaded photograph and its edits illustrate behaviour; they do not measure accuracy or establish a causal training mechanism.'),
    ]
    for title,text in blocks:
        c.setFillColor(base.GREEN if title[0]!='2' else base.LILAC);c.roundRect(30,y-112,900,112,7,fill=1,stroke=0)
        para(c,title,46,y-15,866,19,24,'Head')
        para(c,text,46,y-47,866,12,17,max_h=55);y-=129
    para(c,'Remember the route, not a list of numbers',30,347,900,23,28,'Head')
    para(c,'FRAME / MASK / TRACE / REARRANGE / WHOLE TEST',30,309,900,17,22,'Bold')
    para(c,'The useful question is: what changes in the recognizer when its input changes, and how is its answer formed? The result is not “B has the bigger number”.',30,273,900,13,18)
    para(c,'If the judge asks why this is useful',30,216,900,21,27,'Head')
    para(c,'It lets us inspect a compact recognizer beyond its final label: which pixels were submitted, which views changed, whether its branches disagree and how the final answer was calculated. That makes failures easier to examine. The test study tells us whether the teaching recipe improves recognition on average.',30,179,900,13,18)
    para(c,'For questions only: Keep/Remove tests region versus context; Region Scanner measures nine separate covered inputs, not attention; Stress test changes image quality. Do not add them to the timed route unless they answer a specific question.',30,91,900,11,15,color=base.MUTE,max_h=46)


def render_card(c,d,index,total):
    frame(c,index+3,total,'SCREEN + SCRIPT')
    c.setFont('Bold',10);c.setFillColor(base.MUTE);c.drawRightString(W-30,H-25,d['clock'])
    para(c,f'{index+1:02d} / '+d['title'],30,812,900,29,34,'Head',max_h=36)
    para(c,'DO  '+d['action'],30,769,900,11.5,15,max_h=31)
    shot(c,d['image'],(30,315,900,421),d['crop'])
    para(c,'POINT  '+d['point'],30,303,900,11,14,'Bold',max_h=29)
    c.setFillColor(base.LILAC if d['say'] else base.GREEN);c.roundRect(30,169,900,94,7,fill=1,stroke=0)
    para(c,'SAY' if d['say'] else 'SWITCH',43,249,80,11,14,'Bold')
    para(c,d['say'] or 'No extra speech. Switch to the prepared browser, then continue on the next card.',135,250,778,14,19,max_h=76)
    para(c,'WHY  '+d['why'],30,154,900,11,15,max_h=31)
    para(c,'NEXT  '+d['next'],30,111,900,11,15,'Bold',max_h=31)
    para(c,'CHECK  '+d['check'],30,67,900,10,13,color=base.MUTE,max_h=28)


def markdown():
    p=['# Member 3 project demonstration and speaking guide',
       '11 November 2026. Use the current 41-slide presentation. Read only SAY aloud. Browser budget 4:30; Member 3 target six minutes; team target 20 minutes, ceiling 21.',
       '## What the demonstration contributes',
       'Show the implemented recognizer: edited pixels become actual views, branch outputs and a 50/50 final answer. Compare two separately trained A17/B17 students. The selected photo illustrates behaviour; only the complete official test supports the average teaching benefit.',
       '## Private setup',
       '1. Open http://127.0.0.1:53800/flower-lab. Choose images-6.jpeg, 679 x 452.\n2. Set Follow one class to Bird Of Paradise.\n3. All records > Hide painted d805d25a > Open > Close records > Edit this input.\n4. Zoom Ladder > Centre focus > Load saved result (0 new inputs). Wait until both scores appear on all five cards. Choose Whole-image PNG control.\n5. Start Member 3 on slide 37 after silent divider 36. Slide 38 opens the browser; return through silent 39 to 40, then 41.\n6. Use Presentation/LeafLab_Final_Defense_41_Slides_2026-11-11.pptx and its matching PDF. The deck, photos, return cues and notes are aligned with this guide.',
       'If Run appears instead of Load saved result, restore the matching saved input. Do not imply a loaded response is new inference. Do not redraw the patch or mix the 679 x 452 upload with the earlier square bird photo.']
    for i,d in enumerate(CARDS,1):
        p += [f"## {i:02d} {d['title']}",d['clock'],f"![Actual screen for this passage](Screenshots/{d['image']})",'**DO:** '+d['action'],'**POINT:** '+d['point'],'**SAY:** '+(d['say'] or '[Switch to the browser; no extra speech.]'),'**WHY:** '+d['why'],'**NEXT:** '+d['next'],'**PRIVATE CHECK:** '+d['check']]
    p += ['## Recovery and questions',
          'If a response or capture fails to load, do not infer its output from a thumbnail or older result. Use the corresponding screenshot in this PDF and say it is the previously recorded response. If you are behind time, skip the tile comparison, show the complete test, and return to slide 40. Do not rush the branch explanation.',
          'Keep/Remove asks region versus context. Region Scanner measures nine distinct covered inputs; it is not an attention map. Stress test compares controlled image degradation. These remain optional tools for a specific judge question, not extra stages in the timed path.',
          '## If asked why the demo is useful',
          'It makes the compact recognizer inspectable beyond its final label: actual input pixels, changed views, branch disagreement and the deployed fusion rule. That helps us examine failures. The complete test, not a selected impressive photo, establishes the average benefit of the teaching recipe.']
    return '\n\n'.join(p)+'\n'


def main():
    base.DECK_SHA=json.loads((PACK.parent/'VERIFICATION.json').read_text())['pptx_sha256']
    assert sha(base.DECK)==base.DECK_SHA,'Deck changed: recheck every slide cue.'
    base.setup_fonts();OUT.mkdir(parents=True,exist_ok=True)
    target=OUT/'Member_3_Project_Demo_Guide.pdf'
    c=canvas.Canvas(str(target),pagesize=(W,H),pageCompression=1)
    c.setTitle('LeafLab Member 3 - Demonstrate the Project');c.setAuthor('LeafLab')
    total=len(CARDS)+2
    preparation(c,total);c.showPage();purpose_page(c,total);c.showPage()
    for i,d in enumerate(CARDS):render_card(c,d,i,total);c.showPage()
    c.save();assert len(PdfReader(target).pages)==total
    shutil.copyfile(target,PACK/target.name)
    (PACK/'Member_3_Project_Demo_Guide.md').write_text(markdown())
    # Repository document keeps durable guidance without adding images/model outputs to Git.
    repo_md=markdown().replace('](Screenshots/',f']({base.SHOTS}/')
    (REPO/'docs/presentation/MEMBER_3_PROJECT_DEMO_20261111.md').write_text(repo_md)
    spoken='\n\n'.join(d['say'] for d in CARDS if d['say'])+'\n'
    (PACK/'Speaking_Text_Only.txt').write_text(spoken)
    words=lambda text:len(re.findall(r"\b[\w]+(?:['-][\w]+)*\b",text))
    browser_words=sum(words(d['say']) for d in CARDS if d['browser'])
    timing={'spoken_words':words(spoken),'browser_words':browser_words,'rate_words_per_minute':110,'estimated_browser_speech_seconds':round(browser_words/110*60,1),'browser_budget_seconds':270,'member3_budget_seconds':360,'human_timing_measured':False,'open_browser_on_slide':38,'return_to_slide':40,'conclude_on_slide':41,'silent_member3_dividers':[36,39]}
    assert browser_words<=375 and timing['spoken_words']<=520,timing
    (PACK/'TIMING.json').write_text(json.dumps(timing,indent=2)+'\n')
    shutil.copyfile(REPO/'docs/presentation/PPT_DEMO_ALIGNMENT_20261111.md',PACK/'PPT_Alignment.md')
    (PACK/'START_HERE.md').write_text('''# Member 3 final rehearsal guide

Open **Member_3_Project_Demo_Guide.pdf**. The first two pages explain setup and purpose. The following sixteen cards pair an actual screen with the action, natural speaking passage and reason for showing it. Read only SAY aloud. The cards are not additional presentation slides.

The route is frame > mask > branch calculation > actual captures > rearrange > complete test. Keep the whole five-scale response, branch disagreement, and B's score loss. It is not a contest to find a flattering number.

The browser uses real previously recorded A17/B17 model outputs. The branch calculator changes only a saved-score calculation. This route makes no new inference or training request. The app still supports explicit local model runs; do not describe replay as a new run.

Use the updated deck and matching native-PowerPoint PDF in **Presentation** beside this folder. The old deck is preserved separately. **PPT_Alignment.md** records the completed corrections. Slide 38 opens the browser, slide 40 is the return, and slide 41 closes. Treat this guide as the current Member 3 script; the earlier guides remain historical.

The editable Markdown and speaking-only text are included. Screenshots are authentic browser captures; slide images come from the matching native PowerPoint PDF. No photo pixels or scores were retouched. No models, private datasets or large experiment archives are included.

Budget: six minutes for Member 3, including 4:30 in the browser. The team target remains twenty minutes. A human timed rehearsal and the final PowerPoint/projector check are still required.
''')
    checks={'status':'awaiting final PDF visual inspection','prior_browser_validation':'17 authentic screens and 588 passing app tests from the preceding demo pass; app code unchanged in this slide-alignment pass','new_model_requests':0,'new_training':False,'updated_ppt_sha256':base.DECK_SHA,'user_tabs_untouched':True,'source_photo':'images-6.jpeg','source_dimensions':[679,452],'screenshots':len(list(base.SHOTS.glob('*.png'))),'pdf_pages':total,'human_timed_rehearsal':False,'powerpoint_native_render_verified':True}
    (PACK/'VERIFICATION.json').write_text(json.dumps(checks,indent=2)+'\n')
    print(json.dumps({'pdf':str(PACK/target.name),'timing':timing,'pages':total},indent=2))


def package():
    v=json.loads((PACK/'VERIFICATION.json').read_text())
    assert v['status']=='all final PDF pages rendered and visually inspected'
    assert v.get('browser_space_closed') is True
    rows=[{'path':p.relative_to(PACK).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p)} for p in sorted(PACK.rglob('*')) if p.is_file() and p.name!='MANIFEST.json']
    (PACK/'MANIFEST.json').write_text(json.dumps({'files':rows},indent=2)+'\n')
    target=PACK.with_suffix('.zip')
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(PACK.rglob('*')):
            if p.is_file():z.write(p,p.relative_to(PACK.parent))
    with zipfile.ZipFile(target) as z:
        assert z.testzip() is None
        for r in rows:
            data=z.read(PACK.name+'/'+r['path']);assert len(data)==r['bytes'] and hashlib.sha256(data).hexdigest()==r['sha256']
    print(json.dumps({'zip':str(target),'bytes':target.stat().st_size,'sha256':sha(target),'files':len(rows)},indent=2))


if __name__=='__main__':
    import sys
    package() if sys.argv[1:]==['--package-after-review'] else main()
