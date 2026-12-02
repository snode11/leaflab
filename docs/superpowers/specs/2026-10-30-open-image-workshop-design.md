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
