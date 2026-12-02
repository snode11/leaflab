# UI & Workbench Design Specs and Implementation Plans (26–30 October 2026)

Consolidated architecture design specs and implementation plans previously stored under `docs/superpowers/`.

Merged from **8** original documents (full text preserved losslessly).

## Contents

- [2026-10-26-adaptive-workbench.md — Adaptive saved-run workbench implementation plan](#2026-10-26-adaptive-workbenchmd-adaptive-saved-run-workbench-implementation-plan)
- [2026-10-26-team-demo-git-handoff.md — A-087 — Teammate-ready demo and GitHub handoff](#2026-10-26-team-demo-git-handoffmd-a-087-teammate-ready-demo-and-github-handoff)
- [2026-10-29-unified-workbench-design.md — One connected LeafLab workbench](#2026-10-29-unified-workbench-designmd-one-connected-leaflab-workbench)
- [2026-10-29-unified-workbench.md — Unified workbench implementation plan](#2026-10-29-unified-workbenchmd-unified-workbench-implementation-plan)
- [2026-10-30-decision-playground-design.md — LeafLab Decision Playground — independent comparison candidate](#2026-10-30-decision-playground-designmd-leaflab-decision-playground-independent-comparison-candidate)
- [2026-10-30-decision-playground.md — Decision Playground Implementation Plan](#2026-10-30-decision-playgroundmd-decision-playground-implementation-plan)
- [2026-10-30-challenge-extension-design.md — Keep and extend the Decision Playground](#2026-10-30-challenge-extension-designmd-keep-and-extend-the-decision-playground)
- [2026-10-30-challenge-extension.md — Challenge Extension Implementation Plan](#2026-10-30-challenge-extensionmd-challenge-extension-implementation-plan)

---

## 2026-10-26-adaptive-workbench.md — Adaptive saved-run workbench implementation plan

> Original path: `docs/superpowers/plans/2026-10-26-adaptive-workbench.md`

## Adaptive saved-run workbench implementation plan

> For agentic workers: execute the assigned bounded tasks in the existing team;
> Main integrates and verifies the actual browser. User has already requested
> implementation without another approval/planning pause.

Goal: make the completed adaptive experiment inspectable, not merely a wall of
failed requirements. Keep Tomato default and the existing Flowers visual system.

Architecture: a self-contained React/CSS/SVG workbench consumes the existing
`AdaptiveStudy` and URL-owned `bench_mode`, `bench_metric`, `bench_seed`,
`bench_arm` selectors. It compares the same 60-epoch endpoints, not interpolated
training curves or equal-time results. Historical gates and their receipts remain
separate and unchanged. The raw-episode audit is read-only and does not silently
rewrite a scientific result.

Alternatives considered: another cosmetic frame pass does not meet the user's
need; a new training experiment has neither a diagnosed defect nor an approved
protocol. A saved-endpoint instrument adds useful interaction immediately without
new models, data, dependencies or compute rental.

### Implementation and verification

- [x] Member A audits raw measurement episodes and counts; Member C independently
  audits the frozen definition/implementation. Return concrete evidence, not an
  assumption that validating the completion register proves the experiment sound.
- [x] Member B owns `AdaptiveWorkbench.tsx`, `.css` and its test file. Use TDD:
  12 unique R/A/N/C × seed endpoints; independent accuracy/macro-recall; paired
  differences only against matching-seed Random; exact missing/duplicate/nonfinite
  refusal; committed selection distinct from preview; no fabricated trajectories,
  confidence intervals, success decisions or inference labels.
- [x] Main first adds failing selector/navigation tests: all four `bench_*` keys
  survive adaptive and adaptive-receipt routing, but are not admitted as unrelated
  fixed-study selectors. Existing bracket filters remain independent.
- [x] Main whitelists those keys, mounts `<AdaptiveWorkbench study={m.study}
  query={props.query} onChange={change}/>` before the unchanged four-gate section,
  and verifies integration plus the complete existing suite and production build.
- [x] Main tests actual clicks in a fresh browser workspace: metric/seed/method,
  absolute/paired display, keyboard, source detour/exact return, narrow layouts,
  reduced motion, normal Tomato and Flowers flow. Inspect the actual screenshot;
  do not substitute test counts for the visible outcome.
- [x] Review, storage guard and a new full-app
  preview. Preserve the user's existing workspace and saved work. Remove only
  owned fixture/build/dependency-link copies after verification.

Publication condition: use the existing authorized normal fast-forward Git
workflow, stage only the explicit source/test/Markdown files and verify remote
HEAD before reporting publication. Do not rewrite history or include artifacts.

Constraints: existing results only; no training/inference/model download/GPU or
provider actions; no new dependencies; no changed frozen thresholds or pooled
populations. Paired differences in this tool are descriptive endpoint arithmetic,
not new significance tests. Human/projector/full-platform acceptance remains open.

---

## 2026-10-26-team-demo-git-handoff.md — A-087 — Teammate-ready demo and GitHub handoff

> Original path: `docs/superpowers/plans/2026-10-26-team-demo-git-handoff.md`

## A-087 — Teammate-ready demo and GitHub handoff

> Execute inline with the existing persistent owners and normal guarded Git commands. Main alone stages, commits, publishes and checks the clean build. No temporary replacement agents or new experiment.

**Goal:** Publish the current saved-results demo to the existing private `oba00/leaflab` repository with reproducible setup/test commands and the exact minimal private evidence needed for the same experience.

**Architecture:** Preserve the canonical research checkout and live A-086/A-084 workspaces. The existing GitHub main and local master have no common ancestor, so use a native isolated publishing worktree at the fetched `origin/main`; never force-push or merge unrelated histories into user work. Copy only reviewed source/tests/docs/application assets and compact admitted records. Required ignored native readbacks remain out of Git and are supplied as a bounded hash-verified private evidence sidecar on the same private repository, not models or a whole rental backup. Existing scientific readers/pins remain authoritative.

**Stack:** Existing Python3.11.15, pytest8.4.1/Pillow12.2.0 for tests; existing locked React/TypeScript/Vite/tsx frontend. Current canonical Node is23.8.0. No new model, training, GPU rental, inference or provider action.

### Admission and invariants

- User explicitly requests add/commit/push and teammates able to run/test. Main recommended/reuses the discovered existing private repository; no new repository/account/publication.
- Storage guard passed initially at256MiB, then explicitly rebudgeted and passed at512MiB: clean publishing source <=80MiB, one dependency tree <=100MiB, ignored evidence <=75MiB, one direct-from-canonical sidecar <=75MiB, generated build <=11MiB, Git/fetch/wheel/test/receipt headroom. Stop/rebudget before exceeding it; no threshold lowering.
- Before staging and committing, run `python3 tools/storage_guard.py --staged --preflight`; exact paths only. Changed blobs <=5MiB, total changed <=20MiB, staged tree <=100MiB, Git <=1GiB. No force-added directories, hook bypass, model/array/archive/cache/private-state/LFS-pointer admission.
- Current backend saved readers require ignored native evidence. Do not make generated/mocked tests substitute for real saved readbacks, silently skip failing tests, change source hashes, copy weights or put raw experiment payloads into Git. In particular raw native-session and encoded retained-Flowers payload stay outside Git.
- Build in the isolated workspace, not over a live user build. Keep scientific outputs and user unsaved work unchanged. Preserve all existing remote history and unrelated local edits.

### Work and verification

- [ ] Existing A returns a bounded exact dependency/tracked-status/byte inventory for saved Claim/public/context/teaching/catalog, with minimal-sidecar recommendation. Existing B returns frontend command/path/fixture/build-order blockers. Read-only, no native work or new package.
- [ ] Main establishes isolated publisher from `origin/main` and records exact source scope. Fix only teammate portability: package asset inclusion, launcher defaults, documented Python selection and build-before-test ordering as actually required. Add failing generated/source tests before behavior changes; keep scientific readers unchanged.
- [ ] Main builds one private sidecar directly from canonical files, with exact allowlist/count/bytes/SHA and rights/source notices; no staging tree, weights, environments, credentials or whole output trees. Safe installer rejects traversal/symlink/nonregular/unlisted/corrupt members, verifies existing identical files without overwrite, and refuses conflicting files. Reuse existing import machinery if available rather than invent another app data owner.
- [ ] Main proves setup from the publishing checkout: no owner Downloads or private runtime path; explicit Python path; locked Node dependencies; actual typecheck/build/frontend tests and proportional saved/static backend tests with provisioned exact evidence. Recorded results remain saved, no model request. Document precise OS/version/asset limits and manual browser smoke matching the prior accepted flow.
- [ ] Existing C performs one combined source/data/secret/storage/publication review after stabilization. No repeated science audit or model execution. Main runs the storage guard, stages exact reviewed paths, commits with normal hooks, pushes a fast-forward update to the existing private repository and independently verifies the remote commit. Any evidence download is private and separately verified, never admitted into Git.
- [ ] Main supplies the actual teammate clone/setup/test/start guide, commit/repository link, honest test counts and required sidecar/optional-native limits. Reconcile assignment/status/next/contribution/weekly/registry compactly. Remove only verified redundant task-created transport/dependency/publishing copies after current canonical/off-machine custody and no-consumer checks. No automatic runtime stop or user-data cleanup.

### Rubric and handoff

Implementation, reproducibility and demo/viva readiness only. No new accuracy, field reliability, teacher inference, novelty, independent-human or institutional approval. Source: user-authorized A-086 implementation and actual browser records; current source and canonical pinned readbacks; private GitHub metadata/remote main. Assumption: team has authorized private-repository access. Main owns Git and integration; A/B audit only, C final combined review, Coordinator records. A-086's human projection/native zoom/full-AT/comprehension and recognizer limitations remain separate. Escalate only a genuinely missing destination, unsafe disclosure, unrecoverable divergence or failed storage gate—not routine setup choices.

---

## 2026-10-29-unified-workbench-design.md — One connected LeafLab workbench

> Original path: `docs/superpowers/specs/2026-10-29-unified-workbench-design.md`

## One connected LeafLab workbench

The user approved the preceding consolidation proposal with “make everything fit
together.” This is additive integration, not a replacement theme or a new study.

### Experience

One desktop entry opens Tomato. The permanent Tomato / Flowers / Research
navigation retains the ivory, forest, lilac and Instrument typography. Tomato
offers Crop comparison, Surroundings and the retained Decision Microscope
(explicitly hypothetical weighting, not new inference); Flowers offers Compare students and
Pull apart the current answer. Historical outcomes, the public-photo screen,
fixed teaching, class/case explorer, control, adaptive, Bridge, methods and atlas
remain directly reachable inside the workbench, with an explicit return.

The existing PresenterSession continues to own the image candidates, drafts,
completed native results and pending request. Tool or research switches must
not re-create it, submit inference, erase a result, or silently change replay
mode. Tomato and Flowers keep separate selections and label maps. Background
examples are a distinct 12-photo saved cohort, not arbitrary new-photo results.
Pull apart uses the current Flowers pair and the actual stored branch vectors.

The broader React research app is reused as an embedded evidence surface with
its own internal route/selection state, within the same-origin product shell.
Its redundant global navigation is removed only in explicit embedded mode.
Visible study headings, populations, scope, source links and return controls
remain. Embed messages require the exact parent/frame and origin; they cannot
submit jobs. Standalone routes stay unchanged. The original workbench is kept
mounted while evidence is open, preserving native/candidate/branch state.

### Meaningful effects

Retain crop docking and exact branch unfolding. Tool selection has a short
highlight transition; source results never count up or interpolate. Linked
research graph/table interactions stay intact. Keyboard focus returns to the
launching control; reduced motion retains the identical final information.

### Boundaries and acceptance

- Existing results/models only; no training, model acquisition, provider or PPT work.
- Saved replay, native candidates and completed native results are visibly distinct.
- All three Tomato scores, crop-truth uncertainty and closed-set limitations remain.
- Preserve positive, negative and unresolved studies and correction/regression cases.
- One canonical asset copy, no new model/data trees; original servers/builds and
  user browser work remain untouched. New preview reads canonical assets in place.
- Actual browser checks must cover Tomato crop replay, Background changes,
  Flowers correction/regression, all three branch views, evidence navigation and
  exact return, keyboard, reduced motion, and two desktop sizes. No automatic POST.
- Local inference availability is reported from the actual serving runtime, not
  inferred from old preview URLs. Unavailable service must not become saved output.

### Ownership and provenance

Main owns the presenter integration, browser QA and final handoff. Existing
Member A owns bounded serving integration; existing Member B owns research embed
adaptation. Existing Member C receives one combined stable review. No new or
replacement agents. Prior expert authorship and retained scientific provenance
remain. Rubric impact: demonstration completeness, interaction clarity,
reproducibility and honest interpretation. Human projector/rehearsal approval
and new recognition improvements are not claimed by code/browser tests.

---

## 2026-10-29-unified-workbench.md — Unified workbench implementation plan

> Original path: `docs/superpowers/plans/2026-10-29-unified-workbench.md`

## Unified workbench implementation plan

> For agentic workers: use executing-plans task by task; project persistent-team
> routing overrides temporary replacement agents. The user has approved this
> integration. Do not stop for another design approval cycle.

**Goal:** Connect the retained desktop tools through one presentation workbench.
**Architecture:** Keep the existing vanilla presenter and PresenterSession; add a
small workspace controller and tools bar. Reuse the React evidence app in explicit
embedded mode. Serve both from one bounded local origin with canonical assets.
**Tech Stack:** Existing JS modules, React/TypeScript/Vite and Python local server.

### Global constraints

Tomato first; current Flowers theme. Existing results only. No training, model
downloads, GPU/provider actions, PPT edits, replacement owners or implicit runs.
Preserve original builds/browser work and all input/result/request bindings.
64 MiB additional source/build/QA storage admission passed before implementation.
No bulk asset copies or Git staging/publication in this milestone.

### Tasks

- [x] A: Serving composition. Inspect current runtime and source manifests;
  add only needed bounded support to serve the retained presenter assets and a
  fresh research build from one origin. Test GET routing, traversal/symlink refusal,
  MIME and no eager native load. Document an exact launch using canonical assets,
  preserved workspace/allowance if applicable. Main alone launches. Do not proxy
  arbitrary hosts or silently make native unavailable appear ready.
- [x] B: Explicit research embed. Own `apps/contact/src/workbench-embed.*`,
  minimal App integration, styles and focused tests. Query `workbench=1` is UI-only;
  emit `leaflab:evidence-ready` / `leaflab:evidence-route` and accept
  `leaflab:evidence-navigate` only from same-origin parent and a bounded `/...`
  route. Embedded DOM omits duplicate global shell, retains real content and exact
  internal navigation. Standalone unchanged. No model runs or browser actions.
- [x] Main: Presenter tools/state. Own `apps/presenter/workbench.mjs`, CSS,
  `app.js`, `index.html` and tests. Permanent Tomato/Flowers/Research with task tool
  memory, saved-only Background surface, full study index and retained hidden
  evidence frame. Returning restores the exact originating task/view/branch and
  control. Parent validates messages against its exact frame and origin.
- [x] Main: Test before implementation: assert tool switches never recreate the
  session, accepted evidence routes, exact context restoration, original routes
  preserved, ready/error evidence states and no automatic command submission.
  Run `node --test apps/presenter/tests/*.test.mjs` and focused React tests.
- [x] Main: Start one new bounded preview without touching user servers/tabs.
  Use one owned Ego workspace; operate full saved flow at1440×900 and1280×800.
  Inspect actual screenshots and network, not only code tests. Export a compact
  session record; prove no POST during saved navigation. Browser failure states,
  focus return and reduced motion must be checked.
- [x] Existing C: One proportional combined code/test/actual-QA review; Main
  closes findings with focused regression/browser checks, no broad scientific rerun.
- [x] Main: Record exact entry, capabilities, verification, remaining limitations
  and owners in the checkpoint/status/next/contribution/weekly/registry. Hand back
  only the useful result tab, leaving older demos and slides untouched.

The initial pre-change tests are the existing presenter suite. Each new contract
gets a failing regression before implementation. Keep changes focused; do not
refactor scientific data or duplicate large app/assets to simplify integration.

---

## 2026-10-30-decision-playground-design.md — LeafLab Decision Playground — independent comparison candidate

> Original path: `docs/superpowers/specs/2026-10-30-decision-playground-design.md`

## LeafLab Decision Playground — independent comparison candidate

### Scope and decision

The user asks Main to try its own stronger demo while their expert works, then
compare the candidates. Earlier delegated creative discretion applies to this
isolated prototype, not replacement of the current app or editing the PPT.
No new model execution, training, data acquisition, rental or publication.

Three approaches were considered: another guided presentation (rejected because
it repeats the user's criticism); free-crop native laboratory (needs the absent
runtime/weights); an image-first decision playground (chosen for useful actual
computation available now). Current sources are resources, not the concept gate.

### One workbench, not a page tour

Flowers leads this candidate. Two permanently visible source-photo cards expose
the retained correction and regression. Ordinary and view-matched students stay
side by side. No Next rail, quiz, text input, mandatory inspect or fake waiting.

The large image is an operable surface. Pull apart fans its actual ten captures
into an overview plus nine details. Selecting a tile shows its original bounds
on the photograph and its exact recorded224px input. No tile prediction or
attention value is invented. Escape folds it back; keyboard arrows select tiles.

A physical whole/detail balance changes a precise calculated probability mix
for both retained students. The recorded50/50 state is distinct from a clearly
marked counterfactual: this is arithmetic on frozen recorded branch vectors,
not a trained or executed model variant. Show the actual new leading classes,
their reference examples when available, all102 class values and exact winner
regions. Find next turn locates an upper-envelope decision boundary, not a
favorable chosen threshold. If no turn exists, say so. Original results remain
recoverable with one Reset50/50 action.

The competition has a common0–100% raw-score axis. Class identity is stable
through sorting; winner and source-reference labels are redundant with colour.
The source photo/teacher recipe does not change when weights do. A separate
training class example is never presented as a nearest neighbour or explanation.

Keep up to four observations including photo, both students, mix, winners,
request and receipt pins. Returning to one restores that exact calculation;
export is source-bound and explicitly saved/counterfactual, never a new result.
The full retained study remains one optional context panel with gains and harms.

### Appearance and motion

Warm ivory, forest typography, lilac A and terracotta B; current local Instrument
fonts, no new dependency/font/image downloads. At desktop widths use18px body,
large40–56px leading labels and24px score figures, with scroll rather than
shrinking. Direct manipulation updates immediately; short transform/opacity
transitions follow. No counting of recorded values, fake scans or attention.
Reduced motion preserves the same final information without spatial travel.

### Data and boundary

Read the verified expert packet in place, without expanding/copying assets.
Reuse its byte-verified102-class receipt adapter and exact photo/capture bytes.
Only photos74 and4 have complete branch receipts; both are intentionally
selected previously examined examples, not a representative accuracy sample.
The aggregate study is6149 photographs across three separately fitted seeds,
not the two displayed images. Raw class scores are not calibrated certainty.

Source/probability validation fails closed. Failed reads show Retry and retain
no substitute output. Async photo changes use a generation token so a late
receipt cannot attach to a different image. Server accepts loopback GET/HEAD
only and source/manifest-listed members only. Native APIs remain unavailable.

### Acceptance and honest status

Test real mix arithmetic, envelope crossings (including ties/no-turn), capture
geometry, classification mode and bound export first. Test server routing and
refusal before implementation. Operate pointer/keyboard/mix/photo/observation/
export/retry in a fresh owned browser; inspect1440/1920 and reduced motion.
Check no old source/PPT/package bytes changed and old listeners remain intact.

This is a working interaction candidate, not a claim to have completed a
10–12-minute substantive final demo. Record operated coverage and a short route;
do not infer sufficient duration from an estimated script. The expert comparison
is pending their delivery. Human viewing/projector and aesthetic acceptance
remain open. New arbitrary-image crop scores need runtime integration; robust
unknown/healthy rejection needs a separately validated model/data study.

Self-review: no claim that altered fusion was trained, validated or promoted;
no fabricated tile scores; both correction and harm stay visible. Rubric impact:
operable implementation, clear method demonstration and defensible interpretation.

Owner: Main. One existing Presentation owner supplies a stabilized combined
review; no replacement/subagent or scientific-owner wake.

---

## 2026-10-30-decision-playground.md — Decision Playground Implementation Plan

> Original path: `docs/superpowers/plans/2026-10-30-decision-playground.md`

## Decision Playground Implementation Plan

> Execute inline in the existing isolated worktree. Existing Presentation owner
> provides one bounded combined review after stabilization; no new subagents.

**Goal:** Build a distinct operable image/decision candidate for comparison with
the user's expert, without changing the current demo, PPT or scientific results.

**Architecture:** Small vanilla modules in `apps/decision-playground`, reading
byte-verified retained102-class receipts/assets from the existing ZIP through
one loopback-only read-only server. Pure score/geometry/state functions have
generated tests. Source only; no duplicated payload tree or dependencies.

**Tech Stack:** Browser HTML/CSS/ES modules/SVG, Node built-in test runner,
Python standard library; reuse the existing portable packet reader.

### Global constraints

- Existing research facts and checkpoint pins remain unchanged.
- Custom fusion is counterfactual arithmetic, not native or trained output.
- Actual ten crops do not have individual predictions or attention scores.
- Both retained correction and regression are offered, selections disclosed.
-16MiB additional storage admitted including small QA/export files, no assets.
- Desktop only per user preference; readable reflow, keyboard/reduced motion.
- No model load/run/training/GPU/provider/network acquisition/Git publication.

### Tasks

- [x] Create failing pure-model tests in `apps/decision-playground/tests/lab.test.mjs`:
  mix102 normalization/endpoints, invalid vectors/weights, stable ties, true
  winner-region envelope, next turn/no-turn, exact nine-crop bounds and labelled
  source-bound exports. Run `node --test apps/decision-playground/tests/lab.test.mjs`;
  expected failure: missing exported functions, then implement `lab.mjs` and
  rerun until green. Example: `mix([.8,.2],[.2,.8],.25)` must return `[.35,.65]`.
- [x] Add failing routing tests in `tests/presentation/test_decision_playground.py`
  for exact source whitelist, encoded traversal, external Host, write refusal,
  missing packet member and MIME. Implement `tools/serve_decision_playground.py`.
  Existing `Packet.read` remains the only asset-byte access; no runtime starts.
- [x] Implement `index.html`, `playground.css`, `render.mjs` and `app.mjs`:
  one permanent bench, two photo choices, actual capture geometry/fanout,
  continuous shared mix, both student outcomes,102-class competition, honest
  next-boundary jump, four observation slots, export and source panel. Reuse
  `loadTenViewReceipt` with exact SHA and async generation checks. Include
  native range controls, focus-preserving incremental updates and Escape.
- [x] Start one task-owned read-only server with the existing verified ZIP;
  browser-test pointer/keyboard, both cases, arbitrary mix/recorded reset,
  real turn/no-turn, exact tile selection, observations/export, retry/stale
  response, reduced motion and1440/1920/reflow layouts. Fix found issues with
  focused regression tests. Preserve user workspaces and existing listeners.
- [x] Request one combined source/render/scientific-boundary review from the
  registered Presentation owner. Main resolves actionable findings without a
  fabricated second ACCEPT or new scientific audit. Run one final proportional
  verification and archive only small useful QA, not a duplicate asset bundle.
- [x] Save final candidate/checks/limits, comparison criteria and a short operator
  route; update compact status/next/contribution/weekly/registry. Deliver the
  new separate URL. No claim of10–12-minute completeness or expert comparison
  before those are actually demonstrated; no commit/push in this request.

Self-review: each state comes from an explicit source or calculated scenario;
the old product is not overwritten. No blank instructions or hidden model work.

Final: [candidate and source/browser verification](../../DECISION_PLAYGROUND_20261030.md).
25 Node /35 Python final checks passed. Existing reviewer REVISE C0/I1/M1 on
its earlier snapshot; Main closed both findings with focused source/preview
decoding tests and actual browser fixtures, no invented second ACCEPT. Two
task-only development listeners were replaced as source routes changed; final
61428/PID17787 remains for user comparison. User app/PPT/ZIP/source bytes intact.
Source-only `photo.mjs`/`dock.css` were added to enforce admission and legibility;
there is no additional asset tree, dependency install or model execution.

---

## 2026-10-30-challenge-extension-design.md — Keep and extend the Decision Playground

> Original path: `docs/superpowers/specs/2026-10-30-challenge-extension-design.md`

## Keep and extend the Decision Playground

### Approved direction and ownership

The user likes the existing candidate, explicitly says to keep it, and asks for
substantially more useful operations after supplying Challenge Studio. This
implements that additive direction within Main's existing delegated discretion.
It does not approve replacement, training, local model execution or spending.
Main owns implementation and actual browser QA. One existing Presentation owner
receives a combined stabilized review, not a replacement team or routine wake.

### Source review and choice

Read the expert's complete pasted response, concept, technical contracts and
data-building source. Operate its standalone HTML in new owned Ego36. The crop,
five-frame sweep and carried tray really manipulate pixels; new crops remain
unscored. Its branch arithmetic and full-study class selection are useful.
The expert's elapsed QA session is not a measured human demonstration duration.

Three alternatives: transplant the new prototype (reject: user wants to keep
the bench); add unscored crop previews as the main attraction (defer: no new
model consequences); extend the existing result-backed bench with a linked
challenge wall and an image-led class/error lens (chosen). This is not a claim
that more controls make a 10-minute demo or that a real crop runtime is ready.

### Interfaces

Keep `/` as the original Decision Playground. Add `/studio`, with the same bench
plus two tool launchers. Keep the original source image, exact capture controls,
score mix, observations and reduced-motion behavior. The new full-window native
dialog preserves the bench underneath and returns keyboard focus on close.

1. **Challenge wall:** two genuine saved source photographs, A17/B17 side by
   side, one continuous whole/detail mix. Actual 50/50 stays recoverable.
   Boundaries consider all 102 classes. Both cases load atomically, admitting
   source bytes/decodes and receipts first. Never report two examples as accuracy.
   The regression remains present. Save/restore/export the complete paired state.
2. **Class lens:** all 102 actual training-reference photographs, visibly not
   test-case images or retrieved evidence. Click a class to change its retained
   cohort; add classes, restore all, select the five lower-mean classes, and switch
   seed17/29/43/all. Recalculate macro recall from integer class/seed counts.
   Keep the complete-study +4.40pp anchor fixed and visibly separate. Show four
   paired outcome counts, corrections and regressions together. For one focused
   reference class, show actual A/B confusion destinations with count-preserving
   remainder, not causal attention. Selecting a destination focuses its class.
3. **Changed-case ledger:** exact retained IDs filtered by classes/seed/outcome,
   25 rows per page. Only seed17/photo74 or4 can open the full recorded branch
   bench. Missing photographs, predicted categories and other-seed receipts are
   not invented. Other entries retain their actual reference-match facts.
4. **Saved challenges:** maximum four immutable lens/wall snapshots; restore
   state, export parameters/source identities/full paired vectors and counts.
   Original bench observations are not cleared or rewritten.

### Data and admission

Read the existing canonical expert commission ZIP in place. No extraction,
new duplicated images, models, dataset, font or dependency. Manifest-verified
`canonical_test_analysis.json` supplies 3 fits ×102 class counts and confusion
rows. The existing field-guide catalog supplies 102 training image references.
An explicit bounded read-only `/study-lens.json` projection validates label,
support, seed, diagonal, confusion sum and paired-difference consistency.
The existing 1,599 changed-case records supply correction/regression identities.
Each seed/photo pair is an outcome, not an independent photograph.

Whole/detail adjustments never change the study. Subsets are post-hoc descriptive
views, not new benchmarks; no subset confidence interval is invented. The frozen
whole-study interval remains conditional on the retained fits/test photographs.

### Motion, error and readability

Ivory/forest/lilac/terracotta and Instrument typography; large result figures,
photographs and operable44px controls. Brief linked emphasis follows state;
no fake inference, delayed numerical counting or decorative model scans.
Reduced motion retains all final states. Dialog reserves its own scroll area;
bench dock cannot cover it. Unknown/failed data is neutral and recoverable;
late operations cannot overwrite a newer selected tool/source. Closing the
dialog keeps the bench's photo/mix/capture/observations intact.

### Verification / handoff

Test-first pure aggregation, confusion accounting, changed-case selection,
cross-case mixing and immutable snapshots. Bounded server route/refusal tests.
Compare full-source sums with86.81874004494983/91.21433454469375%,1,182/417.
Browser: complete bench→wall→class lens→exact case→return flow, negative class,
each seed, multi-selection/empty/reset, pins/restoration/export, keyboard,
reduced motion, failure/late fixtures,1440×900/1920×1080/desktop zoom-equivalent.
One independent review at stabilization; Main owns fresh closure checks.
Preserve PPT, prior source manifest, user browser spaces and old listeners.
Rubric: implemented-system clarity, controlled comparison, evaluation honesty,
reproducibility and presentation; no novelty/grade/human-approval claims.

---

## 2026-10-30-challenge-extension.md — Challenge Extension Implementation Plan

> Original path: `docs/superpowers/plans/2026-10-30-challenge-extension.md`

## Challenge Extension Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans inline; persistent
> owner review at stabilization, no temporary replacement agents.

**Goal:** Add meaningful cross-case and whole-study investigation without replacing
the accepted bench or pretending that unexecuted crops have predictions.

**Architecture:** Original root remains available. `/studio` imports the existing
bench and opens one extension dialog. Shared verified receipt cache supplies the
wall; a manifest-verified projection supplies the class lens. Pure calculation
and render modules stay separate from DOM ownership.

**Tech Stack:** Native ES modules, CSS, native dialog, Python standard library,
Node test runner, pytest, actual owned Ego browser.

### Global constraints

- Existing results only; zero model/training/provider/writes-to-service.
- Reuse canonical ZIP/assets;16MiB additional-write admission passed.
- Keep original demo, observations, source assets, PPT and user spaces intact.
- Class subsets exploratory; same-photo repeated fits not independent images.
- Exact source identity; no missing photos/predicted labels silently substituted.

#### Task 1 — verified study projection and pure calculations

Files: `tools/serve_decision_playground.py`,
`tests/presentation/test_decision_playground.py`, new
`apps/decision-playground/study.mjs` and `apps/decision-playground/tests/study.test.mjs`.

- [x] Add failing tests for bounded `/studio` and `/study-lens.json` routes and
  source validation; run `python -m pytest tests/presentation/test_decision_playground.py`.
- [x] Add failing Node tests for cohort counts/macro recall, no-selection,
  per-seed differences, confusion destinations/remainder, exact changed-case
  selection and two-source wall outcomes. Run `node --test apps/decision-playground/tests/study.test.mjs`.
- [x] Implement projection and pure interfaces:
  `cohort(data, ids, seed)`, `confusions(data, classId, seed, limit)`,
  `changedCases(records, ids, seed, outcome)`, `wall(contexts, weight)`.
  Reject invalid IDs/seeds rather than silently widening scope.
- [x] Run generated and actual source arithmetic checks, including all102,
  passion flower, five lower classes and each fitted seed.

#### Task 2 — additive image-led tools

Files: new `studio.html`, `studio.mjs`, `studio-render.mjs`, `studio.css`,
`tests/studio-render.test.mjs`; minimal shared-cache exports in existing `app.mjs`.

- [x] Write failing render checks for distinct saved/what-if lanes, no fake test
  thumbnails, accessible class controls, negative outcomes and full-window shell.
- [x] Implement `/studio` importing existing bench, a shared exact-case loader,
  atomic paired wall, continuous balance and all-range leader rulers.
- [x] Add102-image class field, focused confusion paths, cohort controls and
  paged changed-case ledger; fixed complete-study anchor never takes subset values.
- [x] Implement maximum4 typed snapshots, immutable restore/export and preserved
  bench return. Local model/native execution remains impossible.
- [x] Implement linked selection, short purposeful transitions and reduced motion.

#### Task 3 — actual operation, review and delivery

- [x] Start one new loopback listener; leave61428 and all old listeners alone.
- [x] Operate new preview in Ego36 alongside expert p1; full comparison flow,
  correction AND regression, class/seed/filter/empty, pins/export/restoration,
  keyboard/focus/reduced motion, unavailable/late states and readable sizes.
- [x] Independently recompute exported numeric values and source bindings.
- [x] Run focused Node/Python suite, whitespace and preservation checks.
- [x] One existing Presentation owner combined review; close actual findings with
  fresh proof without claiming a second review acceptance.
- [x] Record actual capability and remaining native-inference gap, not unmeasured
  10-minute completion. Update compact status/next/contribution/weekly/registry.
- [x] Finish Ego36 exactly once keeping only the useful new preview. No commit,
  push, PPT rewrite, old-demo deletion, bulk extraction or paid compute.

### Final handoff

All implementation/verification steps above completed. See
`docs/CHALLENGE_EXTENSION_20261030.md` for actual evidence and remaining human/
native-runtime boundaries. Ego36 finished exactly once, keeping only p2 at
`http://127.0.0.1:62906/studio`: all102 classes/all three fits, motion enabled,
two saved challenges and the expanded bench's capture3/weight0.51/observation
preserved underneath. Expert p1 and fixture p3 closed; no operation after finish.
Existing branch/worktree kept as-is, not merged or published.
