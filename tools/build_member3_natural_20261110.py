"""Conversational Member 3 narration; documents only, no model/browser execution."""
from pathlib import Path
import hashlib
import json
import shutil
import zipfile

from pypdf import PdfReader
import build_member3_rehearsal_20261108 as ui
import build_member3_short_20261110 as previous

REPO = Path(__file__).resolve().parents[1]
SOURCE = Path('/Users/virayatta/Downloads/LeafLab_Member_3_Short_2026-11-10')
PACK = Path('/Users/virayatta/Downloads/LeafLab_Member_3_Natural_2026-11-10')
OUT = REPO/'output/pdf/LeafLab_Member_3_Natural_2026-11-10'
SAY = {
    'handover': 'Those follow-up checks answer different questions from the official test. For the demo, I’ll stay with our main comparison. Let’s see how the same two trained models respond when we change one photo.',
    'opening': 'This is the photo I’ll use. Both models see exactly the same input. A had ordinary teaching, while B had view-matched teaching. I’ll load results we recorded earlier, so we can compare several changes without waiting for new runs.',
    'zoom': 'First, let’s change the frame. In this wider crop, A changes from Bird of Paradise to Fire Lily, while B keeps Bird of Paradise. Now I’ll choose the tighter crop. Both give Bird of Paradise again. So getting closer changes their responses, but not in one simple direction.',
    'paint': 'Next, I’ll go back to the full photo and hide this small patch. The divider shows exactly what I covered. Both models still give Bird of Paradise here. This change affects their scores, but not their top labels.',
    'inside': 'To connect that to our method, I’ll open the actual model inputs. Remember the overview and nine detail crops? The patch appears in four of those ten views. Here is one of the changed detail crops.',
    'tiles': 'Finally, I’ll keep the image pieces but change their order. Here is the intact grid; here is the shuffled version. A now gives Fire Lily. B still gives Bird of Paradise, but notice its score: it drops from about ninety-nine to fifty-three. That drop matters. B kept its label, but the edit clearly affected its score.',
    'study': 'These examples let us explore the models. They don’t tell us overall accuracy. For that, we return to the full test: a four point four percentage-point gain in mean macro recall, with both corrected answers and new mistakes.',
    'conclusion': 'So our main finding is that matching the teacher’s guidance to the views helped the compact student on average. The additional pairing change did not have a confirmed benefit.',
    'thanks': 'The useful part is that we keep the same small student for recognition. The larger teacher helps during training, but it does not need to run in this demo. Thank you.',
}
ORDER = [
    ('handover', 'SLIDE 29 / 13:30-14:00 / THEN SLIDE 30 AND BROWSER'),
    ('opening', 'DEMO 0:00-0:30 / WHOLE PHOTO / POINT TO A AND B'),
    ('zoom', '0:30-1:20 / SELECT THE 80% CROP, THEN THE 20% CROP'),
    ('paint', '1:20-2:00 / LOAD THE SAVED PATCH / WIPE ONCE'),
    ('inside', '2:00-2:35 / PULL APART / DETAIL 8 / BACK TO IMAGE'),
    ('tiles', '2:35-3:35 / INTACT GRID, THEN SHUFFLED GRID'),
    ('study', '3:35-4:05 / WHOLE STUDY / THEN 25 SECONDS TO RETURN'),
    ('conclusion', 'SLIDE 31 / 18:30-19:00'),
    ('thanks', 'SLIDE 32 / 19:00-19:30 / FINISH'),
]
DEMO_KEYS = ['opening', 'zoom', 'paint', 'inside', 'tiles', 'study']


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def speaking_pages():
    pages = []
    for first, last, title in [(0, 4, 'Let’s change what they see.'), (4, 9, 'Follow the edit. Then shuffle.')]:
        blocks = [] if first else [ui.note('Read the connected paragraphs in your own voice. The small action headings are private cues, not words to say. Pause on the changed image or label; you do not have to recite every score.')]
        for key, label in ORDER[first:last]:
            blocks.extend([ui.sub(label), ('say', SAY[key])])
        pages.append((title, 'MEMBER 3 / NATURAL SPOKEN VERSION / '+('1 OF 2' if not first else '2 OF 2'), blocks))
    return pages


def operator_pages():
    pages = []
    for title, kicker, blocks in previous.GUIDE:
        pages.append((title, kicker, [(kind, value) for kind, value in blocks if kind != 'say']))
    pages[0] = ('Prepare the route, not a speech to rush.', 'PRIVATE SETUP / BEFORE THE AUDIENCE', [
        ui.t('The spoken script is a connected explanation, not a list of captions. Keep the route to FRAME - HIDE - SHUFFLE, with one brief look at the actual inputs. Leave other tools for questions.'),
        ui.table(['Talk clock', 'Action'], [
            ['13:30-14:00', 'Slide 29, then slide 30 and the prepared browser.'],
            ['14:00-18:30', 'Browser: 4:30, including 25 seconds to return.'],
            ['18:30-19:00', 'Slide 31: what the evidence supports.'],
            ['19:00-19:30', 'Slide 32: compact deployment and thanks.'],
        ], [119, 390]),
        ui.sub('Prepare once'),
        ui.steps('Use the existing Flower Lab service and select images-6.jpeg, the 679 x 452 scene. Keep Follow one class on Bird Of Paradise. Leave other people’s tabs alone.',
                 'All records > Hide painted, request d805d25a > Close records > Edit this input. This restores the exact saved patch. Do not redraw it in the timed route.',
                 'Zoom Ladder > Centre focus > Load saved result. It must reuse the exact saved inputs, not request fresh inference. Select Whole-image PNG control 46e60058: A 70.46%, B 99.69%, both Bird Of Paradise.',
                 'Leave the browser at the top and PowerPoint on slide 30. After the browser return to that slide, then advance to slide 31.'),
        ui.note('Use the two-page spoken script, not this private guide, for narration. Memorise the reason for each action rather than every word. A short pause while the image changes is part of the demonstration.'),
        ui.note('Screenshots and the earlier browser-flow receipt were captured on 10 November before this wording revision. Their status counters are historical, not a requirement to change the local allowance. This revision makes no new model request or browser interaction.'),
        ui.note('The 19:30 team finish assumes a 13:30 handover. That leaves 90 seconds below 21:00, not extra material to fill. Human timing and projection still need rehearsal.'),
    ])
    pages[1] = (pages[1][0], 'DEMO 0:00-1:20 / INTRODUCE, THEN CHANGE THE FRAME', pages[1][2])
    pages[2] = (pages[2][0], 'DEMO 1:20-2:00 / ONE SAVED PATCH, ONE WIPE', pages[2][2])
    pages[3] = (pages[3][0], 'DEMO 2:00-2:35 / CONNECT THE EDIT TO THE METHOD', pages[3][2])
    pages[4] = (pages[4][0], 'DEMO 2:35-3:35 / BOTH MODELS ARE AFFECTED', pages[4][2])
    pages[5] = ('Return to the evidence, then close.', 'DEMO 3:35-4:30 / THEN SLIDES 31 AND 32', [
        ui.shot('13-whole-study.png', 'The complete-test finding is separate from this selected photo and its edited views.'),
        ui.steps('At about 3:35, scroll to the header > Whole study. Point to +4.40 pp and the corrections/regressions. Use the Study paragraph, not a table-by-table explanation.',
                 'Leave the browser around 4:05. The remaining 25 seconds are for returning to PowerPoint. Return to slide 30 and advance once to slide 31.',
                 'Read the two short closing passages on slides 31 and 32. Finish around 19:30, not at the 21-minute ceiling.'),
        ui.sub('If you are behind'),
        ui.t('Keep Zoom 80%/20%, then intact/shuffled tiles, then Whole study. Skip Hide and the input inspection. Say: “I’ll move straight to changing the arrangement.” Do not speak faster. Keep B’s drop to 53% and the distinction between the photo and the full test.'),
        ui.note('If saved loading is unavailable, use these genuine screenshots and say they are recorded results. Do not troubleshoot a fresh request on stage. No automatic inference or teacher run is part of this route.'),
    ])
    return pages


def main():
    PACK.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (PACK/'Screenshots').mkdir(exist_ok=True)
    for p in sorted((SOURCE/'Screenshots').glob('*.png')):
        shutil.copy2(p, PACK/'Screenshots'/p.name)
    for name in ['images-6.jpeg', 'RESULT_KEY.json']:
        shutil.copy2(SOURCE/name, PACK/name)
    shutil.copy2(SOURCE/'BROWSER_CHECK.json', PACK/'EARLIER_BROWSER_CHECK.json')
    ui.PACK, ui.DATE = PACK, '10 NOVEMBER 2026'
    ui.setup_fonts(); ui.styles()
    script_pages, guide_pages = speaking_pages(), operator_pages()
    word_counts = {k:ui.words(v) for k,v in SAY.items()}
    total, demo = sum(word_counts.values()), sum(word_counts[k] for k in DEMO_KEYS)
    assert 330 <= total <= 400 and 240 <= demo <= 290, (total,demo)
    for name, pages, expected in [('Member_3_Natural_Script',script_pages,2), ('Member_3_Action_Guide',guide_pages,6)]:
        pdf = OUT/(name+'.pdf')
        ui.styles()
        if name=='Member_3_Natural_Script':
            ui.STYLE['say'].fontSize=13.5
            ui.STYLE['say'].leading=18
            ui.STYLE['sub'].fontSize=10.8
            ui.STYLE['sub'].leading=14
            ui.STYLE['sub'].spaceAfter=7
        ui.build_pdf(pdf, pages, name.replace('_',' '))
        assert len(PdfReader(pdf).pages)==expected,(name,len(PdfReader(pdf).pages))
        shutil.copy2(pdf, PACK/pdf.name)
        md = ui.markdown(pages, name.replace('_',' ')).replace('8 November 2026.', '10 November 2026.')
        if name=='Member_3_Action_Guide':
            md=md.replace('Read SAY aloud; actions and checks are private cues.',
                          'Private action guide; use the Natural Script for spoken narration.')
        (PACK/(name+'.md')).write_text(md)
    timing = {'date':'2026-11-10', 'script_words':total, 'browser_words':demo, 'by_passage':word_counts,
              'browser_target_seconds':270, 'browser_content_budget_seconds':245, 'window_switch_buffer_seconds':25,
              'member3_target_seconds':360, 'team_handover_seconds':810, 'team_target_seconds':1170, 'team_ceiling_seconds':1260,
              'human_timed_rehearsal_measured':False, 'whole_script_seconds_at_90_wpm':round(total/90*60,1),
              'browser_speech_seconds_at_90_wpm':round(demo/90*60,1), 'browser_speech_seconds_at_110_wpm':round(demo/110*60,1),
              'private_cues_in_spoken_count':False, 'new_model_execution':False, 'ppt_modified':False}
    (PACK/'TIMING.json').write_text(json.dumps(timing,indent=2)+'\n')
    (PACK/'START_HERE.md').write_text(f'''# Member 3 - natural, not compressed

Use **Member_3_Natural_Script.pdf** instead of the earlier 233-word cue-card script. It has {total} spoken words, of which {demo} are in the browser. The two pages are deliberately spacious. Small headings tell you when to click; speak only the connected paragraphs. You may use your own words without changing the result.

The route is unchanged: frame > hide > inspect the actual inputs > shuffle > full study. The script now explains what each edit tests and connects one action to the next. It retains B’s score drop to 53%, not just favorable results. Other tools stay available for questions.

Use **Member_3_Action_Guide.pdf** once for setup, then keep it as a fallback. Set up before the audience arrives. Use the exact saved measurements: this route is not a new model run. You do not need to read out request IDs, every decimal or every private caveat.

Budget: slide 29 at 13:30, browser at 14:00, back to slide 31 by 18:30, finish slide 32 around 19:30. The browser has 4:30 including a 25-second window-switch allowance. That is 90 seconds below the 21-minute ceiling if the earlier members keep their allocation. Timing is a budget, not a measured performance; practise once with a stopwatch at your own normal pace.

These are existing measured results on images-6.jpeg, not a new accuracy evaluation. The earlier browser-flow receipt and screenshots are explicitly historical checks of this same route. The app, presentation, other members’ scripts, model weights and saved results are not edited by this authoring step. The previous packs and GitHub Release are not overwritten.
''')
    payloads = sorted(p for p in PACK.rglob('*') if p.is_file() and p.name not in ['MANIFEST.json','VERIFICATION.json'])
    manifest = {'files':[{'path':p.relative_to(PACK).as_posix(),'bytes':p.stat().st_size,'sha256':sha(p)} for p in payloads]}
    (PACK/'MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
    archive = PACK.with_suffix('.zip')
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(PACK.rglob('*')):
            if p.is_file() and p.name!='VERIFICATION.json': z.write(p,p.relative_to(PACK.parent))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for entry in manifest['files']:
            raw=z.read(PACK.name+'/'+entry['path'])
            assert len(raw)==entry['bytes'] and hashlib.sha256(raw).hexdigest()==entry['sha256']
    print(json.dumps({'words':total,'browser_words':demo,'pdf_pages':[2,6],'pack':str(PACK),
                      'zip':str(archive),'zip_bytes':archive.stat().st_size,'zip_sha256':sha(archive),
                      'visual_review':'pending'},indent=2))


if __name__=='__main__':
    main()
