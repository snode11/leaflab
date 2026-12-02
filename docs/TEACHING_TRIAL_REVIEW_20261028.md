# A-089 — Teaching Trial combined implementation/evidence review

28 October 2026 · `[Member C] — Evaluation and Reproducibility` → Main Supervisor.

## Outcome

**ACCEPT — Critical 0 / Important 0 / Minor 0.** No actionable implementation,
source-authority or scientific-framing defect found in the bounded current
candidate, including Main's compact Teach/header-picker and result-first Tomato
deltas. This accepts this internal source review, not scientific performance,
independent human approval or completion of the remaining integrated/browser gates.

Review checkout, explicitly used throughout:
`/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification`.
The canonical checkout was not the review target. Existing untracked Light Table
files were treated as prior work, not presumed entirely new changes.

## Checks and concrete evidence

- **Private retained authority stays private.**
  [teaching-data.ts:17](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/apps/contact/src/light-table/teaching-data.ts:17)
  constructs its own `LiveSession` with a throwing live API, calls only the
  existing `openRetainedExample('flowers', ...)`, forces GET/same-origin reads,
  and bounds timeout/abort. The unchanged `walk/assets.ts` path authenticates
  the existing bundled text's bytes/hash before `admitRetained`. No global user
  session, replacement evidence tree or loosened lookup is introduced. Failed
  re-reads retain the last admitted example; current/abort guards discard late
  component updates. This is source inspection, not a new payload-pin audit.
- **Method and picture limits are accurate.**
  [FlowersTeaching.tsx:38](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/apps/contact/src/light-table/FlowersTeaching.tsx:38)
  and its formula/global/cards/source sections retain global-target supervision
  at the final fused answer in both A/B; B alone adds `.25 V` for all ten views.
  Historical B/17 student captures are expressly not paired A/B image results or
  official-test photographs. Teacher-side pixels are repeatedly labelled a
  student-capture illustration, not unavailable actual 448×448 teacher pixels.
  There are no tile predictions, saliency or calibrated-confidence claims.
- **The final opening-picker delta preserves authority.**
  [FlowersTeaching.tsx:55](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/apps/contact/src/light-table/FlowersTeaching.tsx:55)
  selects the same indices 0–9 through the existing controlled `selectView`, is
  disabled until an example exists, retains recipe selection and has an explicit
  accessible label/focus style. `teaching.css:78–109` compacts/reorders only
  presentation: global→fused remains above both cards; formula/provenance remain
  available below. The added regression checks all ten options, controlled index
  change and unchanged source data. Actual opening-fold success remains Main's
  browser/Presentation check, not a claim from static CSS inspection.
- **Sorting/scrubbing cannot become a new result.**
  [FlowersMap.tsx:23](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/apps/contact/src/light-table/FlowersMap.tsx:23)
  validates additive optional presentation keys; sorting copies the class array,
  orders by signed change with ID ties, and keeps original keyed class objects.
  Selection/keyboard navigation use class identity and the displayed order, not
  a substituted array index. Only `aria-hidden` recall meters consume scrub
  interpolation. Measured endpoints/deltas, all 102 classes, three seed rows,
  counts and intervals remain fixed; intermediate positions explicitly say
  “Visual transition—not an intermediate result.” All four recipe means, losing
  class 2, class 20's one correction/one regression and unresolved C−D remain.
- **New motion is finite and intent-bound.**
  [flowers-map-motion.ts:20](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/apps/contact/src/light-table/flowers-map-motion.ts:20)
  moves final keyed nodes with finite FLIP transforms and revision ownership;
  cancellation covers replacement, trusted input, visibility/size changes,
  reduced-motion preferences and cleanup. Stale completion cannot settle a newer
  ticket or steal another control's focus. `FlowersMap.tsx:132–153` consumes a
  prepared matching reorder intent, without queued replay from source readiness.
  `FlowersTeaching.tsx:118–149` provides finite cancellable emphasis and records
  intents even when data are absent, preventing delayed source-arrival replay.
  No scientific number, confidence, training progress or checkpoint is animated.
- **Legacy notes and honest Tomato reveal remain intact.**
  `state.ts:2–35` retains the v1 storage/export schema, named tools/selections and
  earlier observations while adding Teaching. Direct Flowers links still resolve
  Compare; fresh entry is Tomato. `microscope-model.ts:9–17` accepts absent new
  keys; `DecisionMicroscope.tsx:106` keeps absent legacy `revealed` and
  `weightingOpen` true. New defaults ask an optional expectation, including
  “Reveal without guessing”; changing it/reveal does not alter saved vectors.
  Same-class recorded scores remain distinct from hypothetical weighting.
  `microscope.css:29` puts the actual result beside the specimen after reveal,
  with optional weighting below; new selections collapse it, legacy selections
  retain it. The existing shell's important `[hidden]` rule protects reveal
  visibility despite component display rules. Crop-truth/illustration limitations,
  all six saved outcomes and separate research/adaptive routes remain available.

## Verification and provenance

Authoritative implementation scope: the approved
`docs/superpowers/specs/2026-10-28-teaching-trial-design.md` and corresponding
plan, named current source/CSS files, affected teaching/Flowers/microscope/
shell/state/navigation tests, and narrow unchanged retained-admission dependencies.
A-088 `FlowersStudyResult.tsx` is unchanged prior work; no final-result science,
F−C negative analysis, source payload, checkpoint or experiment was reopened.

Fresh reviewer spot check, from this checkout's `apps/contact`:

```sh
TSX_DISABLE_CACHE=1 node --import tsx --test \
  tests/light-table-state.test.ts tests/light-table-navigation.test.ts
```

**12 passed, 0 failed**, 124.205541 ms reported test duration. These checks use
presentation metadata only and cover independent selections, new journey/routes,
legacy notes, exact restoration, immutable snapshots and unsafe-state refusal.
No image/model payload was loaded by this spot check.

Other verification is attributed, not independently replayed: Main reports the
latest opening-picker RED→GREEN, Teaching **9/9**, combined affected **35/35**,
and pre-picker integrated **943/943**, typecheck/build/size gate passing. Earlier
owner/core/shell counts overlap these and are not added. Final inclusive full run,
actual isolated-browser/read-only checks and Presentation capture review remain
with Main/Presentation. This review did not operate a browser, inspect captures,
build, rerun the full suite or certify visual/assistive-technology completeness.

## Scope, limitations, rubric and handoff

Only `docs/TEACHING_TRIAL_REVIEW_20261028.md` was created. The 32 KiB report-write
estimate passed `python3 tools/storage_guard.py --preflight --incoming-bytes 32768`.
No implementation/test edit, Git mutation, source-tree/asset copy, scientific
audit, model/native/inference/training action, provider/SSH access or new agent
was performed. No old custody or scientific-result verification was repeated.

Assumptions: the existing pinned retained adapters and completed-study authority
remain the accepted sources; private local read/browser/runtime setup is Main's
responsibility. Loss coefficients/units were checked against the approved A-089
contract, not reconstructed by a new native run. Unknown biological dependence,
conditional fitted-seed uncertainty, absent official-test photographs and limited
Tomato illustrations are not resolved by an interactive explanation.

Affected rubric: implementation coherence, faithful research explanation,
evaluation/reproducibility communication, demo/viva usability and academic
integrity. No score, scientific promotion, clinical reliability or institutional
approval follows from this review. The UI/verification checklists guided the
accessibility, exact-value and evidence-attribution checks; they caused no source
or design changes.

Self-review: separated measured data from visual operators, old state from fresh
defaults, private retained reads from live authority, and source acceptance from
pending rendered/human gates. Included the final picker/layout delta in this one
combined review; no extra routine review cycle is requested.

Next: **Main Supervisor** integrates this bounded ACCEPT with the final full /
typecheck/build/browser evidence and Presentation review, resolves any actual
render findings, and provides the user-facing handoff. No direct Initiator
contact or independent human/scientific approval is implied.
