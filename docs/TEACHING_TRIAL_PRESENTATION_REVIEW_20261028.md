# A-089 — Teaching Trial presentation review, 28 October 2026

**ACCEPT — Critical 0 / Important 0 / Minor 0.** No actionable presentation revision within the reviewed scope.

Reviewer: [Support Supervisor] — Presentation, Demo and Viva. One combined internal AI presentation/visual review, not independent scientific validation, full browser acceptance, human rehearsal or institutional approval.

## Authority and evidence

Workspace: `/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification`.

Read the canonical project `AGENTS.md` (none is present in this publisher checkout), role contract, presentation/rubric checklists, and the [approved A-089 design](superpowers/specs/2026-10-28-teaching-trial-design.md). Used the existing-UI guidance for this desktop review, without generating a new design system. The completed ZIP intake and Main-reported C source ACCEPT C0/I0/M0 are prior evidence, not repeated or independently certified here; P did not open, extract or copy the archive.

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
