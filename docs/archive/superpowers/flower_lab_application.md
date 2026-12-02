# Superpowers Archive — Flower Lab Application and Release Plans

Design specifications and implementation plans from `docs/superpowers/` covering the Flower Lab desktop app, tool restoration, coherent release, composition, capture comparison, local capacity, startup, opening, and team publication.

Merged from **15** original documents (verbatim full text preserved under each original path).

## Contents

- [`docs/superpowers/specs/2026-11-03-flowers-final-demo-design.md`](#docssuperpowersspecs2026-11-03-flowers-final-demo-designmd)
- [`docs/superpowers/plans/2026-11-03-flower-lab-alternative.md`](#docssuperpowersplans2026-11-03-flower-lab-alternativemd)
- [`docs/superpowers/plans/2026-11-03-flower-lab-tools-restoration.md`](#docssuperpowersplans2026-11-03-flower-lab-tools-restorationmd)
- [`docs/superpowers/plans/2026-11-03-flowers-coherent-release.md`](#docssuperpowersplans2026-11-03-flowers-coherent-releasemd)
- [`docs/superpowers/plans/2026-11-04-flower-lab-composition.md`](#docssuperpowersplans2026-11-04-flower-lab-compositionmd)
- [`docs/superpowers/plans/2026-11-04-rehearsal-safe-route.md`](#docssuperpowersplans2026-11-04-rehearsal-safe-routemd)
- [`docs/superpowers/specs/2026-11-05-flower-lab-capture-comparison-design.md`](#docssuperpowersspecs2026-11-05-flower-lab-capture-comparison-designmd)
- [`docs/superpowers/plans/2026-11-05-flower-lab-capture-comparison.md`](#docssuperpowersplans2026-11-05-flower-lab-capture-comparisonmd)
- [`docs/superpowers/specs/2026-11-05-flower-lab-local-capacity-design.md`](#docssuperpowersspecs2026-11-05-flower-lab-local-capacity-designmd)
- [`docs/superpowers/plans/2026-11-05-flower-lab-local-capacity.md`](#docssuperpowersplans2026-11-05-flower-lab-local-capacitymd)
- [`docs/superpowers/plans/2026-11-06-flower-lab-startup-and-results.md`](#docssuperpowersplans2026-11-06-flower-lab-startup-and-resultsmd)
- [`docs/superpowers/plans/2026-11-07-flower-lab-opening.md`](#docssuperpowersplans2026-11-07-flower-lab-openingmd)
- [`docs/superpowers/plans/2026-11-09-team-publication.md`](#docssuperpowersplans2026-11-09-team-publicationmd)
- [`docs/superpowers/plans/2026-11-10-local-runs-without-cumulative-cap.md`](#docssuperpowersplans2026-11-10-local-runs-without-cumulative-capmd)
- [`docs/superpowers/plans/2026-11-12-desktop-flower-opening.md`](#docssuperpowersplans2026-11-12-desktop-flower-openingmd)

---
## docs/superpowers/specs/2026-11-03-flowers-final-demo-design.md

# LeafLab Flower Lab: proposed final-demo restructure

3 November 2026. **Design proposal, not an implemented or approved replacement.**

## The decision

Build a dedicated **Flowers image experiment workspace**. Keep the existing trained students, real inference, image transformations, inspection data and Response Reel. Replace the accumulated navigation and competing result surfaces with one workspace organized around a photograph and its two model answers.

The user has released the old mixed Tomato/Flowers visual constraint. Do not retain a Tomato task switch in the new presentation interface. Preserve the previous application separately; do not delete or disable it. The 32-slide Flowers presentation remains the scientific and timing reference, not a template for turning the app into slides.

**Audience takeaway:** We taught the same small model in two ways. Here we can change exactly what both students see, measure their answers and examine the actual inputs behind them. The complete test, not a selected live example, supports the general improvement claim.

## What is wrong with the current experience

The 3 November read-only browser review found a functioning Flowers-first entry, but also:

- Three top-level views followed by seven equally prominent tools. The presenter chooses interface vocabulary before doing an experiment.
- Four nearby Run/Load choices in Image bench, plus a latest-result action. The main action is not visually singular.
- A draft crop drawn over the photo while the right-hand results describe the whole image. Labels disclose the distinction, but the composition requires the audience to read them closely.
- Whole-image cards repeat the same value as a before/after delta. A baseline should establish the reference, not look like an experiment with zero change.
- Model identity and execution state are repeated across multiple strips, occupying space that could show the photo and response.
- Inside the answer introduces another tab bar and output controls before the interesting captured inputs. At the observed 1294 × 853 viewport, some central content is below the fold.
- The Image bench document was about 7,584 px tall after loading a response because its history and secondary material continue below. This is not itself a rendering defect, but it is a poor main presentation surface.

The answer is not to discard working functions or merely enlarge every card. Give each thing one place and make each primary action have a visible consequence.

## Three approaches considered

| Approach | Advantage | Main drawback | Decision |
| --- | --- | --- | --- |
| **A. One image experiment workspace** | Direct manipulation, persistent A/B answers, repeatable investigations and clear context | Requires shared state and careful editing/result separation | **Recommended** |
| B. A sequence of short challenge rooms | Easy scripted tour and theatrical transitions | Repeats the slide-like, many-step experience the user rejected | Do not use as the main product |
| C. A large model-comparison dashboard | Makes all studies and numbers accessible | Audience reads panels instead of watching an experiment | Keep aggregate evidence as a secondary view only |

Use A. A rehearsed route is a presenter aid, not a mandatory wizard or game with points.

## The main screen

Working name: **LeafLab / Flower Lab**. Keep the project name; no new fictional product story is needed.

```text
LeafLab / Flower Lab     Photograph ▾       A: Ordinary | B: View-matched
                                           Local CPU · idle     Research

┌──────────────────────────────────┬─────────────────────────────────┐
│                                  │ SAME COMPLETED INPUT            │
│    Large photograph / editor     │ A · Ordinary   B · View-matched │
│                                  │ label + score  label + score     │
│    direct crop or brush gesture  │                                 │
│                                  │ before → after for one class    │
├──────────────────────────────────┤                                 │
│ Crop  Paint  Stress ▾            │ [Open the input breakdown]      │
│ exact preview     [Run both…]    │                                 │
└──────────────────────────────────┴─────────────────────────────────┘
Response Reel: [Original] [Crop] [Hidden region] [Painted] [Failed]
```

This is a functional wireframe, not finished artwork. The expert may improve its composition. The key requirements are persistent source, persistent paired answers and one clearly owned execution control.

### 1. Start with an image and identifiable students

Open a labelled rehearsal scene with the source photograph and an exact saved whole-image response already visible. Say **Saved starting result · no models running**. This reads existing results only; it never runs inference on page load. If no verified saved result exists, show the image and **Run whole image on both students**, not invented numbers.

Model cards use **Ordinary teaching · A17** and **View-matched teaching · B17**. The same architecture, different learned weights and training-only teacher are explained in one short expandable identity panel. Never call A untrained, or imply B gains extra deployment views.

The source picker offers all 204 existing training-reference photographs, the retained reviewed examples and local uploads. Show each source's exposure/label status. The opening reviewed example is deliberately selected, not a random sample. A neutral photo choice must remain easy. Do not fetch arbitrary web photographs or select sources by favorable results.

### 2. Change the image directly

The primary editing strip has three groups, not seven destinations:

- **Crop:** select a rectangle, reposition/resize it, preview the actual submitted crop. Zoom Ladder is a related batch experiment inside this group.
- **Paint:** brush a manual mask; choose Keep or Hide. Keep / Remove offers the complementary rectangle version. Display the exact grey-filled pixels, not a decorative translucent mask as though that is the submitted image.
- **Stress:** blur, black-and-white, tile rearrangement and a measured region sweep. This is an expandable tool group, not a large permanent second navigation bar.

Retain Undo, restore-original and keyboard alternatives. Selecting or manipulating pixels never runs a model. While editing, the draft has its own label and the previous completed input thumbnail remains attached to its answers. Do not float old scores over a new draft.

### 3. Run both, see both

Place a single primary execution button beside the editor. It names the action, e.g. **Run painted image · A + B**, with the actual new-input count and reused controls adjacent. The button changes to **Load saved comparison** only when the exact input/model/control identities match. Do not call a saved Load a fresh Run.

If the original and PNG/control need computing, disclose that in the plan before starting. A comparison can require more than one paired input. Preserve the backend's admission, identity, allowance and once-only protections.

On completion, attach the exact returned input to both cards at the same time when the paired result is complete. Reveal the actual class names and scores; do not count numbers up, interpolate predictions or invent live percent-complete. If the backend exposes only job-level running state, do not invent which student is currently executing.

An unchanged or unfavorable answer is still a completed experiment. Success animation means **execution completed**, never **B won**.

### 4. Make the difference understandable

Keep two separate comparisons readable:

1. **Same input, different training:** A versus B on the selected completed input.
2. **Same model, changed input:** each student's original versus edited response.

Top-label scores can refer to different classes. Show those labels prominently, then provide a shared-class score lens so a selected class is tracked through both students and both inputs on one 0–100% scale. Do not subtract unrelated top-class scores or label the gap an accuracy improvement.

The original alone has no change chart. After a genuine edit, show the named class's before/after points, exact difference in percentage points and whether each top label changed. Keep photo matching and outcome meaning separate.

### 5. Pull apart in place

**Open the input breakdown** expands the image area in the same workspace. It shows the submitted input, one overview and nine actual captured details, and the two recorded branches. Clicking a tile highlights its exact source bounds. A clear return restores the editing mode, draft, selection and scroll/focus.

The detail branch score is pooled across nine views. Do not invent a per-tile prediction. No teacher pixel capture, saliency map, lesion/flower-part detector or causal explanation may be manufactured.

The existing branch-balance calculator is an optional **What-if calculation**, with the tested 50/50 setting visibly marked. It uses stored vectors, not new inference, a newly trained model or a new reported accuracy result.

### 6. Keep Response Reel as the experiment's memory

A compact filmstrip remains below the workspace. Each completed or failed attempt is identifiable by its real input. Hover/focus links its thumbnail to the same record's image and A/B score points; click pins it; Play/Scrub reopens existing results without model calls.

Opening the history expands it on demand. Do not append an ever-growing wall of trials underneath the primary experiment. Preserve all records and exports, including failures. User-pinned trials are an explicitly selected subset, not the entire result history.

## The ambitious extension: measured response map

After the core workspace is coherent, promote the existing Scanner/Zoom capability into a **measured response map** on the photograph. It should feel like operating an instrument, not selecting another page.

The presenter previews a fixed sweep of crops or occlusions, sees how many new paired inputs are required, and explicitly starts it. Completed positions become selectable markers with two linked response tracks. Scrubbing a completed position shows the actual submitted pixels and both returned answers. Pending positions are blank/pending, not interpolated from neighbors.

For the current engines, a region-removal sweep measures responses to removal; it is not a saliency or attention map. The x-axis is the declared position/order or actual crop scale, not elapsed training. A color scale must name the tracked class, model and score change. No smooth colored heatmap between measured positions.

This adds a genuine investigation beyond one crop: **where and at which framing do the answers differ?** It reuses fixed models and can reuse exact previous inputs. New masks, grids, compound edits or metrics must be treated as new engineering work, not already measured results.

## Visual direction: a photographic instrument

Use a neutral, high-contrast visual identity rather than the mixed-task green/lilac page system. Suggested direction: cool porcelain surfaces, deep ink text, a restrained dark image surround, blue for A and plum for B. Flower photographs provide the strongest color. Avoid a wall of dark cards, gaming neon, confetti, fake scans or a new dashboard template.

Use a clean sans-serif for controls and numbers. A restrained serif can remain in the wordmark, not every result heading. Keep the 32-slide deck's vocabulary and authentic imagery without forcing its editorial slide layout onto an interactive workspace.

Proposed desktop sizes: 18–20 px primary reading text, 24–28 px class names, 40–52 px result figures, 44 px minimum action heights. Technical identifiers stay secondary. At 1440 × 900, the photo, paired result and Run/status should be visible together. At 1280 × 720, reduce auxiliary surfaces before reducing primary text. Use normal scrolling when needed, not clipped content or nested tool modals.

Purposeful effects: linked emphasis around 120 ms; selection settling around 180 ms; capture unfolding/expansion around 240–300 ms. State changes immediately and movement follows it. Reduced motion keeps all information and selection. Do not animate a result into existence before it has been received.

These are design targets, not tested contrast/accessibility certification. The expert must validate actual color pairs and render the chosen sizes.

## Presentation fit

Keep the current 32-slide Flowers talk. The app supplies what static slides cannot: arbitrary input editing, actual paired inference, response history and exploration of captured inputs. It should not repeat the four-recipe training diagram as its main interaction.

There are two operator routes: a **five-minute core** for slide 30 and an **8–12-minute exploration** for an extended demo session. The longer route adds a measured sweep and a second photograph or hypothesis, not waiting, mandatory guessing or a form. Do not silently stretch the approved 21–23 minute talk.

## What needs training?

**None of the proposed core restructure needs new training.** New interface/state work and possibly explicit bounded CPU inputs are enough. Existing cached trials remain legitimate labelled playback.

Unknown-input rejection, stronger robustness to unnatural masks, real segmentation, or a demonstrably better recognizer are separate research capabilities. An expert may propose them, but must specify labels/data, evaluation, baselines, compute/cost and a stop rule before any training. Do not sell a renamed UI, lower confidence threshold or filtered success example as such a repair.

## Acceptance gate and non-goals

The proposal is ready for design review. Before replacing the current entry, produce a connected vertical slice with a real image, exact existing paired responses, one draft gesture, clear Run/Load states, an input breakdown and the Reel. Compare the implemented slice against the chosen visual and test it in the browser.

No app change, inference, training, service restart, PPT revision or Git publication is authorized by this proposal file. The current user request is preparation; implementation follows selection of the proposed direction. Existing science and safety contracts remain authoritative. Expert creativity is unrestricted in interaction and visual composition, not in fabricating measurements.

## docs/superpowers/plans/2026-11-03-flower-lab-alternative.md

# Flower Lab alternative — implementation plan

**Completed 3 November 2026.** All six implementation tasks below are complete;
their original checklist is retained as the planning record. The expert's Image
Stage additions (saved-image stage, exact pixel divider and stored branch
calculator) were incorporated. [Delivery and verified boundaries](../../FLOWER_LAB_IMAGE_STAGE_HANDOFF_20261103.md).
674 frontend / 203 backend tests pass; 56 focused tests. Browser verified with
one fresh pair, then exact saved reuse only. Old demo and PPT preserved.

> **For agentic workers:** use subagent-driven development for the independent pure-model task; keep the connected UI and native-service ownership with Main. Do not touch the PPT or replace the current demo.

**Goal:** deliver a usable, Flowers-only image experiment workspace alongside `/demo`, using the existing fixed A17/B17 models and native journal. The user's “you can try it too” approves implementation of the 3 November proposal, not a replacement of the existing entry.

**Architecture:** new `flower-lab` HTML/CSS/modules, reusing the workshop's source validation, mask encoding, request identities and `runDeclared` execution. One image editor, one primary Run/Load action, persistent paired answers, an expandable actual-input breakdown and a compact Response Reel. No second model owner, new training, downloads, automatic inference or allowance reset.

## Tasks

- [ ] 1. Pure interaction/data model (`flower-lab-model.mjs`, tests): exact request plans; pending/failed/cap guards; source-bound result matching; common-class score lens; all-outcome Reel; meaningful labels. Write and run failing tests first.
- [ ] 2. Native adapter (`flower-lab-service.mjs`, tests): reuse the existing executor; recover ambiguous requests by ID; source/model identity checks; retain completion when a later draft fails; mock transport tests before implementation.
- [ ] 3. Native page (`flower-lab.html`, `flower-lab.css`, `flower-lab-editor.mjs`, `flower-lab-view.mjs`, `flower-lab.mjs`): neutral photographic theme, readable A/B cards, Crop/Paint/Stress, editable source library, exact saved-response Load, actual-input inspection, before/after shared-class lens, Reel scrub and export. No modal tool nesting or hidden automatic runs.
- [ ] 4. Add only the new static routes to `serve_counterexample_workshop.py`, with route tests. If a restart is required, first check no in-flight requests; preserve the journal, all rows and remaining allowance using the established closed-resume procedure. No service duplication or cap extension.
- [ ] 5. Browser verification in one new task workspace: opening saved result with unchanged job count; draw/keyboard crop; paint/undo/keep/hide; stress; saved exact reuse; inspect ten actual inputs; common-class lens; Reel; different source; failed/ambiguous simulated transport tests; 1440×900 and 1280×720; reduced motion. At most one genuinely new paired input if required for live verification, and only after reviewing remaining allowance. Preserve user tabs.
- [ ] 6. Independent code review, remedy important findings, fresh scoped and regression tests, screenshots and concise handoff. Leave old demo and PPT untouched; no Git publication.

## Scientific invariants

- A17 ordinary distillation, B17 view-matched distillation; both Compact102, same ten-view deployment. DINOv2 is training-only, not a live model here.
- Results are uncalibrated 102-class scores, not diagnostic confidence. Crops/masks have no verified label. Show unfavorable changes as well as favorable ones.
- 86.82% → 91.21%, +4.40 pp is the three-seed **whole official-test macro recall** comparison, not a score delta for a live photo.
- Existing captures only; no invented teacher pixels, per-tile predictions, saliency, interpolated response maps or simulated model progress.

## Acceptance

The source, current draft, exact completed input, both named models, execution state and next action must be legible together. Editing never changes a reported result. Reopening existing responses never increases model-job count. One paired request is never silently retried. All records remain exportable. The alternate link must work without displacing `/demo`.

## docs/superpowers/plans/2026-11-03-flower-lab-tools-restoration.md

# Flower Lab tools restoration implementation plan

> **For agentic workers:** Execute inline with test-first changes and browser verification. This restores the existing approved tool inventory; it does not introduce another redesign.

**Goal:** Restore the earlier workshop's useful image experiments inside Flower Lab, with one image stage and persistent A17/B17 answers.

**Architecture:** Reuse `workshop-protocols.mjs` for Keep/Remove, nine-region covering and five-level zoom. Reuse `workshop-tiles-model.mjs` for exact permutations and the matched intact-grid control. Extend the existing Flower Lab model/editor/view modules, not a wrapper or iframe.

**Tech Stack:** Native ES modules, Canvas, existing local inference service, Node tests, Ego browser.

## Global constraints

- No new training, remote GPU work, checkpoint changes, cap extension or backend changes.
- Keep `/demo`, `/workshop`, native journal and the presentation untouched.
- Preview, selection and animation never execute models. Only the existing explicit Run does.
- Preserve every failed/unfavorable result. Unmeasured slots stay unmeasured; no fabricated response map.
- Preserve draft and selected response separately. No hidden-draft Run and no stale image beside new scores.
- Test restored plans by loading compatible saved records; do not spend more inference just to test the interface.

## Design decision

Retaining only three generic tool buttons concealed important capabilities. Restore seven clearly named tools in one visible rail: Crop, Keep / Remove, Pixel Reveal, Region Scanner, Zoom Ladder, Tile Lab, Stress. Each operates on the same source and uses the same Run/Load control. Multi-input experiments get a numbered outcome strip with completed, missing and failed slots; selecting a completed slot loads that exact input and both answers. Tile editing is drag-to-swap with click-pair and keyboard alternatives. Inspector, branch calculator, pixel divider, source library, Response Reel and Whole study remain.

## Tasks

- [x] **1. Canonical declarations and saved restoration** — test-first canonical Keep/Remove, scan, zoom and tile declarations, exact controls, source identity and saved-input restoration.
- [x] **2. Direct image interactions** — shared rectangle, nine scanner zones, movable zoom focus, drag/click/keyboard tile swapping, unified Undo, exact integer boundaries and tiny-source guards.
- [x] **3. Connected controls and outcomes** — seven visible tools, same image/model cards, complete batch outcomes, failed/unmeasured states, no inference on navigation.
- [x] **4. Browser and regression verification** — 694 frontend tests (76 Flower Lab), actual saved batch/gesture/inspection flow, 1440×900 and 1280×720 visual checks, no new inference. See the dated handoff for evidence and limits.

No commit or push is included in this user request.

## docs/superpowers/plans/2026-11-03-flowers-coherent-release.md

# Flowers coherent release implementation plan

Requirements: `../specs/2026-11-03-flowers-coherent-release.md`.

1. [x] Read current handoffs, deck, guides and source findings; audit with existing owners.
2. [x] Freeze shared story, labels, scientific invariants, six-part demo route and non-overlapping ownership.
3. [x] Demo owner: red tests, fix five reproduced lifecycle/feedback issues, cohesive tool grouping/theme/readability; focused and full regressions.
4. [x] Deck owner: preserve 32 editable slides; update labels, six-part demo notes, centre-crop qualification and short scripts; render all and verify native package.
5. [x] Main: align team guide, demo step-by-step, Q&A and start page; include all four contrasts and screenshot cues.
6. [x] Main: browser-test complete flow with no state reset or automatic inference; repair issues with owner and repeat affected checks.
7. [x] Main: export six readable PDFs, review all pages and package small final deliverables.
8. [x] Reviewer: final scientific/cross-material and focused code review; resolve material findings.
9. [x] Main: verify live URL, package inventory, source preservation and handoff; leave demo open, report deliverables and honest human checks.

## Progress

- Baseline: current service generation16 survives independently of chat; actual journal105used/23remaining, no unresolved requests. No new inference in this release yet.
- Audit: current numerical findings/native diagrams correct. Correct A's historical centre-crop teacher wording and stale presenter routes; add fourth contrast to supporting guides.
- Audit: reproduced terminal external-request lock, false failed-record success announcement, saved-control count wording, tiny-image plan guidance and followed-class restoration gap.
- Final: all five fixes plus the browser-discovered delayed Whole study navigation issue are repaired and verified. 711 frontend, 11 dated deck, seven PDF and two route tests pass. All 32 slide and 46 reading-PDF pages reviewed; no new inference.
- Package: 45 members / 16,272,326 bytes, all read back and verified. Current handoff: `../../FLOWER_LAB_COHERENT_RELEASE_20261103.md`. Native PowerPoint editing, projector and timed human rehearsal remain explicit user checks.
- Handoff: current original A/B comparison left open in browser space 8; task finished once with p1 retained. Existing user spaces untouched. Final service and journal unchanged; package landing links pass and focused tracked diffs have no whitespace errors.

## docs/superpowers/plans/2026-11-04-flower-lab-composition.md

# Flower Lab composition refinement

**Goal:** Apply the revised Botanical Editorial deck’s visual hierarchy to the existing Flowers-only demo.

**Architecture:** Keep the established image editor and service untouched. Change the presentation of the existing paired answers, measured capture breakdown, and official-test outcomes in Flower Lab.

## Acceptance

- [x] At desktop width, A17 and B17 are aligned side by side. Pull apart is adjacent to the answers, before the optional score lens.
- [x] The submitted input and its exact selected bounds sit beside a contact sheet of nine actual details. The overview remains separately selectable. All ten selections are inspections, not predictions or runs.
- [x] Whole study shows corrections and regressions on one zero-based scale with the denominator and units. Four-contrast and interval disclosures stay source-bound.
- [x] Keep the seven tools, saved/live distinction, earlier workbench and Response Reel. No training, new inference during verification, service restart or presentation edit.

## Verification

1. Add rendering regressions to `apps/decision-playground/flower-lab-model.test.mjs` for card IDs/action order, capture groups and measured geometry, and outcome scale and counts. Run them before implementing.
2. Update `flower-lab.html`, `flower-lab-view.mjs` and `flower-lab.css` under `apps/decision-playground/`. Do not change request plans or source selection.
3. Run the full decision-playground Node tests and the Flower Lab route tests. In a separate browser workspace, verify the saved comparison, an exact Keep / Remove replay, crop selection, calculator reset, Reel, and Whole study. Compare service counters before and after.

**Verified:** 526 frontend and two route tests passed. Chromium checks at 1294 × 853 and 1280 × 720 exercised the route above, including keyboard capture selection and return focus. The study showed 86.82%, 91.21%, +4.40 pp, 1,182 corrections, 417 regressions and all four contrasts. Service counters remained at 105 used / 23 remaining and 91 Flower records, with zero unresolved. No physical projector or fresh inference was used.

## docs/superpowers/plans/2026-11-04-rehearsal-safe-route.md

# Rehearsal-safe route implementation plan

> **For agentic workers:** Execute inline with verification checkpoints. The user approved the preceding review's recommendation with “ok” and “do it”. No new design approval is needed.

**Goal:** Make the existing Flowers presentation easier to finish below 21 minutes and remove the two observed section-navigation delays.

**Architecture:** Preserve the accepted 32-slide design and scientific values. Shorten the tight narration, use the existing four-minute demonstration as the default, and synchronize all notes and reading documents to a 19:00 target. Section navigation is immediate, with content-reveal effects retained. Final inspection also corrects the single visible duration label on slide 30 from five to four minutes.

**Tech stack:** Existing browser JavaScript and node:test; Artifact Tool for PowerPoint note authoring; existing native-part preservation and PDF build helpers.

## Constraints

- Preserve the current worktree and unrelated changes. No commit or push requested.
- No new inference, training, model downloads, or GPU work.
- User-owned browser tabs and drafts remain untouched. Use one new test workspace.
- Keep editable charts, tables, diagrams, photos and source-note tails byte-identical. The only allowed slide-content change is the duration label on slide 30; its position and styling remain unchanged.
- The 21-minute limit covers presentation and demonstration; Q&A is separate.
- Timing remains an estimate until a human team rehearsal is completed.

## 1. Immediate, accessible section navigation

- [x] Add regression assertions to `apps/decision-playground/flower-lab-lifecycle.test.mjs`: Pull apart and Whole study use `behavior:'instant'` even when reduced motion is off; no model request occurs; delayed-study cancellation remains intact.
- [x] Run `node --test apps/decision-playground/flower-lab-lifecycle.test.mjs`; verify the two behavior assertions fail. Observed 36 passing and two expected failures before the fix.
- [x] In `apps/decision-playground/flower-lab.mjs`, replace the two section-navigation scroll options with `{block:'start',behavior:'instant'}`. Do not alter tool motion, model execution or result selection.
- [x] Run all `flower-lab-*.test.mjs` tests and browser checks in normal and reduced motion. All 109 tests pass; headings arrive at about 20px, receive focus, and preserve the record/class and allowance.

## 2. Synchronized 19-minute presentation route

- [x] Create a separate private build directory. Reuse the completed 20-minute source files, not its once-only execution markers.
- [x] Shorten tight narration while retaining scientific meaning. Fresh pronunciation-expanded timing widened the original list to slides 1, 2, 3, 5, 6, 10, 11, 15, 20, 23, 24, 25, 27 and 28. No slide now has less than three seconds spare at 110 words/minute.
- [x] Keep Member 1 at 0:00–6:30; Member 2 at 6:40–13:20; Member 3 starts 13:30. Use demo 14:00–18:00, conclusion 18:00–19:00. Hard return 19:40, hard finish 20:40.
- [x] Use exact original `3b25ac03` and Hide `7657a5ec` responses in the default demo. Keep is optional, not a required hunt through the Reel. Describe saved versus new execution accurately.
- [x] Update three member scripts, run sheet, demo guide, team guide and PowerPoint notes. Retain all source-note tails.
- [x] Count pronunciation-expanded words with separate operating time; test 95–110 words/minute with 3–5 seconds per non-demo slide. Slowest tested scenario is 20:14; all scenarios stay below 21 minutes, not a measured human rehearsal.
- [x] Finalize PowerPoint, inspect all 35 final reading-PDF pages and verify all 32 note/script mappings. The native preview has 31 pixel-identical pages; slide 30 changes only its duration label. All charts, tables, geometry and other visual parts remain identical.
- [x] Deliver a revised pack with checksum manifest; verify all 51 payloads in the 52-member archive after creation. Preserve the prior edition.

## 3. Final handoff

- [x] Record browser outcomes, timing estimates and limits. Task-owned browser workspace 10 closed; user tabs untouched. Private PowerPoint validation copy closed after native PDF export.
- [x] Prepare one verified package, editable deck, slide preview and separate sharing PDFs. Human rehearsal and projector checking remain explicitly outstanding.

Final handoff: [rehearsal edition](../flower_lab_iterations.md#docsflower_lab_rehearsal_handoff_20261104md).

## docs/superpowers/specs/2026-11-05-flower-lab-capture-comparison-design.md

# Flower Lab: compare what entered the models

The existing pixel divider compares two submitted photographs. The next action, Pull apart, should let the presenter trace that edit into the actual inputs consumed by both students. Keep the established presentation route and style.

- For a completed same-canvas edit and its compatible whole-image control, show the selected source rectangle and the exact saved 224 × 224 capture before and after the edit. Select Overview or any of the nine details without moving away from the pair.
- Compare corresponding RGB hashes only after the source, checkpoints, preprocessing, indices and bounds agree. Mark changed and unchanged views. For a successfully opened input, absent or non-aligning comparison data leaves the single-input inspector in place. A failed receipt read still preserves the previous result under the existing custody rules.
- Keep the input choice separate from the stored branch and final scores. Clicking a capture does not produce a per-crop prediction, request inference, or alter the recorded answers.
- Keep controls and both capture images visible together at the desktop rehearsal size. Use clear keyboard focus and text as well as color for selection/change status.

No native service, data, training, prepared presentation artifacts or demo timing changes.

## docs/superpowers/plans/2026-11-05-flower-lab-capture-comparison.md

# Flower Lab capture comparison implementation

**Goal:** Make the existing Overview → Detail 3 action reveal the recorded effect of the edit at model-input size, without adding a step or a model request.

- [x] Write failing pure pairing and inspector-render tests for matched captures, unchanged captures, and an incompatible control.
- [x] Bind the capture panel to the existing selected receipt and cached whole-image control. Update only the selected map and image pair on selection; retain the contact sheet, focus, and branch scores.
- [x] Check the Flower Lab test suite and rehearse the saved divider → Pull apart → Whole study route in an isolated desktop browser at 1280 × 720. Verify exact images, focus, no job submission, and no change to saved results or allowance.

## docs/superpowers/specs/2026-11-05-flower-lab-local-capacity-design.md

# Flower Lab: preserve the demo and add local practice capacity

The shared local journal is full at 128 terminal attempts. Add a bounded 32-input allowance to the same journal; retain the same URL, both checkpoints, uploads, earlier results, deck, and presentation route. Do not reset the counter, start a separate practice owner, or change the data, UI, native worker limit, or storage reserves. Only an explicit user Run may consume the added allowance.

Use the existing closed-maintenance path. An offline operator command checks the terminal closure and all Flower and Tomato custody, then atomically publishes a once-only 128→160 receipt that binds both nonempty histories and the previous extension. It never starts a server or model. The existing launch agent resumes normally and verifies the grant again. A plain resume cannot create a grant; repeating the operator command must not create more capacity. Before stopping the old owner, verify it is idle and hash its saved files; after resume, verify file identity, the three key results and the uploaded photo's Zoom Ladder plan without submitting it.

## docs/superpowers/plans/2026-11-05-flower-lab-local-capacity.md

# Flower Lab local capacity implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans for a handed-off implementation. Steps use checkboxes.

**Goal:** Restore new local runs, including Zoom Ladder on the existing upload, without changing any saved result.

**Architecture:** Add one closed-journal grant to the existing Workshop adapter. The grant binds the terminal IDs and intent/result bytes in both task directories and the predecessor/closure receipts. The normal service reads it; only a separate offline command can issue it.

**Tech stack:** Existing Python/pytest Workshop adapter, macOS launch agent, JavaScript draft planner.

## Global constraints

128 → 160 only. Preserve all prior files and keep localhost port 53800. No model submission, GPU, training, production UI or deck changes. Keep native and storage guards. Leave the user's browser state alone. No Git staging or publishing.

## Task 1: Closed journal grant

- [x] In `tests/presentation/test_workshop_tomato.py`, build a generated 114 Flowers + 14 Tomato terminal journal using the real adapter. Assert `Workshop(..., resume=True, grant_upload_capacity=True)` adds only `limit-extension-160.json`, never constructs an engine, and returns the same grant on a repeat. Normal resume exposes 32 new slots and verifies both histories; a wrong terminal count, missing closure or changed terminal receipt refuses the operation. Run the focused tests and verify the unsupported option is the initial failure.
- [x] In `tools/serve_counterexample_workshop.py`, add `--grant-upload-capacity` (closed resume only, incompatible with `--extend-limit`), a v3 receipt, and the read-back gate. Regular resume must read but never issue the grant. Test publication interruption and refusal of a non-mixed history. Re-run `tests/presentation/test_counterexample_workshop.py` and `tests/presentation/test_workshop_*.py`; review the diff before touching the running service.

## Task 2: Apply and verify locally

- [x] Read the current launch agent and `/workshop/state`; require 128 terminal attempts, zero remaining, and no worker. Record file and key-response hashes before changing the service.
- [x] Gracefully close that exact owner once. Check `closure-16.json` and listener absence. Run the offline grant with the existing archive, assets and workspace, then start the same registered launch agent once. If grant issuance fails with no marker, ordinary resume still serves the old results and cap.
- [x] Verify all existing payloads are byte-identical and HTTP reports `128/160`, 32 remaining and both models ready. Fetch the exact stage and upload receipts by GET, and run the existing pure Zoom planner against the uploaded source and fresh state. Verify it admits four new crops plus two reused input records without POSTing, and record the handoff.

## Observed handoff

Generation 16 closed cleanly with 128 terminal records. The offline grant published once; the existing launch agent resumed generation 17 at port 53800 with 128 used and 32 remaining. All 551 historical non-appending journal files (299,037,011 bytes) matched their preflight SHA-256 inventory; the two append-only log prefixes also matched. The two stage receipts, the uploaded whole-photo receipt, served Flower Lab assets, study data, stage kit, slide PDF and PowerPoint file were unchanged. The uploaded photo's five-scale Zoom Ladder offers **Run A17 + B17** (four new inputs, two saved inputs reused). No model ran during the handoff. 208 generated Python tests and 117 Flower Lab tests passed. No UI, deck, model, storage cap, launch agent definition, or Git publication change.

## docs/superpowers/plans/2026-11-06-flower-lab-startup-and-results.md

# Flower Lab: reliable startup and connected experiment results

Approved by the user: fix startup, keep the image and results together, and verify one real live experiment in the browser. Preserve the presentation and all existing scientific results. No training or GPU rental.

## Design

Keep the existing Flowers visual theme and all tools. Put a compact selectable outcome strip immediately below the active image for multi-input experiments. Selecting an outcome updates the exact saved input and both A17/B17 answers in place, without jumping up and down the page. Keep draft and completed-response attribution distinct. Restore startup through the existing private journal; never reset the allowance or replay a completed command. Provide an idempotent local opener with clear failure output, and graceful service closure for future explicit stops.

## Global constraints

- Existing linked worktree is dirty and user-owned; no Git staging, commit, reset or branch changes.
- Preserve saved model outputs, private journal, uploaded images and the 160-command grant.
- No changes to presentation, scripts, research metrics, trained weights or existing tools.
- Only Main may operate the real service, browser and native inference.
- One new explicit paired CPU input, using A17 and B17; existing controls may be loaded.
- No automatic inference, native retries, background training or cloud actions.

## Tasks

1. [x] UI: test-first compact batch strip inside the image column, stable selection/focus, no forced page scrolling; keep exact binding and every outcome. Owned files: flower-lab.html/.css/.mjs, flower-lab-view.mjs and focused tests.
2. [x] Startup: diagnose absent owner, validate terminal journal and inputs before any post-exit assessment; add tested single-owner opener and graceful SIGTERM handling; start existing journal once without limit change. Explicit idle stop/restart verified closure18 and generation19.
3. [x] Review task diffs and correct defects. Fresh final totals:559 frontend and224 related backend tests. UI follow-up review approves with no remaining findings; startup review has no blocking findings.
4. [x] Browser: isolated Ego space2; all seven tool gestures/entry states, both supplied uploads, library search, exact saved batch selection, keyboard focus/scroll, Pull apart, branch calculator, study return, reduced motion, replay and export. Visually inspected1440×900/1280×720; actual1000×720 draft/saved stage heights match. One real crop completed;450 prior files and final presentation package hash verified unchanged.
5. [x] Deliver app link, one-click opener, concise browser verification and live result. App remains locally available with no automatic experiment running. Delivery record: `docs/demo/FLOWER_LAB_STARTUP_AND_LIVE_CHECK_20261106.md`.

## Verification

Node built-in Flower Lab tests; Python generated journal/startup tests; actual browser at 1440×900 and 1280×720. Final completion requires observed native completed response, not a simulated or replayed test.

## docs/superpowers/plans/2026-11-07-flower-lab-opening.md

# Flower Lab: clearer opening example

User request: replace the recurring pink-flower opening with a better photograph and a more useful existing comparison.

## Decision and boundaries

Use the user's already-registered Bird of Paradise photograph when its exact bytes and a completed whole-image comparison are available. Its saved A17/B17 outputs differ clearly and it has five existing zoom levels. Label it as a selected demonstration example with an unknown reference label, not a representative benchmark or a verified improvement claim. Preserve the Flowers theme and every existing tool, photograph, result and draft. Do not change models, journals, capacity, presentation files or training.

Normal reopening resumes the saved workspace. A fresh workspace prefers this example. An explicit `#opening` link selects its saved whole-image result without deleting other drafts; consume the fragment so later reloads resume normally. A pending request takes precedence. Without this exact private upload and saved comparison, keep the existing safe fallback.

## Implementation and verification

This is one tightly coupled initialization/UI change, implemented in place in the existing isolated worktree.

1. Add failing unit/lifecycle tests for exact-byte selection, whole-image receipt availability, fresh opening, saved workspace priority, explicit opening, pending-work protection and honest labels.
2. Add a small pure opening-selection helper and integrate it into initialization, the photograph heading and photo chooser. No probabilities are hard-coded; fetch and validate existing receipts through the current path.
3. Run the complete Flower Lab and workshop frontend tests. Check syntax and review the diff.
4. In a new browser workspace, verify the new opening, both actual model answers, saved Zoom Ladder loading, resume behaviour, draft preservation and no new model requests. Leave the updated opening available for the user.

Status: complete. The fresh opening, explicit opening, safe fallback, resume priority and pending/loading guards are implemented. All 569 playground tests pass. Browser verification confirmed the exact whole-image A17/B17 answers, five saved zoom comparisons, preserved alternate-photo draft and selection after reload, explicit opening without losing that draft, and unchanged native record count/allowance.

## docs/superpowers/plans/2026-11-09-team-publication.md

# Current Flower Lab team publication implementation plan

> **For agentic workers:** Execute inline with superpowers:executing-plans. No replacement team, live service restart, new model execution or new training is needed.

**Goal:** Publish the existing completed Flower Lab source and current editable presentation material to the existing private oba00/leaflab repository so teammates can update their copies.

**Architecture:** Keep source, tests and compact authored records in the current team branch. Share the already-produced PPTX/PDF and Member 3 packet as private Release assets, not Git blobs. Preserve every existing demo journal, model and user tab.

**Tech Stack:** Git, GitHub CLI, existing Python/Node test environments and the project storage guard.

## Constraints

- Existing branch codex/team-demo-2026-10-26; no force push or main-branch merge.
- Git storage policy: 5 MiB changed blob, 20 MiB aggregate changes, 100 MiB tree, 1 GiB Git storage. No model, data archive, journal, cache or generated scratch tree in Git.
- No new training, inference, model downloads, service restart or replacement of the presentation files.
- Preserve the 32-slide source deck unchanged. The current Member 3 guide overrides its older rehearsal passage; it does not silently change speaker notes.
- Private repository/team distribution only, not public publication or a claim of fresh-machine native readiness.

## Tasks

- [x] Inventory candidate source and existing artifacts; run storage preflight. Exclude output/ and node_modules before exact-path staging. Scan candidate text for credentials without printing possible secrets.
- [x] Run the complete presenter/workshop frontend suite, focused backend/startup/storage checks and feature-transfer unit tests. Check the generated presenter entry, Python syntax and whitespace. Resolve actual failures before committing.
- [x] Update README and a current teammate guide: branch update, exact existing evidence release/hash, separate native asset boundary, tests, presentation release and Member 3 replacement instructions.
- [x] Stage the explicit reviewed source/test/document list. Run the mandatory staged storage/size gate; inspect staged names and diff. Commit and normal-push the existing branch, then compare remote and local commit IDs.
- [x] Create one private repository Release targeting that pushed commit. Upload existing PPTX/PDF, Member 1/2 scripts, team/Q&A material, font/license files and the latest Member 3 ZIP without modifying or repacking them. Read back asset byte counts/digests before publishing the draft.
- [x] Record the verified commit/release URLs and remaining human rehearsal/native-provisioning boundaries in status, next actions, contribution and weekly handoff records.

Source commit 7dbf9cf and tag were read back from GitHub. Published Release 438891786 has 21 assets / 18,463,569 bytes with matching stored SHA256 digests. Final publication-record commit/push synchronization is checked in the closing operation, rather than embedding that commit's own hash into itself.

Source changes in this task are publication documentation and generated-output exclusions, not a product redesign. No new product test is required for prose; existing source behavior is covered by the fresh suites above.

## docs/superpowers/plans/2026-11-10-local-runs-without-cumulative-cap.md

# Local runs without a cumulative cap

> Execute inline in this side conversation. Do not delegate, commit, push, or modify the parent conversation's presentation work.

**Goal:** Remove the artificial lifetime input quota from the local Flower Lab server while preserving every existing input and result.

**Architecture:** The local server explicitly selects `unlimited_local=True`; historical bounded adapters remain available for their existing tests. The native worker accepts `max_jobs=None` in that mode. State exposes `run_policy: local_unlimited` and null limit/remaining values, interpreted consistently by Flower Lab and the earlier workbench. Request identity, exact-result reuse, one active job, timeout, input validation, disk reserve, and durable receipts remain unchanged.

**Tech stack:** Existing Python HTTP adapter and native worker, browser ES modules, pytest, Node's test runner.

## Constraints

- No training, GPU rental, record deletion, history reset, model changes, or presentation changes.
- Preserve all completed and failed receipts and uploaded photographs.
- Restart only the exact local server after verified idle state and native closure.

## Implementation and verification

- [x] Add failing regression tests for uncapped workshop resume/admission, worker admission beyond 64 terminal jobs, and browser action/service capacity handling. Retain bounded-mode tests.
- [x] Implement the explicit local policy in `tools/serve_counterexample_workshop.py` and optional native cap in `src/leaflab/app/demo.py`.
- [x] Add shared capacity helpers in `apps/decision-playground/workshop-capacity.mjs`; update both interfaces' eligibility checks and quota labels, without changing scientific inputs or results.
- [x] Run focused tests, then the related Python and browser-module suites.
- [x] Verify the current journal inventory, gracefully close the idle owner, check its closure receipt, and resume the same owner through the existing local launcher.
- [x] In an isolated browser tab, verify the no-cap status and one new explicit real A17/B17 input. Check that all previous receipts remain byte-identical and completed responses stay attached to their exact input.
- [x] Report the observed result and preserved history. Do not clear any records.

## Executed verification

- 762 browser-module tests passed; 366 related Python tests passed. Newly added regression tests were observed failing before implementation.
- The idle 160-result owner closed cleanly with `closure-19.json` confirming `native_closed: true` and `commands: 160`. The existing launch service resumed the same journal without any model replay or configuration change.
- Live status now advertises `run_policy: local_unlimited`, `limit: null`, and `remaining: null`, while retaining actual usage counts.
- All 646 pre-existing JSON, input and PNG files were rehashed after restart and the live test: every size and SHA-256 remained unchanged. All 160 previous results remain completed.
- A real new 223 × 223 crop ran through the visible browser action: request `28cf3d2bc6e940a3be787125a675bb26`, source `images-4.jpeg`, oriented bounds `[112,112,335,335]`. Both students returned class 7 (bird of paradise): A17 top-class score 50.25%, B17 99.12%. These are uncalibrated exploratory scores, not new accuracy measurements.
- The native receipt confirms two student forwards and zero teacher forwards; its request and exact submitted image hash match the stored input. Usage increased from 160 to 161.
- Moving the Zoom Ladder focus on that upload produces a four-new-input plan with an enabled Run button and no quota warning. That additional plan was not run.
- Only the isolated verification browser workspace was closed. Existing user tabs, model weights, presentation files, prior scripts and saved study results were not edited. An already-open page needs reloading to load the updated interface modules.
- Source changes remain local and uncommitted; no GitHub operation was requested in this side conversation.

## docs/superpowers/plans/2026-11-12-desktop-flower-opening.md

# Desktop Bird of Paradise Opening Implementation Plan

**Goal:** Use the user's Desktop `bird-of-paradise.jpeg` as the fresh Flower Lab opening, without changing results, models, slides or active drafts.

**Architecture:** Reuse the existing exact-byte opening selector. The Desktop file is byte-identical to the registered `images-6.jpeg` upload: SHA256 `e36323bbaf48d7d3cee5723ac01b4d2f225215c8e83fa6eafbd89147a58ef7d4`, 679 × 452 pixels, 61,907 bytes. Point the opening selector at this hash; load its existing completed whole-image receipt. No duplicate image copy or inference is needed.

**Tech Stack:** Existing native JavaScript frontend, Node tests and the running local Flower Lab service.

## Constraints

- Resume existing tab work normally; explicit `#opening` selects the new opening without deleting drafts.
- Keep unknown reference labels, pending-request protection and unavailable-result fallback unchanged.
- Do not change the native registry, journal, PPT or scripts; preserve all other code edits.

## Implementation and verification

- [x] Update opening fixtures in `flower-lab-model.test.mjs` and `flower-lab-lifecycle.test.mjs` to the Desktop image hash; add rejection of the former default and filename-independent identity coverage.
- [x] Run the two test files before production changes and confirm failures identify the old opening selection. Six opening-related tests failed as expected; 107 passed.
- [x] Change only `OPENING_SHA` in `flower-lab-model.mjs` to the new hash.
- [x] Run the focused tests and the full playground test suite. Both commands exited 0; `git diff --check` passed.
- [x] In the separate browser verification workspace, check a fresh opening and explicit `#opening`, exact whole-image answers, saved Zoom Ladder loading and reload continuity. Compare journal count/digest before and after; do not submit model runs.

Baseline live journal: 199 Flowers rows; 213 total saved attempts. Flowers `(id,status)` digest: `4b69f5f4e8622fc7365368af70a7693e65553a322fbd41a678682145f1d77ead`.

Browser result: fresh opening displays the requested 679 × 452 photo with saved whole-image receipt `46e60058f31d4757bf71a12132bd4d38`: A17 Bird of Paradise 70.46%, B17 Bird of Paradise 99.69%. The old tab's selection survived reload; explicit `#opening` selected the new default. All five centred Zoom Ladder positions loaded existing results, including 20% 136 × 90 pixels (A17 97.86%, B17 99.49%). Journal count, used count and digest remained identical. User-owned demo tabs were not touched. Browser verification page kept at the new whole-image opening; no training, duplicate upload, native inference, PPT or script edits.
