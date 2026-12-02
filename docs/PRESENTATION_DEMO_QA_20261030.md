# Presentation-aligned LeafLab demo — final handoff

30 October 2026 · local saved-evidence release · Main integration and browser QA.

## Open and present

**Current demo: <http://127.0.0.1:53203/presenter/>.** The original
<http://127.0.0.1:55374/presenter/> remains running and unchanged. The new entry
is a separate session; no old user page, draft or unsaved result was migrated,
reset or navigated. The completed fifty-slide PPTX and companion scripts are
unchanged.

The six manual stops match slide 41 and return to slide 42:

| Stop | Visible interaction | Presentation point |
| --- | --- | --- |
| Tomato | Whole / wider / close retained inputs and all three scores | A compact recognizer ranks three supported categories. |
| Changed view | Actual crop pixels and their recorded response | Input sensitivity is not a verified crop correction. |
| Two students | Same photograph 74, A17 versus B17 | Same student architecture; different earlier teaching guidance. |
| Pull apart | Drag, buttons or keys: Whole / Nine details / Together | Actual captured inputs, measured branches and fixed equal fusion. |
| Counterexample | Photograph 4 and both outputs | The better average does not improve every photograph. |
| Complete study | Full A/B result, then return to the same photograph | The gain comes from all 6,149 photographs and three fitted seeds. |

[Short operator script and five-minute route](PRESENTATION_DEMO_RUN_20261030.md).
Speaking cues are optional and manual, not a countdown or forced padding.
Explore retains all original Tomato, Flowers and Research tools. Returning to
the presentation deliberately rejoins its named stop; a research detour's own
return restores its launching photograph and tool.

## Implementation and real defects corrected

Only three additive presenter files were added; the fourteen original source
files stayed byte-identical. The staged index imports the new entry and CSS;
the new entry imports the original engine. Existing UI actions and a read-only
inspection hook remain the authority for inputs/results. The overlay has no
transport, model, score recomputation or direct session setter.

Main's browser checks found and corrected issues that generated tests missed:

- Cross-task navigation tried selecting a Flowers-only control before switching
  out of Tomato. The bridge now selects the owning workspace first.
- Compressed A/B cards and a shrinking results group overlapped captions and the
  study button. Intrinsic heights and the existing scrollable column keep them
  separate; the regression footnote and study button had a 9 px gap at 1280×800.
- Interrupted transitions could retain the previous scientific cue over a new,
  partially opened task. Unconfirmed states now use neutral copy, no current
  badge, and an inert partial workspace until explicit retry/rejoin/Explore.
- A manually selected crop could decode after the last DOM mutation, leaving
  the route cue behind. A scoped main-photo load listener now synchronizes only
  after the exact image is observable. It respects cancellation/error guards
  and is removed on disposal.

Each correction has bounded RED→GREEN coverage. No old engine file, result or
evidence binding was patched to make the demonstration succeed.

## Fresh software verification

- **91 presenter Node tests passed**, including the final asynchronous image-load
  regression, all existing presenter tests and the new guided-route tests.
- **91 affected Python tests passed**: source staging, unified serving and
  presenter asset contracts. The stager's 21 cases include a fresh teammate
  checkout with all seventeen sources, preserved fourteen-source manifests,
  no-overwrite, size/hash, symlink and partial-failure refusal.
- **Six final-PPT export/preservation tests passed**: fifty editable slides,
  notes, six hidden backups, native content/links, final hash and all fourteen
  original demo source hashes. No PowerPoint editing was done in this task.
- Scoped whitespace checks passed. Existing Contact frontend/build bytes did
  not change; its earlier 995-test evidence is historical, not rerun here.

Existing A authored staging; B authored the additive route/bridge/styles; Main
integrated and corrected the actual browser issues. Existing C performed one
combined engineering review, closed its interruption finding and froze
[ACCEPT C0/I0/M0](PRESENTATION_DEMO_REVIEW_20261030.md). That verdict covers its
specified snapshot. Main's subsequent results-group sizing and image-load fixes
have fresh generated/browser evidence, not a claimed second C approval. No new
or replacement agent or scientific owner was started.

## Actual browser evidence

Main used only owned Ego space 31. The final v5 candidate completed all six
stops, all three manually selected Tomato inputs and cue synchronization, all
three measured Flowers branch buttons, regression, study and exact-image return.
Its instrumented parent flow recorded four GET fetches and zero captured runtime
errors/unhandled rejections; no model POST occurred. Saved receipt replay is not
a newly executed inference, even though its retained origin records the original
CPU inference that produced it.

Pointer dragging and keyboard selection changed the branch presentation. Number
keys selected the correction/regression without leaving a mismatched claim.
The final v5 keyboard rail and Explore/class-map return also passed: the class
selector contained 102 options, 86 improved / 11 unchanged / 5 declined remained
visible, and the exact regression photograph returned with no pending labels.

Blocked-receipt and delayed/cancelled-receipt tests on v4 used only controlled
saved GET failures/delays in the owned test page. They showed neutral unconfirmed
copy, no current-step badge, no substituted scores, retained cancellation after
late receipt completion, and explicit retry recovery. Final v5 adds only the
main-photo load synchronization; its generated cancellation/late-load tests
also pass. No real native pending job or failure was created or tested.

The actual branch export was downloaded and parsed: 2,554,940 bytes, SHA256
`8353e741477616f4dd41ac7459a1fa60284e6a338dd1e6640d91c8184e8107f3`.
The unchanged production validator accepted the saved mode, exact photo/request,
A17/B17 checkpoint pins, twenty matching model captures, six finite 102-class
probability vectors and fixed half-and-half fusion.

Actual appearances were inspected at 1440×900 and 1280×800. There was no
horizontal overflow. The final hover readback was cream `rgb(255,249,236)` on
forest `rgb(22,60,46)`, not white-on-white. Reduced motion gave 0 s transitions
and animations while preserving the state/results. Final v5 crop, v4 opening,
correction, branches and regression screenshots are retained outside Git; v5
changes no visual CSS from v4. Some driver selectors/waits were initially wrong
(duplicate crop controls; expecting 102 table rows in a button grid; attempting
the rail behind an open modal). Those failed assertions are not counted as
passes; corrected observations and actions provide the evidence above.

## Exact release and preservation

Private root:
`/Users/virayatta/Library/Application Support/LeafLab-Presentation-Demo-20261030`.

- Final `v5/composition.json`: seventeen source members, 233,557 source bytes /
  237,611 total written bytes; SHA256
  `65476ef70f07ffa4360c17f864ed4b53912474f959a8d3beb75a6c223f033235`.
- Input composition SHA256 remains
  `15a12df8b11593badb87221fe9b3f0d90ea35fe52fd5ae355139bda0a4c7941e`.
- Canonical presenter photographs/receipts and the existing Contact build are
  read in place. No model, asset tree, environment or duplicate cache was copied.
- Final read-only preview: port 53203, process 65173, exec session 78890,
  `v5/preview-session`. Native commands are not enabled or instantiated.
- Four earlier small source-only candidates were staged separately to preserve
  refusal-on-drift and no-overwrite behavior. Their task-owned servers were
  retired after use; the original 55374 server was not stopped or restarted.
- Final PPTX SHA256 remains
  `05906ea30fb53f3ad1490df7d49271c739bef26e75d9ed017b73f059a34ae479`;
  scripts SHA256 remains
  `32a00db8636782314ceece7ad2c298e0a1bf5734aaf84d20e4ab7e3b945eaa42`.

The source additions and teammate instructions are local, not committed/pushed
by this task. Existing dirty worktree changes and the current branch are kept.
No new GPU, training, teacher extraction, native retry, provider action or claim
of scientific improvement is involved.

## Remaining human and research boundaries

Rehearse the full talk/demo on the actual laptop and projector. Five minutes is
an operation/explanation allocation, not proof of a timed human rehearsal.
Physical projection and comprehensive accessibility/human visual acceptance
remain open. Existing results only are required for this demo; no new training
is needed to operate it.

Tomato still has no validated healthy/background/unknown rejection. Its close
crop is nearly tied (Late 50.01%, Early 49.98%), with unknown crop truth; this is
not a disease detection/correction claim. Flowers A/B are separately fitted
models, not an ensemble or confidence contest. +4.40 pp is the full-study mean
macro-recall difference. Corrections/regressions are repeated seed–photograph
outcomes, not independent photographs. C/D controls, adaptive negatives, Bridge
and the negative feature-transfer follow-up remain available without being
promoted as repairs of one another. Internal AI reviews are not human approval
or a guaranteed assessment score.
