# Superpowers Archive — Counterexample Workshop and Image Instruments

Design specifications and implementation plans from `docs/superpowers/` covering the counterexample workshop, open image workshop, instruments, evidence/model duel, pixel reveal, scan/zoom, task workspaces, and live completion.

Merged from **29** original documents (verbatim full text preserved under each original path).

## Contents

- [`docs/superpowers/specs/2026-10-30-counterexample-workshop-design.md`](#docssuperpowersspecs2026-10-30-counterexample-workshop-designmd)
- [`docs/superpowers/plans/2026-10-30-counterexample-workshop.md`](#docssuperpowersplans2026-10-30-counterexample-workshopmd)
- [`docs/superpowers/specs/2026-10-30-open-image-workshop-design.md`](#docssuperpowersspecs2026-10-30-open-image-workshop-designmd)
- [`docs/superpowers/plans/2026-10-30-open-image-workshop.md`](#docssuperpowersplans2026-10-30-open-image-workshopmd)
- [`docs/superpowers/specs/2026-10-30-workshop-instruments-design.md`](#docssuperpowersspecs2026-10-30-workshop-instruments-designmd)
- [`docs/superpowers/plans/2026-10-30-workshop-instruments.md`](#docssuperpowersplans2026-10-30-workshop-instrumentsmd)
- [`docs/superpowers/specs/2026-10-31-connected-investigation-design.md`](#docssuperpowersspecs2026-10-31-connected-investigation-designmd)
- [`docs/superpowers/plans/2026-10-31-connected-investigation.md`](#docssuperpowersplans2026-10-31-connected-investigationmd)
- [`docs/superpowers/specs/2026-10-31-continuous-demo-design.md`](#docssuperpowersspecs2026-10-31-continuous-demo-designmd)
- [`docs/superpowers/plans/2026-10-31-continuous-demo.md`](#docssuperpowersplans2026-10-31-continuous-demomd)
- [`docs/superpowers/specs/2026-10-31-evidence-duel-design.md`](#docssuperpowersspecs2026-10-31-evidence-duel-designmd)
- [`docs/superpowers/plans/2026-10-31-evidence-duel.md`](#docssuperpowersplans2026-10-31-evidence-duelmd)
- [`docs/superpowers/specs/2026-10-31-image-lab-proportions-design.md`](#docssuperpowersspecs2026-10-31-image-lab-proportions-designmd)
- [`docs/superpowers/plans/2026-10-31-image-lab-proportions.md`](#docssuperpowersplans2026-10-31-image-lab-proportionsmd)
- [`docs/superpowers/specs/2026-10-31-native-tool-pages-design.md`](#docssuperpowersspecs2026-10-31-native-tool-pages-designmd)
- [`docs/superpowers/plans/2026-10-31-native-tool-pages.md`](#docssuperpowersplans2026-10-31-native-tool-pagesmd)
- [`docs/superpowers/specs/2026-10-31-pixel-reveal-design.md`](#docssuperpowersspecs2026-10-31-pixel-reveal-designmd)
- [`docs/superpowers/plans/2026-10-31-pixel-reveal.md`](#docssuperpowersplans2026-10-31-pixel-revealmd)
- [`docs/superpowers/specs/2026-10-31-scan-and-zoom-experiments.md`](#docssuperpowersspecs2026-10-31-scan-and-zoom-experimentsmd)
- [`docs/superpowers/plans/2026-10-31-scan-and-zoom-experiments.md`](#docssuperpowersplans2026-10-31-scan-and-zoom-experimentsmd)
- [`docs/superpowers/specs/2026-10-31-task-workspaces-design.md`](#docssuperpowersspecs2026-10-31-task-workspaces-designmd)
- [`docs/superpowers/plans/2026-10-31-task-workspaces.md`](#docssuperpowersplans2026-10-31-task-workspacesmd)
- [`docs/superpowers/specs/2026-11-01-experiment-workbench-design.md`](#docssuperpowersspecs2026-11-01-experiment-workbench-designmd)
- [`docs/superpowers/plans/2026-11-01-experiment-workbench.md`](#docssuperpowersplans2026-11-01-experiment-workbenchmd)
- [`docs/superpowers/specs/2026-11-01-model-duel-design.md`](#docssuperpowersspecs2026-11-01-model-duel-designmd)
- [`docs/superpowers/plans/2026-11-01-model-duel.md`](#docssuperpowersplans2026-11-01-model-duelmd)
- [`docs/superpowers/specs/2026-11-01-model-duel-clarity-design.md`](#docssuperpowersspecs2026-11-01-model-duel-clarity-designmd)
- [`docs/superpowers/plans/2026-11-01-model-duel-clarity.md`](#docssuperpowersplans2026-11-01-model-duel-claritymd)
- [`docs/superpowers/plans/2026-11-01-workshop-live-completion.md`](#docssuperpowersplans2026-11-01-workshop-live-completionmd)

---
## docs/superpowers/specs/2026-10-30-counterexample-workshop-design.md

# Challenge the answer — additive image experiment

## Choice and authority

The user asked Main to choose among the twenty expert ideas, add its own better
ideas, preserve the liked demo, and work while they are away. Main selects a
bounded Counterexample Workshop plus Evidence Microscope. Field Detective needs
authentic linked same-specimen photos; Teacher Workshop needs new training.
Neither is silently substituted. No routine design-approval loop under this
explicit delegated decision. The existing private Git release393ad4e remains.

## The activity

Keep the Flowers ivory/forest/lilac theme and large image-led composition. A new
optional `/workshop` page is separate from the published `/studio` and original
Tomato presenter. Choose one of the two existing reviewed Flowers photos, drag a
region, then run both frozen A17/B17 on: a full-frame PNG control, the crop, and
the same region covered in mid-grey. The source image and full-control answers
stay anchored. New results show the actual input and both full102-class vectors.
Drawing only changes the draft. A previous completion never becomes its score.

An optional three-crop sweep uses current, left-shifted and right-shifted bounds,
deduplicates identical edge-clamped crops and includes every attempted condition.
It seeks a changed top label relative to that model's full-frame PNG control,
not a correct crop, disease localization, attention, or a population robustness
claim. No change found is a real outcome. Crop removes context and changes scale;
cover introduces an artificial occluder. Neither establishes causal explanation.

## Runtime and provenance

Use the existing Python3.11.15/torch2.11.0 environment and unchanged
DemoRecognitionService/flower_guide/runtime pins. Main alone executes CPU checks.
Both models receive identical immutable bytes, float32,2threads, no teacher,
controller, optimizer, training, download, new weights or paid compute. Exact
source bytes can be inspected separately; PNG control is NOT assumed equal to
the original saved JPG. Reuse identical completed conditions within this new
task's16-pair budget; never reopen or reset old native owners to get more budget.

The new service owns a fresh private journal; it refuses existing directories.
Persist intent before model submission, then validated native result and actual
transformed input once. After ambiguous acceptance recover by known-ID GET only.
Never automatically retry failed/unknown native work. Every accepted condition,
including failures and unchanged outputs, remains in the ledger. Up to16 unique
pair commands; bounded128MiB output,25GiB free reserve;256MiB total write admission
for code/generated tests, private inputs/results, screenshots and export. No model
copies, archive rebuild or expanded evidence tree.

## Acceptance

Test geometry, source identity, exact crop/cover/control pixels, idempotency,
same-ID conflict, job cap, origin/cookie protection, immutable result ownership,
explicit retry/recovery, empty/failure/no-change states, full vectors and exports.
Operate native browser flow on actual frozen models and both existing sources;
inspect returned captures, identity, execution counts and child closure. Test
keyboard, visible focus, reduced motion and two desktop sizes. One combined
existing-owner science/code review after stabilization. Human rehearsal and
physical projection remain open; no invented10-minute duration.

PPT, protected user tabs, saved demo state and all original studies stay untouched.

Self-review: roles and model IDs are not conflated; the full study remains a
separate anchor; this is an exploratory intervention on two exposed examples.

Rubric: implementation depth, interactive demonstration, reproducibility and
critical interpretation. Sources: supplied twenty-direction brief, prior live
CPU QA and existing pinned scientific source. No new literature claim.

## docs/superpowers/plans/2026-10-30-counterexample-workshop.md

# Challenge the answer implementation plan

> Execute inline using executing-plans in the existing managed worktree. Existing
> CV owner is the bounded independent reviewer; no replacement agents.

**Goal:** Add a real image-intervention instrument without replacing the liked demo.

**Architecture:** New loopback launcher wraps the unchanged serial paired native
service, verified existing archive and bounded task journal. New standalone UI
shares the existing typography/assets, preserves completed inputs, and never
turns a draft into a prediction. Pure geometry and interpretation modules have
generated tests; Main runs actual browser/native checks separately.

**Stack:** Existing Python3.11/Pillow/torch environment; vanilla modules/Node tests;
Ego browser. No dependencies, weights, training or teacher extraction acquired.

## Task1 — bound native intervention adapter

Files: `tools/serve_counterexample_workshop.py`,
`tests/presentation/test_counterexample_workshop.py`.

- [x] RED: use tiny generated RGB images to assert PNG control identity,
  crop coordinates and unchanged outside-cover pixels; reject wrong bounds.
- [x] GREEN: `make_input(raw,kind,bounds)` returns exact encoded bytes; the adapter records geometry.
- [x] RED/GREEN: `Workshop.submit(body)` journals an immutable validated request
  before native admission; exact condition cache, conflicting-ID refusal,
 16-command cap, GET-only recovery and single active request.
- [x] Serve `/workshop`, `/workshop/state`, `/workshop/jobs/<id>` and exact-bound
  input/result/export routes behind loopback Host, Origin and private cookie.
  Keep `/studio` read-only and unchanged.

## Task2 — image instrument and complete ledger

Files: `apps/decision-playground/workshop{.html,.css,.mjs,-model.mjs,.test.mjs}`.

- [x] RED/GREEN geometry normalization, 3-crop planning/dedup, state ownership,
  no-change classification and all102-class response summary.
- [x] Image-led draft rectangle with pointer/keyboard bounds; actual crop/cover result preview;
  primary Test region runs control/crop/cover serially using new IDs once.
- [x] Shared-scale before/after results, actual input capture reveal, request
  recovery, complete tested-condition history and raw JSON export.
- [x] Optional3-crop sweep with fixed declared candidate list and no suppression
  of unfavorable/failed/unchanged outcomes. Reduced motion and visible focus.

## Task3 — actual acceptance and handoff

- [x] Run focused Node/Python suites and one preserved v2 regression suite.
- [x] Start new owned private server only after storage/model metadata gates.
- [x] Main: real browser drag→run→result→capture→sweep→restore/export; second
  reviewed photo, reduced motion, keyboard and desktop resizing; no automatic
  replay of completed native conditions.
- [x] One combined existing CV review and scoped fixes; verify exported actual
  input/model identities, output vectors, forward counts and child closure.
- [x] Update compact QA/status/next/contribution/weekly/registry. Retain working
  preview for user and report honest limits. Existing PPT/demo unchanged.

## Final evidence

[Actual capabilities, native/browser QA and limits](../workshop_iterations.md#docscounterexample_workshop_20261030md).
53 Node/68 Python pass.10 pairs/20 student forwards/zero teacher; both control
pairs exactly agree. Both Important review findings closed by Main; verdict
remains REVISE C0/I2/M0, not a fabricated second ACCEPT. Explicit closed-journal
maintenance preserved10 attempts with6 remaining and no replay. Redundant
22.7MB browser-export QA copy removed after byte/record verification; canonical
trial receipts remain. Human rehearsal/projector acceptance is not claimed.

## docs/superpowers/specs/2026-10-30-open-image-workshop-design.md

# Open-image workshop — keep the demo, remove the two-photo restriction

## Decision and authority

The user asks why only two fixed photographs are available and requests more
functionality. This continues their explicit delegation of design decisions and
existing-team work on 6.1 Sol Max. No routine approval loop or new team. Keep the
liked Flowers theme, all previous demos, PPT, existing results and user tabs.
No training, teacher extraction, new model/data download, GPU or publication.

Choose a searchable image library plus local uploads and two meaningful image
challenges. Merely adding hand-picked favourites would not solve freedom of
choice; running a hidden search for impressive outcomes would distort the demo.

## Experience

The current workbench remains one image-operated workspace. Its chooser gains
**Browse 204 photos**, **Surprise me**, and **Your photo**. The first two use the
existing two training references for each of all 102 classes, without ranking
by model results. The two reviewed correction/regression photos remain visible.
A searchable image sheet uses large thumbnails, class names and explicit
training-reference badges. Surprise me chooses uniformly from the full library
(not by score); choosing only registers/displays a source, never runs inference.

Users may analyse a whole photograph, operate the existing crop/cover/sweep, or
test **Blur & black-and-white**. That last action compares one fixed Gaussian
blur (radius 4 pixels) and grayscale conversion against the same-photo PNG
control. Previews/drafts never acquire a score until a real completed response.
All variants reuse the difference lens, 102-class table, tray and complete ledger.
The image transformation is an input sensitivity challenge, not an attention
map, robustness benchmark, explanation, correction or newly trained method.

Unknown-upload labels stay unknown. Training labels apply to whole reference
photographs, not crops. The existing official-test study remains separate.
Local upload bytes never leave the loopback service. No external upload/API.

## Stable interface between owners

- GET `/workshop/library`: `{schema:'leaflab.workshop-library.v1', class_names,
  items:[{id:'flower-reference-N',class_id,display_name,image_url,split:'train',credit}]}`.
  Exactly the existing catalogue entries, deterministically sorted by class/ID.
- POST `/workshop/sources`: either `{library_id}` or `{data_base64,display_name}`,
  never both. Returns a source object and performs **no model call**. Dedupe
  repeat registration, preserve immutable bytes/metadata; do not trust paths.
- Source object: `{id,title,image:{url,sha256,mime,bytes,width,height},
  reference:{class_id,display_name,...}|null,
  origin:{kind:'reviewed'|'training_reference'|'upload',split,credit,scope}}`.
  Existing reviewed IDs remain `flowers-74`/`flowers-4`. Library IDs become
  `reference-N`; uploads use a content-derived safe ID. `image.url` is the
  same-origin `/workshop/source-images/<id>` route for new sources.
- GET `/workshop/source-images/<id>`: exact source bytes, declared MIME,
  cookie/origin-protected. No HTTP-supplied filesystem path.
- GET `/workshop/state`: existing schema/rows plus expanded `cases` and effective
  cumulative `limit`. Every old command ID and receipt remains unchanged.
- Existing jobs retain `{command_id,case_id,kind,bounds}`. `blur` and `grayscale`
  require `bounds:null`; output is RGB PNG at the oriented source dimensions.
  `blur` is PIL GaussianBlur radius 4; grayscale is ImageOps.grayscale → RGB.
- New static module allowlist: `workshop-picker.mjs` if used by the frontend.

Main owns pure `workshop-model.mjs` contracts: `plan('whole',...)` is
original/control only; `plan('stress',...)` adds blur/grayscale. `candidateClasses`
accepts null source class without inventing one. `comparisonSpec` admits a
same-source/same-canvas wipe for cover/blur/grayscale, with null bounds for the
latter two, and retains the existing exact crop geometry checks.

## Runtime, storage and continuation

Keep model weights, preprocessing, inference arithmetic and scientific helpers
unchanged. Only the operator request service may accept a bounded `max_jobs`
option (default 16, at most 64); no HTTP/environment override. One owned CPU
child, two frozen student forwards per pair, existing timeout and validation.

This new scope authorizes a one-time **cumulative 64-pair** workshop allowance,
not clearing/replaying the old 15 commands or silently recycling an owner.
The operator CLI `--extend-limit 64`, only with closed maintenance resume,
writes an immutable extension receipt binding the old limit, current count,
new limit, date and this scope. Repeated matching admission reads that receipt;
conflicts fail. The original session remains immutable. All future resume
checks apply the effective bound and cannot refund failed/accepted attempts.

Main alone may perform one maintenance stop/resume after fresh no-active-job
and exact-owner checks, retaining the same workspace and port. Never interrupt
user native work; never replay native jobs. Preserve unsaved browser metadata
by leaving user-owned tabs alone. No server change before generated tests pass.

Sources: JPEG/PNG only, ≤8 MiB, one frame, oriented dimensions at least 32×32
and at most 20 million pixels. At most 16 unique uploaded sources / 128 MiB;
library registration references canonical packet bytes rather than copying them.
The private workspace has a 1 GiB hard limit, including inputs/results/sources;
pre-admit the worst next input/result write, enforce the 25 GiB free reserve,
and refuse before native acceptance if insufficient. No model copies/caches.
Current implementation/QA write admission is 256 MiB including small source,
generated fixtures, ≤8 actual new pairs, screenshots and one verified export;
remove redundant QA export after checking canonical receipts. Future explicit
user operations retain their own per-write resource admission.

## Acceptance and attribution

Generated tests must cover source identity, image/file/decode/bounds failures,
training/upload label distinction, duplicate registration, cookie/origin/size
gates, all old ownership/idempotency rules, effective cumulative limit, closed
resume, source persistence and every immutable transformation.

Browser checks: library/search/random/upload, both new transformations and old
crop/tray/inspectors, unknown label, no inference on choose, native controls,
reload/history preservation, keyboard/reduced motion, failure/late selection,
readable desktop layout and exact full export. Main performs ≤8 new CPU pairs,
not an exhaustive 204-photo run. One combined independent existing-owner review
after stabilization; affected owners do not self-certify their own code.

Rubric: implementation depth, demonstrable use, controlled comparison,
reproducibility and critical interpretation. Existing team/expert/photographer
credit remains. Internal AI review is not scientific or human visual approval.

Self-review: no source is called unseen; registration is not inference; random
selection is not a representative evaluation; the 64 allowance is an explicit
new-scope extension with old counters retained, never an automatic reset.

## docs/superpowers/plans/2026-10-30-open-image-workshop.md

# Open-image Workshop Implementation Plan

> Execute with executing-plans in the existing managed worktree. Route bounded
> implementation through the registered CV and Presentation owners, not new
> agents. Main integrates and operates the browser/native service.

**Goal:** Replace the two-photo restriction with an image library/local uploads
and visible blur/grayscale challenges, without replacing the liked demo.

**Architecture:** Extend the existing private journal/service and static
workshop. Retain immutable command/source identities and all prior records.
No changes to frozen scientific model helpers or previous demo source.

**Stack:** Existing Python/Pillow/local CPU service, vanilla JS/CSS, Node tests,
pytest, Ego browser. No dependencies/downloads.

## Global constraints

The [design](../specs/2026-10-30-open-image-workshop-design.md) is authoritative.
204 existing training references; uploads ≤8 MiB / 20 MP, JPEG/PNG, max 16.
64 cumulative pairs only via an explicit immutable closed-resume extension;
1 GiB workspace / 25 GiB free reserve. ≤8 real QA pairs. Old history/PPT intact.

## Task 1 — sources, transformations and cumulative continuation (existing CV)

Files: `tools/serve_counterexample_workshop.py`, optional focused helper
`tools/workshop_sources.py`, `src/leaflab/app/demo.py` (operator max_jobs only),
`tests/presentation/test_counterexample_workshop.py` and focused new source tests.

Consumes the API/source schema in the design. Produces the library/source
routes, blur/grayscale kinds, source restoration and `--extend-limit 64`.

- [x] RED tests: `make_input(raw,'grayscale',None)` has equal RGB channels and
  original dimensions; `make_input(raw,'blur',None)` equals GaussianBlur(4).
  Reject bounds for either. Run focused pytest and verify missing-feature fail.
- [x] Implement exact transformations, with no resizing or invented scores.
- [x] RED generated catalogue/upload tests: 204 deterministic sources; exact
  hash/dimensions; null upload reference; duplicate bytes registration; corrupt,
  multi-frame, oversized, too-small and unknown MIME refusal; no engine calls.
- [x] Implement source registry and routes with cookie/origin/body limits,
  hash-bound canonical library reads and exclusive private upload writes.
- [x] RED resume/limit tests: all old receipts preserved, default16 unchanged,
  one explicit extension to64, repeat receipt no duplicate, conflict refusal,
  source/byte mutation rejection and unchanged failed-attempt accounting.
- [x] Implement extension and bounded operator max_jobs; no runtime/science edits.
- [x] Run affected generated suites; hand off exact CLI/API and test evidence.
  No native/browser/server action by owner; no Git writes.

## Task 2 — meaningful photo freedom (existing Presentation)

Files: `apps/decision-playground/workshop.html`, `workshop.css`, `workshop.mjs`,
optional `workshop-picker.mjs`, new `workshop-picker.test.mjs`.
Do not edit Main-owned `workshop-model.mjs` or CV-owned backend.

Consumes source/API contracts above and Main's plan/candidate/comparison helpers.
Produces searchable library, unbiased selection, upload and whole/stress actions.

- [x] RED pure-picker tests for all 204 entries, search without score filtering,
  injected random index over full library, null reference and unsafe image URL.
- [x] Implement picker, thumbnail loading/failure, class labels and local-only
  upload, with exact source hash/dimensions verified before use.
- [x] Integrate whole/stress actions; source changes never start model requests.
  Distinguish draft, running, completed and previous-source results.
- [x] Update every old two-photo/string-split assumption, null reference copy,
  tray/ledger/lens/exports and persistence. All source metadata remains bound.
- [x] Preserve visible toolbar/reserved scroll area, theme and desktop sizes;
  no static counters or supplied study results used as new image responses.
- [x] Run focused Node tests/checks; hand off. No browser/native/Git actions.

## Task 3 — pure orchestration contracts (Main)

Files: `workshop-model.mjs`, `workshop-instruments.test.mjs`, `workshop.test.mjs`.

- [x] Add RED expectations:
  `plan('whole',id,b,w,h).map(x=>x.kind)` equals `['original','control']`;
  stress equals `['original','control','blur','grayscale']` with null bounds.
  `candidateClasses(row,null)` returns actual A/B classes only.
  `comparisonSpec(blur,control).mode === 'wipe'` with null bounds and same canvas.
- [x] Run Node RED, implement these exact contracts, then GREEN; reject unknown
  plans and preserve existing crop/sweep/control and four-trial tests.

Main checkpoint: 6 new tests failed for the expected absent behavior, then
24 focused tests passed. Also distinguish completed blur/grayscale response copy.
Fresh live read: 16/16 completed (one additional user cover), no active request.
No maintenance or new native inference performed yet; preserve all sixteen.

## Task 4 — integration, native/browser verification and handoff (Main)

- [x] Integrate both owners, run all affected Node/Python tests. One combined
  independent review via existing C, then Main closes scoped findings.
- [x] Read live state/exact PID, preserve current session metadata. Only if
  quiescent stop its exact owned process gracefully; verify closure and receipts.
- [x] Once-only closed resume of same workspace/port with extension receipt;
  read back old IDs/counts before any new inference. No old job replay.
- [x] In a new owned browser workspace test chooser/search/random/upload and
  malformed/decode failures without touching protected tabs. Run ≤8 native
  pairs through explicit actions on two additional photos, retain all outcomes.
- [x] Verify control parity, actual inputs/full vectors, each transform, no
  implicit POST, label scopes, old/new restore, tray, keyboard/reduced motion,
  desktop screenshots and full export. Remove verified redundant QA export.
- [x] Update compact status/next/contribution/weekly/registry and capability QA.
  Finish browser once keeping the final result page; report limitations honestly.
  No automatic push, PPT work, training, GPU or new scientific claim.

Plan self-review: interfaces named, ownership separated, legacy/default tests
retained, one extension rather than reset, upload privacy and unknown labels
explicit. User delegated design/implementation; no new approval question needed.

## Final Main checkpoint

Completed 30 October 2026, approximately 15:39 UTC. All 16 prior raw receipts
remain unchanged; eight new paired CPU checks completed, now 24 used / 40
remaining under one immutable cumulative 64 extension. A further closed resume
deployed Main's save-accounting fix without another extension or native replay.
147 Python / 81 Node tests pass; actual source/transform/browser/export checks
and settled desktop screenshots were inspected. One existing C review remains
REVISE C0/I1/M0, its I1 closed by Main's RED→GREEN repair, not a second ACCEPT.
Owned browser space 39 finished exactly once with p1 kept and the 204-photo
library open; protected user tabs untouched. Temporary duplicate QA artifacts
removed after verification. [Complete handoff](../../WORKSHOP_OPEN_IMAGES_20261030.md).

## docs/superpowers/specs/2026-10-30-workshop-instruments-design.md

# More to operate — image lens, real references and challenge tray

## Choice

The user likes the actual Counterexample Workshop and asks for more. Main's
delegated design discretion remains; no repeated approval loop. Keep the
Flowers theme, previous tools, native owner and ten results intact.

Alternatives: more native transforms would consume the remaining budget without
giving the audience enough visual meaning; Field Detective requires authentic
linked observations and evaluated aggregation. Choose deeper image-operated
instruments using current trials and existing reference assets, without new
training, model runs, server restart or asset acquisition.

## Three connected instruments

1. **Difference lens.** A draggable before/after wipe for the grey-cover trial
   uses its own same-photo PNG control at the exact same dimensions. For crops,
   show the original with recorded bounds beside the submitted crop, with an
   independent magnifier; never stretch mismatched canvases into a false aligned
   comparison. Changing the lens does not alter scores or submit inference.
2. **Look-alike table.** The selected trial's actual top-three A/B classes form
   an inspectable candidate strip. Choosing a class shows its actual scores
   beside two real training reference photos and the exact submitted image.
   Also allow the whole-photo reference class and all102 named classes.
   These are labelled class examples, not nearest neighbors, explanations,
   new model outputs or ground truth for the crop. Query/reference zoom is
   independent; images retain source credit and unavailable states.
3. **Challenge tray.** Keep up to four completed trial IDs; drag/reorder or use
   keyboard buttons, restore an input, and compare the selected trials side by
   side. Each retains source, kind, bounds, both real outputs and its matching
   control. Cross-photo comparisons do not pool accuracy. The complete ledger
   and export remain intact; tray selection is explicitly a selected subset.

## Ownership and integration

Extend the existing served workshop HTML/CSS/JS and pure model helpers; no
backend or model source changes and no restart of53800. Use the existing
metadata-only field-guide catalogue; require the102-name class map and train
split. URL paths stay under the declared local reference route. Late image
loads cannot overwrite a newer selection. Dialogs preserve focus and Escape.
Keep/pointer/zoom/wipe/reference-selection/reorder/export perform no POST.

Store only bounded trial IDs/selection metadata in the current sessionStorage
entry. Never duplicate native vectors/images into another persistent cache.
Native pending/busy state disables tools that would change the active result.
Four-slot selection is not a filter on the preserved full ten-trial history.

## Verification and limits

Test exact source/dimension matching, candidate ordering/ties/full102 vectors,
reference catalogue validation, four-slot dedup/order/remove/restore, export
metadata and DOM mode contracts. Operate the tools in one new owned browser
space; the previously finished user-owned page remains untouched. Verify ten
native rows/six remaining before and after, including reload and fault states.
Inspect1440/1920 desktop layouts, keyboard, reduced motion and image decoding.
One combined existing Presentation review after stabilization.64MiB incoming
admission covers source/tests/screenshots and a temporary export readback; no
models/dataset copies/Git bulk. No actual timed human rehearsal is claimed.

Rubric: useful interactive demonstration, evidence interpretation, provenance
and accessible operation. Main implements/verifies; existing team retains the
research/assets, external expert the concept inspiration. No new accuracy,
training, nearest-neighbor retrieval or scientific approval claim.

Self-review: each interaction has a visible consequence, no implied inference,
no crop truth, no cross-photo baseline, no hidden loss of the complete ledger.

## docs/superpowers/plans/2026-10-30-workshop-instruments.md

# Workshop instruments implementation plan

> Execute inline with executing-plans in this existing managed worktree. Use
> the registered Presentation owner for one combined review, not a replacement.

**Goal:** Add three genuinely operable image tools without replacing the liked demo.

**Architecture:** Existing static workshop files, pure helper tests, unchanged
native server/journal. Metadata-only catalogue supplies real class references.

**Stack:** Vanilla browser modules/CSS, Node tests, existing Python suites, Ego.

## Global constraints

No training/native POST/server restart/new dependencies/model or image downloads.
Startup readback superseded the older ten/six snapshot:15 existing pairs/one
remaining were found and preserved. This pass adds no native work. Old user
page/PPT/v2 stay unchanged.
Four selected trial IDs maximum; catalogue must match all102 names and train split.
Cover wipe requires same-photo/same-canvas PNG control; crops use explicit geometry.

## Task1 — pure contracts, RED then GREEN

Files: `apps/decision-playground/workshop-model.mjs` and new
`apps/decision-playground/workshop-instruments.test.mjs`.

- [x] Implement/test `comparisonSpec(row,control)` → `{mode,bounds,dimensions}`;
  refuse mismatched source/dimensions, distinguish cover wipe/crop geometry.
- [x] Implement/test `candidateClasses(row,sourceClass)` → stable union of actual
  A/B top3 and source class; no renormalization or fabricated categories.
- [x] Implement/test `referenceCatalog(value,names)` → validated class→refs map,
  exactly matching names, integer class IDs, train split and bounded local URLs.
- [x] Implement/test `keepTrial(ids,id,rows)`, `reorderTrials(ids,id,offset)` and
  `restoreTray(ids,rows)`: dedup, four-slot cap, terminal-only, immutable arrays.

Run `node --test apps/decision-playground/workshop-instruments.test.mjs`;
first assert missing helpers, then implement the interfaces to pass.

## Task2 — connected instruments and error states

Files: existing `workshop.html`, `workshop.css`, `workshop.mjs`; no new served paths.

- [x] Add Difference lens / Look-alikes / Keep trial controls and four-slot tray.
- [x] Reuse the inspection dialog with a mode/record generation token. Wipe uses
  CSS clipping of two same-canvas actual images and a native range input.
  Crop shows recorded bounds plus exact input and a1–3× independent magnifier.
- [x] Load catalogue through existing `api`, validate before displaying any
  references; show exact query and two train references with credits. Candidate
  switching/decode failure uses latest-selection guards and explicit refusal.
- [x] Implement drag/drop and equivalent keep/remove/left/right buttons;
  compare cards restore exact record, do not run a model. Persist IDs only.
- [x] Extend existing complete export with kept IDs, never replace all results.
  Keep no-change/failed results in the original ledger. Reduced motion keeps
  all final states without travel; numbers never count/interpolate.

## Task3 — actual browser, proportional regression and handoff

- [x] Run all Node workshop/v2 and affected Python suites.
- [x] New owned browser space: wipe drag/keys, crop zoom, class changes, missing
  image fixture, keep/reorder/remove/restore/compare/reload/export, both examples.
- [x] Assert requests are GET-only and state remains15used/1remaining; verify
  export retained all native records plus selected IDs. Inspect screenshots.
- [x] Existing Presentation combined review and scoped fixes, then compact
  QA/status/next/contribution/weekly/registry update. Remove redundant QA export.
- [x] Keep completed preview for user, do not claim timed human/projector approval.

## docs/superpowers/specs/2026-10-31-connected-investigation-design.md

# Connected investigation and Response Reel

The user likes Pixel Reveal and asks for greater ambition and coherence. Their
standing direction allows Main to decide and implement without an approval loop.
Keep the current Flowers theme, Tomato-first presenter, all liked tools and PPT.
No training, teacher calls, GPU, model download, cap extension/reset or publication.

## Decision

More independent tools add breadth but do not connect the existing evidence.
A trained successor would need separate scientific authority. Select a connected
investigation: shared tool navigation, source-bound drafts, and a new **Response
Reel** linking every accepted input for one photograph to both actual responses.
This is a replay/inspection addition, not another native experiment protocol.

## Experience

Replace the scattered launcher arrangement with one six-tool strip: Image bench,
Pixel Reveal, Keep / Remove, Region Scanner, Zoom Ladder, Response Reel. The same
strip appears inside the instruments. Switching preserves the verified photo,
paint draft and each geometric experiment's own configuration/selected step.
Busy/pending ownership blocks switching. Source changes never attach another
photo's mask, protocol or measured result. Existing sources and full ledger stay.

The Reel pins the whole-image PNG beside the selected actual submitted input.
Two large cards show A17/B17 winners and their uncalibrated scores. A shared
0–100% plot tracks **one named class** through the source's accepted input order.
Both models use that same class; its default is the whole-photo reference when
known, otherwise an actual control winner. It is not a training/time/accuracy
curve. Missing, failed or invalid records are visible gaps, not zero scores.

A filmstrip, keyboard scrubber, linked graph selection and Play saved controls
update the images, cards and cursor together. Hover highlights relationships;
click/scrub selects a record. Numeric values never count through fabricated
numbers. Image decode uses a latest-selection guard and an explicit unavailable
state; an old image cannot silently represent the next record. Reduced motion
preserves every datum. All source-bound rows remain visible in original order;
there is no best-score filter. Per-class choice is exploratory, not a benchmark.

Inspect the selected record's ten actual captures/all102 scores or return it to
the source tool. The main six-stop Tomato/Flowers presenter and separate Flowers
Decision Playground remain available; this does not pool their tasks/results.

## State and ownership

Pure functions own source filtering, score validation, graph segments and strict
source-bound saved selection. UI controllers own display only. The existing
workshop remains the sole native command/custody/recovery/export owner. Reel and
navigation never call execute or POST. Saved Reel selection and bounded protocol
draft cache are included in session/export metadata; outputs stay canonical.

Use the same closed journal for one quiescent static-module deployment if needed.
Inspect fresh count/ownership and old receipt hashes first. Verify native closure,
resume the same journal once without replay, and preserve the exact remaining
allowance. This pass needs **zero new paired inference tests**: replay the existing
real inputs. Do not repeat old archives/custody or expand result/model copies.

## Verification

Test first: source/hash exclusion, chronological all-outcome retention, missing
data gaps, same-class arithmetic, checkpoint compatibility, strict snapshots,
cache isolation, navigation locking and stable replay controls. Retain all prior
Node/Python checks. Actual browser QA covers the Tomato/Flowers route, shared
switching/draft restore, graph/filmstrip/scrub/Play, class changes, image decode,
keyboard/Escape/reduced motion and1294×853/1600×1000. Verify zero POST/no count
change and byte-identical old receipts. Preserve compact proof/final screenshots
only. Human rehearsal/projection remain open; no scientific gain is claimed.

## docs/superpowers/plans/2026-10-31-connected-investigation.md

# Connected investigation implementation plan

> **For agentic workers:** Use executing-plans inline with checkpoints. A bounded
> code reviewer may review after implementation; scientific owners stay frozen.

**Goal:** Connect all image tools around one photo and add actual-response replay.
**Architecture:** Pure Reel/navigation models, separate native-dialog renderer,
existing controllers and sole native owner. No new native protocol or dependency.
**Tech stack:** Vanilla ES modules, SVG/CSS, native dialog, Node tests, Python
generated regressions and the existing authenticated loopback service.

## Constraints

Follow the paired design. Preserve theme/Tomato/PPT/user tabs and every receipt.
Zero new inference/teacher/training/GPU/download/automatic retry/cap change.
No commit/push of the user's large dirty worktree. Use the existing isolation.

## 1. Pure source-bound replay and navigation

Create `workshop-reel-model.mjs`, `workshop-navigation.mjs` and their tests under
`apps/decision-playground`. Expose `reelRows(rows,source)`,
`reelFrame(row,control,trackedClass)`, `reelSeries(rows,control,trackedClass)`,
`reelSnapshot(source,rowId,classId)`, `restoreReel(saved,source,rows)`;
`labNavigation(active,locked)` and bounded `rememberDraft`/`recallDraft` helpers.

- [x] RED generated fixtures: another hash/source excluded, all terminal/pending
  rows retained in supplied order, same named class tracked in both arms,
  failure gap segments, invalid vectors/model mismatch refused, snapshot copies.
- [x] GREEN implement pure validation/segments/snapshot/cache functions; keep
  existing condition identities and native API request contracts unchanged.
- [x] Run `node --test apps/decision-playground/*reel*.test.mjs` and navigation
  tests; expected zero failures after the missing-module RED phase.

## 2. Response Reel interface

Create `workshop-reel.mjs`, `workshop-reel.css` and view tests. Controller signature
`connectReel({state,current,names,remember,show,inspect,restoreTrial})`; expose `open`, `close`,
`refresh`. It has no execute/fetch/submit dependency. Build stable original/input
images, large actual readouts, fixed same-class SVG plot, complete filmstrip,
keyboard scrub, saved Play, class choice and exact input/score inspection.

- [x] RED markup/state tests: one tracked class, shared axis, failures not zero,
  no Run/POST; stable range/image nodes and latest-decode ownership.
- [x] GREEN renderer/controller; separate selected updates from shell render.
- [x] Test replay pause on close, end and manual selection; reduced motion,
  invalid images/results and source mismatch preserve an honest unavailable state.

## 3. Connect existing instruments

Modify `workshop.html`, `workshop.mjs`, `workshop-model.mjs`,
`workshop-paint.mjs`, `workshop-experiments.mjs`,
`workshop-experiment-view.mjs` and server static FILES only.

- [x] RED same six destinations everywhere, busy/pending navigation locked,
  per-source/per-kind draft restore, saved state/export additions backward-safe.
- [x] GREEN common navigation, centralized source-preserving switching, public
  open/close adapters, strict bounded protocol cache and Reel/session metadata.
- [x] Keep old button IDs, free-form entry, state/custody owner and source checks.
  All native submission still passes fresh preflight; navigation never runs it.
- [x] Run all Node checks and114 generated Python checks, syntax/diff review.

## 4. Actual release and handoff

- [x] Read current state/process; preserve all current terminal receipt hashes
  once. Verified quiescent closure then same-journal resume once for static assets.
- [x] In one new owned browser task, operate cross-tool transitions/drafts and
  all Reel interactions, source changes, keyboard/reduced motion,
  native captures/scores, exact return and full Tomato→Flowers→Pull apart route.
- [x] Inspect actual1294×853 and1600×1000 screenshots. Verify all graph/card
  values against actual records, zero non-GET requests/count change, prior bytes.
- [x] Bounded read-only code review; close important findings with regressions.
  Update compact status/next/contribution/weekly/registry and preserve proofs.
  Leave user tabs/PPT intact. Remove only verified regenerable task duplicates.

## Final checkpoint

Implemented and actual-browser verified.191 Node +114 Python checks pass.
One exact-return code-review finding closed with tests/browser proof. Removed
hidden ledger scrubbing rebuild (3→0 mutations); reviewer confirmed no important
stale-state risk. All58 earlier receipts and input hashes verified unchanged;
35 actual graph frames/70 scores and actual in-memory export checked once.
58 complete/6 left/cap64; zero new native pairs or checkpoint loads for QA.
Actual empty/invalid/missing/source-hash rejection is covered by generated
fixtures; real browser source switching used two existing registered photos.
See [release and honest boundaries](../workshop_iterations.md#docsworkshop_connected_investigation_20261031md).
Human rehearsal/projector checks remain. No commit/push or PPT changes.

## docs/superpowers/specs/2026-10-31-continuous-demo-design.md

# Continuous demo and Tile Lab

The user requests a coherent Tomato → Flowers → Pull apart → all-tools demo,
keeps Response Reel, and wants new image interactions, not only replay. No new
training. Their standing instruction allows Main to decide/implement without
another approval loop. Preserve prior entries, theme, PPT, user tabs and results.

## Decision and alternatives

Choose an additive continuous entry `/demo`, retaining the current engines as
long-lived same-origin frames, and a new native **Tile Lab**. Rebuilding all
engines would risk the existing useful interactions. Linking separate pages
would retain their separate navigation/context. The continuous entry instead
owns only scene navigation, readiness and source handoff; child engines retain
their current data, drafts, native ownership and immutable outputs. Old entries
remain independent fallbacks, not removed or redirected.

## One visible product

Four main destinations: Tomato / Flowers / Pull apart / Image lab. Tomato opens
first. A stable Flowers-theme header, brief question, current source/status and
next action remain. Presenter rail/duplicate child mastheads are hidden only in
the embedded entry; readable content and native controls remain. Frames are
lazy-loaded once, retained on switches, and never reloaded to move scenes.

The presenter exposes only an allowlisted saved-scene bridge, not inference.
Flower74 and flower4 can move compare → branches → lab on their exact source.
The lab exposes only a guarded source/tool opener and compact context. Busy,
pending or source-loading state blocks leaving. Native commands remain behind
the existing explicit button and fresh preflight in the sole workshop owner.
If a different library/upload photo has no saved teaching receipt, show that
limit and offer an explicit saved-example return; never assign another photo's
branches. The optional Decision Playground remains accessible within the shell.

## Tile Lab — direct manipulation with actual results

Drag one of nine image tiles onto another to swap; click two or use the keyboard
for the same operation. Undo, Restore and one fixed Scatter layout animate the
same source content into place, without scoring drafts or searching outputs.
The assembled photograph is the main interactive surface. Keep the intact
grid-ready control and two large A17/B17 results beside it. An explicit Test
layout button is the only new native execution path.

Use equal integer source tiles without resampling. For oriented widthW/heightH,
tile width=floor(W/3), height=floor(H/3). The grid canvas is3×those dimensions,
cropping only the final0–2 right/bottom pixels, disclosed in the UI/receipt. Each
tile must be at least32×32. A strict permutation of0..8 maps source tiles to
destination slots. Native Pillow compositing copies each pixel once. Identity
order is a separate exact same-grid control, not inferred from the full PNG.
Compare altered output with that identity-order control; transformed truth is
unknown, raw closed-set scores uncalibrated. This tests layout sensitivity, not
attention, improvement, learning, segmentation or diagnosis.

Existing original/PNG controls are reused, then identity-grid and requested layout
run sequentially only as needed. Identical accepted requests remain deduplicated;
failed owners are not retried. Cumulative64 cap stays unchanged. No new teacher,
weights, GPU, rental or training. At most two new CPU pairs are needed for actual
release verification if capacity and safe quiescence permit; do not extend cap.

Exact tile order, grid bounds, source/input/pixel hashes and all native outputs
remain in immutable receipts/full export. Tile draft is source/hash bound and
session-restorable. Editing cannot relabel previous measurements. Reopen in Reel
restores that exact order; Reel includes every tile result in original order.
All older masks/crops/tools and the complete ledger stay accessible.

## Visual philosophy: a botanical instrument

Keep warm ivory surfaces, forest text/controls, lilac A/selection and terracotta
actions. The frame uses editorial typography and generous image area rather than
another chart index. The shared navigation is compact, consistent and readable.

Image actions explain the operation: lifted tile, target outline, position swap,
then the precise new input. Timings stay short, interrupted input never queues,
and reduced motion has identical final state. Results arrive only with native
completion; numbers never count through invented intermediate values.

Large winners and figures carry the result. Source identity, saved versus newly
measured status and remaining native allowance stay visible. Long caveats and
exact hashes move to inspection without hiding the essential scientific limits.

## Safety, tests and release

TDD covers exact tile pixels/EXIF/odd dimensions/permutation/body validation,
same-ID mismatch/dedup/failure ownership/resume/size/budget, native descriptors,
preview geometry, source-bound drafts, current-versus-previous result labeling,
session/export and exact reopening. Frame-controller tests prove one lazy load,
no native action, allowlisted scenes, busy lock, old-view retention on failure
and explicit unavailable-photo handling.

Keep all earlier tests. Main uses one new browser task, no claim/refresh of the
previous finished/user-owned tabs. Verify real drag/click/keyboard, native calls
only on explicit Test, actual image/control/card/reel/export identities, both
desktop sizes, reduced motion, reload and full continuous route. Inspect actual
frames/screenshots, not only tests. Before the one required runtime deployment,
bind current receipt bytes, confirm quiescence/closure, then resume same journal
once. Never duplicate launch, native commands or completed custody after doubt.
Human rehearsal/projector acceptance remain open; PPT untouched; no commit/push.

## docs/superpowers/plans/2026-10-31-continuous-demo.md

# Continuous demo and Tile Lab implementation plan

> **For agentic workers:** Execute inline with executing-plans and checkpoints.
> Use a bounded existing read-only reviewer after implementation. Main owns all
> native/browser/service work; scientific owners remain frozen.

**Goal:** One connected demo with a new direct image-layout experiment.
**Architecture:** Additive shell/allowlisted bridges; native tile transform under
the existing sole workshop command owner; independent display/draft controller.
**Tech stack:** Existing vanilla modules, CSS/SVG/canvas, Python/Pillow, Node tests.

## Constraints

Follow paired design. Keep all old routes/features/theme/user work/PPT/results.
No training, teacher, GPU, rental, download, cap reset/extension, commit or push.
Existing linked worktree is already isolated; no install/new framework needed.

## 1. Exact native tile protocol

Create `tools/workshop_tiles.py`, `tests/presentation/test_workshop_tiles.py`.
Modify `tools/serve_counterexample_workshop.py` only for closed tile descriptor,
transform/metadata, static routes and same-origin frame permission.

Interfaces: `validate_order(order)->list[int]`,
`tile_geometry(width,height)->dict`, `tile_input(raw,order)->bytes`,
`tile_metadata(order,width,height)->dict`. Request:
`{command_id,case_id,kind:'tiles',bounds:null,order:[nine integers]}`.

- [x] RED exact permutation, odd/exif source RGB, no interpolation, closed field
  names, identity control, native dedup/failure/admission budget and closed resume.
  `tile_input(png,[0,1,2,3,4,5,6,7,8])` equals source crop to multiples of3.
- [x] GREEN implement pure transform and integrate sole native owner; identity
  condition and cache key include order. Legacy descriptors remain byte-compatible.
- [x] Run new fixtures and all114 earlier generated Python checks; no real model.

## 2. Tile Lab controller and all-tool integration

Create `apps/decision-playground/workshop-tiles-model.mjs`, `workshop-tiles.mjs`,
`workshop-tiles.css` and matching Node tests. Modify workshop shell/controller,
navigation/model/reel names and static asset list.

Interfaces: `tileOrder(order)`, `swapTiles(order,a,b)`,
`tilePlan(source,order)`, `tileSnapshot(source,order)`,
`restoreTiles(saved,source)`, `tileReadout(row,control,names,draft)`;
`connectTiles({state,current,names,photo,execute,recover,remember,show,inspect})`
exposes `open/close/refresh/restoreRow`. Only parent `execute` may submit.

- [x] RED protocol/source/order arithmetic, key backward parity, exact session
  copies, busy guard, honest cards/empty states and seven same destinations.
- [x] GREEN pointer/click/keyboard swap, deterministic Scatter, undo/restore,
  exact canvas preview, explicit Test/cost/recovery; native response stays named
  previous if draft changes. Reuse accepted conditions; no drag-triggered POST.
- [x] Connect session/export and exact reopen; all earlier controls remain.
- [x] Run full decision-playground Node suite, syntax and diff checks.

## 3. Continuous shell and bounded bridges

Create `apps/decision-playground/demo.html`, `demo.css`, `demo-model.mjs`,
`demo.mjs` and tests. Add a saved embedded bridge in presenter code (own module
or bounded `SavedPresentationBridge` extension) and workshop's compact façade.

Scene API `open({scene,caseId})` allows tomato/flowers/branches/study/regression;
lab `open({caseId,tool})` permits existing source IDs/seven tools and never runs.
`getContext()` returns task/source/hash/selected/native lock only, no outputs.

- [x] RED scenes/path allowlists, exact source handoff, busy/pending refusal,
  missing branch source explicit return, one lazy frame load, failed transition
  keeps previous scene, no run/POST dependency in shell.
- [x] GREEN four main scene buttons, optional branch mixer, stable shared header,
  no duplicated child mastheads, alive inactive frames, previous/next context,
  keyboard/focus/reduced-motion handling. Entry `/demo` starts Tomato.
- [x] Add child-frame same-origin guard; no arbitrary commands/URL/messages.
- [x] Run presenter, shell, workshop and generated server tests.

## 4. Deploy once, actual-browser QA, handoff

- [x] Read current lightweight state and service birth, bind prior receipt hashes
  once. Only quiescent closed service resumes once to same journal/cumulative cap.
- [x] One new owned browser workspace; do not reclaim prior user result tabs.
  Test continuous Tomato/Flowers/branches/lab/all-tools route, exact source carry,
  user drafts preserved, unsupported-photo branch state, errors and readiness.
- [x] Operate real tile pointer swap, click/keyboard/undo/restore/scatter; verify
  draft no calls, one explicit identity+altered native test if capacity permits,
  exact output pixels/cards/captures/all102/reel/reopen/export and prior bytes.
- [x] Actual1294×853/1600×1000 screenshots, reduced motion, native cap unchanged,
  no unbounded retries; bounded internal review and close important findings.
- [x] Update status/next/weekly/contribution/registry and final operation handoff.
  Retain result page; leave PPT/old routes unchanged, no publication.

## Completion evidence

[Final operation handoff](../workshop_iterations.md#docsworkshop_continuous_demo_20261031md).
313 Node/141 generated Python checks pass; actual full-route desktop browser
and two native tile pairs verified. Prior58 receipt/input bytes unchanged;
60 complete/4 remaining/cap64. Native output/display pixel mismatch was found
and fixed with a hash-verified intact-grid PNG, then independently verified.
All60-trial export payload checked in memory, no duplicate117MB file. Internal
review findings closed; actual projector/timed human rehearsal remain. Native
fault/ownership cases are generated fixtures, not deliberately failed real runs.
No new training/teacher/GPU/PPT change or publication.

## docs/superpowers/specs/2026-10-31-evidence-duel-design.md

# Keep / Remove experiment and smooth interaction

## Intent and decision

The user likes the additive workshop but asks for smoother operation and a more
ambitious image-operated demonstration. Keep the current theme, tools, Tomato
demos, PPT and results. Standing direction is to proceed without routine approval
questions, use the existing team, no new training/rental/downloads. Main chooses
the bounded implementation below; no new scientific benefit claim is implied.

Alternatives: more transform presets are cheap but repeat the same gesture;
another cohort/results explorer adds depth but returns to the slide/dashboard
problem. Recommended: one complementary-pixel experiment with several rounds.

## Experience

**Keep / Remove** asks: “Is this part enough—and what happens without it?” The
presenter draws or moves one rectangle. Two large same-canvas previews update:
keep only the rectangle (grey outside), and remove it (grey inside). An explicit
Run compares both inputs on the frozen A17/B17 pair. No automatic inference on
drag, resize, selection, replay, restore or page load.

The whole-photo PNG control stays the reference. For each side, name both actual
winning categories and scores plus the change in each model's own original
winning class. Unknown crop truth stays explicit. This is not attention,
segmentation, a causal explanation or an accuracy/robustness claim.

After a completed round, Tighten window produces a smaller **draft** around the
same centre. Move it or compare again. All declared rounds remain in measured
history; no selected best outcome or hidden search. A different draft may show
its pixels immediately but cannot inherit the last completed response. Failed,
pending, unavailable and zero are distinct. Previously completed exact inputs
are reused without spending another native pair.

Use large serif headings, forest/ivory/lilac/terracotta, 18px main controls,
44px targets, visible keyboard/focus and reduced motion. Keep Run/Stop/Recover
reachable in the footer. Do not add a wizard, scoring game, fake progress,
synthetic confidence, animated numerical counting or a forced presentation route.

## Exact data contract

Extend existing `createProtocol(kind, source, options)` with kind `duel`.
For duel only, `options` is exactly `{bounds:[x1,y1,x2,y2]}`. All bounds are
integer, source-oriented, inside the image, at least32px in each dimension.
Existing scan/zoom option objects and canonical serialized plans stay unchanged.

The normal protocol identity fields/schema stay the same. Steps:

```js
{id:'duel-keep',label:'Keep only this window',bounds,area_fraction,skipped:false,
 request:{case_id,kind:'keep',bounds}}
{id:'duel-cover',label:'Remove this window',bounds,area_fraction,skipped:false,
 request:{case_id,kind:'cover',bounds}}
// requests: original(null), control(null), keep(bounds), cover(bounds), deduped.
// area_fraction describes the selected window, not a claim about visible signal.
```

Native `keep` is full original width/height RGB PNG, fill[128,128,128] outside
the exact rectangle, source pixels inside. `cover` is its existing complement.
No crop stretching. Full-frame keep equals the PNG control. Full-frame cover is
all grey; present the forced102-class choice honestly, not an unknown rejection.
`protocolView` verifies exact source/request/dimensions and uses actual vectors.
Export always derives from the same complete fetched server receipt snapshot.

View keeps the existing mount contract. For `duel`, call
`onConfigure('duel',{bounds})` and route through the existing single serial owner.
Main supplies `snapshot.duelRounds` (source-bound history entries with index,
protocol,view), `activeExperiment`, and callback `onRestore(index)` if needed.
No native/API/persistence code in view. No second queue, token, owner or cap.

## Smoothness contract

Preserve the actual native input and pointer target during dragging. Commit
source-bound geometry once a gesture completes; local draft visuals follow
requestAnimationFrame during the gesture. No full dialog replacement per frame.
Respect xMidYMid letterboxing and don't interpret margin clicks as source pixels.
Keyboard arrows move10px; Shift resizes; source geometry always stays valid.
Tighten scales each side by0.7, minimum32, clamped around the same centre.

For existing scan/zoom selections, preserve stable image/graph DOM and scroll/
focus rather than replacing the full dialog. Preload only bounded completed
input images as needed for replay; transitions are120–280ms and never queued.
State/number changes remain immediate. Reduced motion gives identical outcomes.

## Custody and operation

Fresh read-only actual state is **50 completed / 14 remaining / no unresolved**,
not the previous46/18. Preserve all50 receipts/inputs and browser spaces≤40.
Main alone actual CPU/browser/service. Use a new owned space41 only. All models,
targets and cached assets reused. Before material writes, admit320MiB upper
bound (at most4 new17MiB pair reservations, a~108MiB QA export plus its transient
browser download copy, code/screens). Initial192MiB admission was increased
before native/export writes to include that browser transport copy explicitly.

At stabilization and actual quiescence, close the existing service once, verify
native closure and resume its same journal with no cap extension/replay. Test
two complementary rounds on the reviewed flowers74; reuse an existing centre
cover so QA should need only3 new pairs, never exceed4. Stop if a new user run
or uncertain request owns the runtime. Do not reset cap64 or replay completed
custody. Keep only canonical results and compact proofs, remove redundant QA
export after verification. No Git publication or provider action this turn.

## Acceptance, review and boundary

Generated TDD checks cover complement pixels, keep journal/resume, input
identity, all old plans byte-compatible, strict source/geometry refusal,
per-model baseline deltas, rounds, fresh-snapshot export, pointer stability,
draft-vs-completed separation, keyboard and reduced motion.
Main operates actual multi-round CPU results, every selection, history/reload,
Stop after accepted pair, complementary-input inspector, export and both desktop
sizes. One existing C combined review after stabilization. Internal AI review is
not human acceptance or scientific approval. Record rubric impact (clear
implemented method demonstration and reproducibility), provenance, gains and
harms, limitations and handoff. Human rehearsal/projector acceptance remains.

## Self-review

One complementary experiment, one existing owner and one bounded milestone.
No new architecture/framework or dependency. Scope preserves earlier tools and
science. Old options stay byte-compatible; new model admission remains Main-only.
No unresolved placeholder or permission request is needed for in-scope work.

## docs/superpowers/plans/2026-10-31-evidence-duel.md

# Keep / Remove and Smooth Interaction Implementation Plan

> Use superpowers:executing-plans through the existing registered owners. No
> temporary replacement agents, automatic commit or separate approval loops.

**Goal:** A smooth complementary-pixel, multi-round image experiment in the
existing workshop, with all older tools preserved.

**Architecture:** Add full-canvas `keep` to the bounded native adapter, extend
the pure protocol with `duel`, and render through the existing instrument view
and serial owner. No new model, framework or training.

**Tech Stack:** Native ES modules/HTML/CSS/SVG, Node tests, generated Pillow/
pytest tests, existing loopback CPU service and Ego browser.

## Global constraints / shared interface

Follow `../specs/2026-10-31-evidence-duel-design.md` exactly. Initial fresh50/14,
cap64 unchanged. Main alone actual execution/browser/service; old user tabs
and PPT untouched. Existing scan/zoom plans serialize unchanged. Duel options
`{bounds}`, IDs `duel-keep`/`duel-cover`, requests original/control/keep/cover.
Reuse `createProtocol`, `restoreProtocol`, `protocolView`, `experimentExport`.
View mount adds optional`onRestore(index)`; snapshot adds`duelRounds` and
`activeExperiment`. No source/view code performs native work itself.

### Task 1 — Exact complement and pure protocol (existing CV)

Files: `tools/serve_counterexample_workshop.py`,
`tests/presentation/test_counterexample_workshop.py`,
`apps/decision-playground/workshop-protocols.mjs` and its tests.

- [x] Add RED tests: keep retains every inside pixel, grey every outside pixel,
  exact width/height, orientation, invalid/edge/full-frame bounds. Keep source
  admission and resume use the same closed request/journal, no hidden API mode.
- [x] Add RED protocol tests:
  `createProtocol('duel',source,{bounds:[10,20,70,90]})` has two exact steps;
  dimensions full canvas, area exact, invalid bounds refused, canonical restore
  catches source/hash/plan mutation; scan/zoom old option keys unchanged.
- [x] Implement keep and duel only. Include keep `fill_rgb` metadata. Reuse
  actual-vector baseline arithmetic and known refusal/serialization patterns.
- [x] Run focused Node and generated Python tests GREEN; return changed paths,
  self-review, limits and handoff. No native/browser/Git or other owner's edits.

### Task 2 — Operable arena and smooth view (existing Presentation)

Files: `workshop-experiment-view.mjs`, `workshop-experiments.css` and view tests.

- [x] Add RED tests for clear opposite previews, actual-vs-draft results,
  pending/failed states, complete model names, footer and source-bound rounds.
- [x] Implement duel in the current mount contract. Source rectangle can draw,
  move/resize by keyboard and Tighten. During gestures patch local SVG previews
  per animation frame; no run calls until explicit footer Run. Commit valid
  bounds on gesture completion, clamp portrait/landscape source coordinates.
- [x] Add source-bound round strip via `onRestore(index)`. Reopen selected
  source/plan/measurements, not a new run. Show paired actual winners/deltas.
- [x] Stabilize scan/zoom selection DOM/scroll/focus; bounded preload and short
  receipt reveal only. Never animate reported numeric values or invent progress.
- [x] Run focused tests and syntax GREEN, self-review; return handoff. Main
  performs actual browser checks. No HTML/controller/backend/native/Git edits.

### Task 3 — Shared owner integration (Main)

Files: `workshop-experiments.mjs`, `workshop.mjs`, `workshop.html`,
`workshop.css`, model/session tests as needed.

- [x] RED tests for duel launcher, original source/bounds, exact round restore,
  same serial owner, export history, clear keep input label and old lens support.
- [x] Add fourth launcher/duel label, default source-bound rectangle, snapshots,
  source-bound `duelRounds` and `onRestore` mapping. Retain old history and24
  bound. No automatic experiment execution or new allowance.
- [x] Include keep in same-canvas Difference lens and exact receipt wording.
  All source/hash/baseline/control gates stay active. Export current results.
- [x] Focused integration tests to GREEN; use storage admission320MiB before
  material output, inventory actual50 baseline before one closed resume.

### Task 4 — Proportional final verification (Main / one existing C review)

- [x] Fresh quiescence/native closure, maintenance resume, preserve50/cap64.
- [x] Use owned space41, actual two-round complement tests on flowers74: first
  centre cover reused, one new keep; second tighter rectangle keep+cover. At
  most4 new pairs, no retry or complete replay. Test Stop, then resume missing.
- [x] Operate native pointer/keyboard and slider controls, opposite previews,
  source/history/reload, selected receipt inputs/scores/lens, scan/zoom/replay,
  reduced motion and1600×1000/1294×853. No additional native tests for visual QA.
- [x] One combined review with existing C after stabilization; close findings
  with focused RED→GREEN and browser evidence, no repeated broad review gate.
- [x] One final affected suite and complete export verification: original50
  unchanged, all new exact complementary pixels, every result/round/delta and
  cap preserved. Keep compact proof; remove redundant export after custody.
- [x] Add strict exact-source/hash/window fragment link after RED; fresh-browser
  cached2/2 and invalid-link refusal GREEN, zero model requests/history invention.
- [x] Update handoff/status/next/contribution/weekly/registry, finish browser
  exactly once keeping the result. No PPT/Git/provider mutation.

## Self-review

Every specification requirement maps above; public APIs/IDs/options agree.
Risk is faithful pixels, native ownership, truthful draft/result association,
and gesture continuity—not scientific protocol changes or new fitted models.

## Final checkpoint — supersedes construction below

Complete:159Node/92Python, three new actual CPU pairs/six student forwards/zero
teacher.53 completed/11remaining/cap64/zero unresolved, prior50 unchanged.
Existing C's single REVISE C0/I1/M0 atomic-export finding closed with three
generated regressions and one complete actual export proof, not a second ACCEPT.
A second justified quiescent maintenance deployed that repair; closure-5 proves
native closure at53. CurrentPID48248/session31041/resume-6 preserves53 without
replay. Fresh-page hash-fragment link opens exact measured bounds without native
requests; query URLs are not served by the strict prototype router. Actual
pointer/keyboard/Stop/reload/resume/inspector/replay and1294/1600 layouts checked.
Verified-redundant export/five earlier screenshots removed,107,845,436B freed;
canonical results/proofs/session metadata/two final screenshots remain.
[Final handoff](../../WORKSHOP_KEEP_REMOVE_20261031.md). All owners frozen; no
new training/GPU/PPT/publication or automatic native work. Human rehearsal and
projector acceptance remain.

Historical construction checkpoint: existing CV complete/frozen;58 generated Python and
23 protocol tests pass. Main6 integration tests pass; fresh generated affected
Python89/89. Actual browser drawing caused24 hidden instrument mutations across
eight moves before the connector guard, zero after it. Old26105/resource-tracker
28761 absent;closure-4 native_closed true/50 commands. Current41779/session77212,
resume-5 preserves50/14 with native_replay false and unchanged cap64. Native
Keep/Remove tests have NOT run at this checkpoint. All50 prior receipts pinned
in private duel-baseline.json. Presentation is still implementing the arena.

## docs/superpowers/specs/2026-10-31-image-lab-proportions-design.md

# Image Lab proportion correction

User asks for correct proportions, neither oversized nor tiny. This is a scoped
layout repair of the existing continuous demo, not a new design direction.
Standing instruction permits implementation without another approval loop.

## Observed cause and chosen approach

At1294×853, the shared shell leaves a712px-high child viewport. The Image bench
photo starts533px into that child and ends866px, below its596px scroll region.
Scanner's fixed header takes311px, leaving286px for its maps; the maps start
below the visible body. Tile/Reveal/Reel use different independent near-full-
screen dialogs, headings and controls. Footer/detail overflow compounds the
inconsistent proportions.

Do not globally scale or zoom the page: that would make readable text smaller.
Do not replace the tools or their composition. Use one scoped embedded layout
policy: bounded1440px content, consistent32–38px tool titles,16px controls with
44px targets, source-preserving image wells, and compact header/navigation rows.
Sizes depend on the actual child viewport. The Image bench places its photo
before its action rows; long geometry/evidence/history remains scrollable.
The three experiment tools retain fixed native footer controls and scroll only
their content. Portrait photos keep their ratio and a usable interaction width;
they may scroll rather than distort. No `zoom` or whole-interface transform.

## Preserve

Flowers theme, shared shell, Tomato default, all seven tools, labels/data,
source/crop/mask/tile coordinates, all drafts/history/receipts/exports, native
ownership/cap64, prior user tabs/PPT. Only embedded lab sizing changes. Existing
standalone routes are not restyled. No training, inference, GPU, new assets,
model downloads, service restart, commit or push.

## Acceptance

At1294×853,1440×900,1600×1000 and1920×1080: common dialogs are bounded; titles,
controls and scores have consistent readable scale; no horizontal overflow;
principal photos are visible at opening, not under a large header or floating
dock. The two result cards remain readable beside relevant inputs. Native images
and canvases retain their original aspect ratio and pixel/coordinate semantics.
Every long section/control is reachable by keyboard/scroll. Check shorter desktop
height and portrait sources without forcing unreadable fit-to-screen scaling.
Source/selected result/drafts survive CSS refresh and tool changes. Actual state
stays60 complete/4 remaining; zero non-GET requests and no native model runs.

## Verification

RED browser bounds on existing content, then scoped CSS contract tests and actual
before/after browser layouts. Full existing Node/Python checks once stable. Save
only a few small final screenshots and compact measurements, no repeated export
or checkpoint/payload hashing. Human projector validation remains outside scope.

## docs/superpowers/plans/2026-10-31-image-lab-proportions.md

# Image Lab proportions implementation plan

> Execute inline with the existing isolated worktree and browser task45.

**Goal:** Correct Image Lab sizing without changing results or interaction state.
**Architecture:** One scoped embedded stylesheet, existing tool DOM/controllers.
**Tech stack:** Existing CSS, native canvas/SVG, Node tests, actual Ego browser.
No new dependencies, services, training, inference, GPU, assets or publication.

## Layout regression and implementation

Files: `apps/decision-playground/demo-embedded.css`, new
`apps/decision-playground/demo-layout.test.mjs`, new
`tools/check_workshop_proportions_20261031.mjs`.

- [x] Freeze baseline screenshots/actual viewport and preserve list; inspect
  Image bench, paint, duel, scanner, zoom, tiles and Reel without model calls.
- [x] Add failing browser bounds/Node stylesheet contracts: max1440 dialog,
 32–40 title,16–18 principal controls,44px targets, first-view photos and
 image-ratio preservation. `node --test apps/decision-playground/demo-layout.test.mjs`.
- [x] Apply scoped styles only: common layout tokens/dialog/header rhythm,
  compact lab toolbar, photo-before-actions bench, balanced image/result wells,
  shorter experiment header and normal-flow dock. Keep scrollable evidence.
- [x] Refresh only the owned test frames' stylesheet, not a user page/service.
  Check all tools at four desktop sizes, shorter height and portrait source;
  tune within scope until bounds and visual inspection pass.

## Final checks and handoff

- [x] Check pointer/keyboard geometry, cached result selection, source/draft
  retention, all scores/inspection, motion and Tomato/Flowers return. No POST.
- [x] Run full Node suite, generated Python suites and `git diff --check`.
- [x] Read unchanged60/4 state; save compact layout proof and final screenshots.
  Do not repeat completed custody/export/model work.
- [x] Update operation/status/next/weekly/contribution/registry and preserve
  browser result for user. Leave standalone demos, PPT and user work untouched.

Final: [Operation and verification](../workshop_iterations.md#docsworkshop_proportions_20261031md).
208 actual layout assertions,322 Node/141 Python checks pass. Two internal
review findings closed. Trial IDs/60 complete/4 left unchanged; no model run.
Human projection/rehearsal remain; no new training or publication needed.

## docs/superpowers/specs/2026-10-31-native-tool-pages-design.md

# Native tool pages, no wrapped applications

The user explicitly rejected the popup-inside-embedded-app structure. This
supersedes the previous iframe-based implementation, not the Flowers identity,
tools or evidence. Main implements inline without another approval loop under
the standing direction; existing review only, no new team.

## Actual cause and decision

The current `/demo` mounts three full applications in iframes, fixes the outer
body to the viewport, and opens principal image tools with `showModal()`. The
result has two scrolling/focus/layout boundaries and a popup Close control on
what should be a workspace. Removing border radii alone does not fix it.

Use real top-level pages with one shared header. `/demo` opens the Tomato saved
page at `/demo-presenter/#tomato`. Flowers' workshop is `/workshop`, and the saved
branch calculator is `/demo-mixer.html`. Shared navigation retains two tasks and
optional views but navigates actual pages, not framed apps. Use existing static
routes/modules so the useful native service need not restart.

The four principal workshop roots become ordinary `section` elements inside
`main`: Pixel Reveal, shared Keep/Remove/Scanner/Zoom, Tile Lab and Response Reel.
Only one is active. A small compatibility surface preserves their existing
open/close lifecycle without opening a modal, top layer, focus trap or backdrop.
One common seven-tool strip controls them. There is no main-tool Close button or
duplicate internal navigation. Normal document scrolling exposes full content.
Small optional source/input/score inspectors may remain dialogs; they do not wrap
an entire application. Whole-study/Tomato-evidence primary destinations are
displayed inline in the saved engine, not inside another application frame.

## State and safety

Use bounded same-tab session navigation state for last task/view, exact source
hash/tool and read-only handoff. The existing workshop snapshot already retains
regions, masks, tile order, Reel selection, measured experiments and accepted ID.
Flush before leaving, pause Reel, block departure while loading/busy/pending, and
perform the workshop's lightweight fresh ownership check. Do not reset or copy
the native journal. Unsupported images cannot borrow saved branch outputs; an
explicit saved-example choice remains required. Confirm source/hash after arrival.
Navigation and view operations never submit model work. Failed/unconfirmed arrival
must be explicit and may not expose a falsely ready native input.

## Acceptance

No primary iframe, no principal-tool modal/top layer/backdrop, one visible header
and tool strip, no popup Close on main tools, normal page scrolling at desktop
sizes. Actual pointer/keyboard paint/tile controls, undo, exact source/draft/tool
return, saved study/regression, pending/recovery guards and exports remain.
Keep all60 completed trial IDs, cap64/remaining4, no new inference/training/GPU,
teacher work, data/model download, service restart, PPT change or publication.
Do actual browser verification in new task5 only; old user tabs stay untouched.
Software/internal AI review is not human projector/rehearsal acceptance.

## docs/superpowers/plans/2026-10-31-native-tool-pages.md

# Native tool pages Implementation Plan

> **For agentic workers:** Inline executing-plans in the current isolated worktree.
> Reuse the existing reviewer at the stable milestone, no replacement agents.

**Goal:** Remove application iframes and principal-tool popups, preserving useful
tools, theme, exact state and recorded results.

**Architecture:** Actual top-level engine pages share navigation. A bounded
read-only same-tab handoff carries exact source/view/tool; existing native
snapshots own drafts and accepted results. Principal tool roots are normal page
sections with their existing lifecycle, no top layer or nested scrollport.

**Tech Stack:** Existing vanilla modules, HTML/CSS, Node/generated Python and Ego.

## Global Constraints

All60 completed IDs/cap64/remaining4 unchanged. No new model submissions,
training/GPU/teacher work, download, service restart, PPT change or publication.
No overwrite/removal of user work. Browser task5 only; older tabs protected.

### Task 1 — Source-bound top-level navigation

Files: existing `demo-model.mjs`, `demo.mjs`, `demo.html`; new Node route tests.
Interface: `pageURL(scene, tool)`, `rememberPage(memory, engine, scene, context)`,
`pageRequest(memory, scene, context, options)`; header installer exported
from `demo.mjs`. All URLs are fixed local routes, never provided by storage.

- [x] Write failing tests for fixed destinations/no iframe, saved-source refusal,
  exact upload/hash/tool return, last view, corrupt state and locked departure.
  Assert `pageURL('tomato') === '/demo-presenter/#tomato'` and that an uploaded
  source cannot produce a saved branch request without explicit fallback.
- [x] Observe RED, implement the smallest immutable state helpers/header, and
  observe GREEN. Handoff state uses a distinct bounded schema in sessionStorage;
  no native pending marker is fabricated. Actual engine context labels the page.
- [x] Adapt the three existing entry adapters to install the shared header and
  consume only a confirmed read-only request. Tomato saved view is remembered.
  Preserve original saved/native guards and fail explicitly on mismatched hashes.

### Task 2 — Real page sections and a single scroll

Files: `workshop.html`, `workshop-navigation.mjs`, `workshop.mjs`, `demo.css`,
`presentation-mode.mjs`, `demo-mixer.mjs` and focused tests.
Interface: `initializeToolPanels(document)` gives only `[data-lab-panel]` sections
their display lifecycle; ordinary inspectors are not intercepted.

- [x] Add failing generated tests: roots are sections, opening does not call a
  modal API, no `aria-modal`, hidden inactive panels, close dispatch once, one
  active tool, no duplicate tool navigation/main Close and no fixed-height body.
- [x] Observe RED, initialize sections before existing tools bind, then retain
  their original mask/tile/protocol/native callbacks. Ordinary inspector dialogs
  remain unaffected. Fresh ownership check runs before cross-page departure.
- [x] Apply existing Flowers tokens/proportions to native pages. One seven-tool
  strip, normal document scroll, no tool backdrop/border/Close wrapper. Inline
  primary saved-evidence pages; confirm source and no native request on return.
- [x] Run affected suites. Replace obsolete iframe-layout assertions with direct
  native-page contracts; retain source/ownership/protocol tests unchanged.

### Task 3 — Actual browser and handoff

- [x] In owned Ego task5 reproduce old nesting, then test new top-level URLs,
  no primary iframes/modal roots, all seven views, pointer/keyboard editing/undo,
  source/hash/draft/Reel return across pages, saved/regression/study and failures.
- [x] Check readable desktop1280/1294 and1600 layouts with normal page scrolling;
  inspect screenshots, no new model jobs. Verify all60 IDs/cap unchanged.
- [x] Run full source-only/generated suites, one bounded existing-team review,
  close material findings and fresh proportional verification.
- [x] Update compact status/next/contribution/weekly/registry/current handoff,
  finish the new browser once keeping the result. No commit/push or PPT edits.

## docs/superpowers/specs/2026-10-31-pixel-reveal-design.md

# Pixel Reveal — an additive image-operated experiment

The user requests a more ambitious and advanced demonstration. Their standing
direction is to make sound implementation decisions without another approval
loop, preserve the Flowers theme and Tomato entry, and retain useful earlier
tools. This is Main's selected design, not external expert or human acceptance.

## Alternatives and decision

1. Richer replay/score graphics: low execution risk, but would not add a new
   intervention beyond the existing crop/cover/scan/zoom tools.
2. **Pixel Reveal, selected:** freely paint an arbitrary shape, keep or hide its
   pixels, explicitly measure the same submitted image with A17/B17, and compare
   against each model's recorded whole-image answer. This adds direct manipulation
   and a meaningful experiment without a new trained model.
3. A learned segmentation or adaptive selection model: potentially worthwhile
   research, but needs a separate data/training/evaluation decision. Not included.

## User experience

Add a fifth independent workshop instrument: **Paint what the model can see**.
The existing photo chooser, all 204 training references, uploads and old tools
stay intact. The retained Tomato-first presenter remains the main product entry;
the Flowers Decision Playground remains available at `/studio`.

The large image is a drawing surface. A circular brush selects a shape; **Keep
painted pixels** greys everything else, while **Hide painted pixels** does the
opposite. Both retain the source canvas size. Brush size, undo, clear, keyboard
movement/stamping and a hold-to-see-original control act immediately, without
inference. A visible brush ring and short purposeful reveal transitions follow
actual input changes. Scores never animate through fabricated numbers.

One explicit **Test painted view** action operates both frozen students. Whole
controls are reused if present; otherwise the existing original/PNG parity gate
runs first. Actual results identify source, mode, mask, checkpoint and input.
Drawing or changing mode makes a new draft and cannot relabel the last completed
result. Saved painted trials reopen their exact mask and results with no POST.
Both favorable and unfavorable outcomes remain in the complete ledger/export.

## Deterministic pixels and ownership

- Binary selection grid: **256 × 256**, row-major/MSB-first packed bits,
  **8,192 bytes**, canonical base64 in a closed request descriptor.
- New kinds: `paint_keep` and `paint_hide`; `bounds: null`; additional `mask`
  field required only for those kinds. Legacy request descriptors/keys unchanged.
- Expand the selection to the oriented source with nearest-neighbour sampling.
  Preserve selected original RGB pixels; replace the opposite selection with
  exactly `[128,128,128]`. No source image rescaling, generated content or alpha.
- Record mask SHA, grid shape, actual selected/visible pixel counts and fill.
  Reject invalid base64/length, empty/full effective masks, extra fields and
  oversized requests before native admission. Request limit **16 KiB** for
  painted jobs; legacy jobs stay bounded at **2,048 bytes**.
- Existing immutable intent/input/result custody, serial ownership, recovery,
  complete export and cumulative **64-pair cap** remain authoritative.
- At most **four new paired CPU tests** for this task's actual verification;
  no teacher forwards, training, model downloads, GPU or automatic retry.

## Visual and scientific boundaries

Keep the existing ivory, forest green, lilac and terracotta palette and fonts.
Desktop principal controls at least18px; main result labels26px or greater and
figures36px or greater. The photograph dominates. An operation is immediately
understandable from the changed pixels, not a required paragraph or guessing game.
Use stable canvas/control nodes during pointer capture; reduced motion and
keyboard operation must preserve the same information. Accessible native dialog
retains Escape/focus return. No pointer-coordinate errors on portrait images.

This is a **manual selection**, not segmentation, lesion detection, attention or
a causal explanation. Grey fill is out of distribution. Flowers remains a
closed102-class recognizer; class scores are uncalibrated. Training references,
reviewed photos and uploads are not new benchmark evidence. Keep whole-image
reference labels separate from unknown transformed-input truth.

## Verification and release

Test masks/pixel complements, coverage, requests, deduplication and source identity
before implementation. Test frontend undo/state, keyboard, stale drafts,
matched control comparisons, replay, failures and no hidden runs. Exercise the
full old/new browser flow at1294×853 and1600×1000, including reduced motion,
portrait mapping, return context and all scores/captures. Confirm old receipts
unchanged and new inputs independently match the mask specification.

Deploy backend changes only after actual quiescence, verified native closure,
then the existing closed-resume mechanism. Preserve the journal and remaining
budget; do not start another owner to bypass limits. Do not claim browser or
native acceptance from generated/mock tests alone. Leave PPT and prior user tabs
unchanged. No publication is implied by this request.

## docs/superpowers/plans/2026-10-31-pixel-reveal.md

# Pixel Reveal Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans to implement this plan
> inline with checkpoints. Existing scientific owners remain frozen.

**Goal:** Add a freely painted, paired image intervention that the presenter can
operate and understand immediately, retaining all existing demonstration tools.

**Architecture:** Pure mask geometry and transform helpers define exact inputs.
A separate browser controller owns drawing and its native dialog. The existing
workshop remains the only command owner, journal, recovery and export service.

**Tech Stack:** Existing vanilla ES modules, Canvas2D, CSS, Python/Pillow, native
dialog, Node test runner and generated-fixture pytest checks. No new dependencies.

## Global constraints

Follow `../specs/2026-10-31-pixel-reveal-design.md`. Retain existing theme, Tomato
entry, all tools, exact checkpoints, source identities and immutable old receipts.
256×256 row-major MSB-first selection; canonical8192-byte base64. New kinds
`paint_keep`/`paint_hide`, `bounds:null`, closed additional `mask` key. Grey128
fill; no source rescaling.16KiB painted command maximum; legacy2048 unchanged.
No training/teacher/GPU/download/cap reset. At most4 new CPU paired tests.

## Task 1 — exact masks and admission

Files: create `tools/workshop_paint.py` and
`tests/presentation/test_workshop_paint.py`; modify
`tools/serve_counterexample_workshop.py` only for closed request/transform/static
module integration.

- [x] RED: generate a patterned96×80 RGB source. Encode a nonrectangular binary
  mask. Assert keep/hide inputs retain original size and are exact pixel
  complements; invalid/empty/full masks fail before admission.
- [x] GREEN: implement `decode_mask(value)`, `paint_input(raw,kind,mask)` and
  `mask_metadata(mask,width,height,kind)`. Keep base64 canonical and coverage
  from the actual expanded source mask.
- [x] RED/GREEN: assert new descriptor keys are closed, distinct masks cannot
  deduplicate, identical masks reuse an existing ID, failures stay counted and
  closed resume preserves old/new receipts without native replay.
- [x] Run generated Python baseline plus new tests with the existing qwen-paired
  virtual environment; mock only the native engine, never pixel transformations.

## Task 2 — pure browser model and execution interface

Files: create `apps/decision-playground/workshop-paint-model.mjs` and its
`.test.mjs`; modify `workshop-model.mjs` condition identity and result scope;
modify `workshop.mjs` for a generic explicit declared paint plan.

- [x] RED/GREEN: test deterministic circular strokes/interpolation, endpoint
  bounds,256² grid, packed-bit ordering, exact odd-dimension coverage, undo,
  closed snapshot restoration and no alias with existing requests.
- [x] Expose `emptyMask()`, `stroke(mask,from,to,radius)`, `encodeMask(mask)`,
  `decodeMask(value)`, `coverage(mask,width,height)` and
  `paintPlan(source,mask,kind)`; all return independent values.
- [x] Reuse `runDeclared` for original/control/paint requests; preserve Stop,
  same-ID recovery, parity gates and permanent attempt accounting.

## Task 3 — image-first interface

Files: create `workshop-paint.mjs`, `workshop-paint.css` and controller tests;
modify `workshop.html`, `workshop.mjs` and server static whitelist.

- [x] RED/GREEN: test source-bound saved-state restore, draft/result identity,
  display-only actions with zero submissions and native input request contracts.
- [x] Build a stable Canvas2D/native-dialog surface, visible brush ring, keep/hide
  switch, size, undo, clear, hold-original, keyboard stamp/move and explicit Run.
- [x] Render large actual A/B classes/scores and each own control comparison;
  preserve all102 scores/ten captures via existing inspection actions.
- [x] Keep the canvas attached during gestures and avoid repainting hidden views.
  Replay exact measured masks without inference; source/mode edits stay drafts.
- [x] Test source errors, pointer cancellation, Escape/focus return, reduced
  motion, old/new request failures and restored state.

## Task 4 — actual release and browser proof

- [x] Run all159 existing Node checks plus additions, affected generated Python
  suites, module syntax and whitespace checks. Read source/diff for regressions.
- [x] Inspect actual journal/readiness; record old terminal receipt hashes once.
  Close only the owned quiescent service and verify native closure. Resume the
  same journal once, no replay or cap extension.
- [x] In the separate owned browser workspace, paint nonrectangular shapes,
  compare both modes, undo/change brush/hold-original/keyboard/reopen/reload.
  Test portrait margins,1294×853 and1600×1000, and reduced motion.
- [x] At most4 new paired CPU tests. Independently reconstruct exact input pixels,
  verify full scores/checkpoint IDs/captures, preserve gains and harms, and prove
  all older receipts remain byte-identical. No repeated native submissions.
- [x] Test old crop/duel/scan/zoom,102 scores and native captures plus the retained
  Tomato→Flowers→Pull apart route. Inspect screenshots, not code tests alone.
- [x] Record current completion/remaining count, bounded findings and handoff.
  Clean only byte-verified regenerable QA duplicates. Leave PPT and user tabs
  untouched; no commit/push unless separately requested.

## Release checkpoint

Implemented and verified. See `docs/WORKSHOP_PIXEL_REVEAL_20261031.md` for actual
versus generated check boundaries.176 Node /114 generated Python tests pass.
Two new real pairs,55 complete/9 remaining; all53 prior receipts unchanged.
One bounded code review's P2 readiness gate fixed and confirmed closed. Actual
browser checks used owned space42 only.109,765,364B of verified regenerable QA
copies removed; canonical results and final screenshots preserved. PPT unchanged.

## docs/superpowers/specs/2026-10-31-scan-and-zoom-experiments.md

# Independent image experiments: Region Scanner and Zoom Ladder

## Decision and authority

The user wants substantially more ambitious demonstrations, and explicitly
allows multiple independent demonstrations rather than one continuous sequence.
Keep the liked Flowers identity and every existing tool. This is an additive
extension, not another replacement app. Main is proceeding under the user's
delegated design/implementation judgment; no new training or provider action.

Compared with more filters/photos, automated measured investigations add a new
capability. Compared with a new trained acquisition policy, these investigations
are feasible with the already-admitted frozen CPU models and real crop/cover
requests. The latter would require a separate scientific experiment.

## Experience

A visible three-choice launcher offers Free-form workbench, Region Scanner,
and Zoom Ladder. The last two open a spacious instrument over the current photo.
They are independently operable and return to the unchanged workbench. The
existing 204-photo library, uploads, tray, pixel lens and Decision Playground
remain. No requirement to complete one tool before using another.

Region Scanner lays a 3×3 grid over the source and evaluates each grey-covered
tile, sequentially, on both models. Two linked maps fill only on actual receipt.
Each map tracks that model's own whole-image winning class; these classes may
differ and are always named. Signed percentage-point change, exact value, label
change and actual covered input are inspectable. One shared symmetric domain
across both maps is labelled. Missing, failed and skipped cells are not zero.
An optional protected current draft skips any intersecting grid cell. An empty
plan does not even run controls. It is input sensitivity, not attention,
segmentation, disease detection, causal attribution or robustness certification.

Zoom Ladder sets a focal point by click or keyboard and samples nested crops
with side fractions 1, .8, .6, .4 and .2. Crops clamp to source boundaries and
remain at least 32×32; identical bounds are deduplicated. The full-frame step
uses the whole-image control. Actual area fraction is displayed, not side
fraction mislabelled as area. Completed images form a scrubbable filmstrip and
two label/score tracks. Report only the first observed change among sampled
crops, never an exact decision boundary or optimal crop. Moving the point,
scrubbing and replaying are model-free until explicit Run.

## Execution, state and evidence

Both instruments use the existing single owner, command IDs, exact-source
verification, original/PNG parity check, all-attempt journal and 64-pair
cumulative limit. No new queue, parallel native runner, automatic retry, budget
reset or extension. Original/control and identical completed requests are
reused. Failed/uncertain requests never silently rerun. Stop ends after the
accepted pair, preserves partial results and all remaining planned conditions.
Controls freeze during work, but stopping and reading completed cells remain
available. Closing pauses further admission after the current pair.

The complete deterministic plan, source hash, actual request IDs and selection
persist in session state and exports. Restore validates/reconstructs plans
against registered source identities; it never resumes computation. An explicit
continued Run can reuse completed conditions and finish only unsubmitted ones.
Replay is labelled replay, never fake running. A cell click and return restores
the exact source/condition. Reduced motion preserves identical final information.

## Owners and verification

Main owns controller/DOM/static routing integration, private browser space 40,
actual native tests and custody. Existing CV owner owns pure plan/measurement
functions and tests. Existing Presentation owner owns instrument UI/CSS and
render tests. Requested model is 6.1 Sol Max for both; no replacement team.
One existing C review follows stabilization for source/control/admission risk.

Storage preflight passed for 256 MiB bounded incoming work. At first fresh
observation there are 33 completed pairs, zero nonterminal, 31/64 remaining;
this supersedes the prior 24-pair handoff and preserves the user's nine new
results. Main QA admits at most 13 additional pairs on a source with completed
controls: nine covers and four crops, then model-free browser/recovery checks.
Fresh state governs if user work changes this allowance. Preserve every outcome.

Acceptance: actual complete maps and ladder on unchanged models; selected-cell
and scrub pixel identity; sequential admission and stop/recovery; no request on
selection/replay; failures/capacity/zero-valid plan; reload and export of all
attempts; keyboard and reduced motion; 1600×1000 and practical laptop layout;
all old tools reachable. Human enjoyment/projector acceptance remains separate.

## docs/superpowers/plans/2026-10-31-scan-and-zoom-experiments.md

# Scan and Zoom Experiments Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans to implement this plan task-by-task. Existing registered owners only; no fresh-agent workflow.

**Goal:** Add two genuinely operable automated input investigations to the current Flowers workshop.

**Architecture:** Deterministic pure protocol helpers generate existing crop/cover requests. A separate instrument view renders actual receipts; Main feeds its plans through the existing serial controller and stores/restores bounded protocol history. No scientific backend changes.

**Tech Stack:** Native ES modules, HTML dialog, CSS/SVG, Node tests, existing Python CPU service and Ego browser.

## Global Constraints

- Keep every previous tool, Flowers theme, PPT and user-owned tabs unchanged.
- No new training, downloads, provider action, automatic retry or cap extension.
- Existing cumulative 64-pair cap; initial actual state 33 completed / 31 remaining.
- Main alone owns actual CPU/browser/service work; owners edit assigned files only.
- State explicit source identities, unknown crop truth and uncalibrated scores.
- Reference specification: `../specs/2026-10-31-scan-and-zoom-experiments.md`.

## Shared contracts

```js
createProtocol(kind, source, options = {})
// kind 'scan'|'zoom'; source {id,image:{sha256,width,height}}
// options {protectedBounds:null|[x1,y1,x2,y2],focus:[0..1,0..1]}
// => {schema,kind,case_id,source_sha256,width,height,options,
//     steps:[{id,label,bounds,area_fraction,skipped,request}],requests:[]}
// requests = original, control, valid cover/crop requests, deduplicated.
// Empty valid scan => requests:[]. Zoom full-frame step uses control.
protocolView(protocol, rows)
// rows = full actual receipt array; => {steps:[...step,{row_id,status,A,B}],
//   tracked:{A,B}, completed,total,failed,domain,firstChanges:{A,B}}
// A/B values null absent; otherwise {class_id,score,tracked_class_id,
//    tracked_score,baseline_score,delta_pp,label_changed}
restoreProtocol(value, sources)
// returns canonical reconstructed protocol or null; rejects changed hash/plan.
```

UI module exports:

```js
mountExperimentLab({root,onConfigure,onRun,onStop,onRecover,onInspect,onSelect,onClose})
// root is empty <dialog id="experiment-lab">. Main controls all state/actions.
// onConfigure(kind, options); onRun(); onStop(); onRecover();
// onInspect(row_id); onSelect(step_id); onClose();
// returns {render(snapshot),open(),close()}
// snapshot={protocol,view,source,names,busy,pending,remaining,needed,
// ready,reduced,selectedStep,message,error}
// No fetch, model calls or storage in UI module.
```

### Task 1 — Deterministic protocols and measured outputs (existing CV)

Files: create `apps/decision-playground/workshop-protocols.mjs` and
`workshop-protocols.test.mjs`. No other production ownership.

- [x] Add failing tests: 3×3 integer coverage, zero-overlap protection, zero-valid
  no controls, small/portrait/non-divisible images, zoom clipping/dedup, actual
  area, rejected invalid kinds/points/bounds, matching source hashes, failed vs
  absent vs skipped, per-arm tracked class, signed pp and all-attempt presence.
- [x] Run `node --test apps/decision-playground/workshop-protocols.test.mjs`;
  observe expected missing-feature failure before implementing.
- [x] Implement the exact shared API. Baseline delta calculation is
  `100 * (selected.probabilities[base.class_id] - base.probabilities[base.class_id])`.
  Never use changed winning score as the tracked-class delta.
- [x] Run focused tests to green; self-review geometry, identity and wording;
  return compact changed-files/test/limits handoff, no native/browser/Git.

### Task 2 — Large linked instruments (existing Presentation)

Files: create `workshop-experiment-view.mjs`, `workshop-experiments.css`,
`workshop-experiment-view.test.mjs`. No workshop controller/HTML edits.

- [x] Add failing render tests for empty/running/partial/completed/error data,
  explicit names/scales, unavailable cells, no invented result, keyboard/focus
  semantics and reduced-motion/replay distinctions.
- [x] Implement pure exported `experimentMarkup(snapshot)` for testability and
  `mountExperimentLab` per contract. Scan: source + linked A/B tile maps + actual
  selected input. Zoom: focal control + nested boundaries + scrub strip + tracks.
- [x] Use existing serif/forest/ivory/lilac/terracotta variables, visible 18px+
  controls and large numbers. Hover 120ms, selection 180ms, reveal 280ms;
  all values fixed, no fake result counting. Honour reduced motion.
- [x] Ensure a clear Run, Stop-after-pair, Recover, Close and complete-count;
  play existing completed conditions without fetching or running models.
- [x] Run focused Node tests and syntax; return self-review and handoff.

### Task 3 — Owner-preserving integration (Main)

Files: modify `workshop.mjs`, `workshop-model.mjs`, `workshop.html`,
`tools/serve_counterexample_workshop.py`; create pure `workshop-execution.mjs`
and its test if needed to isolate serial behavior.

- [x] Add failing tests for additive static routes, protocol history snapshot,
  exact plan reuse, source mismatch, no submission after Stop, parity failure,
  recover-only pending ownership and no automatic restart after reload.
- [x] Add launcher, dialog, stylesheet/imports. Preserve existing actions.
- [x] Extract serial runner without changing its current authority rules:
  exact cached key; new random command ID persisted before POST; bounded poll;
  control parity before transformations; stop after accepted pair; uncertain
  ID retained. Extend it to receive a frozen protocol.requests array and an
  on-progress callback used only to render actual records.
- [x] Add protocol history to session/export (bounded 24 plans); reconstruct on
  restore, match source hash and select original source before opening old plan.
- [x] Run focused and affected suites once after integration. No automatic commit
  of the dirty worktree; no publication requested in this turn.

### Task 4 — Actual operation and handoff (Main, one C review)

- [x] Fresh quiescence/PID check before one closed-resume deployment of static
  routes; preserve full journal and all user receipts, no allowance changes.
- [x] In owned browser space 40 only, execute declared nine-cover scan and four
  nested crops on one source with already completed controls (≤13 new pairs).
  Test all cells and scrub steps by exact request/source/input binding.
- [x] Exercise stop/partial/recovery, replay and selection with no new models,
  protection-empty refusal, source switching, reload/history/export, errors and
  full old flow. Inspect rendered screenshots, keyboard and reduced motion.
- [x] Send one bounded combined stabilized review to existing C; fix findings
  with scoped regressions, not repeated broad reviews.
- [x] Strictly verify exported new protocols against all actual receipts and
  existing history; keep compact proof, remove only redundant test export.
- [x] Update checkpoint/status/next/contribution/weekly/registry; finish browser
  once with the finished instrument kept. Report actual capabilities/limits,
  no training, and tests without claiming human acceptance.

## Self-review

Final source/tests/native/browser/export results are recorded in
`../../WORKSHOP_SCAN_ZOOM_20261031.md`. 136 Node / 72 Python pass; 13 native pairs,
prior 33 byte-identical; 46 completed / 18 remaining. Existing C's two findings
closed with regressions and actual browser proof, not a second review.
Owned browser space 40 was finished exactly once with its completed Scanner
kept for the user. No actions followed browser finish. No commit or push.

The two instruments share plans and the existing owner rather than duplicating
native work. All UI operations, science boundaries, cap/storage and previous
features map to tasks above. Interfaces name identical fields in both owners.
Fresh-state 33 supersedes historical24. The user's multiple-demo preference
removes any forced narrative sequence, not the need for clear source/controls.

## docs/superpowers/specs/2026-10-31-task-workspaces-design.md

# Restore the workshop, organize by task

The user's clarification supersedes the earlier continuous four-chapter tour.
The Response Reel and existing image workshop are the baseline to preserve, not
raw material for another wholesale redesign. Main owns implementation and one
bounded existing-team review; no scientific owner is reawakened.

## Structure

Two permanent task choices, **Tomato** and **Flowers**, replace numbered chapters.
Tomato opens first. Its optional views are **Change view** and **Tomato evidence**.
Flowers opens its **Image workshop** first; **Compare students**, **Pull apart**,
**Whole study** and **Branch calculator** are directly selectable optional views.
The workshop retains its seven existing tool controls, including Response Reel.
There is no compulsory Next button, progress counter or four-step tour.

Use the existing ivory/forest/lilac Flowers identity. A compact two-level header
clarifies task versus view; the working image/tool, not another parent hero, gets
the screen. Existing native tool compositions, proportions and effects stay.

## State and truth

Existing child engines stay alive and own their source, drafts, results and
pending requests. Remember the last view of each task. Returning to the Flowers
workshop from Tomato restores its actual last source hash and tool, including a
library/upload photo. Moving from a retained Flowers comparison into the workshop
intentionally carries that comparison's source. Unsupported photographs never
borrow saved branch/comparison outputs: require an explicit saved-example action.

Tomato evidence opens the original saved evidence drawer with Tomato ownership,
not Flowers data. Source/hash confirmation, ownership rechecks, failed-transition
compensation and native recovery access remain mandatory. Leaving the workshop
pauses Reel playback without clearing its selection. No automatic inference.

## Boundaries and acceptance

- Existing results only; zero new training, GPU work or model submissions in QA.
- Preserve all 60 completed trial IDs, cap64/remaining4 and all original entries.
- No service restart, model deserialization, download or repeated native audit.
- No PPT changes, replacement theme, removal of tools, commit or push.
- Test task/view navigation, direct seven-tool access, source/draft round trips,
  unsupported-source handling, failure recovery, keyboard use and desktop sizes.
- Check actual browser pixels, not code tests alone. Keep old user tabs untouched.
- Human projector/rehearsal acceptance remains open; internal review is not that.

Rubric impact: clear demonstration of implementation, experimental distinctions,
usability and reproducibility. Provenance remains the unchanged source receipts.

## docs/superpowers/plans/2026-10-31-task-workspaces.md

# Task workspaces Implementation Plan

> **For agentic workers:** Use inline executing-plans in the existing isolated
> worktree; the user's standing direction is to implement without a fresh approval
> loop. Reuse the existing reviewer at the completed milestone, no replacements.

**Goal:** Restore the liked image workshop and organize access by Tomato/Flowers
instead of an artificial four-chapter tour.

**Architecture:** The parent shell owns task/view navigation only. Existing child
engines remain alive and authoritative. A task-aware coordinator remembers exact
workshop source/hash/tool and rejects unsupported saved evidence handoffs.

**Tech Stack:** Existing vanilla JS modules, semantic HTML/CSS, Node tests, Ego.

## Global Constraints

Existing results only; zero new training, GPU work or model submissions in QA.
Preserve all60 completed trial IDs, cap64/remaining4. No PPT changes, service
restart, model deserialization, download, repeated native audit, commit or push.

### Task 1: Task-aware scene coordinator and saved evidence

Files: `apps/decision-playground/demo-model.mjs`, `demo-model.test.mjs`,
`apps/presenter/presentation-mode.mjs`, `tests/presentation-mode.test.mjs`.

Interface: `WORKSPACES`, `sceneSpec(scene).task`,
`DemoFlow.goWorkspace(task)` and existing `go(scene, options)`.

- [x] Add failing tests for two real tasks, last-view return, upload hash/tool
  preservation across Tomato, and read-only `tomato-evidence` ownership.
  Example assertion:
  `assert.equal((await flow.goWorkspace('flowers')).caseId,'upload-example')`.
- [x] Run Node tests and observe the missing behavior, not a syntax failure.
- [x] Implement metadata and separate remembered lab context. On lab return use
  the remembered source only when departing Tomato; retained Flowers handoffs
  continue to carry the actual selected source. Pass/confirm its exact hash.
- [x] Implement Tomato evidence by opening the existing saved Tomato view then
  `[data-action="drawer"][data-value="tomato-screen"]`; require actual open drawer.
- [x] Run both suites; retain all lock, hash, compensation and no-native tests.

### Task 2: Replace tour chrome with task/view navigation

Files: `apps/decision-playground/demo.html`, `demo.mjs`, `demo.css`,
new `demo-workspaces.test.mjs`.

Interface: `button[data-workspace]` selects remembered task view;
`button[data-scene]` selects explicit view. Parent never calls a model API.

- [x] Test no numbered tour/Next control; both tasks and all optional views
  exposed, semantic current state and no native transport in shell.
- [x] Run the new suite and observe failure against current four-chapter shell.
- [x] Implement compact task header/contextual view row; preserve shared source
  status, errors, motion control, export delegation and all existing child tools.
- [x] Exercise the strict button selectors, dynamic task labels and lock behavior
  with generated coordinator tests. Run all affected Node suites.

### Task 3: Real browser, review and handoff

Files: `docs/WORKSHOP_TASK_WORKSPACES_20261031.md` and compact existing project
status/next/contribution/weekly/registry/team records. Private QA in existing
LeafLab-Counterexample journal directory, no duplicate expanded result tree.

- [x] Create one new Ego task, leaving prior user spaces untouched; record all60
  IDs via lightweight metadata. Test only display/cached operations.
- [x] Verify Tomato/evidence, Flowers workshop/all7 tools, compare/branches/study,
  unsupported source, last-view/image/tool/draft restoration and reduced motion.
- [x] Inspect actual desktop screenshots at1294×853 and1600×1000 plus short720h;
  fix demonstrated layout issues. Verify zero new native calls/unchanged IDs.
- [x] Run full source-only Node/generated-Python suites and whitespace checks.
- [x] Request one bounded existing-team review; resolve material findings and
  rerun proportional checks. No new scientific or independent human claims.
- [x] Update records, finish browser once keeping final page, report structure
  and genuine limits. Leave work uncommitted and PPT unchanged.

## Execution closeout

Completed inline.335 Node and162 generated Python checks pass;153 actual layout
assertions across three sizes and actual image/return/keyboard tests verified.
Existing review findings closed. A first cached-layout test assumption and the
full-width-scrollport measurement were corrected transparently in the private
proof, without altering scientific outputs. All60 trial IDs/4 remaining intact;
no new model submissions, training, GPU, PPT changes, service restart or push.
Browser task4 finished once, keeping p1 on the updated Response Reel. Worktree
retained as-is. Current handoff: `docs/WORKSHOP_TASK_WORKSPACES_20261031.md`.

## docs/superpowers/specs/2026-11-01-experiment-workbench-design.md

# LeafLab experiment workbench

The user authorizes a whole-demo restructure, asks for ambition that is useful,
and has standing direction to make decisions without routine approval pauses.
Implement this chosen design inline; do not stop at a proposal. Preserve the
Flowers materials, Tomato default, all old tools/results and PPT.

## Chosen approach

A photo-centred workbench beats two alternatives: a longer guided tour would
repeat the slides; separate ambitious mini-apps would repeat the navigation
problem. Three clear Flowers jobs replace the six competing destinations:
Image experiments, Compare changes, and Inside the answer. Study, saved teaching
examples and the calculator move into More, not deletion. Tomato stays distinct.

The new working capability is a two-version comparison. Choose any completed
recorded input for the current exact photograph as a pinned reference; select
another as the changed input. Drop chronological thumbnails onto either pane,
or use labelled keyboard-accessible controls. Both panes show actual input bytes.
A17/B17 cards show reference and changed top labels/scores plus the same tracked
class's change in percentage points. Pinning is an explicit display comparison,
not a claim that an arbitrary input is the experimental control.

Default reference remains the existing compatible measurement control. Tiles
therefore use the intact-grid control, not the differently sized full PNG.
Every manual pair requires exact source ID/hash and per-student checkpoint
identity, valid complete102-class vectors and completed receipts. Missing or
incompatible references have an explicit reason, never zero or inferred scores.

Side-by-side is the default recorded-input view; the existing aligned overlay
remains optional. Drawing is still a draft on the original; only explicit new
Test can run models. Branch mixing remains saved-vector arithmetic. Every
accepted source input stays in chronological history, without score-based
example ranking. Pinned reference, layout and selected input restore only for
the exact source, while source/task switching preserves existing draft state.

The native `anatomy` destination follows the selected receipt, not a historical
fixed example. Both students must retain ten identical actual captures, valid
bounds in the submitted canvas and matching pixel identity. Whole/Nine/Final
controls show saved outputs; an individual capture has no inferred per-tile
score. Different-balance arithmetic stays secondary and explicitly labelled.
The Response Reel prioritises the currently selected input over older memory.

Recorded image panes and their four responses appear before reference-editing
controls. A contextual drag dock allows receipt selection when the full trail
is below the photos. The complete photo chooser expands only from the shared
source button on tool pages and closes after verified source change. Normal
document flow and labelled select controls remain; there is no app wrapper.

A shared Models & execution control names the students, current execution and
remaining allowance at every image tool. Saved Tomato/teaching pages explicitly
run no models. DINOv2 remains training-only. Checkpoint presence is not a fresh
native smoke test. Do not show fake progress, count-up results or change values
during motion. Linked selection/drop outlines and short image reveals carry
the visual effect; reduced motion retains all information and keyboard actions.

## Boundaries and proof

No new training, GPU, weights, static server route or server restart. The current
64/64 allowance is exhausted: no new native request or cap extension in QA.
Existing native owner, recovery/Stop/export, source validation and old links stay.
Reuse the existing isolated worktree and one existing bounded reviewer. No new
team owner or scientific-owner wake. New browser task only; earlier user-owned
tabs are protected. Up to8MB private proof/screenshots admitted, no bulk copies.

Tests cover source/checkpoint/canvas boundaries, honest before/after arithmetic,
reference restoration, missing data, navigation/model state, drag and keyboard.
Real browser checks cover paired/overlay views, pin/reset/drop/history, actual
scores, all tool/source/task returns, two desktop sizes and reduced motion.
The whole study remains the research context; this is not new accuracy evidence.

Actual QA also requires image pixels to fit their wells independently of native
image dimensions. A default-visible, CSP-compatible not-ready/reload state
protects controls if a dependency never loads; it must not retry or submit work.
The main native owner, allowance and content-security policy remain unchanged.

Self-review: scope is one display/navigation milestone; no model/submission
semantics change. UI guidance retains readable text and conflict-free gestures,
not the generic dark palette, new fonts or funnel suggested by the local design
database. Mobbin remains paid-plan blocked; no reference evidence claimed.

## docs/superpowers/plans/2026-11-01-experiment-workbench.md

# Experiment Workbench Implementation Plan

> Execute inline with executing-plans, in the already isolated team-demo-publish
> worktree. Reuse the existing combined reviewer once stable. No new owner.

**Goal:** Make the whole demo one coherent image-operated research workbench,
with meaningful before/after comparisons and explicit model/action state.

**Architecture:** Extend existing served reel model/view/CSS and shared native
navigation. Pure pair validation feeds a two-image display; all native execution
continues through the existing parent callback. No new server route/restart.

**Tech Stack:** Existing vanilla JS/CSS/SVG, Node/generated Python tests, Ego.

## Global constraints

Flowers theme, Tomato default, all tools/results, PPT and old tabs preserved.
No native request, training/GPU/cap extension, weights or extra bulk copies.
Current64 IDs/0 remaining/cap64 unchanged;8MB screenshot/proof admission passed.
No staging/push of the pre-existing dirty worktree is part of this task.

### Task1 — Validated before/after model and display memory

Files: workshop-reel-model.mjs; new workshop-workbench.test.mjs.

- [x] Write RED tests for `comparisonPair(row,reference,classId)` returning
  `{compatible,reason,A,B}`, each arm with reference/selected winner, top score,
  tracked score, deltaPP and labelChanged. Refuse cross-source/hash/checkpoint,
  invalid vectors and incomplete rows without replacing values.
- [x] Implement using existing strict completed-record validation, not native
  loads. Default control selection remains unchanged for tile inputs.
- [x] Extend exact-source comparison session with optional `referenceId` and
  `layout:'paired'|'overlay'`, accepting older snapshots without those fields.
  Restore only an existing compatible reference; test RED then GREEN.

### Task2 — Image workbench and shared navigation

Files: workshop-reel.mjs/CSS, demo.mjs/CSS, demo-lab-bridge.mjs; source/generated
controller tests alongside Task1.

- [x] RED tests for two actual input panes, reference controls/drop targets,
  visible before/after cards, chronological selection and no new transport.
- [x] Add paired-image rendering with stale image-load guards. Selecting or
  dropping a receipt updates actual image/cards immediately; pin/reset/layout
  give visible feedback. Drawing retains the existing original/cost/Run owner.
- [x] Show reference winner/score and same-class delta in each student card;
  distinguish arbitrary pinned reference from matched study control. Branch
  and all-class views retain their existing scientific meaning.
- [x] Simplify primary Flowers views to Image experiments / Compare changes /
  Inside the answer. Preserve all secondary scenes in More. Add read-only shared
  Models & execution panel from sanitized context; no model files/private paths.
- [x] Keep all previous tool links and normal top-level sections. Reuse existing
  fonts/tokens; linked hover/drop and bounded reveals, no invented progress.

### Task3 — Browser, review and handoff

- [x] Run `node --test apps/decision-playground/*.test.mjs
  apps/presenter/tests/*.test.mjs`; run the existing five generated Python suites.
- [x] Create one new Ego task. Verify actual paired/overlay/pin/reset/drop,
  same-class arithmetic, draft/source/task return, model panel, previous tools,
  two desktop sizes and reduced motion. No native test or allowance reset.
- [x] Existing bounded combined review; reproduce/fix findings with regression
  tests. Verify all64 first-observed native IDs/remaining/cap unchanged.
- [x] Inspect final screenshots, clean task intermediates, update compact
  status/next/contribution/weekly/registry/rubric handoff. Leave useful updated
  review tab for the user, finish only that owned browser task exactly once.

Execution additions within the same UI scope: selected-receipt native anatomy
with actual ten captures; current-input Reel priority; contextual drag dock;
progressive photo chooser; intrinsic-size containment; CSP-compatible not-ready
state with inert controls and manual reload. Fresh401 Node/162 Python checks
pass. See `docs/WORKSHOP_EXPERIMENT_WORKBENCH_20261101.md` for actual browser
evidence, review closure and limits. No new native execution was tested.
Owned browser task8 finished once with onlyp1 retained. Three final screenshots
were inspected; one redundant draft preview moved to Trash, recoverable. Native
IDs and allowance matched the prior baseline at final readback20:10:06UTC.

## docs/superpowers/specs/2026-11-01-model-duel-design.md

# Model Duel — ambitious, image-operated comparison

The user approved showing the strongest version of the proposed Model Duel.
Add a separate full-page comparison workspace; do not replace the current tools,
Tomato default, Flowers theme or unwrapped layout. No new training/GPU/assets.

## Demonstration

One source photograph is the working surface. A17 ordinary and B17 view-matched
Compact102 students (MobileNetV3 Small,1,114,194 parameters,seed17) remain named
throughout. DINOv2 is their historical training teacher, not a live opponent.

Three connected interactions, not a slide tour:

1. **Image challenge:** draw a source-bound rectangle, explicitly compare the
   crop and grey cover through the unchanged microscope plan/native owner.
   Cost, pending/recovery/Stop and every outcome stay visible. Drawing is a
   draft, not a score. Inspect actual submitted pixels with a draggable wipe
   only when the control/transformation have the same canvas. Crops use an
   explicit original/submitted switch and recorded geometry, never a fake
   spatial overlay. Choose any accepted input chronologically; no hidden search.
2. **Class difference lens:** compare all102 probabilities for the same actual
   input. Six leading union classes are the compact view; every class remains
   accessible. Highlighting connects A/B values and the named class. Differences
   are signed percentage points, not accuracy or certainty. Same-class baseline
   deltas use each model's exact compatible control, including intact tiles.
3. **Pull apart:** move a shared overview/detail balance over actual branch
   vectors for the selected input. At50/50 show the exact recorded final output;
   elsewhere label pure what-if arithmetic. Missing/malformed branches refuse;
   no new inference, fabricated tile scores or explanations of attention.

Keep up to three exact source-bound trials in a challenge rack, compare their
A/B responses and restore any selection. User-kept subset is labelled; the full
same-source history remains available, including failures. Filters never turn
the selected demonstrations into measured accuracy.

## Integration

`/workshop#compare` is an additional normal SECTION. Shared navigation gets a
Model Duel control; the original seven quick tools and saved Compare students,
Pull apart, full study and calculator remain. Tool/source/hash/memory checks
extend their existing allowlists only. New native work goes solely through the
existing `execute('microscope')`, revalidating source/cost and preserving the
same journal/cap64. No new API, second native owner, restart or retry policy.

Use existing served reel model/view/style modules for the comparison companion,
so the useful frozen local service need not restart to admit new static routes.
Persist bounded display-only comparisonSession, including the draft/received
display state; never fabricate native pending markers. Current exact receipt
takes precedence over a restored selection. Without either, choose the first
same-canvas edit in receipt order, then control/first receipt; never score-rank
or search for a favorable disagreement. The three-slot rack is scoped to the
current photograph; changing photographs starts a separate empty rack, while
all original journal records remain untouched and accessible.

## Quality and limits

One dominant image, large A/B answers, short plain-language labels and one Test
action. Existing ivory/forest/lilac/clay tokens and fonts;44px controls, normal
document scroll and keyboard equivalents. Purposeful linked emphasis and image
transitions, no animated reported counts; reduced motion retains information.

Generated tests cover source/checkpoint/control alignment, all102 values,
what-if endpoint/tie/missing behavior, bounded session/rack and explicit native
plan/cost gates. Main tests image drag/wipe, class lens, crossfader, rack, source
and task returns, all earlier tools at1280 and1600 in one new browser workspace.
The actual browser baseline is62 completed IDs/2 remaining/cap64, superseding
the prior task's60/4 snapshot; the two extra tile receipts already existed at
first observation. QA adds zero native pairs and must preserve that62/2 baseline. One existing
read-only combined reviewer, no replacement/scientific-owner wake. No PPT,
publication, model acquisition or training. Human acceptance remains open.

## docs/superpowers/plans/2026-11-01-model-duel.md

# Model Duel Implementation Plan

> **For agentic workers:** Execute inline in the existing isolated worktree.
> Reuse one existing reviewer at the stable milestone, not new agents.

**Goal:** Show a working ambitious image-operated A17/B17 comparison, preserving
the existing demo and native ownership.

**Architecture:** A normal comparison section shares the current workshop state,
exact records, source lifecycle and microscope executor. Pure comparison helpers
and the view are companions in already-served reel modules; no service restart.

**Tech Stack:** Existing vanilla modules/CSS/SVG, Node/generated tests and Ego.

**Completed:**370 Node /162 generated Python checks;20 actual desktop states,
image/class/branch/rack/source/draft/task-return and reduced-motion checks.
Existing review's four important findings closed. All62 IDs/2 slots unchanged;
no native Test, training, GPU, restart, cap extension, PPT edit or publication.
[Handoff and remaining human checks](../workshop_iterations.md#docsworkshop_model_duel_20261101md).

## Global Constraints

All62 current accepted IDs,2 remaining and cap64 unchanged by QA. The previous
task recorded60/4, but two additional tile receipts already existed at this
task's first browser observation; no attribution or QA run is inferred. No training,
GPU, teacher extraction, new model/data/download, native audit/export replay,
new API/native owner/retry, service restart, PPT change or publication. Existing
tools and user tabs remain. Screenshot/proof admission12MB; no duplicate assets.

### Task1 — Exact paired data, branch calculation and display session

Files: `workshop-reel-model.mjs`; new `workshop-comparison.test.mjs`.
Interfaces: `comparisonFrame(row,control,classId)` returns validated A/B and
102 signed differences; `comparisonMix(row,detailWeight)` returns both arm
probabilities/winners with recorded50/50 identity; `comparisonSnapshot` and
`restoreComparison` bind source/hash/selection/class/bounds/mode/rack.

- [x] Add generated failing tests: same-class control deltas,102 ranks/values,
  exact native final at0.5, independent endpoint arithmetic, invalid/missing
  vectors/ties, source mismatch and bounded rack restoration.
- [x] Observe RED; implement with existing reelFrame/validation; observe GREEN.
  Invalid inputs refuse instead of zeros/substitute results.

### Task2 — Full-page image comparison and existing-owner integration

Files: `workshop-reel.mjs`, `workshop-reel.css`, `workshop.html`, `workshop.mjs`,
`workshop-navigation.mjs`, `demo-model.mjs`, `demo.mjs`, `demo.css` and tests.
Interface: `connectComparison({state,current,names,remember,show,inspect,run,
recover,openTool})` returns `open/close/refresh`; run callback applies exact
integer bounds and calls the unchanged microscope executor only explicitly.

- [x] Add failing markup/integration assertions: accessible image edit/wipe,
  three connected modes, model identity, full history, explicit Test/recovery,
  no model/API transport in the view, normal section, bounded memory.
- [x] Implement the one-image arena, A/B readouts, common-class bars, branch
  balance and three-receipt rack. Exact image decoding uses latest-selection
  guards. State changes immediately; finite motion follows and can be reduced.
- [x] Add allowlisted compare tool/navigation/native root; retain seven direct
  tools and saved views. Source transitions close stale comparison before pixels
  change. Persist display session/export metadata without altering journal data.
- [x] Callback revalidates planAvailability and source/hash before execute.
  Existing fresh preflight, admission, pending/recovery/Stop and cap remain.
  Cost-zero matching plans select existing results without new execution.

### Task3 — Real browser, existing review and handoff

- [x] Create one new owned browser task; keep old user tabs untouched. Test all
  three modes, pointer/keyboard edit, wipe, rack,102-class selection, exact source
  and task return, unavailable branches and reduced motion. No Test of new input.
- [x] Verify1280/1600 proportions, no main modal/frame/internal scroll/overflow;
  inspect screenshots. Compare all62 IDs/2 remaining/cap64, no new native pairs.
- [x] One bounded existing-owner review; fix material issues RED→GREEN, run
  proportional full source/generated verification, maintain compact records and
  retain the new comparison tab for the user's review. No commit/push requested.

## docs/superpowers/specs/2026-11-01-model-duel-clarity-design.md

# Model Duel — clear actions and model status

User reports unclear run/replay/calculation states, no visible response after
clicks, uncertain model availability, and ambiguous image actions in Pull apart.
The addition asks for available models, intended execution and immediate feedback.
This is a targeted functional repair, not another theme or product redesign.

## Preserve

Flowers theme, Tomato default, all existing tools/results, exact source/hash/
checkpoint/geometry semantics, native owner and cap64. No new training/GPU,
model extraction, service restart, publication or PPT edit. Current first
observation is64 completed/0 remaining, already beyond prior62/2. Do not reset
the allowance or submit any new native pair during QA.

## Diagnosis and chosen design

The current page conflates three actions. A disabled Run is below the image,
run cost is shown even in saved mode, the image has an always-drag cursor, and
the same 'Pull apart' label names both a saved three-state inspector and a
what-if branch slider. Model metadata is separated from action state. A click
on the saved inspector chooses an invisible horizontal third, and clicking
within the already-selected third does nothing.

Adding longer instructions alone would retain those conflicts. A compulsory
wizard would add steps to a presentation. Instead use explicit local states:

- Saved input: choose any chronological receipt; 'No models running' and an
  immediate loaded-result acknowledgment. Image wipe uses its labelled handle
  or slider, not any click on the photo.
- Draft: drag a rectangle, then the visible 'Run A17 + B17' button. Show exact
  new-input count / reuse / blocked reason beside it. Cost-zero is named 'Load
  saved comparison'; exhausted allowance is explicit, never silently reset.
- Branch balance: read-only reference photograph; drag the labelled balance
  slider. State 'Calculation only / no models running'. No Run/draw/wipe controls
  or draggable cursor here. Photo click focuses/highlights the actual slider.
- All-class view: select a class; loaded saved scores, not inference.

A compact model panel identifies A17 ordinary and B17 view-matched Compact102,
the available checkpoint files, local CPU and joint execution. DINOv2 is labelled
training-only. Presence-only readiness is not claimed a fresh weight-admission
or native smoke test. A read-only availability check acknowledges start/success/
failure and preserves cached access even if the runtime is unavailable.

Transient action states distinguish preparing, submitting/queued/processing,
saved loading, complete, failed and recovery. Never call a model 'running' just
because the UI is busy. Current accepted request status governs that claim.
Paint immediate feedback before an awaited operation, disable duplicate clicks,
and never introduce a second submission path or automatic retry.

Rename the duplicate navigation labels: the retained whole/details inspector
is 'Whole & details'; the comparison's arithmetic tab is 'Mix branch scores'.
The retained inspector adds explicit click-to-next-view behavior and a visible
next-action label while retaining direct named controls, keyboard and dragging.
One click cycles exactly once; a drag must not also trigger a click transition.

## Verification

Tests first for model inventory, idle/draft/cache/limit/unknown/runtime states,
read-only branch actions, immediate operation feedback and duplicate guards,
plus click-versus-drag behavior. Browser task7 only; preserve user-owned task6
and other tabs. Exercise actual zero-cost load and availability GET, no new
native request. Verify all64 IDs, current cap, source/draft/task returns and
desktop sizing. One existing bounded reviewer; no new scientific owner.

Mobbin lookup was refused by its paid-plan gate; no references or design claims
are attributed to it. Repair decisions rely on the actual source/browser and
the user's explicit feedback. Human first-use acceptance remains open.

## docs/superpowers/plans/2026-11-01-model-duel-clarity.md

# Clear Model Actions Implementation Plan

> Execute inline in the existing isolated worktree using executing-plans.
> Reuse the existing reviewer once stable; no replacement/submission owner.

**Goal:** A presenter can see the available models, what each control does,
whether anything is running and what changed after clicking.

**Architecture:** Pure usage/model-state helpers accompany the served reel
module. Controller renders state beside the action; native submission remains
only in the existing parent executor. Saved inspector cycles actual vectors.

**Tech Stack:** Existing vanilla modules/CSS/SVG, Node/generated tests, Ego.

## Global constraints

All64 first-observed native IDs,0 remaining/cap64 unchanged. No new inference,
training/GPU, new API/native owner/retry, restart, model/data copy, PPT or push.
Theme/default/tools/source/pending checks and user-owned tabs remain.8MB bounded
proof/screenshot admission passed. No paid reference lookup or purchase.

### Task1 — State semantics and tests

Files: workshop-reel-model.mjs; new workshop-clarity.test.mjs.

- [x] RED tests for `comparisonModels(ready)` (exact A17/B17 presence, unknown
  and mismatched models) and `comparisonUsage(options)` (saved/draft/cache/
  exhaustion/queued/processing/recovery/preparing/calculation).
- [x] Implement helpers returning plain labels, next action, interaction and
  truthful processing state. Cost-zero never requires runtime availability.
- [x] GREEN focused tests and existing model/transport regressions.

### Task2 — Visible, non-conflicting controls

Files: workshop-reel.mjs/CSS, workshop.mjs, demo.mjs; clarity tests.

- [x] RED markup/bindings for model inventory, visible feedback, Run next to
  draft, read-only branch image, labelled wipe handle and duplicate guard.
- [x] Render the pure usage state. A button changes visible state immediately
  before awaiting work. Cached loading/failed/recovery remain distinct. Read-only
  availability check calls the existing refresh callback, never model transport.
- [x] Restrict image gestures by mode; saved image uses handle/range, draft uses
  rectangle, branch photo points to its balance slider. Every relevant action
  acknowledges selection, same-selection reload, pin/reorder or failure.
- [x] Refresh model status from actual accepted-record reads; do not invent
  elapsed progress or call a preflight a running model. Keep source owner intact.

### Task3 — Saved whole/detail click behavior and final check

Files: presenter/ten-view.mjs/CSS and tests/ten-view.test.mjs; compact handoff.

- [x] RED click-to-next and drag-without-double-transition generated tests.
- [x] Implement click next, visible next-action and saved/no-run label; preserve
  direct three-mode controls, keyboard, actual captured views and fixed outputs.
- [x] Real browser task7: availability check, cached load, exhausted new-test
  refusal, all three comparison modes, saved inspector click/drag/keyboard,
  image instructions, full source/task return and two desktop sizes.
- [x] Existing bounded review; close findings with regression tests. Fresh full
  source/generated suite,64-ID equality, compact status/handoff and retained tab.

## docs/superpowers/plans/2026-11-01-workshop-live-completion.md

# Workshop live-completion implementation plan

> Execute in the existing isolated worktree. Main owns UI, maintenance and native
> QA. Existing backend owner implements the bounded allowance extension; existing
> read-only reviewers audit UI and runtime changes. No replacement owner.

**Goal:** Finish the approved demo restructure, fix reproduced interface defects,
and enable useful fresh local CPU input tests while preserving every prior result.

**Architecture:** Keep the three-job workbench, existing fixed A17/B17 native
owner, one persisted journal and immutable extension/closure chain. Extend the
cumulative ceiling from64 to128 only through a verified closed-maintenance resume.
No reset, replay, live hotpatch, new training, GPU/rental or science change.

## Authority and preservation

The user's1 November instruction explicitly approves surpassing the demo limit
and fixing the interface. Main selects a finite128 cumulative paired-input cap,
not unlimited execution. The previous64/0 checkpoint remains historical evidence.
Before maintenance, verify no queued/running/uncertain/custody-failed rows and
bind the existing PID/start/port/root. Preserve the64 receipt IDs, masks, inputs,
source metadata, old session, extension and closures. Keep user browser tabs and
their unsaved drafts untouched. PPT authoring is deferred for this demo pass.

## Task1 — Reproduce and repair interface defects

- [ ] Main opens one new owned Ego workspace and inventories actual navigation,
  source/receipt identity, pressed states, gestures, model/run feedback and layout.
- [ ] For each concrete defect, write a focused failing generated test, reproduce
  the failure, implement the smallest repair and confirm the regression passes.
- [ ] Preserve the Flowers theme, Tomato default, all seven tools, complete
  studies, both gains/harms, chronological records and no-run calculations.

## Task2 — Safe additional native capacity and serving reliability

- [ ] Existing backend owner adds generated RED→GREEN coverage for the immutable
 64→128 extension without altering the16→64 receipt or refunding any old command.
- [ ] Independently review active/unresolved refusal, exact binding, ordinary
  resume without extension, engine cumulative cap and malformed-history checks.
- [ ] Diagnose the observed dependency resets, including the HTTP listen backlog;
  apply a proven bounded fix without weakening authentication/CSP or native
  admission. Do not claim all network failures are impossible.
- [ ] Main performs one exact-owner graceful close only after fresh idle checks,
  verifies closure, then once-only resumes the same root/port at128 with prior
  IDs unchanged. Inspect markers/sessions after uncertainty, never duplicate.

## Task3 — Actual browser/native verification and handoff

- [ ] Test fresh manual paint, a new tile layout and one crop/cover comparison
  through explicit UI actions, with at most4 new paired inputs planned. Retain
  exact request IDs/inputs/A17+B17 outputs and native terminal receipts.
- [ ] Confirm visible preparing/queued/processing/completed feedback, duplicate
  click protection, old-result/draft distinction and exact source return.
- [ ] Exercise all tools, comparison/anatomy/Reel continuity, all102 classes,
  the secondary study views, two desktop sizes and reduced motion. Inspect
  final screenshots, not only static tests. No automatic background model runs.
- [ ] Run proportional full Node/generated Python suites and one combined review.
  Preserve the old64 IDs; report actual final count/remaining/cap and separate
  model readiness, fresh inference, saved replay and arithmetic.
- [ ] Update compact status/next/team/contribution/weekly/registry/rubric handoff,
  clean task-created redundant proof, finish only the owned browser task once,
  leave the useful local demo open. No Git publication or PPT mutation.
