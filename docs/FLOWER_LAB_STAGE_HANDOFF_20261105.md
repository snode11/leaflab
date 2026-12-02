# Flower Lab stage edition

For presentation delivery, use the later [final defense kit](../output/LeafLab_Final_Defense_Kit_2026-11-05.zip) and its [start page](../output/pdf/LeafLab_Final_Defense_2026-11-05/START_HERE.html). This earlier stage handoff stays as historical evidence.

5 November 2026. This is the current presentation kit. The previous editions
remain intact. The research results, checkpoints and saved demo responses were
not changed.

- [Complete stage kit](/Users/virayatta/Downloads/LeafLab_Stage_Kit_2026-11-05.zip). Extract it and open START_HERE.html.
- [Editable 32-slide deck](/Users/virayatta/Downloads/LeafLab_Flower_Lab_Stage_Edition_2026-11-05.pptx).
- [Slide PDF with offline fallback on page 30](/Users/virayatta/Downloads/LeafLab_Flower_Lab_Stage_Edition_2026-11-05.pdf).
- [Run of show and offline script](../output/pdf/LeafLab_Stage_Run_of_Show_2026-11-05.pdf).
- [Demo guide](../output/pdf/LeafLab_Stage_Demo_Guide_2026-11-05.pdf).

The ZIP contains the six updated reading PDFs and editable scripts, the
one-page presenter timeline, quick and full Q&A, fonts and evidence. No app
runtime, model weights or new private inputs are in the ZIP. Run the demo on the
tested laptop; a different computer needs a separately prepared runtime.

## Stage cues

Fill the editable names on slide 1. Verify the two saved receipts on the actual
laptop/projector before the talk and leave Whole record 02 (3b25ac03) open.
For Hide, use Response Reel → All records → Open on request 7657a5ec.
Use saved responses only. Slide 30 opens the four-minute demo at 14:00; go back
to slide 31 at 18:00 as planned. If behind at 17:10, go directly to Whole study.
Latest return 19:30, latest finish 20:40. Q&A is outside the timed talk.

Preopen the slide PDF at page 30. If the service or an exact receipt is
unavailable, or the controls stall, use the short offline script in the run
sheet and advance to 31. No retry, restart or model run is needed. The total
19:00 target is an estimate; the revised reading check gives about 18:56 at 100
words/minute and 20:06 with the slower pacing assumptions.

## Fixes and verification

- Saved Load preserves the clicked read-only intent through refresh, requires
  the same completed receipt identities, and cannot allocate or submit a new
  job. A missing, changed or unverified receipt stops Load. Explicit Run is
  separate. Regression cases exercised the failure with mocked requests.
- Compare pixels prioritizes the named-class panel above the large top-label
  cards. The panel prints both whole-to-edited percentages. Projector-size
  fixture checked at 1280 × 720, with no horizontal overflow in mobile checks.
- Main independently ran all 737 frontend tests (zero failures). In a fresh
  tab on the existing Flower Lab service, verified exact Whole/Hide, visible
  same-class scores and divider, captured Detail 3, and Whole study. Zero
  model-submission attempts, 66 saved records and 22 available inputs
  unchanged; no restart, GPU, inference or training.
- Slides 2 and 30 were edited in the original design. The scientific wording,
  slide clocks, offline script and references in all 32 notes match the kit.
  All other slide/design/chart/media parts are unchanged (160 unchanged
  package parts). The PDF retains the original 30 page renders and substitutes
  two newly rendered pages; 30 pixel-identical pages and both changed pages
  visually checked. No native PowerPoint session or physical projector
  rehearsal was claimed.
- All 36 revised reading pages were rendered and reviewed, with no missing source
  blocks or out-of-page characters. 53 ZIP members and all 52 manifested
  payloads were read back; start-page links resolve and archive CRCs pass.

Kit SHA256: `c7c517bd1d0f80e9b1e1a67667b74fd435fe6c6ae1b7d71a8e42b1afb17b79e0`.

Deck SHA256: `cbd3d936d6f7545783264e121bf446172939b99d98c5be3c9a2b5126ad3b4c19`.

Slide PDF SHA256: `81e56b032e669ef11ff0e7910b8f2b7d6067e6f33a048a9acdc5c0fe1039e918`.

Only human checks remain for the stage kit: enter the names, rehearse together
on the actual laptop/projector, and rehearse the offline switch. Local app
changes were not staged, committed or pushed.
