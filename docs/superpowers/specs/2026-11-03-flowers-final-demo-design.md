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
