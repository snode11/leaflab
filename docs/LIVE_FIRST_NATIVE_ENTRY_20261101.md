# LIVE-FIRST-B — native entry and display custody

**Owner:** Member B — Vision-Language Models and Prompting.
**Outcome:** software candidate complete; Main's actual browser/native acceptance pending.

## Delivered behavior

- The top-level native /demo-presenter/ entry imports the real presenter engine
  without forcing replay, installing a saved-only Run guard, or submitting a job.
  Tomato starts with the original real CPU controls. Only explicit Run submits.
- Explicit saved Tomato, Flowers story, branch example and calculator remain
  saved; older standalone/embedded saved entries are not relabelled native.
- Shared status names Tomato Compact or A17/B17 and local CPU, distinguishing
  preparation, queue, processing, recovery, failed attempts, retained previous
  results and completion. Metadata availability is not a loaded/running claim.
  Historical Qwen and training-only DINOv2 are explicitly not live models.
- Returning to real controls reuses an existing candidate/draft/completion rather
  than reselecting a supplied photograph. Tomato evidence does not toggle replay.
  The source header can open the existing native file chooser, without inference.
- Before cross-document departure, the native entry saves its current Tomato
  candidate, draft, original/crop bindings and selected display view. A returning
  document restores them before preparing any supplied fallback. No POST occurs.

## Custody and validation

One sessionStorage key, leaflab.presenter-display.v1, is naturally scoped to its
browser tab and origin. Its serialized UTF-8 payload is bounded to 4 MiB. It is
a temporary display session, not permanent scientific custody or a replacement
for the canonical backend journal. Browser quotas may be smaller.

The stored form excludes preview URLs and stale readiness/running authority.
Restore rebuilds the prepared preview from exact encoded bytes, checks their
SHA-256/count and independently decodes oriented dimensions using the same browser
Image/naturalWidth/naturalHeight behavior as normal input preparation. Stored
dimensions must match that decode even with no completion. It checks source
references, versions and crop bounds, then reuses the
existing NativeClient._admit completion validation offline and
PresenterSession.admit binding checks. This retains the existing model pins,
runtime/score/vector/fusion checks; no transport or arithmetic was changed.
Validation is staged: rejected input does not partially replace the target.

Readiness is rechecked normally after restore. Known uncertain work restores as
uncertain, never running or ready, and can recover only its exact command by the
existing GET-only recovery path. Restore itself makes no request.

Quota, oversized data, silent-write failure or corrupt snapshots prevent normal
cross-document departure with a Keep / Export message. Corrupt stored text is
not erased or silently overwritten. The native before-unload guard also attempts
preservation; browser close/crash/prompt behavior is outside generated assurance.
Closing the tab or clearing browser storage can lose display-session custody.
Large inputs/results that exceed this bounded storage must be exported/kept
before leaving; the implementation never silently drops captures to fit.

## Integration contract for Main

The current workshop server serves only presentation-mode.mjs from live source;
other /demo-presenter/ modules come from its immutable ZIP. Therefore the served
entry is now a self-contained ESM bundle, not an importer of stale packet modules.
Its editable bootstrap is presentation-mode-source.mjs. All 12 authored modules,
including app/session/display custody, are compiled into that one
entry. Only the existing same-origin /demo.mjs public import stays external.
All seven original bridge exports and saved-entry branches are retained.

Rebuild after any presenter source changes, then check without writing:

    node tools/build_presenter_entry.mjs
    node tools/build_presenter_entry.mjs --check

The existing local esbuild 0.28.2 is reused from apps/contact; no installation
or runtime build dependency is introduced. Source and bundled output remain
compact source artifacts. The build replaces its destination atomically and
removes its exact temporary directory. It never changes the ZIP, backend,
service, cookie, allowance or old tab. Main can use the existing dynamic route;
the new helper no longer needs a separately served route. Keep the source/helper
and build/test files for future reproducible edits.

LEAFLAB_WORKBENCH.getState().context is a read-only display projection:
mode, execution, ready, checking, loading, verified, source, models, reason,
error and result. Source contains caseId, sourceHash, title and an optional
verified supplied imageURL, never encoded bytes. Result contains requestId,
kind, current, inputSha256 and region; changed drafts retain their old binding.

LEAFLAB_WORKBENCH.preserveDisplaySession() synchronously saves or throws.
The native navigation beforeLeave calls it before location.assign. The existing
lab context already supplies the Flowers fields used by the common header;
no new Main context field is required. Optional actionSummary is not required
or duplicated in another Flowers banner. Main owns the separate execution strip.

## Evidence

Strict RED preceded production: 7 failures / 58 passes for entry/status/context;
the new retention contract initially had 7 failures. Focused corrections then
passed, including quota/corruption refusal, stale preview reconstruction,
atomic tamper refusal, GET-only known-ID recovery and real-controls preservation.

Proportional command:

    node --test apps/presenter/tests/*.test.mjs apps/decision-playground/*.test.mjs

The original behavior candidate passed 454 tests; the deployment correction passed
460. After closing the one bounded geometry finding, the same combined command
passed **468 tests, 0 failed, skipped or cancelled** (including concurrent
Main-owned additions). The bundle's isolated TDD cycle
was **4 failures to 4 passes**; bundle/bridge/custody focused verification was
**44 passes**. Tests use generated bytes, fake DOM/storage/transport,
not real images, browser operation or models. The app-controller test exercises
a fresh document after a submitted crop plus a different draft: same input hash,
draft and completed request survive, with no additional POST or supplied-source
fetch. A navigation test confirms failed custody prevents location assignment.
All 14 touched JavaScript files pass node --check; scoped git diff --check passes.
No build temporary remains. The bundle test
rebuilds in memory twice, compares exact generated bytes, independently hashes
every compiled source, verifies no relative runtime import remains, and compares
the complete authored/generated export sets. It does not claim browser execution.

## Frozen deployment identity

Generated entry after final crop wording polish: 226,207 bytes, SHA-256
`b4af05c2d44d1788010f96f75c1774d5965eee550bd8f256fb91fcafa5109cef`.
Its first two comments record builder version and the exact bytes compiled:

| Authored presenter file | SHA-256 |
| --- | --- |
| app.js | 025861698dc5da151604dedbc43df9c061fb224b9fe3537a7290a50afbe0d529 |
| crop-geometry.mjs | 5840db80cf3e6da8598ecb716f656218c92d597bfbbb150ee210282fb3a04c14 |
| journey.mjs | 3e4066d798c1031da7c6b82718a74a59468fa3dd5d466b4dc2c85c125afa46fc |
| native-client.js | dd023028a3806346a28f5967571d0ce1d277ae2ab413a159c12096601d748d5c |
| presentation-mode-source.mjs | f841bd536f4a4072b5813d9835edd074d1a60696af8f5f9f47e29d29e95f57ac |
| presentation-trail.mjs | c88ce872690565508596814736250756ea33af5e774301b92ac426136d63bf02 |
| presenter-display-session.mjs | 5aaab31a12453cabd2a670a76c183ca5768bc761eb889a1594268e5140568c20 |
| presenter-session.mjs | 0b79954906c9d7412743fe98388f104b584d673a6214f4dedfc873b72187ba59 |
| presenter-view.mjs | 5e65f010f7ade98c9b763caf635b5d39d8690f90d70f57ffc1b63dacad00e02f |
| ten-view-data.mjs | 7595114c213b57af9e66289148c5b874e70878d6932df7534744d4c862f2fbac |
| ten-view.mjs | 704e20c32f9c618def24a5ffbf6682d945264a53e6ef3f04419b3877005301d2 |
| workbench.mjs | f8babc5de51c4e91fc19e4021c399447ae2d23c82a87140bd72830350cb900f9 |

The snapshot includes existing Main-authored inspector edits, not changes to
their source by B. Rebuild if these bytes change. Storage admission passed with
an honest 2 MiB additional-write bound; no package or bulk artifact was created.

## Bounded P2 correction and closure request

Member C's [final review](LIVE_FIRST_FINAL_REVIEW_20261101.md) correctly identified
that SHA/count alone did not authenticate a selected-but-unrun input's stored
geometry. The correction touches only presenter-session.mjs, its display-session
test, the regenerated entry, and this handoff. No other frontend behavior changed.

Strict RED: **8 failed / 7 passed**, reproducing unrun and pending-only width and
height changes, missing default decode, stored-axis EXIF geometry, and decode
failure. GREEN: **15 restore tests**. The same six-file neighboring command used
by C now passes **92 tests**. The combined command above passes **468**.

Every candidate and captured input is decoded inside staged restoration before
publishing to the target. Disagreement or decode failure leaves the exact target
snapshot, pending/client ownership and listener count unchanged, with zero
transport. The optional decoder boundary lets Node fixtures exercise this without
a browser; production uses only the rebuilt data URI and the browser Image API.
Known pending work still restores uncertain and requires exact-ID GET recovery.

The source test fixture is now a complete generated PNG, rather than arbitrary
bytes. Portrait PNG and generated EXIF-orientation-6 JPEG cases exercise decoded
40x80 dimensions; an independent installed Pillow check confirms the JPEG is
valid 80x40 encoded / 40x80 oriented. The browser Image boundary is faked in Node;
no real-browser EXIF execution is claimed. No new dependency was installed.

The served bundle was rebuilt once for that authored correction. Its 12-source
identity check remained exact; only the session hash changed in that cycle. Main is requested
to obtain C's bounded P2 closure and handle any deployment/runtime verification.
The parallel CV-owned missing live-API work is outside this correction.

## Final browser wording polish

Main subsequently reported successful real Tomato whole/crop execution in the
same generation/workspace with no pending request; that is supplied runtime
evidence, not a new B operation. Its remaining wording defect was reproduced:
the photo rectangle said Draft despite the existing crop-current predicate.

Only presenter-view.mjs now reads that existing predicate for the rectangle's
visible label and aria label. Current completion says **Completed crop · results
beside photo**; changing the draft returns **Draft · no prediction**. There is
no new state, request, score, bound or side-card logic. The regression uses the
real existing session predicate/setDraft, verifies unchanged completed-card HTML
across image rendering, and preserves the exact completed object, scores and
captured bounds after a moved draft.

Focused TDD: **1 failed / 5 passed → 6 passed**. Rendering plus deterministic
bundle tests: **10 passed**. Three corrected/generated modules pass syntax and
scoped diff checks. Per Main's boundary, no broad suite was rerun for this
wording-only change; 468 above remains the preceding geometry milestone's result.
The entry was rebuilt once for this polish, preserving the 12-source manifest;
only presenter-view's hash changed from the preceding bundle. Main preserves
its current display before any refresh. No browser, transport, native run, state
arithmetic, service deployment or Git mutation was performed by B.

Sources: approved [design](superpowers/specs/2026-11-01-live-first-completion-design.md),
[plan](superpowers/plans/2026-11-01-live-first-completion.md), current presenter
session/client contracts and generated tests. Main's 69-complete / 59-left /
cap-128 runtime inventory is supplied context, not queried or reverified by B.

## Files changed

- apps/decision-playground/demo.mjs
- apps/decision-playground/demo-model.mjs
- apps/decision-playground/demo.css
- apps/decision-playground/demo-model.test.mjs
- apps/decision-playground/native-navigation.test.mjs
- apps/presenter/presentation-mode.mjs
- apps/presenter/presentation-mode-source.mjs (new editable bootstrap)
- apps/presenter/app.js
- apps/presenter/presenter-session.mjs
- apps/presenter/presenter-view.mjs
- apps/presenter/presenter-display-session.mjs (new)
- apps/presenter/tests/presentation-mode.test.mjs
- apps/presenter/tests/presentation-bundle.test.mjs (new)
- apps/presenter/tests/presenter-app.test.mjs
- apps/presenter/tests/presenter-view.test.mjs
- apps/presenter/tests/presenter-display-session.test.mjs (new)
- tools/build_presenter_entry.mjs (new)
- this handoff

## Self-review and next handoff

Affected rubric surfaces: implementation correctness, reproducible input/result
identity, honest VLM/specialist model roles and demonstration clarity. No new
scientific performance, diagnosis, institutional approval or grade is claimed.

Existing mixed worktree changes were retained. No workshop source, lab bridge,
PPT, transport/model arithmetic, allowance, server or shared status was changed
by this work. No actual browser/native/model/data/provider/GPU operation,
download, staging, commit or push occurred.

Next: Main verifies the generated entry via the existing dynamic route, completes the Flowers receipt
strip, and verifies actual Tomato original/crop, changed-draft task return,
explicit replay, quota/recovery behavior and two desktop sizes. Existing C
provides the planned combined stable correctness/claim review. Real browser
storage capacity, physical projection and human rehearsal remain unverified here.
