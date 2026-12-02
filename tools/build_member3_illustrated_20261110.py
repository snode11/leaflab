"""Screenshot-matched Member 3 rehearsal cards. No app or model execution."""
from pathlib import Path
from html import escape
import hashlib
import json
import re
import zipfile

from PIL import Image
from pypdf import PdfReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

REPO = Path(__file__).resolve().parents[1]
PACK = Path('/Users/virayatta/Downloads/LeafLab_Member_3_Illustrated_2026-11-10')
SHOTS = PACK / 'Screenshots'
OUT = REPO / 'output/pdf/LeafLab_Member_3_Illustrated_2026-11-10'
DECK = Path('/Users/virayatta/Downloads/LeafLab_Final_Defense_41_Slides_2026-11-10.pptx')
DECK_SHA = 'f647eb90ea0e50b40b87cd0ecd714f8da5b7fdb23d2fe05266b5ec8e25d4be54'
FONTS = Path('/Users/virayatta/Downloads/LeafLab_Final_Team_Pack_2026-11-06/Fonts')
PAGE_W, PAGE_H = 960, 760
INK, PAPER, MUTE = map(HexColor, ['#204C3E', '#F4F1E8', '#52645B'])
LILAC, GREEN, LINE = map(HexColor, ['#EEE7F4', '#E5ECE1', '#CFD8CB'])


def card(title, clock, shot, action, point, say, next_, check, crop=(0, 0, 1600, 800), browser=True):
    return dict(title=title, clock=clock, shot=shot, action=action, point=point,
                say=say, next=next_, check=check, crop=crop, browser=browser)


CARDS = [
    card('Introduce the demo, not a second results talk.', 'SLIDE 37 | TALK 14:00-14:30',
         'slide-37.png', 'Show slide 37 after silent section divider 36.',
         'The follow-ups are context. The browser will use the main A/B comparison.',
         "The follow-up studies tested other ideas, but they didn't replace the main result. For the demo, I'll stay with ordinary and view-matched teaching. Let's see how those two trained models respond when we change one photo.",
         'Advance to slide 38, then switch to the prepared browser.',
         'Current deck: 41 slides. This is not the earlier 32-slide version.', crop=None, browser=False),
    card('This is your cue to open the browser.', 'SLIDE 38 | SWITCH AT TALK 14:30',
         'slide-38.png', 'Switch to the prepared Flower Lab browser tab. Do not start another app.',
         'The slide hands over to the demonstration. The chosen browser photo is images-6.jpeg.',
         '', 'Begin the next card when your bird-of-paradise photo and both whole-image answers are visible.',
         'Private transition: slide 38 uses an earlier illustration. Do not confuse its photo or numbers with the upload.',
         crop=None, browser=False),
    card('Name the two students. Show the whole input.', 'BROWSER 0:00-0:25 | TALK 14:30',
         '01-whole.png', 'Select Whole-image PNG control in the measured Zoom Ladder strip.',
         'Whole photo: A17 Bird Of Paradise 70.46%; B17 Bird Of Paradise 99.69%.',
         "I'll use my bird-of-paradise photograph here. A had ordinary teaching; B had view-matched teaching. For each edit, both see the same pixels. We'll test framing, inspect the branches and disturb the arrangement. I'm loading their actual recorded outputs, not running new inference.",
         'Select 80% side crop.',
         'Check images-6.jpeg, 679 x 452 px, request 46e60058. This upload has no independently verified reference label.'),
    card('A changes its answer at the wider crop.', 'BROWSER 0:25-0:45 | ZOOM LADDER',
         '02-zoom80.png', 'Click 80% side crop. Pause on the two result cards.',
         'A17: Fire Lily 50.48%. B17: Bird Of Paradise 95.69%. Different top labels.',
         "First, let's change the frame. At eighty percent, A changes to Fire Lily, while B keeps Bird of Paradise.",
         'Select 20% side crop without moving the focus.',
         "Request 7d6f3af2, 543 x 362 px. A's lower Bird score is 49.45%, not the Fire Lily top score of 50.48%."),
    card('A changes back. Closer is not always better.', 'BROWSER 0:45-1:05 | ZOOM LADDER',
         '03-zoom20.png', 'Click 20% side crop. Point to the final card and then the complete strip.',
         'At 20%: A17 Bird 97.86%, B17 Bird 99.49%. B fell to 78.87% at 60%, then recovered.',
         'Now A changes back in the tighter crop. B kept the same label, but its score fell and recovered across the ladder. Closer is not automatically better.',
         'Choose Pixel Reveal, then Load saved result for the prepared patch.',
         'Request 76eccf32, 136 x 90 px. Percentages describe crop side lengths. Scores are not accuracy or calibrated confidence.'),
    card('Both final labels agree. Is that the whole story?', 'BROWSER 1:05-1:25 | SAVED PATCH',
         '04-patch.png', 'Pixel Reveal > Load saved result. Then click Pull apart this answer.',
         'The grey patch is in the actual submitted image. Final labels both remain Bird Of Paradise.',
         "Now I'll load this recorded patch. Both final labels still say Bird of Paradise. But that isn't the whole story.",
         'Scroll to the overview / pooled details / deployed final table.',
         'Check Hide painted, d805d25a, A17 68.01%, B17 99.29%. Load the saved mask; do not redraw it.'),
    card('The same final label hides different branches.', 'BROWSER 1:25-2:00 | PULL APART',
         '05-branches.png', 'Read A across the table, then B. Do not average the two winning-class percentages.',
         'A: Bird overview, Fire Lily pooled details, Bird final. B: Bird in both branches and final.',
         "Look inside A. Its overview prefers Bird of Paradise, while its pooled details prefer Fire Lily. B's two branches agree here. The final answer combines all the class scores, not just the winning labels. So the same final label can hide different branch responses.",
         'Click Try the branch balance, then Overview only.',
         "A's Bird arithmetic is (99.89% + 36.13%) / 2, about 68.01%. The 58.24% detail winner is Fire Lily, a different class.",
         crop=(0, 0, 1600, 760)),
    card('Use only the recorded overview branch.', 'BROWSER 2:00-2:15 | BRANCH BALANCE',
         '06-overview-only.png', 'Click Overview only. Point to the two calculated labels.',
         'Both calculated labels are Bird Of Paradise: A17 99.89%, B17 99.95%.',
         "I'll change only the balance, using the saved branch scores. Overview only gives Bird of Paradise for both.",
         'Click Details only.',
         'This is a saved-score what-if. The recorded deployed answers remain A17 68.01% and B17 99.29%.',
         crop=(25, 80, 1550, 650)),
    card('Use only the pooled detail branch.', 'BROWSER 2:15-2:30 | BRANCH BALANCE',
         '07-details-only.png', 'Click Details only. Point to A changing label while B keeps its label.',
         'A17 becomes Fire Lily 58.24%. B17 stays Bird Of Paradise 98.63%.',
         'With details only, A gives Fire Lily; B stays with Bird of Paradise.',
         'Click Deployed 50/50.',
         'Pooled details means the combined detail branch, not one individual crop prediction.',
         crop=(25, 80, 1550, 650)),
    card('Restore the deployed balance before continuing.', 'BROWSER 2:30-2:45 | BRANCH BALANCE',
         '08-restored.png', 'Click Deployed 50/50. Check that the calculator returns to the recorded answer.',
         'Bird Of Paradise returns for both: A17 68.01%, B17 99.29%.',
         "Now I'll restore fifty-fifty. These are calculations from recorded outputs, not new model runs.",
         'Click Inspect the actual input views, then Detail 8 - pixels changed.',
         'Only the calculation changed. No model weights, saved results or deployed probabilities were edited.',
         crop=(25, 80, 1550, 650)),
    card('Connect the edit to the ten actual inputs.', 'BROWSER 2:45-3:10 | DETAIL 8',
         '09-detail8.png', 'Select Detail 8. Point from the source rectangle to the before/after captures. Then Back to image.',
         '4 of 10 inputs changed: overview and Details 7, 8 and 9. Detail 8 shows the covered pixels.',
         'The patch changed four of the ten actual inputs. This detail view shows where. It connects our edit to the architecture, rather than showing a made-up explanation map.',
         'Open Tile Lab, then Restore layout > Scatter tiles > Load saved result.',
         'These are actual 224 x 224 captured inputs. Selecting a capture does not run a model or produce a per-view prediction.',
         crop=(20, 25, 1560, 720)),
    card('Show the intact-grid control first.', 'BROWSER 3:10-3:25 | TILE LAB',
         '10-intact.png', 'Tile Lab > Restore layout > Scatter tiles > Load saved result. Select Intact tile control.',
         'Intact grid: both Bird Of Paradise. A17 99.06%; B17 99.05%.',
         "Now keep the image pieces but shuffle their order. Here's the intact grid first.",
         'Select Your tile arrangement.',
         'Both tile conditions use the same 678 x 450 grid. Do not substitute the 679 x 452 whole-photo baseline.'),
    card('Keeping a label does not mean staying unaffected.', 'BROWSER 3:25-3:55 | TILE LAB',
         '11-shuffled.png', 'Click Your tile arrangement. Point to A changing label and B losing score.',
         'A17: Fire Lily 68.94%. B17: Bird Of Paradise 53.00%, down from 99.05%.',
         "A changes to Fire Lily. B keeps Bird of Paradise, but its score drops from about ninety-nine to fifty-three. So keeping the label does not mean the model was unaffected.",
         'Open Whole study from the page header.',
         "B's label stays the same, but its score falls by about 46 percentage points. Do not call B unaffected or claim robustness from this example."),
    card('Use the complete test for the performance claim.', 'BROWSER 3:55-4:15 | RETURN BY 4:30',
         '12-study.png', 'Click Whole study. Point once to +4.40 pp, then both corrections and regressions.',
         '86.82% versus 91.21% mean macro recall. 1,182 corrections and 417 regressions across seed-photo outcomes.',
         'These tools show behaviour, not overall accuracy. The full test supports the four point four percentage-point gain, with both corrected answers and new mistakes. That is the evidence behind our main conclusion.',
         'Stop clicking by 4:15. Switch to slide 38; advance through silent 39 to slide 40 by 4:30.',
         '6,149 unique official-test photos, 102 classes, 3 fitted seeds. The 18,447 seed-photo outcomes repeat those photos; they are not unique images.',
         crop=(15, 15, 1570, 790)),
    card('State the scope of the result.', 'SLIDE 40 | TALK 19:00-19:30',
         'slide-40.png', 'Return to slide 40, after silent divider 39.',
         'Average teaching benefit, not a guarantee for every image or a confirmed mechanism.',
         "So view-matched teaching helped on average, but it did not improve every response. We also haven't confirmed that the intended relative pairing explains the extra effect. The next step is to check reliability on genuinely new photographs, not just collect more impressive scores.",
         'Advance to slide 41.',
         'The selected upload and its edits are illustrations. The complete official test supplies the headline result.', crop=None, browser=False),
    card('Close on the small deployed student.', 'SLIDE 41 | TALK 19:30-20:00',
         'slide-41.png', 'Show slide 41. Finish here; do not open another tool in the timed talk.',
         'The teaching changes. Recognition still uses the compact student; the teacher is training-only.',
         'The useful change is in teaching, while deployment still uses a compact student. The larger teacher helps during training; it does not run in this demonstration. That is our main contribution: better guidance for the same small architecture. Thank you.',
         'Finish. Open other tools only for a specific question.',
         'Target team finish 20:00; ceiling 21:00. This is a rehearsal budget, not a measured human speaking time.', crop=None, browser=False),
]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def setup_fonts():
    for name, filename in [('Body', 'InstrumentSans-Regular.ttf'), ('Bold', 'InstrumentSans-Bold.ttf'), ('Head', 'InstrumentSerif-Regular.ttf')]:
        pdfmetrics.registerFont(TTFont(name, str(FONTS / filename)))


def para(c, text, x, top, width, size=11, leading=None, font='Body', color=INK, max_h=None):
    style = ParagraphStyle('p', fontName=font, fontSize=size, leading=leading or size * 1.3, textColor=color)
    p = Paragraph(escape(text), style)
    _, h = p.wrap(width, 1000)
    if max_h is not None:
        assert h <= max_h, (text[:80], h, max_h)
    p.drawOn(c, x, top - h)
    return h


def frame(c, page_no, total):
    c.setFillColor(PAPER)
    c.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)
    c.setFillColor(INK)
    c.setFont('Bold', 10)
    c.drawString(30, PAGE_H - 25, 'LEAFLAB / MEMBER 3 / SCREEN + SCRIPT')
    c.setFillColor(MUTE)
    c.setFont('Body', 9)
    c.drawRightString(PAGE_W - 30, 15, f'10 NOV 2026  |  {page_no} / {total}')
    c.setStrokeColor(LINE)
    c.line(30, 32, PAGE_W - 30, 32)


def screenshot(c, name, rect, crop):
    path = SHOTS / name
    with Image.open(path) as img:
        iw, ih = img.size
    x, y, width, height = rect
    sx, sy, sw, sh = crop if crop else (0, 0, iw, ih)
    assert sx >= 0 and sy >= 0 and sx + sw <= iw and sy + sh <= ih, (name, crop, iw, ih)
    scale = min(width / sw, height / sh)
    dw, dh = sw * scale, sh * scale
    dx, dy = x + (width - dw) / 2, y + (height - dh) / 2
    c.saveState()
    p = c.beginPath()
    p.rect(dx, dy, dw, dh)
    c.clipPath(p, stroke=0, fill=0)
    c.drawImage(ImageReader(path), dx - sx * scale, dy - (ih - sy - sh) * scale,
                width=iw * scale, height=ih * scale, mask='auto')
    c.restoreState()
    c.setStrokeColor(LINE)
    c.rect(dx, dy, dw, dh, fill=0, stroke=1)


def intro(c, total):
    frame(c, 1, total)
    para(c, 'Prepare once. Then follow one screen at a time.', 30, 704, 900, 33, 38, 'Head')
    para(c, 'Read only SAY aloud. DO, POINT and CHECK are private cues. More PDF pages do not mean a longer talk.', 30, 651, 900, 13, 18, color=MUTE)
    screenshot(c, '01-whole.png', (30, 300, 530, 323), (0, 0, 1600, 900))
    x, y = 590, 620
    items = [
        ('1 / Choose the right photo', 'Change photo > images-6.jpeg. It is 679 x 452, not the older 447 x 447 upload. Set Follow one class to Bird Of Paradise.'),
        ('2 / Restore the saved patch', 'All records > Hide painted, d805d25a > Open > Close records > Edit this input. Keep the exact recorded mask.'),
        ('3 / Prepare the zoom strip', 'Zoom Ladder > Centre focus > Load saved result. Confirm 0 new inputs. Select Whole-image PNG control: A 70.46%, B 99.69%.'),
        ('4 / Keep both windows ready', 'PowerPoint starts your section at 37. Switch to the browser on 38. Return through silent 39 to 40, then finish on 41.'),
    ]
    for label, text in items:
        y -= para(c, label, x, y, 340, 11, 14, 'Bold') + 5
        y -= para(c, text, x, y, 340, 11, 14, max_h=70) + 19
    para(c, 'Three questions to remember', 30, 273, 900, 23, 28, 'Head')
    for i, (title, desc) in enumerate([
        ('FRAME', 'Can a different crop change the answer?'),
        ('PULL APART', 'What does the final label hide?'),
        ('SHUFFLE', 'Does keeping a label mean stability?'),
    ]):
        xx = 30 + i * 305
        c.setFillColor(LILAC if i == 1 else GREEN)
        c.roundRect(xx, 165, 290, 84, 8, fill=1, stroke=0)
        para(c, title, xx + 14, 232, 260, 11, 14, 'Bold')
        para(c, desc, xx + 14, 207, 260, 12, 16)
    para(c, 'Timing: Member 3 is 14:00-20:00. The browser is 14:30-19:00, including the return to PowerPoint. Practise once with a stopwatch; these are budgets, not measured human timings.', 30, 142, 900, 11, 15)
    para(c, 'This route loads genuine recorded outputs and uses saved-score arithmetic. It does not run new inference or training. The app, deck and saved results have not been changed. For a fresh model run, use an explicit Run action outside this timed route.', 30, 91, 900, 10, 13, color=MUTE)


def render_card(c, d, step, total):
    frame(c, step + 1, total)
    c.setFont('Bold', 10)
    c.setFillColor(MUTE)
    c.drawRightString(PAGE_W - 30, PAGE_H - 25, d['clock'])
    para(c, f"{step:02d} / {d['title']}", 30, 713, 900, 29, 33, 'Head', max_h=36)
    para(c, 'DO  ' + d['action'], 30, 672, 900, 11, 14, max_h=30)
    screenshot(c, d['shot'], (30, 236, 900, 420), d['crop'])
    para(c, 'POINT  ' + d['point'], 30, 222, 900, 10.5, 14, 'Bold', max_h=29)
    c.setFillColor(LILAC if d['say'] else GREEN)
    c.roundRect(30, 98, 900, 91, 7, fill=1, stroke=0)
    para(c, 'SAY' if d['say'] else 'NO EXTRA SPEECH', 43, 177, 86, 10, 13, 'Bold')
    text = d['say'] or 'Pause. Switch windows. Continue the script on the next page when the prepared image and its answers are visible.'
    para(c, text, 137, 178, 777, 14, 18, max_h=72)
    para(c, 'NEXT  ' + d['next'], 30, 86, 900, 10.5, 14, 'Bold', max_h=28)
    para(c, 'CHECK  ' + d['check'], 30, 57, 900, 9, 12, color=MUTE, max_h=24)


def markdown():
    parts = ['# Member 3 - illustrated screen-by-screen script',
             '10 November 2026. Matches the current 41-slide deck. Read only SAY aloud. The extra pages are rehearsal cards, not extra speaking content.',
             'Browser: http://127.0.0.1:53800/flower-lab. Use images-6.jpeg, 679 x 452. Default opening may be the older square photo. Existing measured results only.',
             '## Private setup',
             '1. Change photo > images-6.jpeg; Follow one class > Bird Of Paradise.\n2. All records > Hide painted d805d25a > Open > Close records > Edit this input.\n3. Zoom Ladder > Centre focus > 0 new inputs > Load saved result > Whole-image PNG control.\n4. Keep slide 38 and the prepared browser ready. Return through silent divider 39 to 40; finish on 41.']
    for i, d in enumerate(CARDS, 1):
        parts += [f"## {i:02d} / {d['title']}", d['clock'], f"![Actual screen for this passage](Screenshots/{d['shot']})",
                  '**DO:** ' + d['action'], '**POINT:** ' + d['point'], '**SAY:** ' + (d['say'] or '[No extra speech - switch to the prepared browser.]'),
                  '**NEXT:** ' + d['next'], '**PRIVATE CHECK:** ' + d['check']]
    return '\n\n'.join(parts) + '\n'


def main():
    assert sha(DECK) == DECK_SHA, 'The source deck changed; recheck slide cues.'
    setup_fonts()
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / 'Member_3_Screen_by_Screen_Script.pdf'
    c = canvas.Canvas(str(target), pagesize=(PAGE_W, PAGE_H), pageCompression=1)
    c.setTitle('LeafLab - Member 3 Screen-by-Screen Script')
    c.setAuthor('LeafLab')
    c.setSubject('Actual screens, private actions and natural speaking script')
    total = len(CARDS) + 1
    intro(c, total)
    c.showPage()
    for i, d in enumerate(CARDS, 1):
        render_card(c, d, i, total)
        c.showPage()
    c.save()
    assert len(PdfReader(target).pages) == total
    (PACK / target.name).write_bytes(target.read_bytes())
    md = markdown()
    (PACK / 'Member_3_Screen_by_Screen_Script.md').write_text(md)
    (REPO / 'docs/presentation/MEMBER_3_ILLUSTRATED_20261110.md').write_text(md)
    spoken = '\n\n'.join(d['say'] for d in CARDS if d['say']) + '\n'
    (PACK / 'Speaking_Text_Only.txt').write_text(spoken)
    words = lambda s: len(re.findall(r"\b[\w]+(?:['-][\w]+)*\b", s))
    timing = {'spoken_words': words(spoken), 'browser_words': sum(words(d['say']) for d in CARDS if d['browser']),
              'member3_budget_seconds': 360, 'browser_budget_seconds': 270,
              'team_target_seconds': 1200, 'team_ceiling_seconds': 1260,
              'human_timing_measured': False, 'slide_to_browser': 38, 'slide_return': 40,
              'cards': len(CARDS), 'pdf_pages': total, 'silent_dividers_for_member3': [36, 39]}
    assert timing['spoken_words'] < 450 and timing['browser_words'] < 330, timing
    (PACK / 'TIMING.json').write_text(json.dumps(timing, indent=2) + '\n')
    (PACK / 'START_HERE.md').write_text('''# Member 3 - show this screen, say this passage

Open **Member_3_Screen_by_Screen_Script.pdf**. Page 1 is private setup; pages 2-17 are action cards. Each card pairs the actual screen with **DO / POINT / SAY / NEXT**. Read only SAY aloud. Sixteen cards do not mean sixteen new sections: several show consecutive clicks within one short passage.

The route is still framing > hidden branch disagreement > saved-score calculation > actual pixels > arrangement > complete test. It uses the selected images-6.jpeg, not the older square bird photograph. The vague phrase about a "simple, steady change" is replaced with a direct explanation: A changes label and changes back, while B's score falls and recovers.

The current presentation stays unchanged: slide 37 introduces the demo; 38 is the browser cue; 39 is a silent divider on the return; speak on 40, then conclude on 41. Browser budget 4:30; team target 20:00, ceiling 21:00. A comfortable human timed rehearsal is still required.

Screenshots/ contains full-resolution real interface captures and rendered pages from the current deck. The PDF uses clearly framed crops for legibility, without changing any labels, values or pixels. New interface captures were taken in a separate test workspace on 10 November 2026. No new model request was made: 158 Flower rows and 14 Tomato rows before and after, 172 total. The test workspace was closed; existing user tabs were untouched.

Editable Markdown and speaking-only text are included. This is a rehearsal supplement: it does not change app code, the PPTX, models or measured results. The historical earlier guides are not overwritten. No models, training data or duplicate experiment archives are included.
''')
    verification = {'native_flower_rows_before': 158, 'native_flower_rows_after': 158,
                    'native_tomato_rows_before': 14, 'native_tomato_rows_after': 14,
                    'new_model_requests': 0, 'app_modified': False, 'ppt_modified': False,
                    'ppt_sha256': sha(DECK), 'browser_workspace': 2, 'workspace_closed': True,
                    'screenshot_count': len(list(SHOTS.glob('*.png'))), 'pdf_pages': total,
                    'source_photo': 'images-6.jpeg', 'source_dimensions': [679, 452],
                    'human_rehearsal': 'not measured', 'visual_review': 'pending'}
    (PACK / 'VERIFICATION.json').write_text(json.dumps(verification, indent=2) + '\n')
    print(json.dumps({'pdf': str(PACK / target.name), 'pages': total, 'timing': timing, 'visual_review': 'pending'}, indent=2))


def package_after_review():
    vpath = PACK / 'VERIFICATION.json'
    verification = json.loads(vpath.read_text())
    verification['visual_review'] = 'all 17 final PDF pages rendered and visually inspected'
    vpath.write_text(json.dumps(verification, indent=2) + '\n')
    entries = [{'path': p.relative_to(PACK).as_posix(), 'bytes': p.stat().st_size, 'sha256': sha(p)}
               for p in sorted(PACK.rglob('*')) if p.is_file() and p.name != 'MANIFEST.json']
    (PACK / 'MANIFEST.json').write_text(json.dumps({'files': entries}, indent=2) + '\n')
    target = PACK.with_suffix('.zip')
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in sorted(PACK.rglob('*')):
            if p.is_file():
                z.write(p, p.relative_to(PACK.parent))
    with zipfile.ZipFile(target) as z:
        assert z.testzip() is None
        for e in entries:
            raw = z.read(PACK.name + '/' + e['path'])
            assert len(raw) == e['bytes'] and hashlib.sha256(raw).hexdigest() == e['sha256']
            if e['path'].endswith('.json'):
                json.loads(raw, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
    print(json.dumps({'zip': str(target), 'bytes': target.stat().st_size, 'sha256': sha(target), 'verified_files': len(entries)}, indent=2))


if __name__ == '__main__':
    import sys
    if sys.argv[1:] == ['--package-after-review']:
        package_after_review()
    else:
        main()
