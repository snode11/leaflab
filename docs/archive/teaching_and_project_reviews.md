# Teaching Trial Reviews, Project Walkthrough, and Rubric Matrix Archive

Dated teaching trial reviews, presenter demo review, project team walkthrough handoff, and the 2 November FYP-1 rubric matrix previously at `docs/` root.

Merged from **5** original documents (verbatim full text preserved under each original path).

## Contents

- [`docs/FINAL_PRESENTER_DEMO_REVIEW_20261028.md`](#docsfinal_presenter_demo_review_20261028md)
- [`docs/TEACHING_TRIAL_PRESENTATION_REVIEW_20261028.md`](#docsteaching_trial_presentation_review_20261028md)
- [`docs/TEACHING_TRIAL_REVIEW_20261028.md`](#docsteaching_trial_review_20261028md)
- [`docs/PROJECT_TEAM_WALKTHROUGH_20261031.md`](#docsproject_team_walkthrough_20261031md)
- [`docs/rubric_matrix.md`](#docsrubric_matrixmd)

---
## docs/FINAL_PRESENTER_DEMO_REVIEW_20261028.md

# External presenter workbench review — 28 October 2026

## Decision boundary

Main reviewed the user's new external-expert demo, not an instruction to replace
the existing application. The connected saved-evidence flow is worth retaining.
It passed the operated route below. This is not human product acceptance, a
fresh model evaluation, a verified live deployment or a complete-package sign-off.
The app and its existing user workspaces/results were not changed by this review.

Source: `/Users/virayatta/Downloads/LeafLab_Final_Presenter_Demo_2026-10-28.zip`.
Also read the supplied presenter script, run of show and pasted expert handoff.

## Delivery problem

The local ZIP is 41,455,543 bytes, SHA-256
`af961fc29215691fb7fec6c56a9827915c1de14c6fd2c8a03c0e0b4dc4f355f2`.
Python's ZIP reader rejects it: the central directory/end record is absent.
The file ends exactly after a local member, rather than forming a complete ZIP.
This finding concerns the local delivered copy; the upstream original was not
available for comparison. The supplied library link required sign-in in the
separate review browser, so no replacement download was obtained.

Main recovered 1,196 complete local members, 65,837,678 expanded bytes, validating
every recovered length and CRC. No original archive bytes were rewritten.
All 131 presenter-manifest files, 9,478,920 bytes, are present and match their
declared SHA-256/size. The original retained manifest names 1,338 paths; 287 are
absent from recovered material. Some original-packet exclusions may be
intentional, so not every absent path is attributed to truncation. Full original
source/tool/transport preservation is not verified. Obtain and verify a complete
download before declaring the full engineering handoff delivered.

## What Main actually operated

Ran the supplied standard-library launcher on a separate loopback port with
saved replay only. No installed model, teacher, training job or GPU was used.
Browser testing used one new Ego workspace, 24. Existing user demo workspaces
were not claimed, navigated, refreshed or closed.

| Check | Observed result |
| --- | --- |
| Fresh opening | Tomato T013 original, Early blight 48.06%, source label Leaf mold, saved-replay status. |
| Try close view | Exact crop [180,180,440,400], Late blight 50.01%, Early blight 49.98%; explicit source-label disagreement. The image and its own result changed together. |
| Flowers → Compare students | #74: A17 hard-leaved pocket orchid 49.31%, B17 passion flower 46.07%; only B matches the dataset label. |
| Regression | #4: A17 passion flower 91.71%, B17 great masterwort 53.70%; no stale #74 result. |
| Whole study → Back to photo | Correct macro means, interval and 1,182/417 seed–photo counts; returned to #4, both answers and the opener's focus. |
| Third example | #254: Siam tulip versus water lily, with its correct bound scores and image. |
| Both drag alternatives | Tomato region → result selected the saved crop; Flowers image → result revealed its actual saved pair. |
| Keyboard | Reset and rapid 2→3→1→2 ended on the correct regression photo and results. |
| Reduced motion | Result animation became `none`; selected image/results stayed unchanged. |
| Hover | Crop-frame background remained transparent; the earlier opaque-white crop-cover symptom was not observed in this workbench. |
| Missing image | Withheld only the task-created close-crop copy, reloaded and selected it. The original photograph/result remained, with an explicit error. Restored exact bytes; retry succeeded. |
| Export | Downloaded #4's binding; task, mode, image and complete record exactly match the source projection. |
| Native unavailable | Run button disabled; explicit portable-review explanation; the existing completed result remained. No fake inference or implicit replay substitution. |
| 1280×800 and 1440×1000 | Exact browser viewport checks, no document overflow or broken visible images. Screenshots inspected. Not a physical-projector test. |
| Preserved research | Old Flowers comparison opened in a separate review tab. Old Tomato microscope loaded on loopback with secure context/WebCrypto available. Main workbench selection survived. |

Evidence: `outputs/final_demo/reviews/20261028-presenter/` contains seven actual
browser screenshots and the checked regression export, approximately 3.2 MiB.
The images are QA captures, not generated design boards.

## Source checks

- All 113 displayed assets equal the exact supplied original bytes or exact
  base64-decoded source bytes. No replacement photography was generated.
- All six Flowers 102-class prediction vectors, the three input hashes and
  source labels match the retained native example checks.
- All 1,599 unique correction/regression identities exactly match the retained
  B−A records: 1,182 corrections and 417 regressions.
- Selected CPU demonstration outputs remain distinct from the three-seed,
  6,149-photo official-test aggregate. Scores remain uncalibrated.
- `node --check` passes for the workbench and native client.
- The additive native patch passes `git apply --check` against the current
  checkout. It was not applied. Fresh native inference was not executed.

## Focused improvements before freezing the presentation

1. Keep this connected image-first composition and the existing Flowers theme.
   Do not replace it with another dashboard or rebuild the research story again.
2. Shorten the Tomato opening from the scripted 1:25 to approximately 30–45
   seconds. Show the source-label mismatch and near tie, then reach the Flowers
   correction sooner. Do not hide the failure or fill five minutes with pauses.
3. Enlarge prediction/score and match/mismatch text for projection. At the
   tested desktop sizes the photo is dominant but the decisive badges and raw
   score captions are small. Physical back-row readability remains untested.
4. Motion is currently a restrained 280-ms fade/5-pixel result entrance. A
   focused crop-to-result transition and linked emphasis on the changed answer
   could strengthen the demonstration. Keep exact values immediate and fixed;
   do not invent computation, animated evidence or a free-cropping capability.
5. Saved replay is a valid dependable route. If fresh own-photo inference is
   required, integrate and test the existing admitted CPU runtime separately.
   This requires no new training or GPU rental; the portable ZIP alone does not
   supply it. Keep the prior app/default and unsaved results intact.
6. Once the demo is agreed, remap its run of show to the latest 34-main/six-backup
   slide concept deck. The new run sheet still targets the older 24-main/six-
   backup outline. Do not silently discard the expanded method explanation.

No measured Tomato reliability improvement, new model gain, unknown-input
rejection or training requirement follows from these UI changes. The proposed
abstention experiment is a separate unexecuted proposal, not a present capability.

## Preview and handoff

Review-only preview: <http://127.0.0.1:56879/>. Supplied launcher session 2147,
working directory
`/var/folders/1h/k4h_t13j3h38yjt8kdhwc9g40000gn/T/leaflab-final-presenter-review-vc441kpu`.
Review workspace24 was finished exactly once, keeping only result pagep1 for the
user, reset to Tomato/Original with its image loaded. It is now user-owned; do
not claim or operate it without a new user request. The auxiliary tab was closed.
This one approximately 66-MB expanded copy supports the active preview; it is not
a second canonical research/model backup. Remove it after its preview is stopped
and a complete accepted replacement is available. Do not delete it while served.

Next: user review of the separate preview, complete archive receipt, targeted
integration/polish if requested, then presentation production/rehearsal. No app
replacement, inference, training, provider operation, owner wake, commit, push
or public upload was performed during this review.

## docs/TEACHING_TRIAL_PRESENTATION_REVIEW_20261028.md

# A-089 — Teaching Trial presentation review, 28 October 2026

**ACCEPT — Critical 0 / Important 0 / Minor 0.** No actionable presentation revision within the reviewed scope.

Reviewer: [Support Supervisor] — Presentation, Demo and Viva. One combined internal AI presentation/visual review, not independent scientific validation, full browser acceptance, human rehearsal or institutional approval.

## Authority and evidence

Workspace: `/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification`.

Read the canonical project `AGENTS.md` (none is present in this publisher checkout), role contract, presentation/rubric checklists, and the [approved A-089 design](superpowers/demo_and_teaching_workbench.md#docssuperpowersspecs2026-10-28-teaching-trial-designmd). Used the existing-UI guidance for this desktop review, without generating a new design system. The completed ZIP intake and Main-reported C source ACCEPT C0/I0/M0 are prior evidence, not repeated or independently certified here; P did not open, extract or copy the archive.

Actually viewed these supplied browser PNGs under `/Users/virayatta/Library/Application Support/LeafLab-TeachingTrial-20261028/qa/`:

- `teaching-1440.png`: 1440 × 900.
- `teaching-1280.png`, `tomato-revealed.png`, `compare-opening.png`: 1280 × 800 each.

Read `apps/contact/src/light-table/LightTable.tsx`, `FlowersTeaching.tsx`, `FlowersMap.tsx`, their three stylesheets, and the directly relevant study-result, state, reveal and motion source. No browser, tests, build, model, provider/SSH action, Git command or new agent was operated by P.

## Findings

- **Coherent connected demo.** The same ivory/forest/lilac/terracotta shell carries Inspect / Tomato → Teach / Flowers → Compare / Flowers. Tomato remains the fresh entry; Background and older research routes remain optional in Explore. Continue actions connect the stages rather than launching a separate prototype (`LightTable.tsx:50–70`; `state.ts:16–24`).
- **Meaningful method controls, not simulated training.** A/B changes the teaching illustration. The global target → final fused answer stays present in both; B visibly adds the matched-view connection for all ten inputs. The recipe buttons and captured-region selector have distinct jobs. “Illustration only—not training or a checkpoint change” and historical B/17/non-test provenance appear above the diagram. Exact notation and limitations remain below it (`FlowersTeaching.tsx:45–62`, `:68–111`).
- **Truthful pictures and viewability.** At 1440 × 900, both full square captures are contained in their planes, with no opaque white overlay. Teacher-side wording explicitly identifies a same-region illustration using student pixels, not unavailable actual teacher captures; the student card disclaims per-view predictions. At 1280 × 800, the lower image/caption area is below the workspace fold, consistent with the approved scroll design—not evidence of an image crop. Main's scroll check, not this static frame, establishes access to that lower content (`FlowersTeaching.tsx:73–110`; `teaching.css:98–109`).
- **Crop change is not correctness.** The revealed Tomato frame prominently says a changed answer is not proof of correction, retains the whole-photograph reference and missing crop truth, and shows recorded original/selected outputs. Source retains “Reveal without guessing” and separates optional hypothetical weighting from the saved result (`DecisionMicroscope.tsx:106–157`).
- **Large results preserve the comparison's grain.** The opening comparison clearly displays A 86.82%, B 91.21%, C 91.69%, D 91.51%, alongside the primary +4.40 pp and uncertainty. These are labelled three fitted-seed means, not an ensemble. Corrections and regressions are visible, with 18,447 seed–photograph outcomes distinguished from independent photographs and the macro-recall denominator (`FlowersStudyResult.tsx:13–37`). No new result was recomputed for this review.
- **No selective/default or intermediate-result claim.** Source retains all 102 classes and four contrasts; default comparison is B−A / class 0 / ID order, not the largest gain. Signed-change sorting is explicit and source-stable. Losses, zeroes, regression records and the unresolved C−D interpretation remain available. Scrubbing changes only decorative recall meters; fixed numeric endpoints, deltas, counts and intervals do not interpolate. Intermediate positions are expressly labelled visual transitions (`FlowersMap.tsx:9–33`, `:89–120`). The supplied opening screenshot does not itself show every below-fold class or transition.
- **Accessibility and motion intent are present.** Native controls, pressed/selected semantics, keyboard alternatives, descriptive image alternatives and visible focus styles are provided. Correspondence/reorder effects are finite and cancellable; system/manual reduced-motion paths retain the final information. These are source-level observations, not a P-operated keyboard, assistive-technology or reduced-motion pass (`FlowersTeaching.tsx:18–30`, `:48–56`, `:89–104`, `:118–149`; `flowers-map-motion.ts:18–61`).

## Bounded Main delta in this same review

Main's ongoing flow found Tomato's Keep observation inside the collapsed optional weighting. P checked the corrected source: its single action is now in the revealed recorded-result card, outside that optional section (`DecisionMicroscope.tsx:140–154`). The note leads with recorded original → selected labels, then explicitly identifies hypothetical weighting and says it does not change the recorded answer (`microscope-model.ts:65–69`). This preserves a clear next action without requiring use of the hypothetical tool. Main reports its new regression is green; P did not run it. The Tomato PNG listed above was inspected before this final relocation; Main's rebuilt replacement and final click/visibility checks are not certified by this source-only delta check. The scoped ACCEPT and remaining C0/I0/M0 are unchanged; no second review cycle is requested.

## Boundaries, rubric and handoff

Main is still checking the actual sorting/scrub flow, exact-record return, observation restore/export, refresh, keyboard and reduced motion. P does not certify those outcomes, request another review cycle, or override C's technical review. Source/result authenticity is inherited from the accepted records, not re-audited. Physical projection, native zoom, full assistive-technology use, human speaking ownership and rehearsal remain unverified.

Rubric impact: Prototype Presentation, Prototype Demo, Presentation, Q&A Performance, Demo / Implementation Efforts and Experimental Results & Discussion. The increment supports explaining the method, distinguishing illustration from experiment, reporting gains with harms, and tracing saved evidence. It does not establish novelty, generalization, a grade or institutional acceptance.

Files changed by P: **this review only**. Self-review: all four supplied frames inspected; source versus observed versus Main-owned checks separated; no invented teacher/test photographs, intermediate measurements or human approvals asserted; no source/asset/scientific mutation. Next handoff: **P → Main Supervisor** to integrate this acceptance with Main's completed browser evidence and final handback. No further presentation revision requested.

## docs/TEACHING_TRIAL_REVIEW_20261028.md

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

## docs/PROJECT_TEAM_WALKTHROUGH_20261031.md

# Complete project walkthrough for the LeafLab team

31 October 2026. This handbook answers the request for a clear, step-by-step explanation of the whole project. It supplements the presentation and member scripts; it does not change the demo, deck, models or results.

## Simplified Chinese illustrated edition

[简体中文 PDF](</Users/virayatta/Library/Application Support/LeafLab-Team-Guide-20261031/output/LeafLab_Complete_Project_Walkthrough_Illustrated_Chinese_2026-10-31.pdf>) — 26 pages, 2,767,765 bytes; SHA256 `5271ad37d94b248bd7061867792c72bb8de6c7d2383e708c1e595a738a713939`.

[可编辑中文 Word](</Users/virayatta/Library/Application Support/LeafLab-Team-Guide-20261031/output/LeafLab_Complete_Project_Walkthrough_Illustrated_Chinese_2026-10-31.docx>) — 1,482,129 bytes; SHA256 `b65687e17921d27fca33fa1c52e40b4821b07030a6c9093e18e08ed0dace6dea`.

The complete Simplified Chinese edition translates the prose, all eight tables, eight diagram labels/captions/alternative descriptions, 40 glossary terms, 15 practice questions and all 38 catalogue entries. All 18 chapters, four appendices, research values, interpretation boundaries and 28 exact source paths are retained. Proper model names, recipe identifiers and source identities remain traceable. Text and tables are native editable Word content; the diagram images retain small editable SVG sources.

All 26 pages were visually inspected. Final pages 1, 13, 16, 17 and 20 were inspected after numeric-line and pagination refinements; the other 21 pages match the inspected revision byte-for-byte. The PDF embeds its Chinese fonts and permits text search/copy. Complete paragraph/table coverage, numeric-literal readback, figure/caption placement, unchanged diagram topology and final-copy hashes pass. The accessibility audit reports zero findings. Native Word editing and independent teammate comprehension remain human checks, not claimed acceptance.

Private records are `chinese/translation-map-and-check.json`, `chinese/verification.json`, `chinese/a11y.json` and `chinese/cleanup.json` under the guide workspace. Helpers are `tools/walkthrough_zh_text_20261031.py`, `tools/build_chinese_walkthrough_20261031.py` and `tools/verify_chinese_walkthrough_20261031.py`. Regenerate temporary renders with the retained task-local `chinese/fontconfig.conf`; the bundled converter needs that explicit font configuration to read the Mac Chinese fonts.

158 regenerable task files / 78,760,635 bytes were removed after final copy verification: temporary page and embedded-asset PNGs, preview PDFs, duplicate build Word and task-local font caches/aliases. Final Chinese Word/PDF, small SVGs and proof records remain. All English editions, user fonts, research evidence, demo and PPT are unchanged. No training, inference, browser/GPU/provider operation, agent wake, commit or publication occurred.

## Current illustrated team edition

[Shareable illustrated PDF](</Users/virayatta/Library/Application Support/LeafLab-Team-Guide-20261031/output/LeafLab_Complete_Project_Walkthrough_Illustrated_2026-10-31.pdf>) — 26 pages, 1,804,622 bytes; SHA256 `c33adff2817406ca824e0824e47923fe8566c45581043dbc5726b2d9a5a76704`.

[Illustrated Word guide](</Users/virayatta/Library/Application Support/LeafLab-Team-Guide-20261031/output/LeafLab_Complete_Project_Walkthrough_Illustrated_2026-10-31.docx>) — 1,345,277 bytes; SHA256 `ad21bfb2c7ded86c87f449cfee894f0e075d318929935578a9e7b866cc0b3e3d`.

Eight diagrams explain training versus prediction, the early decisions, the ten-view model, A/B/C/D inheritance, fair evaluation, the main-result conclusions, follow-up decisions and Tomato's forced three-category answer. All 366 original paragraphs and eight native tables are retained unchanged. The text and tables remain editable. The schematics are high-resolution inline images with meaningful alternative text; their small editable SVG sources remain in the private guide workspace.

All 26 pages were inspected. After the final graphic polish, pages 3 and 13 were inspected again; the other 24 pages are byte-identical to the fully inspected revision. Diagram endpoints, no unrelated-node crossings, one shared encoder, attention-from-features, pooling-before-softmax and both C/D inheriting B pass checks. All captions stay with their figures, the data table is whole, final file readback passes, and the accessibility audit reports zero findings. These checks are not independent scientific or human acceptance.

Private proof: `illustrated/build-verification.json`, `illustrated/verification.json` and `illustrated/cleanup.json` under the existing guide workspace. Source helpers: `tools/illustrate_project_walkthrough_20261031.py` and `tools/verify_illustrated_walkthrough_20261031.py`. Re-render temporary pages before repeating the full visual verification.

91 regenerable task files / 39,909,757 bytes were removed after verification: temporary page and asset PNGs, three render PDFs and the duplicate build Word file. The two illustrated deliverables, eight small SVGs and compact verification records remain. The earlier delivered text-only Word/PDF, all research sources, demo and PPT are unchanged. No inference, training, GPU work, agent wake or publication occurred.

## Original text only edition

[Editable team handbook](</Users/virayatta/Library/Application Support/LeafLab-Team-Guide-20261031/output/LeafLab_Complete_Project_Walkthrough_2026-10-31.docx>)

[Shareable PDF](</Users/virayatta/Library/Application Support/LeafLab-Team-Guide-20261031/output/LeafLab_Complete_Project_Walkthrough_2026-10-31.pdf>) — the same 22-page rendered layout, with selectable text. 344,205 bytes; SHA256 `48deae8726fa212567118d225a43fcff2980f5e61fd9e8970912c736d5f64a08`. The already-inspected final PDF was moved into the delivery folder without changing its bytes, so no duplicate copy or second conversion was needed. The editable original is unchanged.

22 rendered pages, 18 main chapters and four appendices. The file is 63,595 bytes; SHA256 `6b0a5baec40b423e6283f3ff3bdb1d529dfb691b86c88b5f215c1bcfe14e773c`. Text and all eight tables are native and editable.

The walkthrough connects the practical Tomato problem, historical negative findings, the move to Flowers, data roles, ten-view processing, the compact architecture, teacher guidance, A/B/C/D controls, fair evaluation, gains and harms, adaptive/Bridge/feature-transfer follow-ups, Tomato failure boundaries, engineering recovery and the current demo. It explains what changed, why a decision followed, and what remains unresolved. Its appendices contain 40 glossary terms, 15 practice questions, all 38 retained catalogue stages and 28 source references. Later work is listed separately rather than silently inflating the catalogue.

Start with chapters 1–4 for the project story. Work through chapters 5–12 together to understand the main experiment. Use chapters 13–17 to explain the follow-ups, failures and demo, then chapter 18 and Appendix B for a team teach-back. Nobody should learn only their own presentation segment.

## Verification and scope

The Documents workflow kept the guide readable and editable. Source values and critical interpretation boundaries were checked against retained reports and code without loading models. Every rendered page was visually inspected; the final changed pages were inspected again, and unchanged pages were byte-compared to the inspected draft. The four-recipe table fits on one page. Chapter/catalogue coverage, native tables, repeated table headers, PDF text/bounds and final file readback pass; the accessibility audit reports no findings.

Private compact proof: `/Users/virayatta/Library/Application Support/LeafLab-Team-Guide-20261031/verification.json` and `source-and-content-check.json`. The source identities describe the captured authoring snapshot, not a promise that project status files can never change. The source helper and verifier are `tools/leaflab_project_walkthrough_20261031.py` and `tools/verify_project_walkthrough_20261031.py`. To repeat the full visual check, regenerate temporary page images first.

46 regenerable task files / 16,798,607 bytes were removed after verification: draft/final page PNGs, a superseded preview PDF and the duplicate build DOCX. The final handbook, its shareable PDF and verification/source/cleanup receipts remain. No user originals, research evidence, model assets, demo or PPT files were removed. Temporary proofs can be regenerated.

No agent was woken, and no browser, service, inference, training, GPU/provider action, commit or publication occurred. Native Microsoft Word editing and teammate comprehension still need human use; the handbook does not claim those acceptance checks have happened.

## docs/rubric_matrix.md

# FYP-1 Rubric Matrix

**2 November — shared understanding across the team and deliverables.**
[Aligned whole-project pack](presentation_reviews_and_qa.md#docsaligned_team_pack_handoff_20261102md) connects
purpose,model,controlled teaching,results,decisions and actual demo operation.
Short scripts,illustrated explanation,complete separate Q&A and source/coverage
maps support understandable presentation and critical analysis. Positive and
negative evidence stay scoped. Tests/rendering/internal review are not measured
rehearsal,independent scientific approval or guaranteed marks. Human checks remain.

**2 November — main talk and viva preparation separated.**
[44-slide deck and complete Q&A guide](presentation_reviews_and_qa.md#docsmain_deck_qa_handoff_20261102md) support
presentation clarity, method explanation, reproducibility and critical analysis.
Short answers retain controls, populations, uncertainty, failure cases and
attribution. Verified files and internal review do not establish human readiness,
new scientific evidence or a guaranteed grade. Human rehearsal remains.

**2 November — clearer spoken explanation with unchanged evidence.**
[Simple scripts and verification](presentation_reviews_and_qa.md#docssimple_scripts_handoff_20261102md) support
presentation/demo-viva clarity, method explanation and critical interpretation.
Short cues and sentences preserve populations, teaching controls, uncertainty,
harms and actual Run/Load distinctions. Editable notes and handouts agree;
native note inspection supports readability, not measured rehearsal, scientific
gain, independent human approval or a guaranteed score.

**2 November — source-bound operation and matched presentation verified.**
[Whole demo/PPT audit](../WHOLE_DEMO_PRESENTATION_AUDIT_20261102.md) supports
implementation effort, reproducibility, demonstration operation, presentation
clarity and critical interpretation. Actual browser/model paths,607frontend/
201backend checks and native editable50-slide inspection support engineering
readiness. They do not establish new accuracy, validated disease rejection,
causal interpretation, human/projector approval, novelty or any guaranteed grade.
Existing scientific gains/harms and attribution remain unchanged.

**2 November — control clarity corrected after user feedback.**
[Real-controls update](demo_controls_and_meaning.md#docsdemo_real_controls_20261102md) supports Demo and
Implementation Efforts: genuine controls, clear model effects, saved/draft
distinction and accessible non-button help.576checks plus actual desktop flow
and bounded internal review support implementation only. The preceding guide
was rejected despite passing tests; no human/projector acceptance, scientific
gain, diagnostic claim or guaranteed grade is inferred. Models/PPT unchanged.

**2 November — clear operation, not another empirical gain.**
[Action guide and evidence](demo_controls_and_meaning.md#docsdemo_next_actions_20261101md) supports Prototype
Demo, Implementation Efforts, reproducible operation and method communication.
552software checks, actual browser interactions and bounded internal review
support the engineering claim. They do not establish higher recognition,
diagnostic rejection, causal explanations, human/projector approval or a grade.
No new training was needed; fixed models/study values/PPT remain unchanged.

**1 November — result interpretation and inspectable pixel provenance.**
[Verified focused update](demo_controls_and_meaning.md#docsdemo_result_meaning_and_spatial_evidence_20261101md)
supports Prototype Demo, Implementation Efforts, reproducibility and method
communication.505software checks, actual browser flow and bounded internal
review establish usable engineering, not a new accuracy/diagnostic/causal claim,
human/projector acceptance, novelty or guaranteed grade. Training was not needed
to improve this interface; Tomato's model-quality limits remain visible.

**1 November — live-first implementation and presentation delivered.**
[Verified handoff](live_first_iterations.md#docslive_first_completion_handoff_20261101md) supports Prototype
Demo, Implementation Efforts, reproducibility and clear communication: actual
Tomato/Flowers outputs, exact input bindings, useful image interaction, truthful
Run/reuse/calculation states and editable source-backed50-slide narrative.
Browser/native checks and internal AI reviews do not establish a new model gain,
human/projector/scientific approval or any guaranteed grade. Rehearsal remains.

**1 November — complete, source-bound model responses.**
[Response repair](workshop_iterations.md#docsworkshop_completed_response_20261101md) supplies actual A17/
B17 outputs for both complementary inputs, clear execution states and preserved
native provenance.365 software checks and actual native/browser proof support
operability and reproducibility, not accuracy gains, novelty or human acceptance.
Grey-masked inputs remain exploratory; failures and unfavorable labels stay.

**1 November — readable controls and coherent native demo styling.**
[Theme refinement](demo_controls_and_meaning.md#docsdemo_theme_refinement_20261101md) supports usable technical
implementation and presentation clarity through verified source/result framing,
selection, keyboard focus and reduced motion. Actual browser and software checks
are implementation evidence, not new model gains, human/projector acceptance,
novelty, institutional approval or a grade.

**1 November — operated implementation and a coherent, source-bound explanation.**
[Finished demo and presentation](presentation_reviews_and_qa.md#docspresentation_demo_aligned_20261101md) supports
technical implementation, fair evaluation, reproducibility, critical discussion
and presentation clarity. Actual input edits, both fixed students, exact captures
and complete gains/harms connect to the editable 50-slide story. Browser/native
checks and internal reviews are evidence of engineering, not a new model gain,
mechanism, novelty, human/projector approval, institutional acceptance or a grade.

**1 November — connected, inspectable image experimentation.**
[Experiment workbench](workshop_iterations.md#docsworkshop_experiment_workbench_20261101md) supports useful
technical implementation and clear method communication: actual before/after
pixels, both named students, exact branch inputs/outputs and complete outcome
history. Saved arithmetic, new inference and aggregate study evidence stay
distinct. Software/browser checks are not a new accuracy gain, causal mechanism,
novelty, human/projector acceptance, institutional approval or a grade.

**1 November — observable operation and clear model ownership.**
[Clear model actions](workshop_iterations.md#docsworkshop_clear_actions_20261101md) supports usable technical
implementation, method communication and reproducibility. Saved replay, new
inference and arithmetic are distinguished; stale clicks/recovery have tested
boundaries. Software/browser checks are not new recognition evidence, human
acceptance, originality, institutional approval or a grade.

**1 November — inspectable implementation, not a new scientific claim.**
[Model Duel](workshop_iterations.md#docsworkshop_model_duel_20261101md) supports clear method communication,
image-operated implementation, exact comparison and reproducibility. It makes
model identity, actual inputs, all class scores and recorded/what-if differences
inspectable. Software/browser evidence does not establish new accuracy, novel
mechanism, human/projector acceptance, institutional approval or a grade.

**20 October — A-048 completed-evidence integration.**
The [completion pack](finishing/2026-10-20/README.md) supports problem framing,
fair evaluation, reproducibility, technical communication and academic integrity:
separate populations/metrics, source-pinned numbers, negative findings and a
bounded zero-new-fit decision. Metadata tests substantiate this import only.
Application acceptance, full thesis/presentation and human assessment remain;
neither a grade nor originality or institutional approval is inferred.

**17 October — full pilot engineering supports implementation and reproducibility.**
Integrated lifecycle, actual-optimizer state isolation, chronological feedback,
falsifiable multi-stage gates, all-cost comparisons and verified preservation
support methodology/technical depth/critical evaluation. 125 generated checks,
portable source and retained negative fixture outcomes are evidence of behavior,
not real recognition, originality, independent acceptance or a grade.
[Evidence](../research/archive/PHASE_II_TEACHING_PILOT_AND_PROFILE.md#phase_ii_teaching_policy_pilot_readinessmd--phase-ii-teaching-policy-pilot--implementation-and-readiness).

**17 October — v2 source repairs strengthen falsifiable controls and reproducibility.**
91 generated checks establish nested comparison, early-float64 measurement,
state/feedback isolation and explicit costs. Complete generated outcomes and
rank limitations are reported, with prospective pilot hurdles before outcomes.
This supports technical depth and critical evaluation, not recognition, originality,
independent acceptance or a grade. [Evidence](../research/archive/PHASE_II_TEACHING_SPECS_AND_REVIEW.md#phase_ii_teaching_policy_v2_readinessmd--the-controller-and-measurement-repairs-are-verified-the-image-pilot-is-not-released).

**17 October — measured native profile supports engineering and critical evaluation.**
Actual optimizer-state isolation, complete-path work/memory/timing, native tensor
readback, all-member Mac custody and verifiedStop support implementation depth,
controlled methodology and reproducibility. Neutral online and unfavorable
offline outcomes are explicit; no recognition gain,novelty,grade or independent
acceptance follows. [Evidence](../research/archive/PHASE_II_TEACHING_PILOT_AND_PROFILE.md#phase_ii_teaching_policy_profile_findingsmd--phase-ii-teaching-policy-profile--findings).

**17 October — final evaluation and consolidated review now supply result evidence.**
The frozen twelve-checkpoint/73,788-prediction test, three population analyses,
complete class/paired reporting, numerical reproduction and verified preservation
support evaluation, implementation, reproducibility and critical discussion.
The [consolidated review](../research/FLOWERS102_RESEARCH_REVIEW.md) maps unresolved
mechanism/originality and comparator gaps without claiming a grade, institutional
acceptance or independent-person review. Earlier no-test-result entries below
remain historical.

**16 October — full fixed-set reproduction verified and preserved.**
All12native selected-checkpoint loads,12,240matching labels,3,745,440exact scalar
comparisons, named-map/state/fusion/provenance checks, clean exit, destination
byte verification and independently observed Stop support implementation and
reproducibility. No held-test result, novel learning method, independent-person
acceptance or grade is implied. [Findings](../research/FLOWERS102_VALIDATION_REPLAY_V2_FINDINGS.md) · [Methods](../research/archive/FLOWERS102_METHODS_AND_SPECS.md#flowers102_validation_replay_v2_methodsmd--flowers-102-corrected-validation-replay-methods-and-execution-record).

**16 October — diagnosed evaluator correction with regression evidence.**
Exact named-flag preservation, retained inference/math/tolerance, 47 generated
checks and sealed-byte readback support implementation correctness,
reproducibility and methodological validity. No full native-gate/test result,
new learned contribution, independent-person acceptance or grade follows.
[Evidence](../research/archive/FLOWERS102_READINESS_AND_PARITY.md#flowers102_evaluator_v2_readinessmd--flowers-102-evaluator-v2--minimal-flag-repair-ready).

**16 October — evidence-backed failure closeout, not final-test success.**
Complete twelve-checkpoint replay, all-class/paired JSON reconstruction, honest
two-scalar failure reporting, full byte custody and independently confirmed Stop
support reproducibility, implementation integrity and critical discussion.
No held-test inference, new contribution, independent-person acceptance or grade
is claimed. [Findings](../research/FLOWERS102_FINAL_EVALUATION_FINDINGS.md).

**16 October — frozen-checkpoint evaluation engineering verified.**
46generated checks, complete byte custody, label-blind prediction sealing,
independent literal count reconstruction and fixed conditional uncertainty support
methodology, implementation depth and reproducibility. This is Main self-review,
not final-test success, novelty, independent-person acceptance or a grade.
[Evidence](../research/archive/FLOWERS102_READINESS_AND_PARITY.md#flowers102_final_evaluation_readinessmd--flowers-102-final-evaluation--package-readiness).

**16 October — source-verified view-transfer experiment preparation.**
The approved four-arm implementation and104generated/affected checks support
controlled design, implementation depth and reproducibility. Full paired/class
reporting and same-information/validation/crop-quality caveats support critical
discussion and attribution. No actual new training result, empirical contribution,
independent-person acceptance, authorship, grade or institutional claim follows.
[Prepared evidence and scope](../research/archive/FLOWERS102_READINESS_AND_PARITY.md#flowers102_view_transfer_readinessmd--flowers-102-view-conditioned-transfer--source-readiness).

**12 October — A-044 spatial research implementation:** Approved local-region
correspondence/student, explicit three-teacher target controls and generated
gradient/mask/role tests support technical depth, controlled methodology and
reproducibility. Main new suite72passed; same independent combined source review
ACCEPT C0/I0/M0. Concise three-page plan includes publisher examples, separate
dataset roles and useful workbench scope. Engineering/documentary support only,
not firstness, outperformance, student authorship, grade, trained demo or native
study readiness. See [actual checkpoint](../outputs/research_notes/2026-10-12_spatial_evidence_implementation.md).

**2026-10-10 — Concurrency correctness and truthful failure accounting improved.**
[Reviewed repair/Main verification](../outputs/research_notes/2026-10-10_reliability_monitor_race_repair.md)
supports engineering depth and reproducibility through actual TDD, real atomic
publication/scan regressions, bounded contention/refusals and explicit original
versus controller-induced exit evidence. Main246 generated passes and sole
source review are not empirical reliability, novelty, native completion,
student authorship, grade or institutional approval.

**2026-10-10 — Instrumented failure accounting and reproducible defect diagnosis.**
[Actual capture/reproduction](../outputs/research_notes/2026-10-10_reliability_instrumented_cpu_capture.md)
supports engineering depth and reproducibility through source/runtime-bound
progress, sampled memory evidence, verified cleanup and deterministic generated
fault injection. It establishes an observable slow verification phase and a
specific monitor defect, not the actual original trigger, successful full native
compatibility, empirical reliability, novelty, grade or institutional approval.
No numerical waiver or app/GPU promotion; human academic adaptation stays separate.

**2026-10-10 — Diagnostic observability and cleanup engineering accepted.**
[Reviewed implementation/Main verification](../outputs/research_notes/2026-10-10_reliability_probe_diagnostics_implementation.md#current-checkpoint--implemented-and-accepted-locally)
supports implementation depth, evaluation integrity and reproducibility through
bounded ownership-safe progress, truthful monitor refusal accounting and tested
cancellation cleanup. Main232-test gate and sole CV acceptance establish source
engineering only. No full native compatibility, bottleneck/speedup, empirical
reliability, novelty, grade or institutional claim. Original scientific/native
limits and deferred human academic review remain.

**2026-10-10 — Captured-evidence interpretation and bounded diagnostic design.**
[Main/C integration](../outputs/research_notes/2026-10-10_reliability_finite_runtime_validation_capture.md#integrated-assessment-and-next-diagnostic-design)
supports accurate failure accounting and reproducibility through verified status/
metadata joins and explicit absent evidence. Observability design is proposed,
not implemented. No complete compatibility, speedup, scientific benefit or grade
claim; human academic adaptation remains separate.

**2026-10-10 — Honest bounded-runtime evidence and failure accounting.**
[Main capture](../outputs/research_notes/2026-10-10_reliability_finite_runtime_validation_capture.md) records a genuine900s guard refusal,
verified exited workers and tiny retained evidence. This supports reproducibility
and engineering integrity, not successful full compatibility, scientific benefit,
novelty or grade. Missing stage/case/peak evidence and rejected additional review
are explicit; human academic adaptation remains separate.

**2026-10-10 — Reviewed validation implementation and adversarial QA.**
[Main closeout](../outputs/research_notes/2026-10-10_reliability_finite_runtime_validation_preparation.md#implemented-and-accepted-locally)
supports implementation integrity, evaluation rigor and reproducibility through
full recurrence, two controls/15 mutations, closed evidence joins and guards.
Main's168-test gate and sole source review are engineering evidence only,
not native/scientific benefit, novelty, student authorship, grade or institutional
approval. Human academic adaptation and submission review remain separate.

**2026-10-10 — Concrete validation implementation planning accepted.**
[Plan](superpowers/plans/2026-10-10-reliability-finite-runtime-validation.md)
adds explicit generated fixtures, complete coverage/mutation checks and
cross-record evidence joins to proposed validation integrity/reproducibility.
Documentary acceptance only; no tests run, numerical PASS, empirical value,
novelty or grade. Human academic adaptation remains separate.

**2026-10-10 — Prospective finite runtime validation claim separation.**
[Reviewed design](superpowers/specs/2026-10-10-reliability-finite-runtime-validation-design.md)
supports proposed validation rigor, failure accounting and reproducibility
through full candidate checks, independent recurrence, meaningful mutations
and explicit replay/production/geometry limits. Documentary acceptance only:
no new implementation, numerical PASS, empirical benefit, novelty or grade.
Human academic adaptation and institutional review remain separate.

**2026-10-09 — Reviewed decoded input/checkpoint-callback/census boundaries.**
[Main integration and verification](../outputs/research_notes/2026-10-09_reliability_native_boundary_implementation.md)
supports implementation depth, controlled design, complete failure accounting
and reproducibility through actual generated-image preprocessing, bounded byte
identity, sanitized fake-loader boundaries and immutable truthful reporting.
A implemented; C checked evidence/schema; sole CV combined review closed its
lookup-sanitization I1; Main integrated and independently verified266 tests and
one small retained example. Overlapping gates are not summed. Engineering only:
no real model/native scoring, empirical benefit, algorithm novelty, grade,
student authorship or institutional approval. Human academic review remains.

**2026-10-09 — Reviewed reliability asset-admission preparation.**
[Main integration](../outputs/research_notes/2026-10-09_reliability_asset_admission_preparation.md)
supports technical depth, controlled design and reproducibility through exact
source/null/role boundaries, current native gaps, complete error census and
storage/rights prerequisites. A authored packet/plan, C dependent consistency,
sole CV documentary ACCEPT C0/I0/M0 and Main verification/integration are AI-role
work. No empirical benefit, native compatibility, method novelty, grade, human
student contribution or institutional approval; human academic review remains.

**2026-10-09 — Generated reliability-adapter implementation evidence.**
[Reviewed Main delivery](../outputs/research_notes/2026-10-09_reliability_adapter_implementation.md)
supports Technical depth, reproducibility and failure-aware experimental design
through strict component/profile/observation joins, retrieval-only references,
complete denominators and 189 generated/regression passes. No real census,
empirical benefit, algorithm novelty, grade, human participation or institutional
approval follows; current app and production admission remain unchanged.

**2026-10-07 A-041 — Accepted manuscript supplement evidence mapping.** [Updated paper](../outputs/reports/2026-10-05_second_opinion_paper_draft.md), [Main integration](../outputs/research_notes/2026-10-07_second_opinion_paper_supplement.md) and sole [Literature ACCEPT C0/I0/M0](../outputs/research_notes/2026-10-07_second_opinion_paper_supplement_review.md) support Methods, Results/Discussion, writing/literature, reproducibility and defensible Q&A through separate six-case/24-call/18-pair reporting with original study/references preserved. No score, novelty, ignored-vision/causal/population-accuracy or institutional claim; AI-role attribution and deferred human academic review remain explicit. The7October review covers the supplement; the5October review remains version-scoped.

**2026-10-07 A-041 — Accepted input-control evidence mapping.** [Main accepted readout](../outputs/research_notes/2026-10-07_qwen_input_control_readout.md) and sole B ACCEPT C0/I0/M0 support controlled Results/Discussion, reproducibility and defensible Q&A: six selected exposed cases/24 calls, six gray and twelve shared-baseline order pairs show answer invariance despite recorded input changes. No novelty/score/population-accuracy/vision-ignore/causal claim; OOD/exposure/dependence/one-pass limits retained. AI-role contributions require deferred human academic review/adaptation. RESULTS/ACADEMIC_HANDOFF integration complete; prior entries are history.

**2026-10-05 A-041 — Accepted bounded empirical evidence mapping.** [Main accepted readout](../../outputs/research_notes/2026-10-05_second_opinion_source_readout.md) and sole [Statistics review](../outputs/research_notes/2026-10-05_second_opinion_source_readout_review.md) ACCEPT C0/I0/M0 support Experimental Results & Discussion, controlled technical implementation and reproducibility through complete frozen-arm reporting, corrections-versus-harms accounting and honest negative findings. Acceptance is descriptive/source-only, not a score, novel algorithm, generalization, student-authorship or deployment approval. Cached ancestry exposure, absent bootstrap and incomplete costs/no routed latency or numerical cost-success gate remain explicit. Main already updated RESULTS/ACADEMIC_HANDOFF; Coordinator does not alter those entrypoints or claim a new result.

**2026-10-03 A-041 — Current LOCAL delivery accepted.** [Main final local handoff](../outputs/research_notes/2026-10-03_local_project_completion.md), [Presentation combined ACCEPT](../outputs/research_notes/2026-10-03_local_completion_combined_review.md); [academic evidence/viva handoff](ACADEMIC_HANDOFF.md), [Inspector accepted engineering](../outputs/research_notes/2026-10-03_model_change_inspector_implementation.md) and [browser](../outputs/model_change_inspector/completion_20261003/browser_acceptance.json)/[restart](../outputs/model_change_inspector/completion_20261003/restart_acceptance.json). Prototype Demo/Implementation: delivered bounded local workflow/recovery/narrow-browser/restart; Results/Discussion/Writing/Reproducibility: source-backed institution-neutral narrative with populations/negative findings/attribution. No score, signed thesis, finished slide deck, human usability, algorithm novelty or institutional acceptance. Student citation/applicable AI-disclosure/format/rehearsal and final human walkthrough remain.

**2026-09-28 A-041 local source-audit/design COMPLETE/ACCEPTED.** Final authority: `outputs/research_notes/2026-09-28_geometry_source_audit_integration.md`; sole CV review ACCEPT C/I/M0/0/0. C numeric reconstruction, A mechanism/options, Main integration; detailed result/provenance in A-041 assignment entry. Retain source no-go/current DINO: no new training/promotion/rental; attention-without-C already tested, optional q=0 diagnostic unapproved. Exposed580-source evidence only;138/940/Rachin boundaries unchanged. Rubric: honest negative-result discussion/controlled reasoning/reproducibility, no novelty or external gain claim. Next Main communicates closure, no follow-on cycle. Provider stopped state unconfirmed; monitor deletion unchanged.

Current evidence mapping: 3 October 2026. The official rubric remains the
authority for criterion wording/weights. The preserved
[earlier matrix](../archive/project_records_20260924/docs/rubric_matrix.md) retains
the original 4 August extraction and older study mapping. “Excellent” is a target,
not a grade or institutional approval.

| Criterion / section | Weight recorded in rubric mapping | Current evidence / remaining gap | Owner |
|---|---|---|---|
| Attitude — Supervisor | 10% section | [Weekly records](../project-logs/weekly_reports.md); human participation/teacher communication cannot be inferred from agent activity | Shared / Coordinator |
| Literature Report — Supervisor | 10% section | [Evidence register](evidence_register.md) and [academic attribution/synthesis](ACADEMIC_HANDOFF.md); human bibliography/style and institutional review remain | B / Literature |
| Prototype Presentation — Supervisor | 10% section | [Current comparison](../../outputs/reports/2026-09-27_leaf_core_comparison.md) and accepted source-backed narrative; no final slide deck or human delivery acceptance claimed | C / Shared |
| Prototype Demo — Supervisor | 10% section | [Accepted local Inspector](../outputs/research_notes/2026-10-03_local_project_completion.md): source/outcome/case, save/reopen/export and recovery; final human walkthrough remains, no real-phone or usability certification | A/B/C / Main |
| Thesis Draft — Supervisor | 10% section | [Institution-neutral methods/results/discussion handoff](ACADEMIC_HANDOFF.md) delivered; full institution-formatted thesis and human acceptance remain separate | Shared |
| Literature — Thesis 45% | 10% | Established methods versus project contribution synthesized with retained primary-source attribution; no worldwide novelty assessment or final human bibliography review claimed | B / Literature |
| Technical depth / Novelty — Thesis 45% | 10% | Multi-view/representation controls, Qwen LoRA comparisons and negative ablations; no universal accuracy/novelty claim | A/B |
| Writing skills — Thesis 45% | 10% | Current documentation and source-backed academic narrative delivered/reviewed; student authorship, institutional formatting and human review remain | Shared |
| Experimental results & Discussion — Thesis 45% | 15% | [Current studies](RESULTS.md) and [academic handoff](ACADEMIC_HANDOFF.md): fixed cohorts, seeds, per-source results, negative controls and exposure; APIs unrun, student citation/interpretation review remains | C / Shared |
| Presentation — Presentation 45% | 15% | Evidence can support slides; final design and rehearsal not complete | Shared |
| Q&A Performance — Presentation 45% | 10% | Defend cohort filtering, source selection, controls, negative findings and CPU trade-offs; human readiness unverified | Shared |
| Demo / Implementation Efforts — Presentation 45% | 20% | [Accepted Inspector engineering](../outputs/research_notes/2026-10-03_model_change_inspector_implementation.md) and [local closeout](../outputs/research_notes/2026-10-03_local_project_completion.md): traceable pair, preserved data, export/restore/restart; human demonstration last, not disease-accuracy improvement | A/B/C / Main |

Do not add the repeated Supervisor section label across rows as if each were a
separate project-wide allocation. Organization helps reproducibility, clarity
and implementation clarity; it does not itself satisfy scientific novelty,
field validity or thesis/public-submission approval.
