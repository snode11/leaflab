"""A shorter speaking route; existing evidence only, no demo/deck mutations."""
from pathlib import Path
from html import escape
import hashlib
import json
import shutil
import zipfile

from pypdf import PdfReader
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, Spacer, Frame, PageTemplate, KeepTogether
import build_member3_rehearsal_20261108 as ui

REPO = Path(__file__).resolve().parents[1]
BASE = Path('/Users/virayatta/Downloads/LeafLab_Member_3_Images6_2026-11-09')
PACK = Path('/Users/virayatta/Downloads/LeafLab_Member_3_Short_2026-11-10')
OUT = REPO/'output/pdf/LeafLab_Member_3_Short_2026-11-10'
ui.PACK, ui.DATE = PACK, '10 NOVEMBER 2026'

SAY = {
    'handover': 'The full test gives us the main result. Now I’ll show how the two trained models respond to one photo.',
    'opening': 'This is our bird-of-paradise photo. A had ordinary teaching; B had view-matched teaching. I’m loading their recorded results, so we can compare the same inputs.',
    'zoom': 'In the wider crop, A says Fire Lily. B keeps Bird of Paradise. In the tighter crop, both say Bird of Paradise. Only the view changed, not the models.',
    'paint': 'Back on the original photo, I hide this patch. Both still say Bird of Paradise. So an edit does not always change the answer.',
    'inside': 'Our model uses one overview and nine detail crops. The grey patch changed four of them. Here are the actual input pixels.',
    'tiles': 'Here is the original tile grid. Now I shuffle its pieces. A changes to Fire Lily. B keeps Bird of Paradise, but its score drops from about ninety-nine to fifty-three. Both models are affected.',
    'study': 'This photo shows behaviour, not accuracy. The full test gave a four point four percentage-point gain in mean recall. It also introduced new mistakes. Now back to the slides.',
    'conclusion': 'The full test supports view-matched teaching. But it did not improve every response. We also could not confirm an extra benefit from the pairing change.',
    'thanks': 'We improved the teaching while keeping the student small. The larger AI model helps during training, but the compact student runs the recognition. Thank you.',
}
ui.SCRIPT = SAY
ORDER = [
    ('handover', 'SLIDE 29 · 13:30-14:00 · THEN OPEN THE BROWSER FROM SLIDE 30'),
    ('opening', 'DEMO 0:00-0:25 · WHOLE PHOTO · POINT TO A AND B'),
    ('zoom', '0:25-1:05 · ZOOM LADDER · SELECT 80%, THEN 20%'),
    ('paint', '1:05-1:45 · PIXEL REVEAL · LOAD THE PATCH, THEN WIPE'),
    ('inside', '1:45-2:20 · PULL APART · DETAIL 8 · THEN CLOSE'),
    ('tiles', '2:20-3:10 · TILE LAB · INTACT GRID, THEN SCATTERED'),
    ('study', '3:10-3:35 · WHOLE STUDY · RETURN TO SLIDE 31 BY 4:00'),
    ('conclusion', 'SLIDE 31 · 18:00-18:30'),
    ('thanks', 'SLIDE 32 · 18:30-19:00 · FINISH'),
]
DEMO = ['opening', 'zoom', 'paint', 'inside', 'tiles', 'study']

t, note, sub, steps, table, shot, say = ui.t, ui.note, ui.sub, ui.steps, ui.table, ui.shot, ui.say
GUIDE = [
    ('Three image questions. One short route.', 'PRIVATE SETUP / NOT EXTRA SPEAKING', [
        t('Memory cue: FRAME - HIDE - SHUFFLE. Inspect the hidden patch briefly between Hide and Shuffle. Do not tour every tool. The full app and all its saved results stay available for questions.'),
        table(['Talk clock', 'Do'], [
            ['13:30-14:00', 'Slide 29, then slide 30 and the prepared browser.'],
            ['14:00-18:00', 'Four-minute browser window, including a 25-second return buffer.'],
            ['18:00-18:30', 'Slide 31: what we can claim.'],
            ['18:30-19:00', 'Slide 32: compact deployment and thanks.'],
        ], [119, 390]),
        sub('Prepare once, before the audience'),
        steps('Open the existing Flower Lab service. Do not restart it or refresh anyone else’s tab. Select images-6.jpeg, the 679 x 452 orange-flower scene. Set Follow one class to Bird Of Paradise.',
              'Open All records and select Hide painted record 11 / request d805d25a. Close records, then Edit this input. This restores the exact saved patch; do not redraw it during the timed route.',
              'Zoom Ladder > Centre focus > Load saved result. Verify the action says 0 new inputs. Select Whole-image PNG control 46e60058: A 70.46%, B 99.69%, both Bird Of Paradise.',
              'Leave the browser at the top and PowerPoint on slide 30. After the browser, return to that slide and advance once to slide 31.'),
        note('A fresh browser tab initially opens the older 447 x 447 bird image, not images-6. Choose the correct source explicitly. A saved result can hide the Run/Load bar until you choose a tool; that is expected.'),
        note('The current service has no allowance for new inputs. Exact saved Load and inspection still work. Do not extend the cap, rerun a model or promise a fresh experiment to follow this script.'),
        note('Target 19:00 overall, leaving two minutes below the 21:00 ceiling. The timing is a rehearsal budget, not a measured human performance. Speak the one-page script, not these setup notes.'),
    ]),
    ('1 / Change the frame', 'DEMO 0:00-1:05 / INTRODUCE, THEN USE TWO ZOOM LEVELS', [
        shot('02-zoom-80.png', 'At 80%, the two models give different labels. The strip keeps all five outcomes available.'),
        steps('Start on the whole-photo control. Give the short opening line. The AI teacher is not a third model running here: A17 and B17 are two already-trained compact students.',
              'The Zoom Ladder is already prepared. Click 80%, pause on the two labels, then click 20%. Do not repeat setup or read all five rows and every decimal.'),
        say('zoom'),
        table(['Selected view', 'A17', 'B17'], [
            ['80% / 7d6f3af2', 'Fire Lily 50.48%', 'Bird Of Paradise 95.69%'],
            ['20% / 76eccf32', 'Bird Of Paradise 97.86%', 'Bird Of Paradise 99.49%'],
        ], [127, 191, 191]),
        note('80% and 20% describe crop side lengths, not certainty. Crops are selected saved measurements. The full test, not this selected upload, supports the average teaching benefit.'),
    ]),
    ('2 / Hide a small patch', 'DEMO 1:05-1:45 / ONE MASK, ONE WIPE', [
        shot('08-paint-result.png', 'The manual grey patch is in the actual submitted input. Both top labels remain Bird Of Paradise.'),
        steps('Pixel Reveal > Load saved result, 0 new inputs. Confirm Hide painted / d805d25a, not a fresh draft or a different saved crop.',
              'Compare pixels > drag the divider once left and right > Back to saved input. Scores stay fixed while you wipe because this is an image comparison, not inference.'),
        say('paint'),
        note('A 68.01%, B 99.29%, both Bird Of Paradise. The mask roughly covers a purple patch near the bottom and some nearby pixels. It is a manual edit, not an automatically found flower/lesion region. Do not claim that unchanged labels prove the patch was irrelevant.'),
    ]),
    ('3 / Follow the patch into the inputs', 'DEMO 1:45-2:20 / NO SLIDER DETOUR', [
        shot('11-capture-before-after.png', 'Detail 8 shows the actual patch in the saved 224 x 224 model input.'),
        steps('Keep the painted result selected. Pull apart this answer > Detail 8. Point to 4 of 10 changed views and the before/after pixels.',
              'Close with Back to image. Do not scroll to the branch calculator or try its endpoints in the main route.'),
        say('inside'),
        note('The selected Detail 8 is the bottom-centre region [169,226,510,452] of the 679 x 452 input. A tile click selects pixels and geometry; it does not produce a new per-view prediction. This is not an attention map or proof of why the model answered.'),
    ]),
    ('4 / Shuffle the same pieces', 'DEMO 2:20-3:10 / KEEP B’S DECLINE IN THE STORY', [
        shot('06-tiles-scattered.png', 'A switches to Fire Lily. B keeps Bird Of Paradise, but its score also falls.'),
        steps('Tile Lab > Restore layout > Scatter tiles > Load saved result, 0 new inputs.',
              'Select Intact tile control, then Your tile arrangement. Compare B with its own intact-grid score, not with A’s differently named top-class score.'),
        say('tiles'),
        table(['Input', 'A17 top label / score', 'B17 top label / score'], [
            ['Intact / f3b91f7d', 'Bird Of Paradise 99.06%', 'Bird Of Paradise 99.05%'],
            ['Shuffled / 9cb81b65', 'Fire Lily 68.94%', 'Bird Of Paradise 53.00%'],
        ], [127, 191, 191]),
        note('Both grids use the same 678 x 450 pixels, omitting one right-edge column and two bottom rows. That is why this control differs from the whole-photo control. Keep Follow one class on Bird Of Paradise. A’s shuffled Bird score is 12.19%; its 68.94% top score belongs to Fire Lily.'),
    ]),
    ('Return early. Finish calmly.', 'DEMO 3:10-4:00 / THEN SLIDES 31 AND 32', [
        shot('13-whole-study.png', 'The complete-test finding is separate from the selected upload and edited images.'),
        steps('At demo 3:10, scroll to the header > Whole study. Point to +4.40 pp and both error counts. Do not read the entire table.',
              'Aim to leave the browser around 3:35. The remaining 25 seconds are for the window switch and pause, not another feature. Return to slide 30 and advance once to 31.',
              'On slides 31 and 32, use the two short closing passages. No extra photo explanation.'),
        t('Use the Study paragraph from the one-page script, then switch back to PowerPoint.'),
        sub('If you are behind'),
        t('Use the 2:30 rescue route: whole photo > Zoom 80%/20% > intact/shuffled tiles > Whole study. Skip Hide and the input inspection. Keep B’s drop to 53% and the full-study boundary. Do not try to catch up by speaking faster.'),
        note('If exact saved loading is unavailable, use these real screenshots and say they are recorded measurements. Do not troubleshoot on stage. Keep the hard browser return at 4:00.'),
    ]),
]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_script(path):
    pstyle = ParagraphStyle('spoken-short', fontName='Body', fontSize=12.4, leading=16.3, textColor=ui.INK, spaceAfter=0)
    cue = ParagraphStyle('private-cue', fontName='Bold', fontSize=8.2, leading=10.5, textColor=ui.MUTED, spaceAfter=4)
    story = [ui.para('THE SHORT VERSION / SAY THE PARAGRAPHS, NOT THE CLOCK CUES', 'kicker'),
             ui.para('Frame. Hide. Shuffle.', 'title'),
             ui.para('Four-minute demo. Finish the team talk around 19:00. Keep a calm pace.', 'note'), Spacer(1, 3)]
    for key, label in ORDER:
        story.append(KeepTogether([Paragraph(escape(label), cue), Paragraph(escape(SAY[key]), pstyle), Spacer(1, 10)]))
    doc = ui.Doc(str(path), pagesize=ui.A4, title='Member 3 - short natural script', author='LeafLab')
    doc.footer_label = 'Member 3 - short script / optional tools are not part of the talk'
    doc.addPageTemplates(PageTemplate(id='short', frames=[Frame(ui.MARGIN,43,ui.CONTENT_W,ui.H-93,leftPadding=0,bottomPadding=0,rightPadding=0,topPadding=0)], onPage=ui.page_frame))
    doc.build(story)


def main():
    PACK.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (PACK/'Screenshots').mkdir(exist_ok=True)
    shutil.copy2(BASE/'images-6.jpeg',PACK/'images-6.jpeg')
    pictures = ['02-zoom-80.png', '08-paint-result.png', '11-capture-before-after.png', '06-tiles-scattered.png', '13-whole-study.png']
    for name in pictures:
        target=PACK/'Screenshots'/name
        if not target.exists():
            shutil.copy2(BASE/'Screenshots'/name,target)
    ui.setup_fonts(); ui.styles()
    words = {key:ui.words(value) for key,value in SAY.items()}
    total = sum(words.values()); demo = sum(words[k] for k in DEMO)
    assert total <= 250 and demo <= 180, (total, demo)
    build_script(OUT/'Member_3_Short_Script.pdf')
    ui.build_pdf(OUT/'Member_3_Short_Guide.pdf', GUIDE, 'Member 3 - short operator guide')
    for name,count in [('Member_3_Short_Script',1),('Member_3_Short_Guide',6)]:
        path=OUT/(name+'.pdf');reader=PdfReader(path)
        assert len(reader.pages)==count,(name,len(reader.pages),count)
        shutil.copy2(path,PACK/path.name)
    script_md=['# Member 3 - short natural script','', '10 November 2026. Speak only the paragraphs below. Current demo and PowerPoint remain unchanged.','']
    for key,label in ORDER:
        script_md.extend(['## '+label,'',SAY[key],''])
    (PACK/'Member_3_Short_Script.md').write_text('\n'.join(script_md))
    (PACK/'Member_3_Short_Guide.md').write_text(ui.markdown(GUIDE,'Member 3 - short operator guide').replace('8 November 2026.','10 November 2026.'))
    timing = {'date':'2026-11-10','script_words':total,'browser_words':demo,'old_script_words':462,'old_browser_words':341,'word_reduction_percent':round(100*(1-total/462),1),'browser_target_seconds':240,'browser_content_budget_seconds':215,'window_switch_buffer_seconds':25,'team_target_seconds':1140,'team_ceiling_seconds':1260,'human_timed_rehearsal_measured':False,'speech_seconds_at_90_wpm':round(total/90*60,1),'browser_speech_seconds_at_90_wpm':round(demo/90*60,1),'private_script_cues_in_spoken_count':False,'main_tools':['Zoom Ladder','Pixel Reveal','actual capture inspection','Tile Lab','Whole study'],'optional_only':['Keep/Remove','Stress test','branch slider','Reel playback'],'new_inference':False,'new_training':False}
    (PACK/'TIMING.json').write_text(json.dumps(timing,indent=2)+'\n')
    data=json.loads((BASE/'MEASUREMENTS.json').read_text())
    prefixes=['46e60058','7d6f3af2','76eccf32','d805d25a','f3b91f7d','9cb81b65']
    checks=[]
    for prefix in prefixes:
        row=next(r for r in data['rows'] if r['id'].startswith(prefix))
        checks.append({'id':row['id'],'source_sha256':row['source_sha256'],'dimensions':row['dimensions'],'A':row['models']['A']['top'][0],'B':row['models']['B']['top'][0]})
    (PACK/'RESULT_KEY.json').write_text(json.dumps({'source':'images-6.jpeg','source_sha256':data['source']['image']['sha256'],'records':checks,'source_record_date':'2026-11-09','note':'Existing local CPU measurements, not new accuracy estimates. Full original measurements are in the 9 November pack.'},indent=2)+'\n')
    (PACK/'START_HERE.md').write_text(f'''# Member 3 - shorter and easier to speak

Use Member_3_Short_Script.pdf: one page, {total} spoken words, including slide 29 and the two closing slides. The browser portion is {demo} words, down from 341. Read the short paragraphs; the clock/action lines are private cues.

Memory cue: FRAME - HIDE - SHUFFLE. The four-minute route keeps three image experiments and one actual-input inspection, then returns to the full study. Keep/Remove, quality changes, the branch slider and Reel playback are for questions, not required narration. No tools or records were removed.

Use Member_3_Short_Guide.pdf for private setup, exact clicks, authentic screenshots, results and the short emergency route. Do setup before the audience arrives. Every planned input is an existing saved record; do not draw a different mask or make fresh requests during this route.

Leave PowerPoint on slide 30 while the browser is open. Return to slide 31 by 18:00 total, finish slide 32 around 19:00. That leaves two minutes below the 21-minute ceiling, assuming the existing 13:30 handover. The buffer is not permission to add extra demonstrations. Human timing and physical projection still need rehearsal.

The app, editable PPT, model weights and Member 1/2 materials are unchanged. No new model execution or training. This local short pack supersedes the required speaking route in the 9 November pack, not its full evidence or optional tool reference. The existing GitHub Release was not overwritten by this revision.
''')
    payloads=sorted(p for p in PACK.rglob('*') if p.is_file() and p.name not in ['MANIFEST.json','VERIFICATION.json'])
    manifest={'files':[{'path':p.relative_to(PACK).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p)} for p in payloads]}
    (PACK/'MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
    archive=PACK.with_suffix('.zip')
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(PACK.rglob('*')):
            if p.is_file() and p.name!='VERIFICATION.json':z.write(p,p.relative_to(PACK.parent))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for item in manifest['files']:
            raw=z.read(PACK.name+'/'+item['path']);assert len(raw)==item['bytes'] and hashlib.sha256(raw).hexdigest()==item['sha256']
    print(json.dumps({'pack':str(PACK),'zip':str(archive),'bytes':archive.stat().st_size,'sha256':sha(archive),'script_pages':1,'guide_pages':6,'spoken_words':total,'browser_words':demo,'word_reduction_percent':timing['word_reduction_percent'],'visual_review':'pending'},indent=2))


if __name__=='__main__':
    main()
