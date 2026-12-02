# Expert Handoff Archive — Final Demo and Keep-and-Extend Additions Commissions

External expert commission documents previously stored in `docs/expert_final_demo/2026-10-28/` and `docs/expert_additions/2026-10-29/` (non-Markdown scripts remain at their original paths).

Merged from **8** original documents (verbatim full text preserved under each original path).

## Contents

- [`docs/expert_final_demo/2026-10-28/00_EXPERT_PROMPT.md`](#docsexpert_final_demo2026-10-2800_expert_promptmd)
- [`docs/expert_final_demo/2026-10-28/01_SUGGESTED_DEMO_AND_PRESENTATION.md`](#docsexpert_final_demo2026-10-2801_suggested_demo_and_presentationmd)
- [`docs/expert_final_demo/2026-10-28/02_CURRENT_BUILD_AND_REJECTIONS.md`](#docsexpert_final_demo2026-10-2802_current_build_and_rejectionsmd)
- [`docs/expert_final_demo/2026-10-28/03_EVIDENCE_AND_ENGINEERING_MAP.md`](#docsexpert_final_demo2026-10-2803_evidence_and_engineering_mapmd)
- [`docs/expert_final_demo/2026-10-28/04_DELIVERABLES_AND_ACCEPTANCE.md`](#docsexpert_final_demo2026-10-2804_deliverables_and_acceptancemd)
- [`docs/expert_additions/2026-10-29/00_EXPERT_PROMPT.md`](#docsexpert_additions2026-10-2900_expert_promptmd)
- [`docs/expert_additions/2026-10-29/01_BUILD_AND_EVIDENCE.md`](#docsexpert_additions2026-10-2901_build_and_evidencemd)
- [`docs/expert_additions/2026-10-29/SHORT_PROMPT.md`](#docsexpert_additions2026-10-29short_promptmd)

---
## docs/expert_final_demo/2026-10-28/00_EXPERT_PROMPT.md

# Commission: finish LeafLab's demo and fit it into the presentation

You are a fresh expert team taking over a school computer-vision project. We
need a coherent, impressive **presenter-operated desktop demo**, not another
dashboard, slide viewer, or collection of inspection forms. Build a playable
prototype and give an integration-ready handoff, not only more suggestions.

The presenter should manipulate photographs and immediately understand what
changed, what the model returned, and why that demonstrates the research.
Judging supervisors may know little about this project and will not necessarily
read the paper. Make the technical work understandable and visually memorable.
Do not confuse impressiveness with unsupported scientific claims.

## First, understand the rejection

The owner supplied Field Guide **ideas**. The engineering assistant then made
that idea the main app, reducing the opening to classification plus class
references. The owner rejected this as replacing the existing demo with something
that did not make sense. **A-093 is a rejected implementation, not the target.**
The preceding A-092 app and all its research tools still exist. Its compiled
preview is supplied separately. It also felt too much like a presentation and
had confusing controls; do not assume it is a perfect or accepted final design.

Preserve useful work. Do not wipe the app or promote an isolated prototype as a
replacement merely because it is the newest attachment. Reference documents,
previous QA passes and the suggestions in this pack are not user approval.

## Your objective

Create one connected LeafLab experience using the recognisable Flowers visual
identity: warm ivory, forest green, lilac/terracotta accents and editorial type.
Tomato opens first; Flowers is permanently reachable and has a separate research
role. Improve this identity if useful; do not impose another unrelated theme.

The useful story is:

**A practical plant-image problem → what the recognizer sees → whether better
teacher guidance improves a compact recognizer → what the evidence permits us
to conclude.**

Keep the primary interaction simple: an image, one obvious action and a visible
result. Prefer meaningful image manipulation, direct comparisons, linked
highlights and restrained game-like feedback over extra buttons, quizzes,
inspect/review steps or animated numbers. The audience watches the presenter;
they do not need to operate it or guess an expected answer.

Current features are **not a ceiling**. Propose new tools, pretrained-model
integration, data or training if a missing capability genuinely matters. Explain
the benefit, smallest experiment, controls, hardware, time/cost, stopping rule
and fallback. Do not run paid compute or claim a proposal is already measured.
Do not require new training merely to decorate a result that already exists.

## Fit the whole presentation

There are three members, about30 slide concepts,20–25 minutes **including** a
five-minute demo, and a speaking pace of110 words/minute. A workable23-minute
plan and the existing slide storyboard are included. Coordinate the demo with
the research narrative, not as an unrelated AI image tool or an extra uncounted
five minutes. The live sequence should contain a few meaningful actions, not a
tour of every research page. Preserve the negative findings in accessible depth.

## Deliver

1. One recommended final concept, with a brief reason it improves the rejected
   versions and a clear keep/change/remove decision list.
2. A connected, playable desktop prototype using authentic supplied photographs
   and exact saved results. Clearly distinguish replay, illustration, real
   execution and proposed capabilities. If you can implement in the supplied
   app, provide the integrated source/patch and exact run instructions.
3. A five-minute presenter script: action, visible effect, sentence to say and
   research point, plus30-second opening and short failure recovery.
4. A three-member presentation/demo handover plan. Do not create a real PPTX yet;
   the earlier separate slide commission requested image concepts/specifications.
5. A realistic implementation checklist and any genuinely needed ML proposal.

Read `01_SUGGESTED_DEMO_AND_PRESENTATION.md` for a starting suggestion, not a
locked blueprint. Read `02_CURRENT_BUILD_AND_REJECTIONS.md` before copying any
interface. Use the authoritative reports/data in `evidence/`; illustrations do
not govern numbers. Do not deliver another long report without a playable result.

## docs/expert_final_demo/2026-10-28/01_SUGGESTED_DEMO_AND_PRESENTATION.md

# A starting suggestion, not an approved replacement

## The feel: an image workbench with a visible scientific payoff

Keep the existing Flowers identity and broad capabilities. Make the photograph
the main working surface. Let a presenter drag/select a view or place the same
photograph into a comparison, then show the actual consequence beside it.
There should be a satisfying sense of operating a tool, not advancing slides.

One persistent workspace can carry two large task choices, **Tomato / Flowers**,
with a compact research drawer. Keep source tables and receipts available, but
do not make opening them the main demonstration. Existing features need not all
occupy the first screen. Preserve their access rather than deleting them.

This is only one promising approach. The expert may recommend a better one.

## Three possible directions

| Direction | What the presenter does | Strength | Main risk |
| --- | --- | --- | --- |
| **Image workbench — suggested** | Manipulates an authentic view; compares actual model answers and relevant source records | Direct, easy to watch; reuses real capabilities | Must produce a useful visible consequence, not merely another crop rectangle |
| Model comparison stage | Drops the same photograph between separately trained students; reveals their returned categories and class references | Strong controlled Flowers story; real A/B path already exists | A larger score is not necessarily a more correct answer; avoid treating one example as the whole study |
| Evidence challenge | Starts from a real recognition success/failure, then operates a tool to test a bounded hypothesis | Strong research purpose and critical thinking | Must not become a quiz, many-step review or a fake intervention that always wins |

Combine their strengths if useful; do not build three disconnected products.

## Suggested meaningful tools

### 1. Tomato: keep the model, change the actual input

Start with a large tomato-leaf photograph and a clear practical purpose:
compact recognition among three studied leaf-condition categories. A crop/view
interaction should visibly show the submitted pixels and actual returned answer.
Use an admitted saved response or the existing frozen-model runtime, with
truthful mode labelling. Never animate a model improvement that did not occur.

The original and changed input should remain easy to compare. If the top class
does not change, say so and show the real same-class score difference. Prefer a
case with a meaningful recorded outcome for the short route, but disclose the
selection and keep failures/the complete small screen accessible. The12-photo
background test had zero label flips; it is optional evidence, not a guaranteed
dramatic opening. Do not manufacture flips or present its exposed cases as new.

Purpose: demonstrate input sensitivity and the limits of a small recognizer,
not a clinical diagnosis, lesion detector or a proven cure for late-blight errors.

### 2. Flowers: one photograph, two actually trained students

Make the teaching research visible through a returned result, not duplicate
teacher/student photographs or switches that only redraw arrows. The current
code can run ordinary A17 and corresponding-view B17 on identical uploaded
bytes. Both predicted categories and complete score vectors are real outputs.
The teacher was used in earlier training; no teacher trains or runs live here.

Possible action: move one flower into a comparison slot, then reveal the two
answers together. Selecting a predicted category can change the class-reference
photographs without claiming similarity search or attention. A small linked
result card can connect the individual outcome to the **whole-study** result:
mean macro recall86.82%→91.21%, about+4.40 percentage points on the official test.

Show one regression as well as a correction. Photographs74/254 are known A17→B17
corrections;4 is a regression. They are explicitly selected, previously examined
examples—not an unseen or representative evaluation sample. Own-file input is
possible in the authenticated native runtime, but has no automatic ground truth.

Purpose: explain how training guidance can improve a compact model while its
deployment architecture stays the same, and why aggregate benefit is not a
promise that every photograph improves.

### 3. A visible connection to the research, not another tool menu

After the image result, reveal one well-labelled comparison or linked set of
gains and harms. The presenter can point to the exact case in the whole-study
records, then return to the same photograph. Keep the pairing control, adaptive
negative result and feature-transfer failure in an optional research layer.
They remain part of the project; they need not all become presentation screens.

Purpose: show controlled evaluation and intellectual honesty, not promote
unsupported adaptive machinery as the project's successful innovation.

## Effects worth considering

- A submitted crop/view moves or expands into the comparison pane while its
  exact identity remains visible. State updates immediately; effects follow it.
- Matching records/images/graph marks highlight together on hover or selection.
  Committed results and axes do not drift or count up.
- A returned result gets one short reveal tied to actual completion. Waiting
  follows the true request state. No endless theatrical inference animation.
- Image wipe, lens, anchored crop frame or side-by-side comparison makes the
  changed pixels obvious. Do not label a graphic as learned attention.
- Selection survives detours. Rapid input, reduced motion and failure retain
  the same information without ghost frames or fake replacement results.

Use these only where they explain cause/effect. The expert may propose more
creative interactions. Avoid decorative particle fields, arbitrary point scores,
confetti for a wrong prediction or a slow obligatory animation sequence.

## Suggested continuous five-minute demo

| Time | Presenter operation | What the audience should understand |
| --- | --- | --- |
|0:00–0:30|Open Tomato on an authentic leaf; perform one obvious action|What LeafLab is useful for, and that an image is the input|
|0:30–1:30|Change/compare one real input view and its recorded or native answer|The pixels changed; the model stayed fixed; the answer may or may not improve|
|1:30–3:15|Switch to Flowers; compare two actual student answers on the same photo|The controlled research changes earlier teaching, not the photograph or deployment architecture|
|3:15–4:15|Show one regression and the exact whole-study gain/harms|Better on average is not better on every case; raw scores are not certainty|
|4:15–5:00|Return to the main photo, connect to usefulness and give the scoped conclusion|A working image tool backed by research, with a clear remaining limitation|

This is a starting run sheet, not a requirement to use these exact five blocks.
Few meaningful moves are preferable to many small buttons. Provide a local
saved fallback for real execution failure, **labelled replay**, not silent success.

## Fit within the full talk

The existing separate slide commission proposes30 concepts:24 main plus6
question-only backups. Preserve the20–25-minute total rather than presenting
all backups or adding a second demo. Recommended arithmetic:

| Role | Slide narration | Spoken words at110/min | Other time | Total |
| --- | --- | ---: | --- | --- |
|Member1 — problem/application|7:00|770|0:20 handover|7:20|
|Member2 — controlled teaching/research|7:00|770|0:20 handover|7:20|
|Member3 — follow-up/use/demo/conclusion|3:00|330|5:00 demo+0:20 pause|8:20|
|Total|17:00|1,870|6:00|**23:00**|

Demo commentary should be roughly275 words or fewer **inside its five minutes**,
leaving time to move images, see outputs and wait for genuine requests. Do not
calculate2,145 spoken words/110 and then add another complete five-minute demo.

For a20-minute cut, use14 minutes/1,540 words of slide narration, the same5-minute
demo and1 minute of buffers. For25 minutes, cap slide narration at19 minutes/
2,090 words, plus5+1. Assume Q&A is separate until rehearsal confirms otherwise.

Suggested transitions: Tomato establishes the application and reliability
problem; Flowers isolates whether better teaching helps the small recognizer;
the demo operates that distinction; the conclusion states benefit and limits.
Speaker labels are planning roles, not invented names or historical contributions.

The new expert should improve the transitions and timing. No actual PPTX is
requested in this package; the prior image-concept storyboard is supporting input.

## docs/expert_final_demo/2026-10-28/02_CURRENT_BUILD_AND_REJECTIONS.md

# What exists, what failed, what must not be erased

## Status is not preference

| Material | Status | How to use it |
| --- | --- | --- |
|A-092 Seeing & Teaching Lab / Light Table|Preceding connected app, preserved; had confusing/slideshow-like interactions|Existing capability/style baseline, not proof of a perfect or accepted product|
|A-093 Field Guide|Latest code and isolated preview; **explicitly rejected by owner**|Inspect what was implemented and reusable native plumbing; not a replacement target|
|Corrected external Field Guide HTML|User-supplied idea with Tomato and Flowers|An idea/reference; not authority to replace everything|
|Older walkthrough MP4s|Owner said too many buttons, steps, inspections and reviews|Negative references, not a sequence to reproduce|
|Technical QA reports|Test/native/browser evidence for named builds|Engineering verification, not human design approval|

The owner said, in substance: “I gave you an idea, not permission to clear
everything and replace it.” This commission supersedes earlier suggestions that
A-093 was the final accepted direction. No restoration or further application
change was made while preparing this package. Previous code, saved studies and
builds remain present; A-093 mainly changed the fresh entry and added a surface.

## Existing capabilities to evaluate, not blindly preserve as primary UI

- Tomato saved original/crop experiments, exact crop bounds and comparisons.
- Actual frozen Tomato three-class CPU inference for chosen photographs.
- The complete10-photo public diagnostic screen, with source tiers and failures.
- Twelve exposed background examples, approximate preserved regions,36 saved
  inputs and raw class-score comparisons; zero recorded label flips.
- Historical138-photo Compact/Qwen comparison, paired outcomes and records.
- Flowers teaching explanation, actual10 student input captures and geometry.
- Actual frozen ordinary-A17/matching-view-B17 CPU pair execution on identical
  input bytes; full102-class scores and exact model/request/input identities.
- Flowers official-test recipe/seed/class comparisons, corrections/regressions
  and source-bound pairing-control inspection.
- Adaptive12 fixed endpoints, continuations and matched-cost results, all four
  benefit gates, supplementary Bridge comparisons, and the later negative
  feature-transfer experiment.
- Research catalogue, methods, class/source inspection, evidence receipts,
  export and held navigation/observations in the existing instruments.
- A-093 class-reference catalogue:3 Tomato categories and all102 Flowers classes,
  using training photographs. It is **not** learned similarity retrieval.

## What the owner repeatedly rejected

1. Another theme replacing useful work, or multiple disconnected mini-products.
2. A photo upload/classification screen being presented as the entire research.
3. Controls whose selections produce no meaningful visible difference.
4. Duplicate photographs pretending to explain changed teaching.
5. Abstract negative gates, near-zero counts or technical terminology as the
   opening without a clear research question, consequence and practical point.
6. Many inspect/review/guess/confirm steps before seeing a result.
7. A presentation-shaped app with effects added to otherwise inert pages.
8. Cherry-picked successes without harms or access to the whole population.
9. Test counts or internal AI reviews used as a substitute for human usability.

## Specific scientific/asset traps

- A/B training recipes are not live settings that alter a trained model's
  weights. Switching a diagram does not produce a newly trained answer.
- The ten student captures can be selected and their geometry shown. A selected
  tile is not necessarily an individually scored prediction or attention map.
- Some exact448×448 historical teacher captures were unavailable. Do not place
  the same224×224 student photo on both sides and label it an actual teacher input.
- The background test's high original scores and zero label flips cannot be
  repaired by animating numbers or fabricating a new outcome.
- Raw closed-set probabilities are uncalibrated. An unfamiliar/healthy/nonplant
  image may still receive a studied category; unknown rejection is not validated.
- A-093 native exports contain real102-class vectors but omit bulky view pixels;
  the separate retained captures and source geometry are supplied. Missing
  exact photographs must remain unavailable, not be filled with invented images.
- A-093's live Flowers example74 is corrected by B despite B's top-class score
  being lower than A's wrong-class score. Scores from different classes/models
  are not a universal correctness ranking.

## Preservation rule for the expert

Develop in an isolated branch/prototype. Inventory what the previous app can do
before deciding what to replace. Explicitly list retained capabilities and how
to reach them. Show the proposed primary flow to the owner before making it the
default or deleting/deprecating anything. Keep old routes/results usable while
integrating, or provide a specific, reversible migration accepted by the owner.

This does not force the final layout to resemble old screens. It prevents the
same mistake: treating an interesting attachment as approval to erase the app.

## docs/expert_final_demo/2026-10-28/03_EVIDENCE_AND_ENGINEERING_MAP.md

# Scientific truth, assets and implementation map

## Keep populations and meanings separate

| Evidence | Valid presentation | Do not claim |
| --- | --- | --- |
|Tomato historical comparison|Compact133/138 vs Qwen A43 121/138 on exposed development photographs, under different input pipelines|General field-diagnosis accuracy, identical-input causal superiority or Flowers transfer to Tomato|
|Tomato public-photo screen|5/10 source-label matches; Late blight4/7, Early blight1/1, Leaf mold0/2; mixed source-label strength|A representative clinical/field evaluation or a repaired recognizer|
|Tomato background screen|12 exposed photos,36 saved inputs, no top-label flips|Independent new validation or a guaranteed dramatic model change|
|Frozen DINOv2 recognizer|99.61% on1,020 exposed validation images in an earlier comparison|The compact student's official-test result|
|Flowers fixed teaching, official test|A86.8187%, B91.2143%, C91.6900%, D91.5136% mean **macro recall**;6,149 photos,102 classes,3 separately fitted seeds|Accuracy interchangeable with macro recall, a seed ensemble or a measured Tomato gain|
|B−A|+4.3956pp macro recall;98.75% conditional basic interval[3.6805,5.1030];1,182 corrections/417 regressions|1,182 unique independent photographs or a promise every upload improves|
|C−B|+0.4756pp;98.75% interval[0.1001,0.8439]|A large new mechanism demonstrated merely by that score|
|C−D pairing control|+0.1764pp; interval[-0.0692,0.4194], directional/all-seed rule failed|Pairing-specific mechanism proved; equivalence proved; all adaptation useless|
|Flowers adaptive study|12 fixed runs,3 original continuations,9 cost matches completed; overall four benefit criteria not met|Near-zero measurement-qualified feedback is near-zero classification accuracy|
|Bridge VM/REL|Separate supplementary validation comparisons, retaining R/A/N/C results without rerunning them|Repair of the original failed adaptive gates or an official-test confirmation|
|Feature transfer F−C|−0.457516pp mean;95% interval[-1.111111,0.196078];all3 seeds negative;no promotion|A successful new repair or a reason to hide the existing B−A finding|

Study1 A/B/C/D and Study2 Random/Additive/Nested/Cubic are different recipes and
populations. Reused letters are not a pooled leaderboard. All exact precision,
seeds, intervals, class metrics and source trails remain in `evidence/`.

## Where to look in the package

- `evidence/reports/`: authoritative findings/methods/classes, including full
  official-test and supplementary/negative reports.
- `evidence/frozen-source-data/`: exact compact inputs for Tomato, Flowers,
  adaptive measurement, Bridge and the38-stage research catalogue.
- `replay/teaching/`: full source-backed correction/regression exports for all
  four fixed-teaching contrasts; the portable server pages these without fitting.
- `evidence/feature-transfer/`: final analysis and negative report.
- `evidence/native-demo/`: actual A-093 compatibility checks and selected native
  results/exports. Their CPU outputs are not a new accuracy benchmark.
- `assets/catalogue.json` and `assets/photo-index.json`: all13 declared example
  photographs plus210 training class references, with exact bytes/SHA/source
  membership. Actual files may be deduplicated into their canonical packet path.
- `source/`: current complete frontend, local app/runtime/study/storage source,
  focused tests, dependency locks and native asset manifest. No installed
  dependency tree, virtual environment, model weights or full dataset.
- `presentation/`: existing30-concept storyboard and time/word allocation;
  source-backed slide projections. This is not a finished PPTX.
- `screenshots/` and `GALLERY.html`: actual earlier/current captures, labelled
  by build and rejection status. `reference-videos/` are negative references.

## Architecture and entry points

The current working tree includes uncommitted A-093 additions and earlier work;
its Git HEAD alone is not an exact snapshot of the preceding A-092 app.

Frontend: `source/apps/contact/src/`.

- `main.tsx` / `field-guide-entry.ts`: A-093 fresh entry; this is where the
  unapproved replacement of the main opening occurred.
- `light-table/`: preceding connected tools; old entry helper/routes remain.
- `App.tsx`, `navigation.ts`: same-app routing and held state.
- `field-guide/`: new task-separated input/native-result/reference UI; optional
  reusable implementation, not an accepted final design.
- `studies/`, `evidence/`, `walk/`, `demo-experience/`: full research depth.

Python: `source/src/leaflab/`.

- `app/demo.py`: bounded serial worker service and known-ID recovery.
- `demo/runtime.py`, `assets.py`, `flower_guide.py`: exact frozen recognition,
  A17 ordinary/B17 corresponding-view pair, class/source admission and validation.
- `app/field_guide_assets.py`: bounded pinned image catalogue, not similarity.
- `app/context_demo.py`, `saved_trials.py`, `tomato_review.py`: retained Tomato.
- `studies/`: completed-study/contrast/case/catalogue adapters.

Existing native endpoints: POST `/api/demo/jobs` for Tomato, POST
`/api/demo/flower-guides` for an exact A/B pair, with GET recovery of the same
known32-hex command ID. The same image bytes go to both Flowers students. No
teacher/controller/optimizer runs during this inference. Original architecture,
preprocessing, selected epochs, constructor flags and fusion must be preserved.

The native app requires separately admitted local trained weights and the
matching CPU environment. Their small manifest/source/hash map is included;
weight files are deliberately not copied. A full private native installation
is not implied by the portable preview. Ask for specific missing assets rather
than downloading a model zoo or refitting completed experiments.

## Portable review, without ML installation

Open `START_HERE.html` for the offline gallery. To operate the preceding app,
run `python3 RUN_REVIEW.py --version previous` and open its printed loopback URL.
`--version rejected` shows the latest rejected surface; native runs are disabled
and explicitly unavailable, not replaced with invented answers. Current actual
native outputs can be inspected in the screenshots/JSON exports.

The portable server uses standard Python only, exact captured responses and
declared assets. It blocks all POST/PUT/PATCH/DELETE. It does not access the
owner's workspace, download, load a model, train, or contact an external host.
This is a review aid, not the final product. Unknown/missing records remain
unavailable. `VERIFY_PACKAGE.py` checks hashes before use.

## Rights and missing capabilities

Private educational/expert review only. Preserve original dataset/publisher
attribution and per-photo rights. No public deployment/publication permission is
inferred. Catalogue references are training examples, not diagnostic standards,
nearest neighbours, learned attention or proof of why a model answered.
Live acquisition, calibration, segmentation, unknown rejection and improved
field robustness require explicit engineering/research proposals if desired.

## docs/expert_final_demo/2026-10-28/04_DELIVERABLES_AND_ACCEPTANCE.md

# Final deliverable and acceptance

## Deliver something the presenter can operate

Deliver one connected desktop prototype and, where possible, integration-ready
source/patch. Explain what is native, saved replay, illustration or proposed.
A gallery of beautiful generated screens alone is not a completed demo. A
working prototype with fabricated predictions is also not acceptable.

Keep the recommendation decisive. A short comparison of alternatives is useful;
another long selection/review process is not. Use the included suggestion as a
starting point, not an instruction to rebuild that exact layout.

## Required experience checks

1. In five seconds a new viewer can identify what LeafLab does, what the current
   photograph is and the next useful action.
2. Tomato opens first and Flowers remains directly reachable in the same app.
3. A primary action visibly changes the input/comparison/result in a meaningful
   way. Do not offer choices that only move decoration or repeat the same photo.
4. The model/recipe identity and what stays fixed are understandable without
   opening methods. Changing a recipe illustration is not presented as training.
5. An actual result is more prominent than procedural controls. No guessing or
   expectation quiz is needed to see it.
6. A five-minute continuous presenter route demonstrates the research, rather
   than a random image effect. Research/table/receipt detours are optional.
7. At least one honest failure/regression can be shown. Whole-population gains
   and harms are accessible; selected examples are labelled as selected.
8. Scores, percentages, percentage points, populations and class maps are exact
   and distinct. References/attention/retrieval are not interchangeable concepts.
9. Effects clarify the acted-on pixels, correspondence or comparison. Values
   never count up to pretend that a model is learning live.
10. Last completed output survives failure; stale results are not attached to
    newly selected images. Saved fallback is explicit, never automatic deception.
11. Basic keyboard, reduced motion, visible focus and fast repeated input work.
    Test actual desktop1280×800 and1440×1000, not only code/static renders.
12. Existing source/results/old tools are preserved until an explicit replacement
    decision. Document route migrations; no casual deletion of unique work.

## Presentation deliverables

-30-second opening: exact action, visible consequence and short sentence.
-Five-minute script with timestamps; do not force continuous narration while
  something visually important happens.
-Three-member20–25-minute overall run sheet at110 words/minute, counting the
  demo only once. Include slide↔app handover, question detour and a short version.
-A few likely judge questions and concise source-backed responses.
-A clear final claim, practical usefulness and remaining limitation. Avoid
  commercial/clinical claims for a school prototype.

No real PPTX is requested now. The previous slide commission's30 image concepts
and storyboard are included for alignment; improve them if needed without
claiming those slides are already approved or authored by the students.

## If a new model/tool is needed

Supply a compact decision sheet: missing capability, usefulness in the five-minute
demo, smallest build/fit, compatible retained assets, public-data/licence needs,
controls, independent evaluation plan, GPU/RAM/disk, approximate runtime/cost,
stop conditions and no-training fallback. Do not start a rental, run training,
silently change the scientific scope or rerun completed R/A/N/C/Bridge work.

## Final handoff contents

-Runnable prototype and integrated source/patch where feasible.
-One-page keep/change/remove map covering old capabilities.
-Exact asset/result bindings and real/missing/proposed capability list.
-Presenter script and presentation timing.
-Actual executed browser checks and remaining manual/human gates, not just
  test counts or a claim of perfection.
-A small sensible package: no model zoo, duplicate caches, full datasets or
  giant Git history. Preserve the canonical research assets.

Success means the owner understands and wants to demonstrate it. Internal AI
review, pixel polish and hundreds of passing tests do not substitute for that.

## docs/expert_additions/2026-10-29/00_EXPERT_PROMPT.md

# Add useful image tools to the accepted LeafLab demo

The owner likes this version. Preserve it. Your task is to propose additions
that make its research easier to demonstrate and more useful, without erasing
working tools, changing the Flowers identity or restarting the whole design.

## The experience we want

The presenter operates photographs while judges watch. A visible action should
lead to a visible, understandable result. Someone seeing the screen for five
seconds should know the photograph, what changed and why the result matters.
Judges may know little about the project. Explain the purpose through what the
tool does, without requiring them to learn an evidence-review workflow.

We want a technically interesting research demonstration with striking effects
where they help follow the input and its response. We do not want another
dashboard, a sequence of slides disguised as tools, many buttons, compulsory
guessing, review queues or repeated inspection steps. A meaningful demonstration
can finish early. Do not fill five minutes with fake computation or long pauses.

## What now works

Tomato opens first. We can run an original with an existing frozen three-class
Compact model, freely draw/move a crop and run that exact new input. The original
result stays pinned. Returned pixels, bounds and all three raw scores stay bound
to that run. Own photographs also work.

Flowers compares two trained compact students on identical photograph bytes.
A17 learned from ordinary teacher-output distillation. B17 additionally learned
from guidance matched to each student view. The app runs the completed students
locally on CPU. The teacher and optimizer do not run during this comparison.
The supplied examples include both a correction and a regression. The complete
official-test study is one action away, with an exact return to the photograph.

Current input captures, all102 class scores, native JSON export, explicit saved
replay, interrupted-request recovery and earlier research tools are available.
Actual screenshots and six real request receipts are included. The standalone
package has saved replay and source, not the private model weights/runtime.

## The research your additions should illuminate

Tomato supplies a practical recognition problem and clear limitations. Its
historical Compact/Qwen pipeline comparison used138 exposed development photos
and different input pipelines. A separate small public-photo screen matched5/10
source labels. Free cropping demonstrates input sensitivity, not validated
diagnosis or proof of a better answer. A source label for the whole image is not
ground truth for every crop. Scores are uncalibrated and closed-set.

Flowers supplies the main controlled teaching comparison. The same compact
architecture achieved mean macro recall86.82% versus91.21% for B versus A, a
4.40-percentage-point gain on6,149 official-test photos and three fitted seeds.
There are1,182 corrections and417 regressions counted as seed-photo records,
not distinct independent photographs. The relative term adds a smaller gain.
Its disrupted-pair control leaves the pairing explanation unresolved. Adaptive
and feature-transfer follow-ups include negative results and remain available.
Flowers gains must never become claims of measured Tomato improvement.

## Scope is open, the current build is the starting point

Current features and safety caps describe what exists, not the ceiling for
your proposal. New algorithms, models, tools, datasets or training are allowed
as proposals when they create a clearer useful demonstration. State the actual
data and labels needed, baseline/control, expected runtime, GPU/RAM/storage,
cost and stopping rule. Separate observed outcomes from hoped-for improvements.
Do not start training or rent compute on our behalf.

Possible starting points, not required answers:

- A region-response explorer that shows how measured class scores change when
  specific pixels are removed or retained. If using perturbations, label them
  as sensitivity measurements rather than attention, lesions or explanations
  of the model's internal reasoning. Let the presenter manipulate the image.
- A photograph-condition testbench for a useful concrete question such as
  framing or lighting. Run actual inputs, expose failures and give a practical
  next action. Do not promise robustness or an improvement without evaluation.
- A ten-view instrument that visibly shows the measured overview/detail/fused
  outputs or actual ablations. Explain how this relates to training guidance.
  Never change weights or scores by moving a decorative slider.

You may recommend something stronger. Prefer one memorable capability to five
small effects. The existing free-crop and paired-student tools must remain.

## Deliverables

1. Review the working flow. Identify one genuine missing capability and what
   a judge would understand after seeing it demonstrated.
2. Propose three distinct additions. For each, give the presenter's image
   action, visible result, research purpose, whether it uses existing models
   or new work, and the main risk. Rank them and recommend one.
3. Produce a small connected prototype or precise action/result storyboard of
   the recommended addition in the existing Flowers theme. Do not rebuild the
   application into a different product. Use actual included assets/results;
   label any unimplemented model response as a proposal, never a measurement.
4. Give a short engineering plan, scientific validity checks and a simple
   presenter script fitting the whole talk. Start with the existing tools,
   add the strongest new moment and retain a counterexample.
5. If new training is justified, give a bounded experiment and resource/cost
   estimate before any execution. If existing results suffice, say so.

## Presentation fit

The talk has three members at approximately110 words/minute. The current
structure has34 main pages and six backups, with a recommended23-minute route:
17 minutes of slide narration, five minutes of demonstration including its
commentary, and one minute of handovers/buffer. Tomato is the practical opening;
Flowers is the separate controlled teaching experiment. The slides explain the
method. The demo should let us operate it and reveal something useful, rather
than repeat the slides. Suggestions for a better demo/slide transition are welcome.

## Nonnegotiable boundaries

Keep the current app and results. No forced replacement or invented success.
Keep Tomato and Flowers identities, populations and class maps separate. Use
original photographs for evidence. No generated disease examples masquerading
as real observations, fabricated saliency, fake result animation or hidden
regressions. No public redistribution or clinical/treatment claims. Source
photograph rights remain those of the original publishers.

## docs/expert_additions/2026-10-29/01_BUILD_AND_EVIDENCE.md

# Current build and evidence guide

## Open the current design

After extracting this package, open a terminal in its folder and run:

```sh
python3 RUN_REVIEW.py
```

Open the printed address and choose **Saved replay** explicitly. The
portable package has no native model service, so native run controls are
unavailable here. This is truthful retained output, not a newly executed model.
Actual native capabilities and the current tested layout appear in the gallery
and receipts. The original owner can run them at their local `/presenter/` route.

## Files

- `demo/`: current exact UI text, styles, scripts, fonts, real photographs,
  input captures and retained response data. No new visual theme.
- `retained/`: the verified selected scientific source/report subset. Historical
  engineering reports here are context, not the current commissioning brief.
- `source/`: current presenter tests, backend mount/native services and staging
  code. Read current integration instructions before trying native inference.
- `actual-results/`: six completed CPU request receipts and the strict exported
  results. Raw scores and examples do not constitute new evaluation accuracy.
- `screenshots/`: actual browser captures. The1294px legacy-named crop captures
  have their actual dimensions recorded in the gallery. Generated concepts are
  not used as screenshots.
- `presentation/`: operated script, current slot and compact outline for the
  existing40-page presentation. Individual image concepts are external design
  references, not research photographs or editable production slides.

## Actual functionality and checks

The local implementation passed112 affected backend and33 presenter tests,
six actual CPU commands, exact input/capture bindings, known-ID GET recovery,
uploads/invalid-file preservation, JSON export and1280/1440 desktop checks.
These are engineering checks, not human approval, clinical validation or a new
benchmark. The current16-command session cap is an engineering safeguard.

No model weights, environment, full dataset, private workspace/database,
credentials or Git history are included. Original rights and membership records
remain in the asset/source bindings. This package is for private expert review.

## docs/expert_additions/2026-10-29/SHORT_PROMPT.md

We like the current LeafLab demo. Keep it and its Flowers theme. Suggest a few genuinely impressive additions that I can demonstrate by directly playing with photographs and immediately seeing understandable results. The demo already runs real free Tomato crops and two frozen Flowers students, supports own photographs, shows corrections/regressions, and connects to the complete research. Do not replace it with another dashboard, slide show or complicated inspect/review workflow. Every new tool should make our research and its practical use clearer, not be a random AI image effect. You may propose new tools, models or training if they add real value, with data, compute, cost and evaluation stated first. Give three strong options, recommend one, and build a small connected prototype or precise interaction storyboard. Keep honest results and visible failures. Read START_HERE.html and00_EXPERT_PROMPT.md. The presenter operates it for judges within a five-minute slot in a23-minute, three-member presentation.
