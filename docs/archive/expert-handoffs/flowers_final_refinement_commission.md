# Expert Handoff Archive — Flowers Final Refinement Commission

External expert commission documents previously stored in `docs/expert_demo_handoff/2026-11-03-flowers-final-refinement/`.

Merged from **11** original documents (verbatim full text preserved under each original path).

## Contents

- [`docs/expert_demo_handoff/2026-11-03-flowers-final-refinement/START_HERE.md`](#docsexpert_demo_handoff2026-11-03-flowers-final-refinementstart_heremd)
- [`docs/expert_demo_handoff/2026-11-03-flowers-final-refinement/00_EXPERT_PROMPT.md`](#docsexpert_demo_handoff2026-11-03-flowers-final-refinement00_expert_promptmd)
- [`docs/expert_demo_handoff/2026-11-03-flowers-final-refinement/01_READ_ME_FIRST.md`](#docsexpert_demo_handoff2026-11-03-flowers-final-refinement01_read_me_firstmd)
- [`docs/expert_demo_handoff/2026-11-03-flowers-final-refinement/03_CAPABILITIES_AND_CODE_MAP.md`](#docsexpert_demo_handoff2026-11-03-flowers-final-refinement03_capabilities_and_code_mapmd)
- [`docs/expert_demo_handoff/2026-11-03-flowers-final-refinement/04_INTERACTIONS_AND_STATES.md`](#docsexpert_demo_handoff2026-11-03-flowers-final-refinement04_interactions_and_statesmd)
- [`docs/expert_demo_handoff/2026-11-03-flowers-final-refinement/05_PRESENTER_ROUTES.md`](#docsexpert_demo_handoff2026-11-03-flowers-final-refinement05_presenter_routesmd)
- [`docs/expert_demo_handoff/2026-11-03-flowers-final-refinement/06_SCIENCE_AND_DATA_CONTRACT.md`](#docsexpert_demo_handoff2026-11-03-flowers-final-refinement06_science_and_data_contractmd)
- [`docs/expert_demo_handoff/2026-11-03-flowers-final-refinement/07_ACCEPTANCE_AND_BUILD_ORDER.md`](#docsexpert_demo_handoff2026-11-03-flowers-final-refinement07_acceptance_and_build_ordermd)
- [`docs/expert_demo_handoff/2026-11-03-flowers-final-refinement/08_VISUAL_DIRECTION.md`](#docsexpert_demo_handoff2026-11-03-flowers-final-refinement08_visual_directionmd)
- [`docs/expert_demo_handoff/2026-11-03-flowers-final-refinement/09_CURRENT_REVIEW.md`](#docsexpert_demo_handoff2026-11-03-flowers-final-refinement09_current_reviewmd)
- [`docs/expert_demo_handoff/2026-11-03-flowers-final-refinement/ASSETS_AND_FIXTURE_README.md`](#docsexpert_demo_handoff2026-11-03-flowers-final-refinementassets_and_fixture_readmemd)

---
## docs/expert_demo_handoff/2026-11-03-flowers-final-refinement/START_HERE.md

# LeafLab — final Flowers demo refinement

**Prepared 3 November 2026. Design proposal and expert-ready context, not an implemented replacement.**

## The recommended change

One flower photograph becomes a workspace. Change its pixels, run the same two trained students, compare their answers, unfold the actual inputs, and move through the Response Reel without losing context.

**Keep:** real models, image tools, exact saved results, the Reel and the research.

**Replace:** stacked navigation, mixed Tomato/Flowers presentation, competing Run/Load buttons, tiny images and repeated result panels.

**Add:** one clear execution action, linked before/after scores, in-place input inspection and a measured response map built from actual crop/occlusion trials.

The visual recommendation is a clean photographic instrument: porcelain surfaces, deep ink, blue/plum model identities and large readable answers. The expert may propose a stronger direction; the old theme is not a constraint.

## Open these first

1. [Expert commission](00_EXPERT_PROMPT.md)
2. [Proposed structure](02_PROPOSED_DESIGN.md)
3. [Full reading guide](01_READ_ME_FIRST.md)
4. [Current screenshots and observed issues](09_CURRENT_REVIEW.md)

The current editable 32-slide deck is in `Presentation/`. Exact reports and a compact completed-result fixture are in `Evidence/`. Selected current interface code is in `Current source/`. Original/captured image assets are in `Assets/`. These are design references, not a standalone model deployment.

The current app, PPT, models and saved attempts have not been replaced. No new inference or training was needed to prepare this pack.

## docs/expert_demo_handoff/2026-11-03-flowers-final-refinement/00_EXPERT_PROMPT.md

# Commission: make LeafLab a coherent Flowers research demonstration

We need your best final-demo proposal, not another dashboard or a slideshow with buttons.

Our teacher has approved a **Flowers-only presentation**. A presenter operates the demo while the audience watches. They should quickly understand what image changed, which real models ran, how their answers changed, and why this relates to our research. No audience typing, mandatory guessing or long inspection/review chains.

You may completely rethink the visual identity and information architecture. You are **not** required to keep the old Tomato/Flowers theme or existing page layout. Keep the strong image interactions, actual models/results and Response Reel; do not throw away working capabilities without explaining how they are replaced or remain accessible.

Our recommendation is a single **Flower Lab** workspace: a large directly editable photograph, persistent Ordinary versus View-matched student answers, one clear execution control, a linked result history, and an in-place unfolding of actual model inputs. A measured crop/occlusion response map could provide a more ambitious extension. These are suggestions, not a creative ceiling.

The core research is improving the same compact flower recognizer through better teacher guidance. A17 and B17 are real trained student models on the local CPU. The DINOv2 teacher is training-only. The full Flowers test measured 86.82% versus 91.21% mean macro recall, independently rounded +4.40 percentage points. A demo example is not the test result; failures and unchanged responses must remain visible.

Please propose **three genuinely different interaction directions**, recommend one, and then deliver a connected desktop prototype plus a precise build specification. Use authentic supplied photographs and exact supplied results. Prototype state transitions may use clearly labelled saved responses; do not pretend a new drawing produced a measured model output unless it actually did.

Prioritize visible cause and effect: change pixels → submit explicitly → receive two real answers → compare → investigate further. Make it impressive through useful linked motion, response maps, spatial input tracing and direct manipulation, not decorative effects.

Design enough depth for **8–12 minutes of meaningful investigation**, with a clear five-minute core route for our existing presentation. Every extra minute should add a new question or experiment, not more instructions or clicks. Keep the 32-slide research story aligned; propose only necessary slide/script adjustments, not an unsolicited deck redesign.

You may propose new tools, runtime capabilities or training if they materially improve the research demonstration. Separate **buildable now using fixed models**, **engineering requiring new measurements**, and **research requiring new data/training**. For training, supply a bounded protocol, controls, compute/cost estimate and stopping criteria. Do not launch or assume approval for training, rentals or paid services.

Read `01_READ_ME_FIRST.md`, the design proposal, capability map and scientific contract. Inspect the real current screenshots and selected source modules. This package contains no weights or private model runtime: it is design context, not a standalone deployment.

## Your first delivery

1. Three direction summaries and a strong recommendation.
2. One convincing desktop opening plus completed, editing, running and failure states.
3. A connected playable vertical slice using real saved evidence.
4. Five-minute and 8–12-minute presenter routes with simple spoken explanations.
5. What stays, moves, merges, gets rebuilt, or is proposed as new work.
6. Clear acceptance checks, component/state contracts and implementation priorities.

Do not begin with forty pages of theory. Show the actual interaction and explain why it is useful. If our recommendation is weak, improve it rather than merely styling it.

## docs/expert_demo_handoff/2026-11-03-flowers-final-refinement/01_READ_ME_FIRST.md

# Read this first

3 November 2026. **Prepared proposal and expert commission. Not a rebuilt demo.**

## The current decision

Flowers is the sole topic of the final presentation. Tomato remains in the older project, but it does not need a switch, color identity or explanatory section in the new presenter interface. Keep the current working app intact until the replacement is visually and functionally accepted.

## Reading order

1. `00_EXPERT_PROMPT.md`: the short commission and requested deliverables.
2. `02_PROPOSED_DESIGN.md`: recommended structure, alternatives, visual direction and ambitious extension.
3. `03_CAPABILITIES_AND_CODE_MAP.md`: what actually exists, where it lives and what is only proposed.
4. `04_INTERACTIONS_AND_STATES.md`: controls, source/result identity, safe execution and observable effects.
5. `05_PRESENTER_ROUTES.md`: five-minute core and longer investigation, with simple talk tracks.
6. `06_SCIENCE_AND_DATA_CONTRACT.md`: exact scientific claims and demo boundaries.
7. `07_ACCEPTANCE_AND_BUILD_ORDER.md`: evidence required before calling the new demo ready.
8. `08_VISUAL_DIRECTION.md`: optional art direction, sizes and motion language.
9. `09_CURRENT_REVIEW.md`: current screenshots and what Main observed on 3 November.

`Presentation/` contains the current editable 32-slide deck and numbered narration. It is the presentation context, not a demand to reproduce the current app theme. `Evidence/` contains canonical methods/results and a small existing live-result fixture. `Current source/` is a selected frontend snapshot, not the whole runnable repository. `Assets/` contains one retained flower photograph and actual submitted examples/captures with their rights information. `Screenshots/` contains current application captures, not proposed designs.

## One sentence to anchor the demo

**We can improve a compact flower recognizer through training guidance, then compare how two trained students respond when we change the exact pixels they see.**

The demonstration makes behavior inspectable. The complete test supports the research claim. Do not turn a single visual experiment into a diagnosis, broad robustness result or proof of the proposed pairing mechanism.

## Keep these distinctions visible, but concise

- **Run:** real new inference on explicitly submitted pixels.
- **Load / Replay:** exact previously completed results, no new model execution.
- **Draft:** edited pixels with no answer for them yet.
- **Calculation:** arithmetic on stored vectors, not new training or inference.
- **Whole-study result:** the complete declared evaluation population, not the chosen demo photos.

The reading and source materials are supplied for private expert review and education. Original photograph and font rights remain with their owners. Do not publish the photos or code merely because they are inside this pack.

## What this pack does not contain

No model weights, feature caches, raw datasets, credentials, GPU access, dependency folders, old design archives or full experiment backups. No new model call or training was made to prepare it. The local URL `http://127.0.0.1:53800/demo` works only where the current local service and admitted assets are already installed.

`MANIFEST.json` records every other payload's byte count and SHA256. `VERIFICATION.json` records the scope of the inspection and pre-package checks; the delivered ZIP also has a separate readback verification receipt. Neither is proof that the proposed replacement has been built or accepted.

The canonical historical reports are preserved verbatim. Their original repository/absolute links can refer to larger archives deliberately omitted from this small pack. The included reports and fixture supply the review context; those old links are not claims that every historical artifact is bundled. Start-page links and all named design inputs are included.

## docs/expert_demo_handoff/2026-11-03-flowers-final-refinement/03_CAPABILITIES_AND_CODE_MAP.md

# Capabilities, ownership and code map

This is a 3 November snapshot of current functions, not a requirement to retain their current UI. Avoid reimplementing the native scientific engine during a visual restructure.

## Keep, reorganize, add

| Capability | Today | Proposed home | What must be preserved |
| --- | --- | --- | --- |
| Real A17/B17 inference | Working local CPU pair | Persistent named model cards | Checkpoint/class-map/input identity and actual execution state |
| Source library | 204 training-reference photos, retained reviewed examples, local uploads | Photograph picker | Origin, exposure, label status and original proportions |
| Whole photo and crop/cover | Working; explicit Run or exact Load | Main editor / Crop | Original/control checks and recorded submitted pixels |
| Pixel Reveal | Working Keep/Hide brush and Undo | Main editor / Paint | Exact manual mask, fill pixels, draft identity |
| Keep / Remove | Working complementary-region comparison | Paint secondary option | Matching same-canvas region and both outcomes |
| Zoom Ladder | Working declared nested-crop batch | Crop / Explore scales | Actual crop geometry and finite completed positions |
| Region Scanner | Working declared region-removal batch | Stress / Response map | Measured positions only, explicit plan and allowance |
| Tile Lab | Working 3×3 rearrangement | Stress / Rearrange | Its own intact-grid control, exact order, Undo |
| Blur / black-and-white | Working bounded transformations | Stress options | Actual transform and same-source controls |
| A/B comparison and class lens | Working separate surface | Always-visible response area | Same class across inputs, same model across changes |
| Actual ten-view inspection | Working actual captures and spatial bounds | In-place input breakdown | No invented teacher pixels or per-tile scores |
| Branch calculator | Working stored-probability calculation | Optional calculation inside breakdown | Original 50/50 benchmark distinguished from what-if |
| Response Reel | Working play, pause, scrub and saved input handoff | Persistent compact filmstrip | No new execution, all outcomes, source-specific selection |
| Complete-study report | Working supporting view | Research secondary action | Full test and later validation studies remain distinct |
| Export | Existing full attempt trail and selected IDs | History / Export | Do not silently filter failures or discard raw values |

**New interface engineering proposed:** unified persistent workspace, reduced navigation, one execution entry, shared-class before/after lens, linked source/trace emphasis and recorded-result opening scene.

**New optional engineering:** a unified response-map presentation over existing Scanner/Zoom measurements; presentation bookmarks; clear immutable comparison snapshots. These require integration and browser tests. They are not new trained methods.

**Not currently claimed:** arbitrary composition of every transform into one input; real-time model answers while dragging; new C/D deployment; automatic unknown-image rejection; object segmentation; causal explanations; adaptive student training; live teacher comparison; GPU acceleration. Propose these separately if useful.

## Frontend map

Paths are relative to the existing repository. The selected files are copied into `Current source/apps/decision-playground/` for inspection.

| Files | Responsibility |
| --- | --- |
| `demo.html`, `demo.mjs`, `demo-model.mjs`, `demo.css` | Entry shell, primary routing, identity and current Flowers-first behavior |
| `demo-lab-bridge.mjs` | Connection between shell and native workshop without duplicating ownership |
| `workshop.html`, `workshop.mjs`, `workshop.css` | Main workshop, existing data loading, source/result state and execution UI |
| `workshop-execution.mjs`, `workshop-transport.mjs` | Declared plans, cache reuse, request recovery and truthful status |
| `workshop-model.mjs`, `workshop-protocols.mjs` | Input plans, exact controls, result scope and experiment grouping |
| `workshop-picker.mjs` | Source IDs/hashes, 204-photo catalogue, source validation and image decoding |
| `workshop-navigation.mjs` | Current tool lifecycle and source-bound draft persistence |
| `workshop-paint*.mjs`, `workshop-paint.css` | Brush masks, Keep/Hide, actual plan and recorded-paint restore |
| `workshop-tiles*.mjs`, `workshop-tiles.css` | Tile layout, intact-grid baseline, drag/keyboard swap and restore |
| `workshop-experiments*.mjs`, `workshop-experiment-view.mjs` | Scanner/Zoom/Keep-Remove instruments |
| `workshop-reel*.mjs`, `workshop-reel.css` | Recorded-input playback, shared comparison, class lens and branch inspection |

Tests named beside these modules demonstrate important contracts. The complete application also depends on runtime routes, asset metadata, retained data and files outside this curated snapshot. Do not claim this snapshot is independently runnable or that its tests constitute complete deployment verification.

## Observed local service contract

Read-only routes seen in the existing source:

- `GET /workshop/state`: availability, current allowance, source metadata and attempt metadata.
- `GET /workshop/jobs/{id}`: exact request and returned result.
- `GET /workshop/inputs/{id}`: actual submitted image.
- `GET /workshop/library`: existing 204-image training-reference catalogue.
- `GET /workshop/export`: retained attempt/export records.

Mutating routes exist, including `POST /workshop/jobs` and source registration. A design reviewer must not call them simply to explore the design. The actual implementation must preserve the existing request ID, admission, concurrency, recovery, asset and byte-identity guards rather than adding a second unmanaged inference path.

The final audit snapshot showed local availability, 25 remaining inputs of 128 and no pending job. Counters are time-specific, not permission to consume them. They must be refreshed before any authorized execution. Model weights and tensors are not in this pack.

## docs/expert_demo_handoff/2026-11-03-flowers-final-refinement/04_INTERACTIONS_AND_STATES.md

# Interaction and state contract

The visible task is always: **edit this photograph and compare the same two students**. Technical guards stay in the implementation; avoid filling the screen with them.

## One execution control

| State | Visible response | Main action | What may happen |
| --- | --- | --- | --- |
| New photograph, no exact response | Photo and named empty model cards | Run whole image · A + B | Explicit declared paired inference only |
| Exact saved whole response exists | Loaded baseline with Saved label | Edit an input | Read only; no hidden automatic Run |
| Draft differs from selected result | Draft preview and last-result thumbnail separated | Run this edit · A + B | Displays actual new paired-input count and reused controls |
| Exact edit already completed | Named saved comparison available | Load saved comparison | Read exact existing record, zero new execution |
| Preparing | Checking input and existing records | Disabled for submission | Do not claim native processing yet |
| Queued / running | Actual accepted job state | No second submission | Preserve current draft and prior completed responses |
| Completed | Exact returned pixels + both answers | Edit again / input breakdown | No forced next step or silent re-execution |
| Failed | Failure attached to this attempted input | View attempt / explicit recovery if valid | No fabricated result or automatic native retry |
| Uncertain connection | Existing request ID kept | Check existing request | Read the same request, not submit a replacement |
| No allowance / unavailable model | Specific reason beside action | Load existing result if available | Do not reset allowance, restart service or switch models silently |

Partial status must reflect the backend's actual record granularity. If A/B results are returned atomically, the interface cannot honestly show invented per-student progress. A completed pair must not combine one old model response with a new response from the other model.

## Canonical workspace state

Keep separate owners for:

1. **Source:** source ID, source hash, oriented dimensions, origin and reference status.
2. **Draft:** tool, exact bounds/mask/order/transform and the source identity it belongs to.
3. **Plan:** admitted inputs and controls, exact model identities, new/reused counts.
4. **Request:** accepted command/job identity and actual status.
5. **Completed comparison:** matching input, control, both checkpoints, vectors and captures.
6. **Presentation selection:** active class, pinned trial, Reel position and expanded breakdown.

The presentation selection is not scientific state. A branch slider, a tile selection or a replay transition must not mutate a stored result. New source selection must not relabel the previous source's output as current.

## Gestures that have a visible consequence

| Gesture | Immediate visual effect | Does it run models? |
| --- | --- | --- |
| Drag crop | Bounds and actual crop preview change together | No |
| Paint / erase | Mask and exact grey-filled preview update | No |
| Swap tiles | The intended two tiles exchange positions; Undo restores | No |
| Click Run | Accepted plan/status appears and eventually the exact returned pair | Yes, only declared missing inputs |
| Hover/focus a trial | Its image, score markers and label are emphasized together | No |
| Click a trial | That complete input becomes selected with its original control | No |
| Scrub a measured sweep | Jumps among measured input positions and corresponding two outputs | No |
| Select a class | Same class's values are tracked across both students and versions | No |
| Open breakdown | Actual captures unfold with source bounds; previous context remains | No |
| Adjust branch balance | Stored branch vectors recombine; what-if label remains | No |

Do not introduce live inference on pointermove, mouseup, hover, source selection or tab navigation. Do not hide a batch execution behind a button that sounds like visual inspection.

## Result semantics

- Every label and score is attached to a named input and model.
- Same-class deltas are percentage-point changes in uncalibrated model scores, not accuracy gains.
- Different top-class scores are not directly comparable as a correctness margin.
- A whole-photo source label does not validate a crop, painted remnant or rearranged image.
- A map of responses to occlusion is not model attention or a causal explanation.
- The three-seed aggregate is not a live model or an ensemble.
- No source, model, metric or recipe is silently selected for favorable performance.

## Preservation and migration

Create a new presentation surface that uses the current service/contracts. Keep the old URLs working. Do not wrap old full pages inside iframes or stack the new app over old navigation. Do not clear local/session storage, delete trials, overwrite user uploads or reset model budgets. Use explicit versioned draft migration and verify rollback.

All tools must use the same source and comparison identities, but an edited draft and a completed response remain distinct. Returning from Research or the breakdown restores both, with keyboard focus. Long class tables and histories can use normal scrolling on their own expanded surface; do not create nested scroll traps in the image editor.

## docs/expert_demo_handoff/2026-11-03-flowers-final-refinement/05_PRESENTER_ROUTES.md

# Presenter routes: operate a question, not a menu

## What the audience should understand

**Same model design. Different teaching. Same submitted pixels. Two actual answers.**

The presenter performs the interaction. The audience does not need an account, an input form, a quiz or instructions for using the app themselves.

The current 32-slide talk reserves five minutes at slide 30. Its surrounding slides already explain the study, so do not repeat the training diagrams inside the demo. Return to slide 31 for limitations and slide 32 for the conclusion.

## Five-minute core route

These are pacing budgets, not artificial delays. Select a source for its explanatory role and disclose that it is a selected example. Keep a source with less favorable behavior available, and allow the presenter to choose another source without breaking the interface.

| Budget | Operate | Say simply | Why it earns its time |
| --- | --- | --- | --- |
| 0:00–0:35 | Open the image with the exact baseline and both named students visible. Point to Saved or Completed status. | These are two trained copies of our small recognizer. One had ordinary teacher guidance; the other had guidance matched to each view. | Establishes what is actually being compared |
| 0:35–1:30 | Crop or paint a meaningful region. Show the submitted preview; Run once or explicitly Load its exact completed result. | I am changing the pixels, not retraining the models. Both receive this same input. | Direct manipulation and a real model-response event |
| 1:30–2:20 | Follow one named flower class through A and B, before and after. Keep both top labels visible. | We can see whether each answer moved and which class gained score. A larger number is not automatically a correct answer. | Makes the difference interpretable |
| 2:20–3:15 | Open the actual-input breakdown. Select a detail crop, follow its bounds, and switch overview/pooled details/final. | This shows the exact views entering the compact model. The details are pooled before the final answer. | Demonstrates an inspectable pipeline beyond a slide |
| 3:15–4:20 | Return to the same edit and use the Reel to contrast original, changed and an unchanged/unfavorable recorded input. | The history keeps all these attempts. Better teaching does not make every edited photograph reliable. | Preserves continuity and avoids cherry-picking |
| 4:20–5:00 | Briefly open the full-study summary, then return to the talk. | These are individual examples. The overall claim comes from all 6,149 test photos and all three fitted seeds. | Connects the demonstration to the actual research |

Do not force a label flip or wait for a dramatic output. If the answer stays the same, compare its same-class score and branches. If a request is slow or unavailable, load an exact completed response and explicitly call it saved playback. If an input fails, retain the failed attempt and use a different already-completed comparison.

## Eight-to-twelve-minute exploration

This is an optional expanded session, not extra time silently inserted into the current talk.

1. **Baseline and framing, about 2 minutes.** Choose a source, compare students and change a crop. Establish the reference once.
2. **Evidence removal, about 2 minutes.** Keep and hide the same region or paint two related conditions. Compare actual submitted pixels, not just rectangles.
3. **Measured response map, about 2–3 minutes.** Preview a bounded Scanner or Zoom plan. Reuse exact recorded inputs; Run only explicitly authorized missing ones. Scrub completed positions and follow one class. Explain that measured occlusion responses are not attention.
4. **Input path and branches, about 1–2 minutes.** Open a changed answer's real ten views. If useful, try the branch calculator and reset to the recorded 50/50 result.
5. **Second source or competing hypothesis, about 1–2 minutes.** Choose a different source without ranking by success. Keep the same tool and investigate whether the previous behavior repeats. Do not imply two examples establish robustness.
6. **Reel and full evidence, about 1 minute.** Keep successes, unchanged labels and regressions together. End at the complete study.

The duration comes from investigating different inputs, not explaining controls, clicking Next repeatedly or playing a long animation.

## Existing example that prevents a guaranteed-success script

The previously examined Passion Flower example has a source reference of passion flower. On its recorded whole-image PNG control, A17's top class is hard-leaved pocket orchid (49.31%); B17's is passion flower (46.07%). Their top scores refer to different classes.

In the retained 14.70%-visible Keep painted trial, both models prefer hard-leaved pocket orchid: A17 45.80%, B17 58.11%. B's whole-image label no longer leads. This is useful to show sensitivity, not a successful repair and not a verified diagnosis of the painted remnant.

Use the exact values from the included fixture for design. The next new drawing is free to produce a different answer. Never make the animation or script promise these numbers for arbitrary pixels.

## Minimal presentation alignment later

- Keep the 32-slide count and scientific claims.
- Update only the demo screenshot/cue on slide 30 and Member 3's operations after the replacement has passed browser checks.
- Replace old tab names with the chosen final controls; preserve the five-minute budget.
- Keep the meanings of A, B, C and D identical in deck, script, UI, Q&A and exports.
- No Tomato digression in this presentation. Older Tomato work remains available outside it.

## docs/expert_demo_handoff/2026-11-03-flowers-final-refinement/06_SCIENCE_AND_DATA_CONTRACT.md

# Scientific and data contract

Exact source reports in `Evidence/` govern numbers. Design prose and images are not authority to alter them.

## Research question and methods

Can additional view-specific teacher guidance improve a fixed compact flower-recognizer design?

- Student: Compact102, shared ImageNet-pretrained MobileNetV3 Small encoder, 576-dimensional features, one overview and nine overlapping detail inputs, 224 × 224 per view.
- One shared encoder, not ten independent backbones. Class-specific attention weights use projected features. Detail logits are weighted and pooled, then softmaxed. Final probabilities are the equal average of overview and pooled-detail probability vectors.
- Teacher: frozen DINOv2 ViT-B/14 plus Flowers102 head. Training guidance only; absent from the current live demo.
- A: labels and ordinary global teacher guidance. Already has ten student views and a teacher.
- B: A plus corresponding-view guidance. Same student architecture and deployment inputs, different trained weights.
- C: B plus the relative overview-to-detail term.
- D: keeps B intact, disrupts only the teacher/detail pairing inside the relative term.

Do not rename B as an architecture upgrade, C as an adaptive controller, or D as a model without matched-view guidance.

## Complete official-test study

1,020 training photos; 1,020 validation photos for checkpoint selection; 6,149 official-test photos; 102 classes. Four recipes × seeds 17/29/43 = twelve separately fitted students. Twenty training epochs per fit. The evaluation uses frozen selected checkpoints, not a seed ensemble.

| Recipe | Mean macro recall |
| --- | ---: |
| A | 86.8187% |
| B | 91.2143% |
| C | 91.6900% |
| D | 91.5136% |

| Comparison | Mean difference, percentage points | Prespecified 98.75% conditional interval |
| --- | ---: | --- |
| B − A | +4.3956 | [+3.6805, +5.1030] |
| C − B | +0.4756 | [+0.1001, +0.8439] |
| C − D | +0.1764 | [−0.0692, +0.4194] |

Display **86.82% → 91.21%, +4.40 pp**, with the difference independently rounded from the exact values. These are macro recall, not accuracy or top-class score. The intervals hold the fitted models and class set fixed; they do not cover every possible future training run.

B−A improves in all three fitted seeds. Across the paired seed–photo records there are 1,182 corrections and 417 regressions. Those counts reuse the same photographs over three seeds; do not call them unique corrected photographs. Class-average outcomes are 86 improved, 11 tied and 5 worse.

The C−D interval includes zero and the required directional rule fails. The pairing explanation remains unresolved; neither equivalence nor universal failure is proven. B−A is evidence for the complete added objective, not isolated proof that correspondence alone caused all improvement.

## Current live pair

| Card | Frozen identity | Selected epoch | Role |
| --- | --- | ---: | --- |
| Ordinary · A17 | `flowers_fixed:ordinary:17` | 15 | Ordinary teacher-guided Compact |
| View-matched · B17 | `flowers_fixed:view_matched:17` | 20 | Compact with corresponding-view guidance |

A checkpoint SHA256: `4567916acdc75fb71ab650c79a5c12a4d83fd786c342664f59e88c40b548d41e`.

B checkpoint SHA256: `b61d25a51d2f803040626f876c0a39963330d623939f2016fb82bc7a7fde5cfd`.

Class-map SHA256: `ab5a01c306ee34c15a8b197b40a46f3964972275aba7ec9d7ec55569d19c36a9`.

These are two of the fitted students, not the three-seed mean and not DINOv2. Their real local CPU output is legitimate inference, not simulated output. CPU is the current runtime, not evidence that CPU is optimal or faster than a GPU.

## Source and input limits

- The 204-photo library is a training-reference catalogue, two per class. It is not an unseen test set and not nearest-neighbor retrieval.
- The supplied Passion Flower example is a previously examined, deliberately selected official-test photo. It can illustrate the frozen output but is not fresh confirmation or a newly sampled test.
- Local uploads have unknown truth. Crops, occluded images, brush edits and rearrangements do not automatically inherit a verified class label.
- Scores are uncalibrated class preferences. A large value is not diagnostic certainty. There is no validated unknown/non-flower rejection rule.
- The recorded detail branch is pooled. The UI cannot invent a per-tile score or actual teacher capture absent from the record.
- Original-byte, whole-image PNG and intact-grid controls are not interchangeable. Tile tests use their matching intact-grid control.

## Later studies

Adaptive teaching did not meet its joint benefit requirements. Bridge is a separate validation comparison, not another official-test result. Added feature transfer did not support promoting its tested recipe: the primary F−C mean was −0.4575 percentage points, with an interval spanning zero. Do not pool these protocols or present the near-zero adaptive qualification rate as recognition accuracy.

The final demo can focus on A/B while retaining these findings under Research. It does not need to narrate every historical experiment. It must not erase unfavorable findings to make the demonstration impressive.

## New proposals

New controls, linked motion, replay, spatial capture inspection and response-map presentation need engineering, not new training. New segmentation, abstention, robustness gains, C/D runtime support or teacher inference need separate assets/runtime/evaluation work. New training requires an explicit bounded protocol and cost decision. None is launched by this handoff.

## docs/expert_demo_handoff/2026-11-03-flowers-final-refinement/07_ACCEPTANCE_AND_BUILD_ORDER.md

# Build order and acceptance

This is a design-level delivery order, not an approval to implement or launch model work. The running app, earlier PPT and user results remain intact while a direction is selected.

## Ordered delivery

### 1. Design proof

Show three meaningfully different interaction structures, recommend one and supply a rendered opening, completed result, edited draft, running state and failed state. Use real supplied images and exact saved numbers. The important proof is the interaction hierarchy, not a wallpaper change.

**Gate:** a viewer can identify the task, source, two students and next action without explanation. The chosen direction must be approved before replacing the app entry.

### 2. One connected vertical slice

Implement one source, an existing saved baseline, one crop/paint edit, its clear execution/reuse states, persistent two-model result cards, in-place input breakdown and Reel selection. Use the existing contracts and service; do not build a second model owner.

**Gate:** browser operation demonstrates the source → draft → exact request → completed pair → actual captures → history chain without losing identity. Prototype-only results are labelled and cannot be mistaken for real new inference.

### 3. Migrate the tools into the workspace

Integrate Crop, Paint and Stress groups, followed by measured Scanner/Zoom paths. Keep all old tools reachable while verifying the replacement, but do not render their old navigation inside the new screen. Retain legacy URLs separately.

**Gate:** returning between tools preserves source-specific drafts and completed selections. Advanced features do not crowd the first screen or create nested dialogs.

### 4. Complete the measured response map

Preview exact planned inputs and controls; execute only explicit authorized missing inputs; link each completed position to its measured pair. Reuse existing records. Unmeasured positions remain unmeasured.

**Gate:** no invented interpolation, fake running state, invalid baseline or score/accuracy confusion. A map of changed-input responses must not be labelled attention.

### 5. Visual and presenter acceptance

Review the full flow at 1440 × 900 and 1280 × 720, then on the actual projector. Test font enlargement, keyboard-only operation, reduced motion, a long class name, source failure and a slow/uncertain request. Rehearse the five-minute route and an 8–12-minute optional investigation without filler.

**Gate:** captures of every primary state, executed test records and a real operator rehearsal; not just unit tests or a rendering harness. Once accepted, change only the matching demo slide/cues in the 32-slide presentation.

## Acceptance matrix

| Check | Required evidence |
| --- | --- |
| One obvious starting action | A new reviewer can explain it after five seconds; human check, not self-certified |
| Model identity | A17/B17 names, method meaning, local device and training-only teacher agree with records |
| Result/input binding | Selecting a new draft cannot relabel previous outputs; missing controls block comparisons |
| Source freedom | Existing catalogue and local uploads work; source truth/exposure remains visible |
| Gesture meaning | Crop/brush/tile change the visible preview immediately; keyboard equivalent and Undo work |
| Run versus Load | Fresh job ID only when explicitly submitted; exact saved Load creates none |
| Honest progress | Preparing, accepted, running and completed reflect actual returned states |
| Failure recovery | Previous completed result survives; request is inspected, not blindly retried |
| Paired comparison | Four relevant values bind same class / same students / original and changed input |
| No misleading zero change | Original-only state is a baseline; delta appears only for an actual comparison |
| Input breakdown | Actual captured images map to bounds; pooled branch is not per-tile prediction |
| Shared state | Return restores source, draft, trial, class, scroll and focus |
| Response Reel | Playback does not infer; all outcomes can be reached; source-bound controls remain correct |
| Response map | Every plotted position has a real input/result or explicit pending/failure state |
| Motion | No fake score counting, scan or progress percentage; reduced-motion final state is identical |
| Readability | Class names, scores, Run and status remain readable together at the target desktop sizes |
| Evidence | Selected examples, complete test and later studies are labelled as different scopes |
| Preservation | Prior attempts, uploads, source files, old URLs and prior deck remain intact |

## Stop doing these things

- Do not turn a capability list into the primary navigation.
- Do not label status text like a clickable control.
- Do not make inspection or an audience guess a prerequisite for seeing an answer.
- Do not load the whole history into an enormous first-screen page.
- Do not build a game score that rewards selecting the favored model.
- Do not solve weak scientific evidence by hiding harms or changing labels/thresholds.
- Do not add GPUs, retraining, arbitrary web-image downloads, new paid services or large local caches for an interface redesign.

## Expert flexibility

The expert can reject the suggested composition and offer a stronger one. Preserve the research meaning, actual input/result contracts, desktop presenter use and ability to investigate beyond a single button click. New research is welcome as a separately costed proposal, not a prerequisite imposed on the existing completed work.

## docs/expert_demo_handoff/2026-11-03-flowers-final-refinement/08_VISUAL_DIRECTION.md

# Optional visual direction: a photographic instrument

The user is not requiring the current mixed-task theme. This direction is a recommendation for the expert, not a fixed theme to imitate. Keep LeafLab recognizable through its name, authentic flower imagery and research vocabulary.

## Feel

Precise, spacious and tactile. An image-editing instrument with large readable results, not a botanical report page, bank dashboard or futuristic spaceship control room. Let the photographs carry the strongest visual color.

## Suggested foundation

| Layer | Recommendation | Purpose |
| --- | --- | --- |
| Page | Cool porcelain `#F2F5F7` | Neutral outer frame |
| Surface | White `#FFFFFF` | Clear controls and results |
| Main text | Deep ink `#132635` | Readable information |
| Image surround | Slate `#192936` | Contains photography without tinting it |
| Student A | Blue `#2058AC` | Stable Ordinary identity |
| Student B | Plum `#793FA2` | Stable View-matched identity |
| Secondary text | Slate `#4D6170` | Context, not low-contrast microtype |
| Warning / failure | Separate amber/red with explicit text | Never reuse model identity color as outcome |

These are candidate raw tokens. Define semantic roles and component tokens for selected, hover, focus, loading, warning and disabled states. Test actual combinations before adoption; this table is not a contrast audit. Model A/B must also be distinguished by labels and shapes, not color alone.

Prefer an existing installed sans-serif such as Instrument Sans for controls and values, with tabular numbers. Instrument Serif may remain in the wordmark only if it helps. No new font download or new UI framework is required.

## Proportion targets

- One compact header, one image-tool strip, one main stage. Remove the current stacked navigation bands.
- At 1440 × 900, roughly two-thirds of the stage belongs to the image, one-third to paired results. Adapt for long class names rather than truncate the answer.
- Main reading text 18–20 px; class labels 24–28 px; result figures 40–52 px; action heights at least 44 px. These are CSS layout targets, not a promise that every projector will be readable.
- Keep native image proportions. Crops can have different proportions; do not stretch display pixels to force equal cards.
- Group exact input metadata beside its image. Put hashes and long provenance behind a secondary disclosure.
- Keep the compact filmstrip below the experiment. Expand full history on request; do not turn every trial into a permanently rendered card wall.
- On a 1280 × 720 desktop, collapse secondary context before shrinking main labels. Allow normal vertical scroll rather than overlap or nested scrolling inside a modal.

## Effects worth building

1. **Linked selection:** a selected trial's image, two model markers and history cell emphasize together. Approx. 120 ms color/outline change.
2. **Measured response trace:** scrub real crop positions; input frames and score points move together. Discrete positions remain discrete, not interpolated predictions.
3. **Pixel correspondence:** click an actual detail capture and its source bounds brighten. Approx. 180 ms selection emphasis, no claim of saliency.
4. **Input unfolding:** the submitted photograph opens into its actual overview and details, then returns to the same editing context. Approx. 240–300 ms; no long choreographed journey.
5. **Completed-response arrival:** one restrained visual emphasis when the actual pair is complete. No numbers counting from zero and no success celebration tied to correctness.
6. **Reversible direct gestures:** crop handles, brush footprint and tile swap have immediate feedback; Undo visibly restores the exact prior draft.

Make the state correct first. Motion follows it and never delays input. Rapid repeated interactions must not queue animations. Reduced-motion mode uses the same end state without spatial travel. Actual keyboard focus must stay visible through expansions and returns.

## Opening composition request to the expert

Show an authentic flower and both named model answers, not a giant slogan. The question can be a short line: **What changes when we change the view?** Beneath the models, a one-line relationship anchors the research: **Same compact design. Different teaching.**

Show source/reference context succinctly. Do not write four warnings in the hero, but do not hide saved-versus-live or score meaning. Every component must earn its space through something the presenter can show or do.

## docs/expert_demo_handoff/2026-11-03-flowers-final-refinement/09_CURRENT_REVIEW.md

# Current demo review and preservation record

3 November 2026. Main inspected the actual local app through one new browser workspace. Previous user tabs were not claimed, navigated, refreshed or closed. This was a design audit, not a complete new regression test pass.

## Screenshots

| File | Actual state | Design issue to address |
| --- | --- | --- |
| `Screenshots/current-opening.png` | Stable Flowers entry, current crop draft, no selected completed answer | Three main views plus seven tools; several competing execution/load actions; the first photo is relatively small |
| `Screenshots/current-paired-result.png` | Exact existing whole-image result loaded, zero new inputs | Current crop draft and whole-image results coexist; same-value baseline arrows consume space |
| `Screenshots/current-input-inspection.png` | Actual recorded overview/detail breakdown | Further navigation/control bands push the captured inputs down; preserve the content, improve the composition |

These are current application screenshots, not new design concepts. Main viewed all three image files. The initial not-ready status cleared normally as initialization completed; it is not recorded here as a persistent defect. One stale browser automation reference was refreshed; it did not cause an application/model operation.

## What was actually done

- Opened the existing Flowers entry in a fresh audit workspace.
- Loaded an exact already-completed whole-image comparison.
- Opened the corresponding actual-input breakdown.
- Read existing state and selected source/result metadata.
- Captured the three screenshots and selected existing public-study photo assets for private expert review.

No Run button was pressed. No new inference, training, teacher extraction, server restart, cap reset, model download, GPU action, app source edit, PPT edit or Git publication was performed.

At inspection, the local service reported ready, **25 remaining inputs of 128**, with no pending record. This is a time-specific snapshot, not authorization to use the remaining capacity or a count of unique source photographs. The source remains the previously reviewed `flowers-74`, not a newly obtained image.

## Why prepare rather than replace immediately?

The latest request asks for full preparation/restructuring and releases the old theme constraint. The package proposes a concrete replacement and supplies enough current evidence for an expert to improve it. It does not assert visual acceptance or implementation of that replacement. The working demo and 32-slide deck remain the fallback while the direction is reviewed.

The design-planning and design-system workflows informed the alternatives, canonical state separation, size hierarchy and component/motion states. The key self-review checks were research scope, preservation, model identity, Run/Load semantics, exact controls, realistic route timing and no invented results.

## docs/expert_demo_handoff/2026-11-03-flowers-final-refinement/ASSETS_AND_FIXTURE_README.md

# Asset and result reference

This is a small design fixture, not the full dataset or a new evaluation.

## The included photograph

`Assets/flowers-74.jpg` is the retained Oxford Flowers 102 photograph used by the current local demo. It is 667 × 500 pixels, with a whole-photograph dataset reference of **passion flower**, zero-based class index **76**. It was previously examined and deliberately selected. It is not a freshly sampled unseen image.

Recorded credit: Oxford Flowers 102 / original photographer. Original photograph rights remain with their owners. The retained image carries a visible photographer credit. Preserve it. The supplied project scope is private educational review; this package does not grant a new public-publication license.

The publisher address and exact source hash are in `Evidence/SOURCE_AND_LABELS.json`. The 102 class names in that file use zero-based vector indices. Keep vector order unchanged.

## Existing responses, not new model runs

`Evidence/EXISTING_RESULT_FIXTURE.json` contains a lossless numeric projection of two completed local records:

| Input | Record ID | Included pixels |
| --- | --- | --- |
| Whole-image PNG control | `3b25ac03477a46d5b53ee9be5a32403d` | `Assets/whole-image-control.png` |
| Keep-painted image, about 14.70% of source visible | `fcfc0a85965b4d0da09c32fbcc124af9` | `Assets/keep-painted-input.png` |

Both rows contain the exact two model identities, all 102 final class scores, overview and pooled-detail vectors, and all ten capture metadata records. They omit embedded base64 image payloads, unrelated raw request fields and logits to keep the package small. This is a curated projection, not a substitute for the original full receipt or a complete attempt history.

The exact source JPEG and decoded/re-encoded PNG control have different byte hashes; their identities must not be conflated. The painted input has unknown ground truth. Its whole-source reference does not validate what remains in the edited image.

`Assets/captured-overview.png` and `Assets/captured-detail-03.png` are real 224 × 224 preprocessing captures from model A's whole-image-control record, view indices 0 and 3. They are not teacher inputs, generated examples, saliency or per-tile predictions. Other captures' metadata are present in the fixture, but their image bytes are deliberately not duplicated here.

## Current source and screenshots

The selected code and three screenshots are from the existing app, not a built version of the proposed redesign. Test files contain artificial unit-test values; those are engineering fixtures, never scientific or demonstration evidence. Use only the named result fixture and canonical reports for real numerical mockups.

## Presentation fonts

`Presentation/Fonts/` contains Instrument Sans and Instrument Serif files and their original SIL Open Font License texts, carried from the current presentation pack. Install them to review the editable deck accurately. Font inclusion does not require the new interface to keep the old typography.

No model weights, tensors, training data cache or credentials are included. Do not present this archive as a runnable authenticated model deployment.
