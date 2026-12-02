"""Build rehearsal documents; never touches application state or model outputs."""
from pathlib import Path
from html import escape
import csv, hashlib, importlib.util, json, shutil, zipfile
from PIL import Image
from pypdf import PdfReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from presenter_qa_20261111 import SLIDES

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('previous',ROOT/'tools/build_virayatta_smooth_guide_20261111.py')
g=importlib.util.module_from_spec(spec);spec.loader.exec_module(g)
OUT=ROOT/'output/pdf/LeafLab_Presenter_Preparation_2026-11-11'
PACK=Path('/Users/virayatta/Downloads/LeafLab_Presenter_Preparation_2026-11-11')
OLD=Path('/Users/virayatta/Downloads/LeafLab_Virayatta_Demo_Guide_2026-11-11/Screenshots')
PPT=ROOT/'output/presentations/LeafLab_Final_Defense_Jin_Tang_2026-11-11.pptx'
PDF=ROOT/'output/pdf/LeafLab_Final_Defense_Jin_Tang_2026-11-11.pdf'
EXPECTED={PPT:'b28c0fc0d538c3018cb22880a273ca2b08050f450fd564120730ac363e18a350',PDF:'a952631bc6f599fef66ad8d94ec2fd6694ecc1ec7282db6817d0b143eec08037'}
SHOTS=PACK/'Virayatta/Screenshots'
g.SHOTS=SHOTS
g.OUT=OUT
PARA=g.para;FRAME=g.frame;PHOTO=g.photo
INK,PAPER,MUTE,LINE,LILAC,GREEN,RUST=g.INK,g.PAPER,g.MUTE,g.LINE,g.LILAC,g.GREEN,g.RUST
CARDS=g.CARDS
PRE=g.PRE
DISCUSS=g.DISCUSS
CLOSE=("To conclude, we built a compact flower recognizer and tested four teaching conditions: ordinary, view-matched, relative-view, and a disrupted-pair control. "
       "View-matched teaching gave the main improvement: four point four percentage points in macro recall. The relative term added a smaller gain, but the control did not clearly confirm its intended pairing benefit. "
       "We also built a working demo that lets us change an image and inspect how both trained models respond. "
       "Our main contribution is better recognition with the same compact architecture. The teacher helps during training, but the small model runs on its own.")
THANKS="Thank you for listening. We're happy to take your questions."
PREP=list(g.PREP)
PREP[-1]=('Windows','Leave PowerPoint ready on slide 37. Slide 38 opens the browser. Return through silent divider 39 to slide 40, conclude on 41 and show Thank You on 42. Keep this PDF available as the honest fallback.')

SOURCE_PATHS={
 'D':('Current presentation',PPT),
 'M':('View-transfer methods',ROOT/'docs/research/FLOWERS102_VIEW_TRANSFER_METHODS.md'),
 'E':('Final-test methods',ROOT/'docs/research/FLOWERS102_FINAL_TEST_METHODS.md'),
 'F':('Final-test findings',ROOT/'docs/research/FLOWERS102_FINAL_TEST_FINDINGS.md'),
 'C':('All-class appendix',ROOT/'docs/research/FLOWERS102_FINAL_TEST_CLASSES.md'),
 'A':('Adaptive teaching results',ROOT/'docs/research/PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md'),
 'B':('Bridge comparison results',ROOT/'docs/research/FLOWERS_BRIDGE_VM_REL_RESULTS_20261021.md'),
 'T':('Feature-transfer findings',ROOT/'docs/research/FLOWERS_FEATURE_TRANSFER_FINAL_HANDOFF_20261027.md'),
 'R':('Recorded demo results and checked capture guide',g.CSV),
}

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def intro(c):
 FRAME(c,1,'PREPARE / NOT SPOKEN')
 PARA(c,'Your part: from results to a working system.',30,839,900,32,40,'Head')
 PARA(c,'Virayatta Te / slides 36-42 / current 42-slide presentation',30,786,900,19,25,'Head')
 PARA(c,'Use the speaking script to practise your words. Use this guide for the exact clicks and the screen that belongs with each sentence. Only SAY is spoken; DO, WHY, NEXT and CHECK are private.',30,742,900,14,20,max_h=60)
 c.setFillColor(LILAC);c.roundRect(30,614,900,63,6,fill=1,stroke=0)
 PARA(c,'FRAME  /  LOOK INSIDE  /  ARRANGEMENT  /  IMAGE QUALITY  /  WHOLE STUDY',45,658,870,14,20,'Bold')
 PARA(c,'The point is to investigate responses, not to read out whichever score is higher.',45,633,870,11,15,color=MUTE)
 y=586
 for label,text in PREP:
  PARA(c,label.upper(),30,y,105,11.5,16,'Bold')
  hh=PARA(c,text,150,y,780,13,18,max_h=60);y-=hh+18
 PARA(c,'If Run appears instead of Load saved result, restore the exact record. Do not run an improvised draft and read the prepared numbers over a different response.',30,y-2,900,12,17,color=RUST,max_h=45)
 PARA(c,'Existing browser captures and saved records checked on 11 November are reused here. No fresh browser execution, model inference or training was performed for this document revision.',30,86,900,11,15,color=MUTE,max_h=34)
 c.showPage()

def timing(c,counts):
 FRAME(c,2,'TIMING / PRIVATE PLAN')
 PARA(c,'One story. Five useful questions.',30,839,900,36,43,'Head')
 rows=[('0:00-0:25','Start','Same photo. Same design. Different teaching.'),
 ('0:25-1:15','Frame','Does a tighter view always help? Inspect the whole ladder.'),
 ('1:15-2:05','Look inside','Can the same final label hide disagreement? Compare the branches.'),
 ('2:05-2:50','Arrangement','Does keeping the label mean no effect? Check the matched tile control.'),
 ('2:50-3:40','Image quality','Do blur and removing colour have the same effect? Not here.'),
 ('3:40-4:10','Whole study','What supports the average gain? The complete test, not this one photo.'),
 ('4:10-4:30','Return','Back to PowerPoint. Pass silent slide 39 and show slide 40.')]
 y=774
 for clock,title,meaning in rows:
  c.setStrokeColor(LINE);c.line(30,y-63,930,y-63)
  PARA(c,clock,30,y,135,14,19,'Bold');PARA(c,title,180,y,170,21,25,'Head')
  PARA(c,meaning,355,y,575,14,19,max_h=40);y-=80
 PARA(c,'Team-plan target: finish by 20:50.',30,186,900,25,30,'Head')
 PARA(c,'Starting at 14:15: slide 37 0:30; browser 4:30; slide 40 0:30; conclusion 0:55; Thank You 0:10. Dividers 36 and 39 are silent. This leaves only 10 seconds below 21 minutes if the earlier speakers finish on time.',30,145,900,13,18,max_h=55)
 PARA(c,f"Browser: {counts['browser_words']} words, about {counts['browser_speech_seconds']:.0f} seconds at 110 words/minute. About {270-counts['browser_speech_seconds']:.0f} seconds remain for clicks, pauses and return. Timing is estimated; rehearse on the presentation laptop.",30,76,900,11,15,color=MUTE,max_h=34)
 c.showPage()

def return_page(c):
 FRAME(c,15,'RETURN / SLIDE 40')
 PARA(c,'Explain what the demonstration can establish.',30,839,900,32,40,'Head')
 PHOTO(c,'slide-40.png',30,466,900,320)
 PARA(c,'DO',30,438,75,11,15,'Bold')
 PARA(c,'At browser 4:10 stop clicking. Return to PowerPoint, pass silent slide 39 and show slide 40. Your browser segment ends by 4:30.',130,438,785,14,20,max_h=45)
 c.setFillColor(LILAC);c.roundRect(30,246,900,120,6,fill=1,stroke=0)
 PARA(c,'SAY',44,345,75,12,16,'Bold');PARA(c,DISCUSS,130,345,785,17,23,max_h=96)
 PARA(c,'WHY',30,212,75,11,15,'Bold')
 PARA(c,'Separate three claims: an average recipe benefit, an unresolved pairing explanation, and a working inspection tool. The demo gives examples; it does not establish an accuracy rate on uploaded photos.',130,212,785,14,20,max_h=65)
 PARA(c,'NEXT  Slide 41: summarize the whole project, not just the browser.',30,98,900,14,20,'Bold')
 c.showPage()

def close_page(c):
 FRAME(c,16,'CONCLUSION / SLIDES 41-42')
 PARA(c,'Close the whole project.',30,839,900,35,42,'Head')
 PHOTO(c,'slide-41.png',30,480,900,300)
 PARA(c,'SLIDE 41 / ABOUT 55 SECONDS',30,454,900,11,15,'Bold')
 PARA(c,CLOSE,30,426,900,17,23,max_h=175)
 c.setFillColor(GREEN);c.roundRect(30,126,900,91,6,fill=1,stroke=0)
 PARA(c,'Then advance to slide 42 / Thank You.',46,198,868,23,28,'Head')
 PARA(c,THANKS,46,160,868,16,22,max_h=25)
 PARA(c,'MEMORY  Built the recognizer. Tested A-D. Main gain. Smaller gain and open explanation. Working tools. Student runs alone.',30,90,900,12,17,color=MUTE,max_h=36)
 c.showPage()

def result_page(c,rows):
 # Reuse the verified answer table, but give it its new page number.
 old=g.frame
 g.frame=lambda cv,n,section,*a,**kw:old(cv,17,section,*a,**kw)
 try:g.check_page(c,rows)
 finally:g.frame=old

def recovery_page(c):
 old=g.frame
 g.frame=lambda cv,n,section,*a,**kw:old(cv,18,section,*a,**kw)
 try:g.questions_page(c)
 finally:g.frame=old

def build_guide(counts,rows):
 p=OUT/'Virayatta_Te_Screenshot_Demo_Guide.pdf'
 c=canvas.Canvas(str(p),pagesize=(960,900));c.setTitle('Virayatta Te - complete screenshot demo guide');c.setAuthor('LeafLab')
 intro(c);timing(c,counts);g.handover_page(c)
 for n,d in enumerate(CARDS,4):g.screen_card(c,d,n)
 return_page(c);close_page(c);result_page(c,rows);recovery_page(c);c.save();return p

def build_speech():
 p=OUT/'Virayatta_Te_Full_Speaking_Script.pdf';w,h=650,920
 c=canvas.Canvas(str(p),pagesize=(w,h));c.setTitle('Virayatta Te - full speaking script');c.setAuthor('LeafLab')
 pages=[
 [('SLIDE 36 / SILENT','Pass the divider',''),('SLIDE 37 / ABOUT 30 SECONDS','Follow-ups',PRE),
  ('SLIDE 38 / OPEN THE BROWSER','Start your 4:30 browser clock',''),
  ('0:00-0:25 / WHOLE PHOTO','Same photo',CARDS[0]['say']),
  ('0:25-1:15 / 80%, THEN 20%','Frame',CARDS[1]['say']+'\n\n'+CARDS[2]['say'])],
 [('1:15-2:05 / PATCH, BRANCHES, DETAIL 8','Look inside','\n\n'.join(d['say'] for d in CARDS[3:6])),
  ('2:05-2:50 / INTACT, THEN SCATTERED','Arrangement','\n\n'.join(d['say'] for d in CARDS[6:8]))],
 [('2:50-3:40 / BLUR, THEN BLACK-AND-WHITE','Image quality','\n\n'.join(d['say'] for d in CARDS[8:10])),
  ('3:40-4:10 / WHOLE STUDY','Research result',CARDS[10]['say']),
  ('4:10-4:30 / RETURN','Back to PowerPoint; pass silent slide 39',''),
  ('SLIDE 40 / ABOUT 30 SECONDS','Discussion',DISCUSS)],
 [('SLIDE 41 / ABOUT 55 SECONDS','Conclusion',CLOSE),
  ('SLIDE 42 / THANK YOU','Stop here',THANKS)],
 ]
 for n,blocks in enumerate(pages,1):
  FRAME(c,n,'SPEAKING COPY / READ ONLY PARAGRAPHS',w,h);y=861
  for label,title,text in blocks:
   PARA(c,label,30,y,590,10,14,'Bold',color=MUTE);y-=23
   if not text:
    hh=PARA(c,title+'. No speech.',30,y,590,12,17,color=MUTE);y-=hh+24;continue
   hh=PARA(c,title,30,y,590,27,33,'Head');y-=hh+10
   for passage in text.split('\n\n'):
    hh=PARA(c,passage,30,y,590,16.2,22);y-=hh+13
   y-=13
  if n==4:
   c.setFillColor(GREEN);c.roundRect(30,155,590,90,6,fill=1,stroke=0)
   PARA(c,'Your six memory cues',45,226,560,22,27,'Head')
   PARA(c,'Built. Four conditions. Main gain. Open explanation. Working tools. Student alone.',45,191,560,13,18,max_h=40)
  assert y>=50,(n,y)
  c.showPage()
 c.save();return p

def screenshot(c,p,x,y,w,h):
 with Image.open(p) as im:iw,ih=im.size
 k=min(w/iw,h/ih)
 c.drawImage(ImageReader(str(p)),x+(w-iw*k)/2,y+(h-ih*k)/2,iw*k,ih*k)

def qa_frame(c,n,label):
 w,h=595.28,841.89
 c.setFillColor(PAPER);c.rect(0,0,w,h,fill=1,stroke=0)
 c.setFillColor(INK);c.setFont('Bold',9);c.drawString(36,h-26,'LEAFLAB / SLIDE-BY-SLIDE Q&A')
 c.setFont('Body',9);c.drawRightString(w-36,h-26,label)
 c.setStrokeColor(LINE);c.line(36,35,w-36,35)
 c.setFont('Body',8);c.setFillColor(MUTE);c.drawString(36,21,'Private preparation. Not part of the audience-facing PowerPoint.')
 c.drawRightString(w-36,21,str(n))

def build_qa():
 p=OUT/'LeafLab_Slide_by_Slide_QA.pdf';c=canvas.Canvas(str(p),pagesize=(595.28,841.89))
 c.setTitle('LeafLab - Questions and answers for all 42 slides');c.setAuthor('LeafLab')
 qa_frame(c,1,'11 NOVEMBER 2026')
 PARA(c,'Know the question.\nAnswer the point.',36,778,523,34,40,'Head')
 PARA(c,'A separate rehearsal guide for all 42 slides',36,673,523,18,25,'Head')
 PARA(c,'Start with the short answer. Use the extra detail only if asked. If a question goes beyond what we measured, say so clearly instead of guessing.',36,626,523,12,18)
 y=532
 for who,scope in [('Yichen Wu','Slides 1-15: background, architecture and teacher'),('Jin Tang','Slides 16-35: teaching, experiment and results'),('Virayatta Te','Slides 36-42: demo, limitations and conclusion')]:
  PARA(c,who,36,y,523,19,25,'Head');PARA(c,scope,36,y-32,523,11.5,17);y-=82
 PARA(c,'Keep these five facts clear',36,264,523,22,28,'Head')
 facts=['A already uses a teacher. B adds matching guidance for each view.',
 '1,020 train + 1,020 validation + 6,149 test = 8,189 photos.',
 'B-A: +4.40 pp. C-B: +0.48 pp. C-D: pairing unresolved.',
 'Demo scores are not accuracy or calibrated confidence.',
 'The deployed student runs without the teacher.']
 y=226
 for f in facts:hh=PARA(c,f,36,y,523,11.5,17);y-=hh+9
 c.showPage()
 md=['# LeafLab - slide-by-slide Q&A','11 November 2026. Separate preparation guide; do not insert these questions into the PowerPoint.','Current deck: LeafLab_Final_Defense_Jin_Tang_2026-11-11.pptx, 42 slides. Names: Yichen Wu, Jin Tang, Virayatta Te.','Answer the short paragraph first. Extra detail is optional. A section divider is silent in the talk but still has preparation questions below.']
 for s in SLIDES:
  owner='Yichen Wu' if s['n']<=15 else 'Jin Tang' if s['n']<=35 else 'Virayatta Te'
  qa_frame(c,s['n']+1,owner.upper())
  hh=PARA(c,f"{s['n']:02d} / {s['title']}",36,783,523,24,29,'Head',max_h=60)
  top=783-hh-20
  screenshot(c,ROOT/f"tmp/presenter-name-20261111/deck-{s['n']:02d}.png",36,top-146,260,146)
  PARA(c,'THE POINT',314,top-5,245,9,13,'Bold',color=MUTE)
  PARA(c,s['point'],314,top-27,245,12,17,max_h=106)
  y=top-169
  md.extend([f"## Slide {s['n']:02d} - {s['title']}",f'Lead: {owner}',f"**The point:** {s['point']}"])
  for i,qa in enumerate(s['questions'],1):
   hh=PARA(c,f"{i}. {qa['question']}",36,y,523,13.3,18,'Bold');y-=hh+7
   hh=PARA(c,qa['answer'],36,y,523,11.5,16);y-=hh+7
   if qa['detail']:
    hh=PARA(c,'If asked for detail: '+qa['detail'],36,y,523,10.5,14.5,color=MUTE);y-=hh+8
   y-=10
   md.extend([f"### {qa['question']}",qa['answer']])
   if qa['detail']:md.append('**If asked for detail:** '+qa['detail'])
  assert y>=119,(s['n'],y)
  c.setFillColor(GREEN);c.roundRect(36,65,523,53,5,fill=1,stroke=0)
  PARA(c,'KEEP THE BOUNDARY',46,107,503,8.5,11,'Bold')
  PARA(c,s['avoid'],46,91,503,10.2,14,max_h=28)
  PARA(c,'Sources: '+', '.join(s['refs'].split(',')),36,54,523,8,10,color=MUTE)
  md.extend(['**Do not overclaim:** '+s['avoid'],'Sources: '+s['refs']])
  c.showPage()
 qa_frame(c,44,'SOURCE KEY / CHECKED RECORDS')
 PARA(c,'Where the answers come from',36,781,523,27,34,'Head')
 y=725;md.append('## Source key')
 for key,(title,path) in SOURCE_PATHS.items():
  PARA(c,f'{key} / {title}',36,y,523,13,18,'Bold');y-=25
  hh=PARA(c,path.name,36,y,523,9.8,14,color=MUTE);y-=hh+21
  md.append(f'- {key}: {title} - {path.name}')
 PARA(c,'Scope of this revision',36,y-4,523,21,27,'Head')
 PARA(c,'Answers were checked against retained research reports, the current presentation and saved demo records. This is preparation, not a new experiment or independent human scientific approval. Unknown claims should remain unknown.',36,y-40,523,11.5,17)
 c.showPage();c.save()
 (PACK/'LeafLab_Slide_by_Slide_QA.md').write_text('\n\n'.join(md)+'\n')
 return p

def markdown(counts):
 speech=['# Virayatta Te - full speaking script','Current 42-slide deck. Slide 38 opens the browser; return through 39 to 40; conclusion 41; Thank You 42. Read only the speaking paragraphs. Cues are private.','## Slide 36 / silent divider','[Advance without speech.]','## Slide 37 / Follow-ups / about 30 seconds',PRE,'## Slide 38 / Open the browser','[Start the 4:30 browser slot. Use the prepared whole-photo result.]']
 guide=['# Virayatta Te - screenshot demo guide','Current 42-slide deck, 11 November 2026. Existing checked browser captures and recorded real A17/B17 results are reused; no new inference or browser execution in this document revision.','## Prepare']
 for title,text in PREP:guide.append(f'- **{title}:** {text}')
 guide+=['## Slide 37 - introduce the working system','![Slide 37](Screenshots/slide-37.png)',PRE,'## Slide 38 - open browser','[Switch windows. Start at the whole-photo control.]']
 for i,d in enumerate(CARDS,1):
  speech += [f"## Browser {d['clock']} / {d['cue']}",f"[{d['action']}]",d['say']]
  guide += [f"## {i:02d} / {d['title']}",f"Browser {d['clock']} / {d['cue']}",f"![Recorded demo screen](Screenshots/{d['image']})",'**DO:** '+d['action'],'**SAY:** '+d['say'],'**WHY:** '+d['meaning'],'**NEXT:** '+d['next'],'**CHECK:** '+d['check']]
 for l in (speech,guide):
  l+=['## Return / browser 4:10-4:30','[Stop clicking. Return through silent slide 39 to slide 40.]','## Slide 40 / Discussion / about 30 seconds',DISCUSS,'## Slide 41 / Conclusion / about 55 seconds',CLOSE,'## Slide 42 / Thank You',THANKS,
  '## Timing and fallback - private',
  f"Browser script: {counts['browser_words']} words, approximately {counts['browser_speech_seconds']:.0f} seconds of speech at 110 words/minute. The full browser slot is 270 seconds. If previous speakers finish at 14:15, this part targets 20:50 overall. This is a plan, not a measured rehearsal.",
  'If behind time, omit the Tile Lab pair, keep the colour test and complete-test comparison, and return to the slides. If a saved record is unavailable, show its matching screenshot and say: This is the response we recorded earlier. Do not read prepared numbers over a different input.',
  '## What not to claim',
  'This is a selected demonstration photo with no independently verified reference label in the app. A class score is not calibrated confidence or measured accuracy. Editing inputs shows particular responses, not the cause of the whole-study gain. Loading saved outputs does not run a new model. The teacher is not used during deployment.']
 (PACK/'Virayatta/Virayatta_Te_Full_Speaking_Script.md').write_text('\n\n'.join(speech)+'\n')
 (PACK/'Virayatta/Virayatta_Te_Screenshot_Demo_Guide.md').write_text('\n\n'.join(guide)+'\n')

def main():
 for p,d in EXPECTED.items():assert sha(p)==d
 OUT.mkdir(parents=True,exist_ok=True);SHOTS.mkdir(parents=True,exist_ok=True)
 (PACK/'Evidence').mkdir(exist_ok=True);(PACK/'Presentation').mkdir(exist_ok=True)
 for name,file in [('Body','InstrumentSans-Regular.ttf'),('Bold','InstrumentSans-Bold.ttf'),('Head','InstrumentSerif-Regular.ttf')]:pdfmetrics.registerFont(TTFont(name,str(g.FONTS/file)))
 for d in CARDS:shutil.copy2(OLD/d['image'],SHOTS/d['image'])
 for n in (37,38,40,41,42):shutil.copy2(ROOT/f'tmp/presenter-name-20261111/deck-{n:02d}.png',SHOTS/f'slide-{n}.png')
 for p in (PPT,PDF):shutil.copy2(p,PACK/'Presentation'/p.name)
 for key,(title,p) in SOURCE_PATHS.items():
  if key!='D':shutil.copy2(p,PACK/'Evidence'/p.name)
 shutil.copy2(g.CSV,PACK/'Virayatta/ALL_RESULTS.csv')
 with g.CSV.open(newline='') as f:rows={r['input']:r for r in csv.DictReader(f)}
 assert rows['80% crop']['A_top_class']=='fire lily'
 assert rows['20% crop']['request_id'].startswith('76eccf32')
 assert float(rows['20% crop']['A_top_score_percent'])>97
 counts={'browser_words':sum(g.words(d['say']) for d in CARDS),'slide_37_words':g.words(PRE),'slide_40_words':g.words(DISCUSS),'slide_41_words':g.words(CLOSE),'thank_you_words':g.words(THANKS)}
 counts['browser_speech_seconds']=counts['browser_words']/110*60
 counts['conclusion_speech_seconds']=counts['slide_41_words']/110*60
 assert counts['conclusion_speech_seconds']<=55,counts
 paths=[build_speech(),build_guide(counts,rows),build_qa()]
 for p in paths:shutil.copy2(p,PACK/('Virayatta' if p.name.startswith('Virayatta') else '')/p.name)
 markdown(counts)
 (PACK/'START_HERE.md').write_text('# LeafLab - current presentation and presenter preparation\n\n11 November 2026.\n\n1. Presentation/: editable 42-slide PowerPoint and matching PDF, with Jin Tang (t330034046). Research, formulas and layout are unchanged by the name correction.\n2. Virayatta/Virayatta_Te_Full_Speaking_Script.pdf: your complete Member 3 words, including the demo and whole-project conclusion.\n3. Virayatta/Virayatta_Te_Screenshot_Demo_Guide.pdf: exact screen, action, spoken line, purpose and next action for each step.\n4. LeafLab_Slide_by_Slide_QA.pdf: preparation for every slide, outside the PPT.\n\nMarkdown copies are editable. Evidence/ contains the small source reports and recorded example table; no weights, datasets or large caches are included.\n\nCurrent flow: 38 opens the browser; return through silent 39 to 40; conclude on 41; Thank You on 42. Browser target 4:30. Overall team-plan target 20:50 assumes previous speakers finish at 14:15. A human timed rehearsal remains necessary.\n\nThe demo uses images-6.jpeg (679 x 452), not the older square image. The app and saved results were not modified. Existing browser captures verified on 11 November are reused, not described as a fresh execution. The local server must be running to use the app; this is not a self-contained app package.\n')
 check={'scope':'Name-only presentation correction plus separate preparation documents','deck_slides':42,'pptx_sha256':sha(PPT),'deck_pdf_sha256':sha(PDF),'names':['Yichen Wu','Jin Tang','Virayatta Te'],'qa_slide_coverage':[s['n'] for s in SLIDES],'qa_question_count':sum(len(s['questions']) for s in SLIDES),'timing':counts,'new_inference':0,'new_training':0,'browser_reexecuted_this_revision':False,'human_timed_rehearsal':False,'visual_review':'pending','pdfs':{p.name:{'pages':len(PdfReader(p).pages),'sha256':sha(p)} for p in paths}}
 (PACK/'CHECKS.json').write_text(json.dumps(check,indent=2)+'\n')
 print(json.dumps(check,indent=2))

if __name__=='__main__':main()
