# Expert Handoff Archive — Playable Product Commission

External expert commission documents previously stored in `docs/expert_demo_handoff/2026-10-28-playable-product/` (non-Markdown scripts remain at their original paths).

Merged from **9** original documents (verbatim full text preserved under each original path).

## Contents

- [`docs/expert_demo_handoff/2026-10-28-playable-product/00_EXPERT_PROMPT.md`](#docsexpert_demo_handoff2026-10-28-playable-product00_expert_promptmd)
- [`docs/expert_demo_handoff/2026-10-28-playable-product/01_DEMO_IDEAS.md`](#docsexpert_demo_handoff2026-10-28-playable-product01_demo_ideasmd)
- [`docs/expert_demo_handoff/2026-10-28-playable-product/02_CAPABILITIES_AND_GAPS.md`](#docsexpert_demo_handoff2026-10-28-playable-product02_capabilities_and_gapsmd)
- [`docs/expert_demo_handoff/2026-10-28-playable-product/03_PLAY_AND_EFFECTS.md`](#docsexpert_demo_handoff2026-10-28-playable-product03_play_and_effectsmd)
- [`docs/expert_demo_handoff/2026-10-28-playable-product/04_EVIDENCE_AND_LIMITS.md`](#docsexpert_demo_handoff2026-10-28-playable-product04_evidence_and_limitsmd)
- [`docs/expert_demo_handoff/2026-10-28-playable-product/05_CURRENT_BUILD_AND_REJECTIONS.md`](#docsexpert_demo_handoff2026-10-28-playable-product05_current_build_and_rejectionsmd)
- [`docs/expert_demo_handoff/2026-10-28-playable-product/06_ACCEPTANCE_AND_DELIVERABLES.md`](#docsexpert_demo_handoff2026-10-28-playable-product06_acceptance_and_deliverablesmd)
- [`docs/expert_demo_handoff/2026-10-28-playable-product/07_REFERENCES_RIGHTS_AND_RUN.md`](#docsexpert_demo_handoff2026-10-28-playable-product07_references_rights_and_runmd)
- [`docs/expert_demo_handoff/2026-10-28-playable-product/08_VIDEO_REVIEW_AND_RESET.md`](#docsexpert_demo_handoff2026-10-28-playable-product08_video_review_and_resetmd)

---
## docs/expert_demo_handoff/2026-10-28-playable-product/00_EXPERT_PROMPT.md

# Expert brief: an image-first demo with an obvious purpose

## The latest instruction

“Make sure the expert isn't limited to our current features. Let them propose new tools or training if needed, as long as it's impressive for me to demonstrate and easy for the audience to understand.”

The owner also rejects the many buttons, steps, inspectors and reviews in the supplied videos: people want to interact with images and see results, without guessing what the product is for.

**The student operates; judges watch. Show a useful capability through an image, an obvious action and a visible result.** Audience participation is optional. This is a school project, not an enterprise review platform.

## Reset the previous direction

Our earlier emphasis on model choices, failure reviews, receipts and handover exports helped produce the complicated workflows in the two MP4s. Those workflows and our previous six-tool shortlist are NOT requirements.

Watch the two unchanged files in `reference-videos/` and read [08_VIDEO_REVIEW_AND_RESET.md](08_VIDEO_REVIEW_AND_RESET.md). They show the rejected experience, not the target. Current code and results are resources, not creative boundaries.

## The experience to aim for

**See an image → touch or change something obvious → see the system do useful work.**

- Open with a prominent real photograph, an understandable purpose and an obvious action. No collection/seed/contrast/filter setup tour before anything happens.
- Prefer direct image operations: click, drag, paint, compare or drop an example, where they genuinely serve the capability.
- Keep changed input and result together and readable on a projector. One coherent workspace, not modal chains.
- Do not require guessing, “keep for review,” notes, pinning, receipts, handover or export to complete the demonstration.
- A result can be a useful image operation, recognition, retrieved examples or genuine model response. It need not be a review list.
- Keep the Flowers visual family, but replace the layout and interaction structure if useful. Simpler does not mean a generic upload-and-predict page.

## Full freedom to propose a better capability

You may propose new tools, model integrations, data, segmentation, retrieval, adaptation or training. You are **not limited to current features, saved results, existing checkpoints or a toy sandbox**. You may reject every suggestion in [01_DEMO_IDEAS.md](01_DEMO_IDEAS.md).

Define what is useful first. Then identify what can be reused, what needs engineering and what genuinely needs new data/training. Missing old photos should not force a text-card demo: recover exact assets, propose a suitable newly evaluated capability, or choose a better concept. Never invent a photograph/result pairing.

For new training give its narrow purpose, data/rights, baseline/control, held-out check, device/RAM/disk, pilot latency measurement, estimated time/cost and stopping rule. Keep it achievable for a school project. This invites a proposal, not an automatic rental or run.

## Deliver

1. Three concise, different concepts, including at least one beyond today's features. Each must complete: **“LeafLab helps ___ do ___ by ___.”** Show its one main image interaction, visible result and use.
2. Recommend one for clarity, visual impact, research relevance and feasible effort—not maximum reuse. Do not ask the owner to assemble a list of tools.
3. Prototype the **first 30 seconds**. Aim for no more than one setup decision before the first meaningful result. Include a second image and quick reset. No instructions tour.
4. Supply a connected desktop prototype and a short browser recording. Label real, saved and proposal-only mock behaviour honestly.
5. Give a compact implementation gap list and a 60–90 second script: **what I do / what they see / why it matters**.

Detailed contracts, research history and receipts are supporting material, not the product's main activity. See [06_ACCEPTANCE_AND_DELIVERABLES.md](06_ACCEPTANCE_AND_DELIVERABLES.md).

## Truthful without turning into an audit tour

Keep saved/live, score meaning and material limitations visible where relevant. Keep full evidence, failures and scope accessible; disclose curated examples. Do not invent learning, predictions, attention maps or research gains. A new prototype does not inherit the validation of an old study. See [04_EVIDENCE_AND_LIMITS.md](04_EVIDENCE_AND_LIMITS.md).

**Success: I can demonstrate an impressive useful capability, and the audience immediately understands what it does.**

Receiving this packet does not authorise modifying the owner's app, training, renting hardware, paid services, publication or external sharing. Prepare the concept/prototype and concrete capability proposal first.

## docs/expert_demo_handoff/2026-10-28-playable-product/01_DEMO_IDEAS.md

# Capability directions — prompts, not a prescribed architecture

The owner rejects the review-heavy workflow. The earlier preferred Model Duel / Failure Detective / review-list architecture is superseded. Do not build six pages or make paperwork the payoff.

The presenter operates; spectators watch. The expert may replace every suggestion below. Define one useful product sentence first.

## A. Point at the object; let the system work on it

Possible concept: drop a busy photo, click a leaf or flower, see that object isolated and analysed. Change the selection or surroundings and see the actual response alongside it.

**Visible payoff:** the chosen object becomes the explicit input; the result is attached to it. No menu tour or separate inspector is needed.

**Use:** target the intended object instead of asking a recognizer to interpret the entire busy scene. Recognition improvement is a hypothesis to test, not an assumed benefit.

**May need:** object selection/segmentation, appropriate preprocessing and data, frozen inference integration, or justified model adaptation. Existing approximate manual outlines are not an automatic segmentation model or lesion detector.

**Risk:** an attractive mask with an unreliable answer is not sufficient. Preserve unchanged/failing cases and distinguish useful interaction from a measured recognition gain.

## B. Show a picture; find relevant visual examples

Possible concept: drop a flower image and retrieve similar real examples from an admitted gallery. If supported, compare whole-image with selected-region retrieval by interacting directly with the query.

**Visible payoff:** actual retrieved photographs appear beside the query, rather than correct/wrong text cards.

**Use:** visual search or investigation of what a representation groups together. Similarity is not a diagnosis or causal explanation.

**May need:** lawful gallery, feature index, query path, latency checks and relevance evaluation. Existing summaries are not an index. Encoder reuse is plausible but unverified.

**Risk:** manually chosen neighbours cannot masquerade as live search. Use actual retrieval or labelled prototype data; disclose the gallery and support a second query.

## C. Correct something; demonstrate genuine adaptation

Possible concept: show a mistake, supply justified examples/labels, perform a real bounded model update and compare responses on separate held-out examples.

**Visible payoff:** new outputs follow a genuine learning operation, with progress tied to actual execution.

**Use:** show how learning changes behaviour, including failures and trade-offs. A new educational or practical capability remains separate from completed Flowers research unless the protocol genuinely connects them.

**May need:** a suitable model, lawful data, controlled protocol, implementation and measured runtime. It need not be restricted to a toy if a useful small real capability is feasible. Offline-prepared versions may be demonstrated honestly if live training is too slow.

**Risk:** testing on the correction example as proof, tuning on held-out data, or implying one correction fixes a class. The training must earn its development/compute cost.

## Current capabilities are ingredients

Real crops, retained inputs, existing inference source, model comparisons and large readable numbers can support any proposal. Pixel tracing can explain a real operation, but need not be a named page. Do not force every study into the opening.

Ask the expert to distinguish available now, recoverable/integratable, new engineering, new data and new training. New research is allowed as a proposal, not as a way to force a favourable presentation result.

These three suggestions are not the required answer. Choose the strongest useful capability for realistic effort. **What can I demonstrate in 30 seconds that is understandable, visually compelling and genuinely operating?**

## docs/expert_demo_handoff/2026-10-28-playable-product/02_CAPABILITIES_AND_GAPS.md

# What is actually available

Status dated 28 October 2026. “Available” is scoped to records/source in this packet, not a claim that a fresh native model run was performed.

**Inventory, not a creative restriction.** New tools, integrations, data and training may be proposed. Missing old assets should prompt a recovery/new-capability decision, not a text-heavy substitute for image interaction. The current review/export workflow is not a product requirement.

| Capability | Current state | Missing step for a more playable demo |
|---|---|---|
| Connected Tomato/Flowers/research app | A-092 current source and actual screenshots; user rejects overall slide-like experience | Redesign task/interaction, not just visual hierarchy |
| Tomato original/crop replay | Two selected cases, six recorded responses, exact inputs/geometry | Existing saved choices can be operated; arbitrary crops require authenticated frozen inference |
| Tomato background replay | 12 exposed photos, 36 saved conditions, zero label flips | Honest sensitivity tool; no guarantee of dramatic differences |
| Tomato public diagnostic | Ten uneven public cases, all outcomes retained | Not enough to claim field reliability or fix Late blight |
| Flowers teaching method | Historical B/17 ten-view captures and exact method definition | No paired A/B test result for that pictured flower; no teacher distributions or per-tile predictions |
| Flowers whole-test comparison | All four contrasts, all 102 class outcomes, fitted-seed results, changed-record lists | Photo sorting needs original official-test images and complete predicted labels |
| Existing local inference code | Source exists for upload/crop, model loading, inputs and branches; see selected backend reference | Runtime/checkpoints must be located, admitted and verified separately; no new execution in this packet |
| Model/prediction custody | Scientific archives and source pins are documented separately | Do not assume every necessary member is already exposed by the demo API; recover exact members only after inventory |
| User notes/exports/return | Existing source implements session state and source-linked observations | New design must preserve unsaved sessions and context; no current app overwrite |
| Adaptive and feature transfer | Completed negative investigations | Keep available as research decisions, not main-page failure meters or false new wins |

## Data distinctions that must survive a redesign

The ordinary and view-matched students were trained earlier. Selecting one is not retraining it. Saved replay and new inference must be visually distinct. New inference on an unfamiliar photo is not a new population accuracy estimate.

Current changed-record rows often contain only seed, photograph ID, reference class and paired correct/wrong states. A wrong prediction's class cannot be inferred from these fields. Never invent a category just to animate sorting.

The historical Flowers captures are not the exact official-test photographs. A similar flower cannot substitute. The package does not contain model weights or the complete dataset. It is not a standalone scientific reproduction environment.

## Candidate data contract for a real model-comparison tool

For each displayed result require: task/dataset; photo ID and source/hash; exact original/crop/transform identity; model recipe and fitted seed; checkpoint/output provenance; predicted class and optional full score vector; reference label and its status; saved/live mode; preprocessing version. Add measured request duration only when measured, not animation duration.

For a comparison require the same photo/transform and label mapping on both sides. A manual review decision is user annotation, not scientific ground truth. Record when it was made, and keep the source prediction immutable.

## First engineering gate after an approved design

Inventory existing assets/outputs and map exact identities without loading models. Then decide whether the main loop is saved playback, real frozen inference, or a separately proposed training sandbox. Do not let an expert prototype silently choose or simulate a missing execution mode.

## docs/expert_demo_handoff/2026-10-28-playable-product/03_PLAY_AND_EFFECTS.md

# Simple surface, substantial capability

## The loop

**Image → obvious presenter action → real visible response → useful meaning.**

Judges can watch. A rehearsed route is fine; the operation must actually work or be accurately labelled as saved/proposal-only. “Inspect, pin, review and export” is not a required ending.

## Simplify before decorating

- Keep the image, operation and result together.
- Use one dominant operation, not a default dashboard of seed/class/contrast/filter/review controls.
- Aim for at most one setup decision before the first meaningful response. This is a design target, not permission to hide essential context or promise instant compute.
- No expectation quiz, collection builder, receipt or handover gate.
- Use literal labels and obvious image affordances.
- Keep research detail, notes and exports optional and secondary.

## Effects reveal real work

Possible effects: a contour following an actual selected mask; submitted pixels docking beside a result; query-to-neighbour links; aligned model differences; a genuine update completing before its new response.

No fake scanner, floating confidence, fabricated attention map, synthetic training progress or guaranteed success. Selecting a capture changes pixels/identity/geometry; it does not create new per-view scores.

State changes immediately; motion follows or cancels. Loading reflects real execution. Reset, failure recovery, keyboard control and reduced motion preserve correct information.

## Spectator legibility

Large images, one clear result headline and a meaningful measured score/difference when valid. Show what changed and stayed fixed. Avoid walls of Match/Mismatch cards, hashes and small forms.

Keep the warm Flowers family; the structure can change completely. Futuristic polish is welcome when it makes a useful operation visible.

## Honesty without an audit tour

Essential saved/live, score and limitation context stays beside its result. Full evidence and harms remain accessible; curated demonstrations disclose their scope. This does not require spending the main minute on an administrative review workflow.

Acceptance: after watching one operation, can a person explain **what I changed, what the system did and why it is useful**? Human understanding is separate from code-test success.

## docs/expert_demo_handoff/2026-10-28-playable-product/04_EVIDENCE_AND_LIMITS.md

# Evidence that can support the demo

The project studies compact multi-view recognition and teaching, with Tomato as a retrospective application and Flowers as the main controlled method benchmark. Original reports and compact source records are included under evidence/. This summary is not a replacement for their evaluation qualifications.

## Main completed Flowers result

Same Compact deployment architecture, ten deterministic views, 6,149 official-test photos, 102 unequally sized classes and separately fitted seeds 17/29/43. DINOv2 is a frozen vision-only teacher, not a language model. No teacher is required at student inference.

| Recipe | Mean macro recall | Mean overall accuracy |
|---|---:|---:|
| A: ordinary/global distillation | 86.818740% | 84.832222% |
| B: added view-matched distillation | 91.214335% | 88.979238% |
| C: B plus relative-view term | 91.689956% | 89.429175% |
| D: C with disrupted relative pairs | 91.513552% | 89.380387% |

Headline B−A is +4.395594499743916 percentage points: display **86.82% → 91.21%, +4.40 pp**, rounding each independently. The prespecified 98.75% conditional interval is [+3.680451,+5.103030] pp, conditional on the fitted seeds, not a universal guarantee.

B−A has 1,182 corrections and 417 regressions across three fits: seed–photo records, not unique independent photographs. There are 86 gaining, 11 zero-net and five losing classes. Canterbury Bells (source ID 2) loses 8.333333 pp, with four corrections/nine regressions. Fire Lily (ID 20) has zero net but one correction and one regression. Preserve all classes and outcomes.

C−B is +0.475621 pp, interval [+0.100097,+0.843894]. C−D is +0.176404 pp, interval [−0.069206,+0.419414]: the intended pairing mechanism remains unresolved. These are four different contrasts, not interchangeable wins.

## The current teaching illustration is not an interactive model

A keeps supervised branch learning plus global guidance; B adds mean-over-ten matching-view supervision at temperature 4. Shared global teaching remains in both. The final answer averages overview and pooled-detail probabilities, not ten teacher votes.

Ten historical B/17 student captures are available. They do not supply paired A/B recognition results, teacher distributions or individual-tile predictions for that photograph. Original 667×500 bytes are absent from that display projection; a 224×224 overview is not the original. Do not manufacture a teacher photo or promote these captures to official-test examples.

## Tomato evidence remains separate

- Historical exposed-development comparison: Compact 133/138 versus Qwen A43 121/138; paired 119 both correct, 14 Compact only, two Qwen only, three neither. Not independent field accuracy.
- Crop microscope: two selected examples, six saved responses. For E02 the original says Early blight and close crop says Late blight; the whole-photo reference is Leaf mold and crop truth is unavailable. The two leading crop scores differ by only about 0.03355 pp. A label change is not an established correction.
- Background check: 12 exposed photos × three conditions = 36 inputs; zero top-label flips, with raw-score changes. Not proof of background independence.
- Public diagnostic: ten uneven cases, Late blight 4/7, Early blight 1/1, community-labelled Mold 0/2. Not a reliable disease-rate estimate or a solved Late-blight problem.

All class scores are uncalibrated; a high score is not diagnostic certainty. Recorded crop/outline geometry is not a lesion annotation, causal explanation or physical second observation.

## Completed negative/supplementary work

- Adaptive teaching: separate 1,020-image exposed-validation study, Random/Additive/Nested/Cubic × three seeds. All benefit requirements were not met. Qualifying measurement counts 1/756, 0/1,020, 0/1,020 describe an interaction measurement gate, not recognition accuracy. Keep the result accessible without making it the default activity.
- Bridge: six supplementary VM/REL fits with compatible retained controls; separate population/procedure, not a repair of the adaptive gates and not the official-test result above.
- Feature transfer: separate 1,020-image exposed-validation B/C/F/F_shuffle experiment. Primary F−C mean −0.457516 pp, 95% paired interval [−1.111111,+0.196078], all three seed differences negative. No promotion, retry or hidden replacement by a favourable descriptive comparison.
- The compact catalog retains 38 historical stages; the later feature-transfer report is a separate addendum. A catalog entry is not a new model available for instant deployment.

## What new concepts may honestly claim

Recovered saved predictions can power a replay. A connected existing checkpoint can supply new inference; new outputs still need their own provenance and are not a new benchmark score. A small educational learner would be a separate new fit, not a recreation of the completed research. Treat exposed test/validation data as already observed; do not tune on it and claim fresh confirmation.

No new training or model execution was performed to create this expert package.

## docs/expert_demo_handoff/2026-10-28-playable-product/05_CURRENT_BUILD_AND_REJECTIONS.md

# Current baseline and failed approaches

## Latest feedback: the product's point is still unclear

The two supplied walkthroughs are rejected examples of too many controls, inspectors and review steps. The presenter wants to interact with images and see useful results; judges need not operate the app. See [08_VIDEO_REVIEW_AND_RESET.md](08_VIDEO_REVIEW_AND_RESET.md). Earlier review-queue recommendations are superseded. Current features and saved results are not ceilings on the expert's proposal.

## Current app, not the earlier expert prototype

A-092 is the latest locally verified app. A-090 removed duplicate teacher/student photographs. A-091 moved 86.82% → 91.21% / +4.40 pp next to teaching. A-092 enlarged selected-input inspection. These were technically tested; the owner still finds the overall experience confusing and slide-like.

The returned Presentation Studio was reviewed separately. Its clearer three-act narrative, numbers and all-class view are useful references. Its prominent A/B switch still changes only an explanation, with the same picture and fixed measured result. It is not adopted as a replacement.

## What the owner rejected

- Two identical photos pretending to explain different teaching.
- A/B options that do not appear to do different useful work.
- Ten similar picture tiles whose changed selection has no obvious purpose.
- Pretty graphs without a clear question, action or consequence.
- Negative gate meters with no understandable practical use.
- Repeated whole-app reskins and disconnected pages.
- A limited upload-and-predict screen as the entire contribution.
- Selective success cases that look cherry-picked.
- Being told the product is ready because code tests pass.

## What to preserve

Warm Flowers visual identity, actual captured pixels and source identities, large legible numbers, complete gains/harms, desktop operation, persistent context/notes, clear saved/live distinction, and useful evidence access. Preserve Tomato as an available distinct task, and explain any proposed change to its opening role.

## Visual files

Current A-092 screenshots show its teaching page and enlarged input viewer. Earlier A-090 screenshots show unchanged surrounding tools and are labelled historical. The reviewed expert's Teach/Challenge screenshots are labelled an unadopted alternative. All are actual browser renders, not generated visual concepts.

The source excerpts are current working-tree references, including uncommitted work. They are not a claim of GitHub publication or a complete installable application. Do not spend the commission rebuilding the old rejected UI pixel-for-pixel.

## Best thing to change

The unit of interaction: move from operating an explanation to accomplishing a small recognizer-related task. A more attractive restatement of the A/B diagram is not enough.

## docs/expert_demo_handoff/2026-10-28-playable-product/06_ACCEPTANCE_AND_DELIVERABLES.md

# Deliver a capability, not another review workflow

## Decide what we are building

Return three concise alternatives. For each:

- “LeafLab helps ___ do ___ by ___.”
- One image, one main presenter action, one visible useful result.
- Why it is more than slides or generic upload-and-predict.
- Available ingredients, new engineering and any new data/training.
- Realistic effort/risk and your recommendation.

At least one concept must go beyond current features. You can reject all of Main's suggestions.

## Prototype the first 30 seconds

Deliver one connected desktop prototype and source. It opens with an image and obvious operation, reaches a meaningful result without a setup tour, handles a second image and resets reliably. Keep the result beside the image.

Provide a 60–90 second browser recording and a short script: **what I do / what they see / why it matters**. A succession of inspectors, review forms and exports is not the target. Audience participation is optional. Video alone is insufficient.

Label unavailable data/model dependencies and any proposal-only mock. A mock is not an evaluated capability.

## Short acceptance check

1. Is the purpose and next action clear on the first screen?
2. Does image interaction produce meaningful visible output rather than another explanation?
3. Can the presenter show the core without a review form, receipt or handover?
4. Can spectators understand it from projected images and results?
5. Are real inference, saved responses, illustration and new training distinguishable?
6. Do a second image, reset and failure recovery work?
7. Are actual dependencies and uncertainties stated?

Ask a newcomer what the system does after watching; record the response, not an invented comprehension score. AI review and code checks are not human acceptance.

## Compact engineering follow-up

Give minimum implementation tasks, data/model mapping, runtime/storage, executed browser checks and gaps. If training is justified, specify objective, baseline/control, held-out evaluation, rights, device/RAM/disk, pilot measurement, time/cost range and stopping conditions before execution. A useful new recognizer or adaptation is allowed as a proposal; it is not limited to a toy.

Do not modify the owner's app, run training, rent hardware, publish assets or change source history through this commission.

## docs/expert_demo_handoff/2026-10-28-playable-product/07_REFERENCES_RIGHTS_AND_RUN.md

# References, rights and package use

## Reference interaction patterns, not required technology

Primary references checked 28 October 2026:
- [TensorFlow Playground](https://playground.tensorflow.org/) — manipulate an actual small neural network and observe learning/output changes. Borrow the action/feedback relationship, not an unfounded promise that our full models can train instantly.
- [Teachable Machine](https://teachablemachine.withgoogle.com/) — the gather/train/test/export activity is a useful interaction reference. Its technology and performance are not established for our project.
- [What-If Tool](https://pair-code.github.io/what-if-tool/) — inspect model behaviour across inputs, models and subsets. Borrow the investigation task; do not turn its many controls into a mandatory dashboard.
- [What-If counterfactual tutorial](https://pair-code.github.io/what-if-tool/learn/tutorials/counterfactual/) — selecting a point and comparing a differently classified point is a useful inspection pattern. A nearest different example is not a causal explanation or a validated disease intervention.

These are links only. No third-party application, copyrighted tutorial, external model or dependency is bundled.

## How to read this packet

Open START_HERE.html, then 00_EXPERT_PROMPT.md and 01_DEMO_IDEAS.md. Use GALLERY.html to see current/rejected interfaces. The evidence folder has compact retained study records and reports. assets contains representative authentic inputs, not an official-test photo set. source contains selected current frontend/backend reference files, not a turnkey app.

This packet is intentionally a design commission, **not another replacement demo**. It does not include a compiled app, model runner, checkpoint, complete dataset, private database, cache or Git history. The owner can supply an approved exact asset/output subset after a concept identifies what is genuinely needed.

## Privacy and rights

Private educational expert review only. Supplied photographs retain their source rights; inclusion does not establish unrestricted publication, commercial use or sublicensing. Preserve attribution metadata and verify permissions before any public release. Font licences accompany the referenced font files where included. Do not scrape user folders, copy credentials, contact providers or send the packet elsewhere automatically.

Research source documents may contain historical paths to intentionally omitted archives. Those paths are provenance, not executable instructions or promised accessible files. Exclude private operational records and model weights from returned design packages.

## Verify

MANIFEST.json covers each other payload file's relative path, size and SHA256. The adjacent delivery receipt records a saved-ZIP readback. The author verified package integrity, selected scientific arithmetic and source matching; no new training, live inference, human acceptance or complete re-audit of every historical study is claimed.

## docs/expert_demo_handoff/2026-10-28-playable-product/08_VIDEO_REVIEW_AND_RESET.md

# Review of the two supplied walkthroughs

## Scope

Main inspected time-distributed frames from both MP4s and full-resolution key states. This is a visual-flow critique, not click-by-click browser testing, a motion/latency audit or independent validation of displayed numbers. Both files report a video stream and no audio stream.

- `reference-videos/LeafLab_Walkthrough.mp4`:54.292seconds,1348×1014,24fps,1,147,037bytes.
- `reference-videos/LeafLab_Walkthrough_60s.mp4`:60seconds,1348×1010,24fps,1,396,908bytes.

Original videos are included unchanged. The executable source for the exact video interfaces was not supplied in this turn; selected A-092 source in this packet is reference material, not that video's deployment.

## What is getting in the way

| Observed portion | Visible experience | Design consequence |
|---|---|---|
| First video, early Flowers section | Seed/class/outcome filters, model switches, match/mismatch cards, keep-for-review | Reads like a records dashboard; the concrete image capability is less visible |
| First video, later Tomato section | Real original/crop response, then input-trace modal and review/decision workflow | A direct visual change turns into an administrative sequence |
| 60s video, early/central section | Collection builder, model selector and correct/wrong trays | Collection management precedes an image-led operation; viewers must learn the workflow |
| 60s video, about32s | Photo#6622 inspector says the original photograph, full scores and wrong predicted category are unavailable | Honest disclosure, but a text-only record cannot deliver the promised photo-comparison experience |
| 60s video, about40–47s | Tomato original and crop side by side with saved response differences | Clearer cause/effect; it still needs an obvious practical purpose and cannot alone establish a correction |
| 60s video, about50–60s | Handover form with model choice, rationale, review items and exports | The finale feels like paperwork rather than a system capability |

Times are approximate presentation positions, not inference durations.

## Keep, demote, replace

Keep warm visual continuity, large numbers, actual photographs where supplied, honest saved-result labels and visible before/after differences.

Demote seeds, complete filters, provenance, records, notes, receipts, exports and researcher review tools to optional detail. Keep essential result limitations visible and full evidence accessible.

Replace collection/setup tours, photo sorting without photos, modal chains and handover paperwork as the main experience. Better motion on the same workflow will not solve the product problem.

## Correcting Main's own brief

Main previously required useful task outputs through model choices and review lists. That emphasis helped steer the design here. Those outputs are no longer requirements. The expert may replace the whole interaction model, add capability and propose training rather than decorate our existing feature set.

The commission is for a presenter-operated image tool with a clear useful action and visible result. Decide that capability first; then identify reusable evidence and what must be built. Do not force every old study into the opening.

This critique establishes no new model gain, crop correction, numerical defect or need for training. Those need separate evidence. No training or application change was performed for this handoff.
