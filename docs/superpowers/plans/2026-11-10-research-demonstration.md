# Research demonstration implementation plan

**Goal:** Turn the approved Flowers demo from a tool tour into an explanation of framing sensitivity, hidden branch disagreement and score stability.

**Architecture:** Keep Flower Lab, all seven tools, the Flowers theme, original photos, fixed A17/B17 models, native requests and retained results. Add a source-derived overview/detail/final comparison to the existing inspection renderer and explicit presets to the existing saved-score calculator. No new production module, backend, training, model download, GPU, quota or presentation change is required.

**Tech stack:** Existing native HTML, CSS and ES modules; Node generated-fixture tests; the existing local Flower Lab service; browser verification in one separate workspace; ReportLab rehearsal documents.

## Approved design and constraints

The user approved the proposed three-question research route with “show me the best, finish it” and is away. Do not pause for routine choices. This is not another theme redesign.

1. Framing: use the exact whole/80%/20% records on images-6.jpeg. Explain that closer is not monotonically better.
2. Inside the result: use the exact hidden-patch record. Show overview, pooled details and deployed final side by side. Explain that identical final labels can hide branch disagreement. Make this the centrepiece, not a 35-second detour.
3. Stress: compare intact and shuffled grids. A changes label; B retains its label but its score drops. Do not hide that decline.
4. Return to complete-test evidence for average performance, with both gains and harms. A selected upload is not an accuracy estimate or proof of the training mechanism.

The calculator recombines saved branch probabilities. Presets are 100% overview, recorded 50/50 and 100% pooled details. They must never submit a request, modify a receipt or alter the deployed output. Ties must be identified. Missing or incompatible branch data must not receive invented labels.

Existing isolation: codex/team-demo-2026-10-26 linked worktree. Existing unrelated/overlapping user changes are retained. Baseline: all 142 Flower Lab tests passed. Preserve a small before-copy of the four app files touched. No existing tabs are claimed or refreshed. No subagents are needed for this focused change.

## Task 1: Evidence-derived inspection

Files: apps/decision-playground/flower-lab-view.mjs and a new flower-lab-research.test.mjs.

- [x] Add failing generated-fixture tests: asymmetric branch agreement, reversed A/B result, ties, malformed branches, escaped class names, and no receipt mutation.
- [x] Add branchEvidence(row, names), deriving endpoints through the existing branchBalance validation, not a second calculation or stored-case condition.
- [x] Add branchEvidenceMarkup(row, names): large, aligned overview / pooled details / deployed final columns, explicit agreement states and one conditional takeaway. Keep all ten exact captures and existing fallback states.
- [x] Place this comparison before the capture contact sheet in inspection, preserving the current input-selection behaviour.
- [x] Add a compact result-level invitation to inspect internal disagreement only when actual compatible data establishes it.
- [x] Verify generated tests and all existing Flower Lab tests.

## Task 2: Explainable saved-score interaction

Files: flower-lab-view.mjs, flower-lab.mjs, flower-lab.css, flower-lab.html, flower-lab-lifecycle.test.mjs.

- [x] Write failing tests for three calculator presets, selected state, preserving main cards/receipts/draft, no new request, and reset on another record.
- [x] Render Overview only / Deployed 50-50 / Details only buttons, with aria-pressed, keyboard operation, explicit calculated status and a conditional explanation of label changes.
- [x] Route presets through existing branchBalance and update the slider/preset selection consistently. Preserve the slider and existing Reset control.
- [x] Give the inspection a question-led heading and direct actions to input inspection and calculator. Buttons are buttons; explanatory labels are not disguised controls.
- [x] Style within current ivory/forest/lilac tokens. Readable type, responsive containment, stable axis/values and reduced-motion parity. Do not draw a fake network or animate reported numbers.
- [x] Run regressions, syntax and route tests.

## Task 3: Browser and presenter handoff

- [x] Use one new browser workspace; retain the user's tabs and drafts untouched. Read actual service status before any possible recovery.
- [x] Load exact existing images-6 results; verify whole/80%/20%, hidden patch, branch agreement, calculator endpoints, 50/50 restoration, capture selection, tile control/shuffle and Whole study.
- [x] Check keyboard activation, fresh photo/record reset, draft persistence, 1280 and 1600 desktop layouts and reduced motion. No fresh model request is necessary.
- [x] Record before/after journal counts, native result bindings and the unchanged PPTX SHA256. Screenshot actual implemented states.
- [x] Deliver a new guide and natural Member 3 script with the current 41-slide cues (38 to browser, 40 return). Keep the 4:30 browser budget inside a 20-minute team target; human timing remains unmeasured.
- [x] Render and inspect every final PDF page. Package only useful documents, the source photo, screenshots and compact verification; no models, duplicate caches or experiment trees.

## Review gates

No hardcoded case-specific win claims. No implication that class scores are calibrated confidence. No inference from selecting an input or a calculator preset. No modification to training weights, fused deployment probabilities, source labels, scientific results, other scripts, presentation visuals or saved journal files. Preserve prior guides as historical, not as the current route.

## Completed handoff

All 584 interface tests and both Python route tests passed. Browser verification kept the journal count at 172, with zero new model requests. An internal read-only AI review found no remaining Critical/Important issue after a tied-output wording correction; both minor coverage suggestions were implemented. This is not independent human/scientific acceptance.

The new browser workspace 3 was kept on the implemented comparison, without touching the user's existing tabs. Seven useful screenshots were retained; transient animation frames were omitted. The clear matrix screenshot predates the final same-class arithmetic beneath it, so that boundary is stated in the handoff. The unchanged full-study view is retained from the earlier same-day screenshot and rechecked numerically. The exact native branch trace binds the added arithmetic.

Download handoff: /Users/virayatta/Downloads/LeafLab_Research_Demo_2026-11-10.zip, 5,411,742 bytes, SHA256 3cc0f099e892ace66bdc3b80d5f994b44112efe67c70538b2ee2b5c3ee5b11fd. It contains a ten-page action guide, three-page natural Member 3 script (412 words; 293 browser words), editable text, seven screenshots, source photo, result key and compact checks. All thirteen PDF pages were rendered and visually inspected; byte/member/SHA/strict-JSON ZIP readbacks passed. No models or duplicate experiment archives are packaged.

Presentation unchanged: SHA256 f647eb90ea0e50b40b87cd0ecd714f8da5b7fdb23d2fe05266b5ec8e25d4be54. No new training, model download, extraction, inference, GPU rental, quota change, push or merge. Existing worktree and user changes are preserved. Human stopwatch rehearsal and physical-projector checks remain outside automated verification.
