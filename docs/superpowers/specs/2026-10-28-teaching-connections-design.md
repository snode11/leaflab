# A-090 — Show the teaching change, not duplicate photographs

## User-approved correction

The user identified that A-089's two large panes show the same student crop.
Main confirmed both call `picture(selected, ...)`; this is intentional duplicate
illustration, not two authentic teacher/student captures or compared outputs.
Disclosing that fact did not make the composition useful. The user now explicitly
requests implementation with the existing team on **6.1 Sol Max**: show what
changes between A and B, not duplicate photos. This approves Main's preceding
proposal to show the teaching connections and connect them to measured results;
no additional design interview or training is required.

This supersedes A-089's paired-image teaching composition only. Tomato-first
entry, current Flowers theme, comparison data, private read authority and saved
selection schema remain unchanged. Earlier tests/reviews remain historical
bounded checks, not evidence that the user accepted the duplicate-photo design.

## Chosen design and alternatives

Use **one authentic selected student input + an operated guidance diagram**.
Do not replace the duplicated picture with an enlarged copy labelled teacher:
that preserves the original problem and suggests unverified teacher pixels.
Do not show invented teacher score bars or a simulated training curve: those
would need evidence absent from this interface. A static text-only explanation
would be truthful but would not make the requested difference visually apparent.

Within the retained ivory/forest/lilac/terracotta theme:

1. Ask plainly **what view-matched teaching adds**. Keep A/B buttons and the
   ten-view selector near the opening. Identify this as a method illustration
   using historical B/17 student captures, not a live fit or paired A/B image result.
2. Keep one large real student capture with its index, 224×224 input identity
   and recorded coordinates. Thumbnail selection is allowed; no large teacher
   photograph or teacher-illustration image is rendered.
3. Keep the **global teacher target → final fused student answer** path visible
   and semantically identical in A and B. It does not terminate at each view.
4. Show the ten student inputs, overview 0 and details 1–9. In A, explicitly
   state **no individual-view teacher targets**. In B, add **ten corresponding
   target-to-view connections**, one for every index. These are symbolic guidance
   connections, not measured teacher outputs; targets need not have different
   numeric distributions. A single global bus must not imply one target copied
   indiscriminately to all views.
5. Selecting a view links its authentic capture, bounds and diagram index.
   Switching A/B leaves those pixels unchanged and changes the additional
   guidance, not a prediction, checkpoint or test score. A finite connection
   reveal/emphasis gives that state change a visible payoff; no training progress,
   endless activity, count-up values or queued delayed effects.
6. Keep a compact completed-study cue or explicit action to inspect the saved
   **A/B** comparison. If numbers appear, show fixed A/B macro recall together,
   not a score changing in response to the switch. Main binds this action to
   B−A even when the comparison tool was previously left on another contrast.

Exact loss notation remains available in method/source details:
A `0.75 H + 0.25 K(global → fused)`; B adds `0.25 V` across all ten views.
Both keep supervised learning and global distillation; B adds matched-view
distillation. No new difference in student deployment architecture is claimed.
The [bounded method note](../../TEACHING_CONNECTIONS_METHOD_20261028.md)
clarifies that V is averaged over ten individual-view logits, not ten separate
unaveraged 0.25 additions. Global-target preprocessing was historical center
crop: no verified full-frame teacher photograph or equality with aligned view0
is implied. Keep hard-label learning retained in both; fusion is overview plus
pooled-detail probabilities, not ten equal teacher votes.

## State, data and error contract

- Preserve `TeachingSelection={recipe:'A'|'B';viewIndex:number}`, default A/5,
  component props, v1 observations and private pinned reader unchanged.
- The historical capture is not an official-test image or a sample of a newly
  selected high-performing class. Never substitute another photo if admission fails.
- The existing reader's timeout/abort, last-admitted recovery, image-failure
  handling, source hash and no-live-session authority remain in force.
- Maintain filmstrip/picker keyboard controls, selected index and exact note
  restoration. New notes describe guidance, not a teacher picture; old notes
  remain readable and restore the same recipe/index without migration.
- Continue uses a pure `teachingComparisonSelection` helper: choose `b-a`, keep
  class/order/scrub and keep recordId only if it already belongs to B−A. Existing
  saved notes are never edited; global Compare navigation still resumes its
  current independent selection.
- All 102 comparison classes, four recipe means, gains, harms and unresolved
  C−D interval stay unchanged. This page does not establish the pairing mechanism.

## Ownership and acceptance

Main owns this spec/plan, the explicit A/B result-link callback and tests,
isolated build/runtime, real-browser acceptance and compact final records.
Existing A owns only `FlowersTeaching.tsx`, `teaching.css` and their focused
tests. Existing B supplies a short read-only method/claim note; no second model
or VLM is introduced. C and Presentation each receive one stabilized bounded
review: source/compatibility and actual explanatory usefulness respectively.
All substantive requests use `gpt-6.1-sol` / `max`, Standard/default tier;
no new/replacement team or settings-only wake.

Write failing regressions before source changes. They must reject the old
teacher-image duplicate, require the invariant global route and ten B-only
connections, preserve real input/geometry under both modes and maintain recovery,
keyboard/notes/motion. Main's navigation regression must reject a C−D continuation
and incompatible record pin. Finish with one inclusive frontend/typecheck/build
gate, then actual 1280/1440 desktop interaction and screenshot inspection.

The browser must show a clear answer to “what changed?”: one global lesson stays;
B adds a corresponding lesson to each input. Merely labelling a duplicate or
adding decorative motion is a rejection, even with passing code tests. Check
all ten connections, unchanged photo/result values, selected-view linkage,
explicit B−A continuation, exact notes/refresh, recovery and reduced motion.

Protect user-owned spaces 6/11/12/13/14 and existing runtimes/unsaved results.
Use a new isolated preview; do not overwrite the build at62610. Reuse canonical
dependencies/assets. A **32 MiB additional-write estimate** passed storage
admission. Retain the 10 MiB static cap; no new assets, dependencies, raw arrays,
model loads, extraction, inference, training, provider/SSH action or Git publication.

Rubric: faithful research explanation, implementation, reproducibility and
demo/viva usability. Internal AI reviews are not human/scientific/institutional
approval. Native zoom, physical projection and full assistive-technology/human
rehearsal remain separate. Self-review: the correction fixes the rejected
composition without changing the scientific result or broadening the project.
