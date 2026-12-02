# LeafLab — real-model presentation route

Use this with the corrected 50-slide Flowers-theme presentation. The entry is
http://127.0.0.1:53800/demo and opens Tomato. Confirm the live service is ready
before presenting. A photograph or crop that you have only edited is a draft,
not a completed prediction.

Open **Models & status** if you need to show the named checkpoint and execution
state. The local installation has one shared allowance for Tomato inputs and
Flowers paired inputs; saved inspection does not use it. Do not reset or extend
that allowance to hide prior work.

## The three ideas to keep separate

1. **Change the input:** one photograph has an original and an edited version.
2. **Compare the students:** Flowers A17 and B17 answer each submitted version.
3. **Pull apart an answer:** each version was processed as one overview and nine
   details; inspect those real captured inputs and the returned branch outputs.

Tomato has its own three-class Compact recognizer. Flowers uses two Compact102
students with the same MobileNetV3 Small architecture and separately trained
weights: A17 ordinary teaching, B17 view-matched teaching. CPU is the computer
hardware running their real inference, not a replay or substitute model.
DINOv2 taught Flowers during training; it does not run in the demo. Qwen A43 is
the historical Tomato comparator, not a live model or a Flowers A43 student.

## Five-minute main demonstration

| Time | Operate | Say in plain English |
| --- | --- | --- |
| 0:00–1:05 | Tomato: check model status, Run whole photograph, draw a crop, then Run this crop once. Read the returned scores beside their exact inputs. | “The weights stay fixed. I change only the pixels. This model must choose among three diseases; the crop has no verified disease label.” |
| 1:05–2:25 | Flowers → Image experiments → Pixel Reveal. Keep one source. Paint a small region, choose Keep or Hide, then Run A17+B17 once. Watch the execution receipt. | “A and B are differently taught students. Both receive this same edited input. We wait for actual answers; painting alone runs nothing.” |
| 2:25–3:05 | Compare changes: select the just-completed input against its whole-image control. Follow one named class across the versions. | “Two input versions, with both students on each. These are actual scores. A changed answer is not automatically a better answer.” |
| 3:05–3:50 | Inside the answer: Whole view → Nine details → Final answer. Select a captured image and show its geometry. | “One overview and nine details entered the model. These are the captured pixels, not a heatmap. The final answer uses the recorded equal branch mixture.” |
| 3:50–4:20 | Load the completed flowers-4 whole-photo example. Show A’s Passion flower and B’s Great masterwort with its source label. | “We keep an unfavorable example. Better average performance does not mean B wins on every photograph.” |
| 4:20–5:00 | More → Whole Flowers study. Show 86.82% versus 91.21%, +4.40 pp, corrections and regressions. Return to the image, then slide 42. | “The gain comes from the complete test, not the examples I selected. The live tools help inspect behavior; the controlled study measures average performance.” |

Treat these times as a rehearsal target, not a measured five-minute recording.
Explain each visible change while operating it; do not pad the talk with waits
or tour every button. The model may agree with the original or produce an
unfavorable result. Show what actually returned.

## What the buttons and states mean

- **Run:** submit the declared pixels to the named real frozen model(s).
- **Preparing / Accepted / Running:** different request states. Only actual
  running indicates the models are processing. Previous answers keep their own
  input identity throughout.
- **Last Run completed:** real answers arrived for that Run. Any later edit is
  still a draft until explicitly run.
- **Load completed / Response Reel:** exact previous answers, no new inference.
  Repeating an identical Flowers input reuses its receipt; “0 new” is honest.
- **Whole / Nine / Final, class scores and branch slider:** inspect or calculate
  from recorded outputs. They do not retrain or execute a model.
- **Recover existing request:** read the same accepted ID. Never click Run again
  to replace an uncertain request.

Switching Tomato/Flowers retains the selected photo, drafts and completed
bindings. Display storage is per tab and bounded; if saving fails, keep the page
and export rather than discarding it. Do not clear browser storage or restart
the service during the presentation.

## Optional longer demonstrations — choose one

- **Tile Lab:** swap two pieces, compare the same class before/after, Undo,
  and explicitly Run only the chosen new layout. It tests spatial sensitivity,
  not whether the shuffled photograph has a new valid flower label.
- **Keep / Remove:** one rectangle, two opposite inputs on the original canvas.
  Move or tighten the rectangle and Run missing inputs. Keep both students’
  favorable and unfavorable responses visible.
- **Region Scanner / Zoom Ladder:** inspect the complete declared sweep or
  nested views, including failures/missing regions. Replay measured responses
  without pretending another model run occurred.

These are alternative experiments, not compulsory stages. The complete trail
remains available. A selected example is not a new accuracy estimate.

## What not to claim

Closed-set scores are uncalibrated, not diagnostic certainty. Tomato does not
have validated healthy, background or unknown-image rejection. A whole-photo
label is not verified crop truth. Flower uploads/transformed images can have
unknown truth. Training references are not unseen official-test photographs.

The Flowers test covered 6,149 photographs, 102 classes and three fitted seeds.
Its 1,182 corrections and 417 regressions are seed–photograph outcomes across
18,447 paired decisions, not 1,599 different independent photographs. The +4.40 pp gain
belongs to Flowers, not Tomato. Pairing-mechanism uncertainty, adaptive negative
findings and the unsuccessful feature-transfer follow-up remain disclosed.

## Three-member talk and rehearsal

Member 1: slides 1–18. Member 2: 19–36. Member 3: 37–44 plus the demo at 41.
Slides 45–50 are Q&A backups, hidden from normal playback but fully editable.
The corrected deck and all three scripts use this same order.

The 23-minute plan has 17 minutes for slides, 5 for the operated demo and 1 for
handovers. The short slide scripts contain about 1,404 spoken words outside the
demo: roughly 12:46 at 110 words/minute. The remaining slide time is for following
the **Show** cues through diagrams and results, not silent padding. Rehearse the
complete route together and adjust naturally to the 20–25-minute requirement.
Physical projector readability and human speaking pace still need your team’s
check. Automated tests cannot certify those.

No new training is needed to operate these tools. Improving real-world Tomato
recognition or adding reliable rejection is a separate evaluation/model task,
not something this interface can honestly claim to have solved.
