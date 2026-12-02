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
