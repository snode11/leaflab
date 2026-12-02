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
