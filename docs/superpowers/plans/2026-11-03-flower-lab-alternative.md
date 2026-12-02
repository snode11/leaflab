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
