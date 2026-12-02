"""Document-only revision. Uses observed UI screenshots and existing response records."""
from pathlib import Path
from html import escape
import csv
import argparse
import hashlib
import json
import re
import shutil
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
PACK = Path('/Users/virayatta/Downloads/LeafLab_Virayatta_Demo_Guide_2026-11-11')
OUT = REPO / 'output/pdf/LeafLab_Virayatta_Demo_Guide_2026-11-11'
SHOTS = PACK / 'Screenshots'
FONTS = Path('/Users/virayatta/Downloads/LeafLab_Final_Team_Pack_2026-11-06/Fonts')
DECK_DIR = Path('/Users/virayatta/Downloads/LeafLab_Final_Defense_Cover_Plain_2026-11-11')
DECK = DECK_DIR / 'LeafLab_Final_Defense_Cover_Plain_2026-11-11.pptx'
DECK_PDF = DECK.with_suffix('.pdf')
EXPECTED = {
    DECK: 'ac5019656c1b067c99b5b35d37ae507b1dd8a09a2aeb33d590b3359aa96fee02',
    DECK_PDF: '1139e88ddf77a1ff2cdef7f63ca3823b5da4adfc6ff4ed2734c7da47691a2450',
}
CSV = Path('/Users/virayatta/Downloads/LeafLab_Member_3_Images6_2026-11-09/ALL_RESULTS.csv')
INK, PAPER, MUTE, LINE, LILAC, GREEN, RUST = map(HexColor,
    ['#204C3E', '#F5F2E9', '#52645B', '#CFD8CB', '#EEE7F4', '#E5ECE1', '#A84B31'])
W, H = 960, 900

PRE = "Our follow-up studies tried other teaching ideas on the validation set we had already used during development. Adaptive teaching and feature transfer did not replace our main recipe. The bridge study scored higher, but it is separate from our test-set comparison. Now let's look at the working system."
DISCUSS = "The study supports view-matched teaching on average, not a better answer for every photo. We also cannot yet say that the intended pairing explains the extra benefit of the relative term. Next, we need broader checks on new photos and a reliable way to say when the model cannot give a useful answer."
CLOSE = "To sum up, we built a compact flower recognizer, tested four teaching methods, and built tools to examine its answers. View-matched teaching improved mean macro recall by four point four percentage points without making the model larger. The extra relative term helped less, and its explanation remains open. The teacher is needed only during training. Thank you."


def card(title, cue, clock, image, action, say, meaning, check, next_action):
    return dict(title=title, cue=cue, clock=clock, image=image, action=action,
                say=say, meaning=meaning, check=check, next=next_action)


CARDS = [
    card('Start with the two models.', 'SAME PHOTO', '0:00-0:25', '01-whole.png',
         'Select Whole-image PNG control. Keep Follow one class on Bird Of Paradise.',
         "These are two trained models with the same design. Both learned from a teacher. B also received guidance for each matching view. I'll load their saved responses to this photo. The teacher was used in training, not here.",
         'The demo shows the actual A/B models from the teaching study, not two unrelated systems.',
         'images-6.jpeg, 679 x 452. Both Bird Of Paradise: A17 70.46%, B17 99.69%. Request 46e60058.',
         'Click 80% side crop in Zoom Ladder outcomes.'),
    card('Change the frame.', 'FRAME', '0:25-0:50', '02-zoom80.png',
         'Click 80% side crop. Point to A changing category, not just the percentages.',
         "First, I'll change the frame. A now chooses Fire Lily, while B keeps Bird of Paradise. Each crop creates a new overview and nine detail views, so framing changes what the model receives.",
         'This connects the image interaction to the ten-view method explained in the slides.',
         '543 x 362. A Fire Lily 50.48%; B Bird 95.69%. A\'s Bird score is 49.45%, not 50.48%. Request 7d6f3af2.',
         'Click 20% side crop. Scroll the outcome strip horizontally if necessary.'),
    card('Show that closer is not always better.', 'FRAME', '0:50-1:15', '03-zoom20.png',
         'Click 20% side crop. Point back across all five measured positions.',
         "At the tighter crop, A returns to Bird of Paradise. B keeps that label across all five views, but its score also drops and recovers. So a closer view is not automatically a better view.",
         'Explain the changing response across the whole ladder, not a selected high score.',
         '136 x 90. A Bird 97.86%; B Bird 99.49%. B dipped to 78.87% at 60%. This is not the older square bird photo. Request 76eccf32.',
         'Choose Pixel Reveal, then Load saved result for the prepared grey patch.'),
    card('Look beyond the final label.', 'LOOK INSIDE', '1:15-1:25', '04-patch.png',
         'Load the prepared Hide painted result. Click Pull apart this answer.',
         "Now let's see what the final label hides after this small patch is covered.",
         'Both final labels agree, so the next step asks a different question rather than repeating the score comparison.',
         'Exact saved patch d805d25a. Both Bird: A17 68.01%, B17 99.29%. Do not redraw a different patch.',
         'Show the overview, pooled-details and final-answer table. Do not open the branch slider.'),
    card('Explain what the final label hides.', 'LOOK INSIDE', '1:25-1:50', '05-branches.png',
         'Read the A row across, then point to B. Leave the actual 50/50 rule unchanged.',
         "A's overview says Bird of Paradise, but its details favour Fire Lily. B's two branches agree here. The same final label can therefore hide different answers inside the model.",
         'The table reveals branch disagreement that a normal upload-and-predict screen would hide.',
         'A\'s final Bird score averages Bird 99.89% and Bird 36.13%, not Fire Lily 58.24%. No model runs when this table opens.',
         'Click Inspect the actual input views, then Detail 8.'),
    card('Connect the edit to the actual inputs.', 'LOOK INSIDE', '1:50-2:05', '06-detail8.png',
         'Select Detail 8. Point to the grey patch in the actual before-and-after captures.',
         "The patch changed four of the ten inputs. This lets us trace our edit into the views the models actually received.",
         'The input captures explain what a view is. They are not a heatmap or proof of the cause of the overall teaching gain.',
         'Changed: overview and Details 7, 8, 9. Detail 8 bounds [169,226,510,452], captured at 224 x 224. Selecting a tile does not predict a new answer.',
         'Back to image > Tile Lab > Restore layout > Scatter tiles > Load saved result. Select Intact tile control.'),
    card('Keep the pieces. Change their order.', 'ARRANGEMENT', '2:05-2:25', '07-intact.png',
         'Show Intact tile control before selecting Your tile arrangement.',
         "Next, I'll keep the image pieces but change their order. This intact grid is our starting point, with the same pieces in their original places.",
         'A matched starting image makes the arrangement test meaningful.',
         'Intact grid: A Bird 99.06%; B Bird 99.05%. Both tile images use 678 x 450 pixels, not the full 679 x 452 original. Request f3b91f7d.',
         'Select Your tile arrangement.'),
    card('Show that B is affected too.', 'ARRANGEMENT', '2:25-2:50', '08-tiles.png',
         'Select Your tile arrangement. Point to A\'s label and B\'s drop.',
         "A changes to Fire Lily. B keeps Bird of Paradise, but its score falls from about ninety-nine to fifty-three percent. Keeping the label does not mean the model was unaffected.",
         'This demonstrates a weakness as well as a stable label; do not present B as immune to changes.',
         'A Fire Lily 68.94%; B Bird 53.00%. B\'s Bird score drops about 46.05 percentage points from the intact grid. Request 9cb81b65.',
         'Choose Stress test, select Blur with radius 4, then Load saved result.'),
    card('Try a different kind of change.', 'IMAGE QUALITY', '2:50-3:15', '09-blur.png',
         'Load the saved Blur response. This is a separate edit of the original, not blur added to the shuffled tiles.',
         "Next, I'll change image quality. With this amount of blur, both keep Bird of Paradise. Now, from the original photo, let's remove colour instead.",
         'Compare two specific changes rather than assuming all image damage has the same effect.',
         'Blur radius 4. A Bird 63.17%; B Bird 94.64%. Request f296e8c0. No new inputs or model runs.',
         'Click Stress test again to edit. Choose Black-and-white, then Load saved result.'),
    card('Find something worth testing next.', 'IMAGE QUALITY', '3:15-3:40', '10-no-colour.png',
         'Show the Black-and-white result beside the transformed image. Do not call either result a measured error rate.',
         "Both now choose different flowers. A high score on a clear colour photo did not tell us how they would respond to this change. This gives us a useful follow-up question: how well do they handle changes in colour?",
         'The tool exposes a concrete limitation to investigate. It does not just reward whichever model has the bigger number.',
         'A Bee Balm 43.79%; B Globe Thistle 41.75%. Their Bird scores are 1.81% and 0.28%. Request 1e027ea3. No verified edited-image label.',
         'Whole study. Optional quick reset first: Response Reel > Whole-image PNG, record 2. No model runs.'),
    card('Connect the demo to the research result.', 'WHOLE STUDY', '3:40-4:10', '11-study.png',
         'Open Whole study. Point once to +4.40 and then to both corrected and worsened answers.',
         "These examples help us examine the model. To judge overall performance, we use the complete test. That showed a four point four percentage-point gain in mean macro recall, with both corrected answers and new mistakes.",
         'The demo explains behaviour. The full controlled study supports the average teaching benefit.',
         '6,149 unique test photos, 102 classes, three fitted seeds. 1,182 corrections and 417 regressions across 18,447 seed-photo outcomes, not 18,447 different photos.',
         'Stop clicking. Use 4:10-4:30 to return to PowerPoint, pass silent slide 39, and show slide 40.'),
]

PREP = [
    ('Photo', 'Open http://127.0.0.1:53800/flower-lab. Change photo > images-6.jpeg. Check 679 x 452, not the older square bird upload. Set Follow one class to Bird Of Paradise.'),
    ('Patch', 'All records > Hide painted, request d805d25a > Open > Close records > Edit this input. This restores the exact saved grey patch for the later Pixel Reveal step.'),
    ('Ladder', 'Zoom Ladder > Centre focus > Load saved result. Check all five outcomes are measured. Select Whole-image PNG control to start, not the automatically selected last crop.'),
    ('Other tests', 'Rehearse the exact saved tile, Blur radius 4 and Black-and-white loads. The tile route is Restore layout > Scatter tiles > Load saved result. It must match request 9cb81b65.'),
    ('Windows', 'Leave PowerPoint ready on slide 37. Slide 38 is the browser cue. Return through silent divider 39 to slide 40; finish on 41. Keep this PDF available as the honest fallback.'),
]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def words(text):
    return len(re.findall(r"\b[\w]+(?:['-][\w]+)*\b", text))


def para(c, text, x, top, width, size=13, leading=None, font='Body', color=INK, max_h=None):
    p = Paragraph(escape(text), ParagraphStyle('p', fontName=font, fontSize=size,
                  leading=leading or size * 1.34, textColor=color))
    _, h = p.wrap(width, 2000)
    if max_h is not None:
        assert h <= max_h + 0.1, (text[:70], h, max_h)
    p.drawOn(c, x, top - h)
    return h


def frame(c, n, section, w=W, h=H):
    c.setFillColor(PAPER); c.rect(0, 0, w, h, fill=1, stroke=0)
    c.setFont('Bold', 10); c.setFillColor(INK)
    c.drawString(30, h-27, 'LEAFLAB / VIRAYATTA TE')
    c.setFont('Body', 10); c.setFillColor(MUTE)
    c.drawRightString(w-30, h-27, section)
    c.setStrokeColor(LINE); c.line(30, 32, w-30, 32)
    c.setFont('Body', 9)
    c.drawString(30, 16, '11 NOV 2026 / PRESENTER COPY / READ ONLY THE SPOKEN LINES')
    c.drawRightString(w-30, 16, str(n))


def photo(c, name, x, y, width, height):
    p = SHOTS / name
    with Image.open(p) as im:
        iw, ih = im.size
    k = min(width/iw, height/ih)
    c.setFillColor(HexColor('#FFFEF9')); c.setStrokeColor(LINE)
    c.rect(x, y, width, height, fill=1, stroke=1)
    c.drawImage(ImageReader(str(p)), x+(width-iw*k)/2, y+(height-ih*k)/2,
                iw*k, ih*k, preserveAspectRatio=True, mask='auto')


def intro_page(c):
    frame(c, 1, 'PREPARE / NOT SPOKEN')
    para(c, 'Less repetition. More meaning.', 30, 838, 900, 38, 44, 'Head')
    para(c, 'Your revised 4:30 browser demonstration', 30, 782, 900, 22, 28, 'Head')
    para(c, 'The branch slider is now for questions only. Your main route shows what framing, hidden pixels, arrangement and image quality reveal about the same two trained models.', 30, 741, 900, 15, 21, max_h=50)
    c.setFillColor(LILAC); c.roundRect(30, 612, 900, 65, 6, fill=1, stroke=0)
    para(c, 'FRAME  /  LOOK INSIDE  /  ARRANGEMENT  /  IMAGE QUALITY  /  WHOLE STUDY', 45, 657, 870, 14, 20, 'Bold')
    para(c, 'Each word is a memory cue, not a sentence to read aloud.', 45, 631, 870, 11, 15, color=MUTE)
    y = 582
    for label, text in PREP:
        para(c, label.upper(), 30, y, 105, 11.5, 16, 'Bold')
        ph = para(c, text, 150, y, 780, 13, 18, max_h=60)
        y -= ph + 21
    para(c, 'If Run appears where you expect Load saved result, stop and restore the exact saved record. Do not invent a result or describe a loaded response as a new live run.', 30, y-2, 900, 12, 17, color=RUST, max_h=45)
    para(c, 'No application, model, result or PowerPoint was changed for this guide. Browser actions were checked with saved records on 11 November. Your own timed rehearsal is still needed.', 30, 86, 900, 11, 15, color=MUTE, max_h=34)
    c.showPage()


def timing_page(c, counts):
    frame(c, 2, 'TIMING / NOT SPOKEN')
    para(c, 'One story. Five useful questions.', 30, 838, 900, 36, 43, 'Head')
    rows = [
        ('0:00-0:25', 'Start', 'Same photo. Same design. Different teaching.'),
        ('0:25-1:15', 'Frame', 'Does a tighter view always help? No: inspect the whole ladder.'),
        ('1:15-2:05', 'Look inside', 'Can the same final label hide disagreement? Yes: A\'s branches differ.'),
        ('2:05-2:50', 'Arrangement', 'Does keeping the label mean no effect? No: B\'s score falls too.'),
        ('2:50-3:40', 'Image quality', 'Do blur and removing colour have the same effect? Not here.'),
        ('3:40-4:10', 'Whole study', 'What supports the overall gain? The complete test, not this one photo.'),
        ('4:10-4:30', 'Return', 'Back to PowerPoint: pass silent 39, show 40, then 41.'),
    ]
    y=773
    for time, title, explanation in rows:
        c.setStrokeColor(LINE); c.line(30,y-66,930,y-66)
        para(c, time, 30,y,135,14,19,'Bold')
        para(c, title, 180,y,170,21,25,'Head')
        para(c, explanation, 355,y,575,14,19,max_h=40)
        y-=82
    para(c, 'Member 3: 14:15-20:15 in the team plan',30,175,900,23,29,'Head')
    para(c, 'Slide 37: 30 seconds. Browser on slide 38: 4:30. Slide 40: 30 seconds. Slide 41: 30 seconds. Dividers 36 and 39 are silent. The deck remains 41 slides.',30,134,900,13,18,max_h=40)
    para(c, f"Browser script: {counts['browser_words']} words, about {counts['browser_speech_seconds_at_110_wpm']:.0f} seconds at 110 words/minute. The remaining {270-counts['browser_speech_seconds_at_110_wpm']:.0f} seconds allow for clicks, pauses and returning. These are estimates, not a measured human rehearsal.",30,78,900,11,15,color=MUTE,max_h=32)
    c.showPage()


def handover_page(c):
    frame(c,3,'SLIDES 37-38 / BEFORE THE BROWSER')
    para(c,'Introduce the working system.',30,839,900,34,40,'Head')
    photo(c,'slide-37.png',30,492,900,286)
    para(c,'SAY ON SLIDE 37 / 14:15-14:45',30,467,900,11,15,'Bold')
    para(c,PRE,30,438,900,17,23,max_h=95)
    c.setFillColor(GREEN); c.roundRect(30,212,900,112,6,fill=1,stroke=0)
    para(c,'Slide 38 is your cue to open the browser.',46,304,868,25,30,'Head')
    para(c,'Switch windows. No extra introduction: begin with the next card when the whole photo and both answers are visible. Start the 4:30 browser clock now.',46,262,868,14,19,max_h=42)
    para(c,'Private reminder',30,180,900,18,24,'Head')
    para(c,'Validation and test images come from the same Flowers102 dataset, but serve different roles. The follow-ups used 1,020 already-examined validation images; the main recognition comparison used 6,149 official test images. Do not present the follow-up scores as a new official-test gain.',30,145,900,13,18,max_h=65)
    c.showPage()


def screen_card(c, d, n):
    frame(c,n, d['cue']+' / BROWSER '+d['clock'])
    para(c,d['title'],30,840,900,32,38,'Head',max_h=40)
    para(c,'DO  '+d['action'],30,794,900,13,18,max_h=40)
    photo(c,d['image'],30,325,900,420)
    c.setFillColor(LILAC); c.roundRect(30,203,900,104,6,fill=1,stroke=0)
    para(c,'SAY',44,289,75,12,16,'Bold')
    para(c,d['say'],130,290,785,17,23,max_h=75)
    para(c,'WHY  '+d['meaning'],30,183,900,12,17,max_h=37)
    para(c,'NEXT  '+d['next'],30,131,900,12,17,'Bold',max_h=38)
    para(c,'CHECK  '+d['check'],30,78,900,10.5,14,color=MUTE,max_h=36)
    c.showPage()


def closing_page(c):
    frame(c,15,'RETURN TO POWERPOINT / SLIDES 40-41')
    para(c,'Finish the whole project story.',30,839,900,34,40,'Head')
    photo(c,'slide-40.png',30,524,435,250)
    photo(c,'slide-41.png',495,524,435,250)
    para(c,'SLIDE 40 / 19:15-19:45',30,493,900,11,15,'Bold')
    para(c,DISCUSS,30,465,900,17,23,max_h=95)
    para(c,'SLIDE 41 / 19:45-20:15',30,343,900,11,15,'Bold')
    para(c,CLOSE,30,315,900,17,23,max_h=118)
    c.setFillColor(GREEN); c.roundRect(30,65,900,100,6,fill=1,stroke=0)
    para(c,'Built. Tested. Made understandable.',46,147,868,24,29,'Head')
    para(c,'End on these three contributions. Do not reopen another tool during the conclusion. The demo does not replace the dataset experiment, and the study result does not guarantee every edited image will work.',46,109,868,13,18,max_h=40)
    c.showPage()


def check_page(c, rows):
    frame(c,16,'RESULTS / PRIVATE CHECKS')
    para(c,'The answer key - not a speech.',30,839,900,34,40,'Head')
    para(c,'Top labels and their scores. A score is not a measured accuracy or a promise that the answer is right.',30,791,900,13,18,max_h=40)
    display = [('Whole PNG control','Whole'),('80% crop','80% crop'),('60% crop','60% crop'),('40% crop','40% crop'),('20% crop','20% crop'),('Hide painted patch','Painted patch'),('Intact tile control','Intact grid'),('Scattered tiles','Scattered grid'),('Blur, radius 4','Blur'),('Black-and-white','No colour')]
    y=733
    for x,text,width in [(30,'INPUT',185),(230,'A17 / ORDINARY',315),(575,'B17 / VIEW-MATCHED',345)]:
        para(c,text,x,y,width,11,15,'Bold')
    y-=31
    for key,label in display:
        r=rows[key]
        para(c,label,30,y,185,13,18,'Bold')
        para(c,f"{r['A_top_class'].title()}  {float(r['A_top_score_percent']):.2f}%",230,y,315,13,18)
        para(c,f"{r['B_top_class'].title()}  {float(r['B_top_score_percent']):.2f}%",575,y,345,13,18)
        c.setStrokeColor(LINE); c.line(30,y-29,930,y-29); y-=43
    para(c,'Keep these distinctions clear',30,235,900,24,29,'Head')
    points=[
        'Each edit starts from the original. Blur is not applied on top of the tile rearrangement; black-and-white is not blur plus colour removal.',
        'The tile comparison uses the intact 678 x 450 grid. Other tests use the whole 679 x 452 photo. Do not mix their controls.',
        'This is a selected demonstration photo, with no independently verified label in the app. The edits are examples, not a new accuracy study.',
        'The overall +4.40 pp is independently rounded from the full study. Corrections and regressions count repeated seed-photo outcomes.',
    ]
    yy=195
    for p in points:
        hh=para(c,p,30,yy,900,12,16,max_h=34); yy-=hh+10
    c.showPage()


def questions_page(c):
    frame(c,17,'QUESTIONS AND RECOVERY / NOT IN TIMED ROUTE')
    para(c,'Use extra tools only to answer a question.',30,839,900,33,40,'Head')
    qa=[
        ('Why is this useful?', 'The slides describe how the recognizer works. The demo lets us change its input and examine where its responses change, including disagreements and weaknesses. The complete test tells us whether the teaching change helps on average.'),
        ('Are these real models or saved pictures?', 'They are saved outputs from the real A17 and B17 models. The app can also run them locally, but this route loads the recorded inputs and answers so the comparison is repeatable. It does not pretend to be a new run.'),
        ('Which model is better?', 'B did better on average in the complete test. That does not mean it will be better for every image. In this demo, it keeps its label through more of these edits, but its scores change and it also changes label without colour.'),
        ('Why are you not running the teacher?', 'The teacher supplied guidance during training. Recognition uses the smaller trained student. That is the point: keep the smaller architecture while improving how it learns.'),
        ('What if someone asks about the formula?', 'Then use the branch slider. On the saved painted patch: overview-only gives Bird for both; details-only gives Fire Lily for A and Bird for B; restore 50/50. Average the score for each same class, not the two winning percentages. This changes a calculation, not a trained model.'),
        ('What if a record does not load?', 'Do not improvise its output. Open the matching screenshot in this guide and say, "This is the response we recorded earlier." If behind time, omit Tile Lab, keep the colour test, and return to the full study. Finish the browser within 4:30.'),
    ]
    y=772
    for q,a in qa:
        para(c,q,30,y,900,21,27,'Head')
        hh=para(c,a,30,y-36,900,13,18,max_h=60)
        y-=hh+64
    c.showPage()


def build_guide(counts, rows):
    p=OUT/'Virayatta_Te_Screenshot_Guide.pdf'
    c=canvas.Canvas(str(p),pagesize=(W,H)); c.setTitle('Virayatta Te - Screenshot Demo Guide')
    c.setAuthor('LeafLab')
    intro_page(c);timing_page(c,counts);handover_page(c)
    for i,d in enumerate(CARDS,4): screen_card(c,d,i)
    closing_page(c);check_page(c,rows);questions_page(c);c.save()
    return p


def build_speech():
    p=OUT/'Virayatta_Te_Natural_Speaking_Script.pdf'
    w,h=650,920
    c=canvas.Canvas(str(p),pagesize=(w,h));c.setTitle('Virayatta Te - Natural Speaking Script');c.setAuthor('LeafLab')
    pages=[
        [('SLIDE 37 / 30 SECONDS','Follow-ups',PRE),
         ('SLIDE 38 / SWITCH TO BROWSER','Open the prepared browser',''),
         ('BROWSER 0:00-0:25 / WHOLE PHOTO','Same photo',CARDS[0]['say']),
         ('BROWSER 0:25-1:15 / 80%, THEN 20%','Frame',CARDS[1]['say']+'\n\n'+CARDS[2]['say'])],
        [('BROWSER 1:15-2:05 / PATCH, BRANCHES, DETAIL 8','Look inside','\n\n'.join(d['say'] for d in CARDS[3:6])),
         ('BROWSER 2:05-2:50 / INTACT, THEN SCATTERED','Arrangement','\n\n'.join(d['say'] for d in CARDS[6:8])),
         ('BROWSER 2:50-3:40 / BLUR, THEN BLACK-AND-WHITE','Image quality','\n\n'.join(d['say'] for d in CARDS[8:10]))],
        [('BROWSER 3:40-4:10 / WHOLE STUDY','Research result',CARDS[10]['say']),
         ('BROWSER 4:10-4:30 / RETURN TO POWERPOINT','Pass silent slide 39',''),
         ('SLIDE 40 / 30 SECONDS','Discussion',DISCUSS),
         ('SLIDE 41 / 30 SECONDS','Conclusion',CLOSE)],
    ]
    for n,blocks in enumerate(pages,1):
        frame(c,n,'SPEAKING COPY',w,h)
        y=855
        for label,title,text in blocks:
            para(c,label,30,y,590,10,14,'Bold',color=MUTE);y-=24
            if not text:
                hh=para(c,title+'. No extra speech.',30,y,590,13,18,color=MUTE);y-=hh+28;continue
            hh=para(c,title,30,y,590,28,34,'Head');y-=hh+12
            for passage in text.split('\n\n'):
                hh=para(c,passage,30,y,590,16.2,22);y-=hh+13
            y-=16
        assert y>=45,(n,y)
        c.showPage()
    c.save();return p


def make_markdown(counts):
    lines=['# Virayatta Te - smooth demo guide',
           '11 November 2026. This replaces the old Member 3 browser script, including the repeated overview-only / details-only / restore section. The current 41-slide PowerPoint is unchanged.',
           '## Use this guide',
           'Read only SAY aloud. DO, WHY, NEXT and CHECK are private. Browser slot: 4:30. Member 3: 14:15-20:15 in the team plan; overall ceiling 21 minutes. Timings are rehearsal allocations, not a measured human rehearsal.',
           '## Before the talk']
    for i,(title,text) in enumerate(PREP,1):lines.append(f'{i}. **{title}:** {text}')
    lines+=['If a saved draft is not an exact match, restore its record instead of running it. Do not pretend that loading a saved response runs a new experiment.',
            '## Slide 37 - follow-up studies','**SAY:** '+PRE,
            '## Slide 38 - open the browser','Switch without extra speech. Start with the whole photo and both saved answers.']
    for i,d in enumerate(CARDS,1):
        lines += [f"## {i:02d} / {d['title']}",f"Browser {d['clock']} | Memory cue: {d['cue']}",
                  f"![Actual checked demo screen](Screenshots/{d['image']})",'**DO:** '+d['action'],
                  '**SAY:** '+d['say'],'**WHY:** '+d['meaning'],'**NEXT:** '+d['next'],'**CHECK:** '+d['check']]
    lines += ['## Return to PowerPoint','At 4:10, stop clicking. Return through silent divider 39 to slide 40 by 4:30.',
              '## Slide 40 - discussion','**SAY:** '+DISCUSS,'## Slide 41 - conclusion','**SAY:** '+CLOSE,
              '## Keep the calculator for questions only',
              'If asked about fusion, use overview-only, details-only and restore 50/50 on the saved painted-patch response. Do not do all three in the main route. Average each same-class score; do not average the two winning percentages from different classes.',
              '## Honest fallback and timing',
              'If a result does not load, show its screenshot and say: "This is the response we recorded earlier." If short of time, skip Tile Lab, keep the colour comparison, and go to Whole study. Do not rush into extra tools.',
              f"Browser script: {counts['browser_words']} words. At 110 words/minute, about {counts['browser_speech_seconds_at_110_wpm']:.0f} seconds of speech; the rest of the 270-second slot is for clicks, pauses and return. Rehearse on the actual laptop.",
              '## Evidence boundaries',
              'All displayed example scores are existing A17/B17 CPU results on images-6.jpeg and its edits. The image is selected for demonstration and is not an independently labelled accuracy sample. The complete study uses 6,149 unique Oxford Flowers102 official-test photos across three fitted seeds, with 1,182 corrections and 417 regressions across 18,447 seed-photo outcomes. The +4.40 pp is a gain in mean macro recall, not a claim that every edit improves. No new training or inference was performed for this revision.']
    guide='\n\n'.join(lines)+'\n'
    simple=['# Virayatta Te - natural speaking script','Read the paragraphs aloud. Bracketed cues are private. Use the screenshot guide for the exact clicks.',
            '## Slide 37 / 14:15-14:45',PRE,'## Slide 38 / open the browser','[No extra introduction. Start the 4:30 browser slot.]']
    for d in CARDS:simple += [f"### {d['cue']} / {d['clock']}",f"[{d['action']}]",d['say']]
    simple += ['## Return / 4:10-4:30','[Back to PowerPoint. Pass silent 39.]','## Slide 40 / 19:15-19:45',DISCUSS,'## Slide 41 / 19:45-20:15',CLOSE]
    return guide,'\n\n'.join(simple)+'\n'


def finalize():
    """Run only after the latest rendered pages have been visually inspected."""
    checks=json.loads((PACK/'CHECKS.json').read_text())
    for p,digest in EXPECTED.items():assert sha(p)==digest
    for name,info in checks['pdfs'].items():
        p=PACK/name
        assert sha(p)==info['sha256']==sha(OUT/name)
        reader=PdfReader(p)
        assert len(reader.pages)==info['pages']
        text='\n'.join(page.extract_text() for page in reader.pages)
        assert 'No extra speech. No extra speech.' not in text
        assert 'four point four' in text
        assert 'colour' in text
        assert 'Slide 38' in text or 'SLIDE 38' in text
    guide_text='\n'.join(page.extract_text() for page in PdfReader(PACK/'Virayatta_Te_Screenshot_Guide.pdf').pages)
    for expected in ['70.46%', '99.69%', '97.86%', '99.49%', '43.79%', '41.75%', '1,182', '417', '4:30']:
        assert expected in guide_text,expected
    checks['visual_review']='All 17 guide pages and all 3 script pages rendered and inspected; corrected repeated cue and slide-image spacing.'
    checks['new_model_requests']=0
    checks['saved_result_count_before']=38
    checks['saved_result_count_after']=38
    (PACK/'CHECKS.json').write_text(json.dumps(checks,indent=2)+'\n')
    files=sorted(p for p in PACK.rglob('*') if p.is_file() and p.name!='MANIFEST.json')
    manifest={str(p.relative_to(PACK)):{'bytes':p.stat().st_size,'sha256':sha(p)} for p in files}
    (PACK/'MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
    files.append(PACK/'MANIFEST.json')
    archive=PACK.with_suffix('.zip')
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for p in files:z.write(p,str(Path(PACK.name)/p.relative_to(PACK)))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        assert len(z.namelist())==len(files)
        for p in files:
            name=str(Path(PACK.name)/p.relative_to(PACK))
            assert hashlib.sha256(z.read(name)).hexdigest()==sha(p),name
    print(json.dumps({'archive':str(archive),'bytes':archive.stat().st_size,'files':len(files),
                      'archive_sha256':sha(archive),'all_members_verified':True,
                      'pdf_pages':[17,3],'browser_words':checks['timing']['browser_words'],
                      'deck_unchanged':True},indent=2))


def main():
    for p,digest in EXPECTED.items(): assert sha(p)==digest,(p,'deck changed')
    OUT.mkdir(parents=True,exist_ok=True)
    for name,file in [('Body','InstrumentSans-Regular.ttf'),('Bold','InstrumentSans-Bold.ttf'),('Head','InstrumentSerif-Regular.ttf')]:
        pdfmetrics.registerFont(TTFont(name,str(FONTS/file)))
    with CSV.open(newline='') as f: rows={r['input']:r for r in csv.DictReader(f)}
    assert rows['Black-and-white']['A_top_class']=='bee balm'
    assert rows['Black-and-white']['B_top_class']=='globe thistle'
    assert rows['80% crop']['A_top_class']=='fire lily'
    assert rows['20% crop']['request_id'].startswith('76eccf32')
    counts={'browser_words':sum(words(d['say']) for d in CARDS),
            'slide_37_words':words(PRE),'slide_40_words':words(DISCUSS),'slide_41_words':words(CLOSE)}
    counts['browser_speech_seconds_at_110_wpm']=counts['browser_words']/110*60
    counts['total_words']=sum(counts[k] for k in ['browser_words','slide_37_words','slide_40_words','slide_41_words'])
    assert counts['browser_words']<=380,counts
    assert all(counts[k]<=59 for k in ['slide_37_words','slide_40_words','slide_41_words']),counts
    pdfs=[build_guide(counts,rows),build_speech()]
    guide,speech=make_markdown(counts)
    (PACK/'Virayatta_Te_Screenshot_Guide.md').write_text(guide)
    (PACK/'Virayatta_Te_Natural_Speaking_Script.md').write_text(speech)
    (PACK/'README.md').write_text('# Updated Member 3 route\n\nStart with Virayatta_Te_Natural_Speaking_Script.pdf. Rehearse the clicks with Virayatta_Te_Screenshot_Guide.pdf. Markdown copies are editable. Screenshots are genuine browser captures; slide images are from the unchanged current deck.\n\nThis revision replaces only the Member 3 guide. The repetitive branch-calculator sequence is now for Q&A. The main route adds the saved blur / black-and-white comparison. No app, PowerPoint, model or saved result was edited.\n\nUse the current LeafLab_Final_Defense_Cover_Plain_2026-11-11 deck: slide 38 opens the browser; return through silent 39 to 40, then conclude on 41. Team plan 20:15; browser 4:30. A human timed rehearsal is still required.\n\nLocal URL: http://127.0.0.1:53800/flower-lab (the local server must be running). This package is a guide, not a self-contained application.\n')
    for p in pdfs:shutil.copy2(p,PACK/p.name)
    shutil.copy2(CSV,PACK/'ALL_RESULTS.csv')
    verification={'created':'2026-11-11','scope':'Presenter documents only; no new model calls',
                  'browser_checked':True,'browser_workspace_closed':True,'timed_human_rehearsal':False,
                  'timing':counts,'pptx_sha256':sha(DECK),'deck_pdf_sha256':sha(DECK_PDF),
                  'pdfs':{p.name:{'pages':len(PdfReader(p).pages),'sha256':sha(p)} for p in pdfs},
                  'visual_review':'pending rendered-page inspection',
                  'source':'ALL_RESULTS.csv; fresh browser captures; FLOWERS102_FINAL_TEST_FINDINGS.md'}
    assert verification['pdfs'][pdfs[0].name]['pages']==17
    assert verification['pdfs'][pdfs[1].name]['pages']==3
    (PACK/'CHECKS.json').write_text(json.dumps(verification,indent=2)+'\n')
    for p,digest in EXPECTED.items():assert sha(p)==digest
    print(json.dumps(verification,indent=2))


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--finalize',action='store_true');args=ap.parse_args()
    finalize() if args.finalize else main()
