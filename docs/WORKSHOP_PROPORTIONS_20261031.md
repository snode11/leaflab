# Image Lab proportion repair — 31 October 2026

[Open the connected demo](http://127.0.0.1:53800/demo), then Flowers → Image workshop.
Navigation now follows [two task workspaces](WORKSHOP_TASK_WORKSPACES_20261031.md).
The original sizing review's
review tab is left on the corrected lab. Earlier user tabs were not refreshed;
they retain their work and need a deliberate refresh to load the changed CSS.
Tomato remains the initial task on a fresh load.

## What was wrong and what changed

The shared header left a712px-high lab viewport at1294×853. The older standalone
layout still used large independent full-screen headings and spacing. Its bench
photo ended below the visible scroll region, Scanner spent311px on its header,
and several model readouts or actions sat below the first view. A full-page zoom
would have made the text smaller, so the fix changes composition instead.

- All seven embedded instruments use one bounded1440px working width,36px main
  tool titles,16px principal controls and44px control targets. Image wells scale
  with the actual lab viewport, not with the outer browser's full height.
- The Image bench brings the photograph ahead of its actions and the two scores
  ahead of the longer completion context. Secondary saved-experiment history is
  below the direct operation. The inspection dock occupies a real layout row;
  it no longer floats over the workspace.
- Measured Pixel Reveal places both student responses beside its two image
  panes. Its controls, original/draft distinction, baseline deltas, saved masks
  and exact inputs remain. The unmeasured state still shows an explicit empty
  result, not scores copied from another input.
- Scanner's protection option and status share a utility row. Smaller common
  header spacing leaves its two source maps visible without shrinking the whole
  interface. Keep / Remove and Zoom retain their existing scrollable content and
  explicit execution footers.
- Tile Lab has a bounded natural-ratio grid rather than growing to a570px-high
  photo on larger displays. Portrait layouts retain usable width and scroll when
  necessary. Response Reel uses balanced image/readout/graph sizes; its full
  filmstrip and controls remain reachable.

The correction is scoped to `.demo-embedded:has(#photo-stage)`. It does not
restyle Tomato, Flowers, Pull apart, the Decision Playground or standalone
entries. Their original small embedding rules remain unchanged. Flowers theme,
labels, all tools, source/crop/mask/tile coordinates, drafts, results, receipts,
complete exports and PPT are preserved. No whole-interface scaling or new font,
framework, dependency, image asset, training or model was introduced.

Long provenance, geometry and evidence areas remain scrollable. This is not a
claim that every optional section fits on one screen, especially in a short
window or with a portrait photo. Essential controls retain their size rather
than being compressed into microtype.

## Actual verification

- Browser reproduction initially failed61 of196 layout assertions across four
  desktop sizes. Final checks pass **208/208** at1294×853,1440×900,1600×1000 and
  1920×1080: dialog bounds, consistent heading/control sizes, principal-photo
  visibility, no horizontal overflow, two measured score readouts and the bench's
  explicit action in view. These are software/layout checks, not study trials.
- All seven actual rendered tool screens were inspected. Final small/large
  screenshots are retained; they include native saved responses, not invented
  mock values. The before screenshots retain the observed defects.
- At1280×720 all seven scroll regions remain usable and their full content is
  reachable, without horizontal overflow. The existing500×791 upload displays
  at its natural tile ratio, with a260×411.92 display grid and native166×263 tiles;
  the photo is not stretched to fill a landscape card.
- Actual tile drag/click/undo restored the exact nine-piece order. Actual mouse
  painting plus undo restored the preview byte-for-byte. Keyboard paint/undo was
  also checked. Flowers → Pull apart → lab returns to the same selected tool.
- **322 Node and141 generated Python checks pass:463 total.** Nine added checks
  cover layout/teardown contracts, with targeted style/cleanup failures observed
  before their fixes. The generated interruption regression separately checks
  safe teardown. Syntax and whitespace checks pass.
- Current native trial IDs remain unchanged: **60 completed / 4 remaining /
  cap64**, no unresolved work. Sizing QA attempted zero non-GET requests; no new
  inference, teacher forward, training, GPU, model/payload download, native
  re-audit or export copy was performed. The useful local demo service was not
  restarted.

The existing6.1 Sol Max reviewer found two P2 issues: new styles could leak into
the separate Decision Playground, and the temporary browser test guard was not
restored. Main isolated every new sizing selector to the lab, added regression
checks, and made request-guard/viewport cleanup failure-safe. The reviewer
confirmed both closures and found no important issue in the measured Paint/bench
delta. Actual fetch restoration was verified before handoff. The reviewer did
code/generated checks only, not browser/native/model/provider work. This is
internal AI review, not independent scientific or human approval.

## Files, evidence and handoff

Production change: `apps/decision-playground/demo-embedded.css` only. Supporting
checks: `apps/decision-playground/demo-layout.test.mjs` and
`tools/check_workshop_proportions_20261031.mjs`. Spec/plan are under
`docs/superpowers/{specs,plans}/2026-10-31-image-lab-proportions*`.

Compact private evidence is `proportion-layout-proof.json` in
`/Users/virayatta/Library/Application Support/LeafLab-Counterexample-20261030`.
It records baseline/final bounds, four viewports, unchanged native IDs/cap,
gesture restoration and teardown. Final visual records are:

- `proportion-release-bench-1294.png`, `proportion-release-paint-1294.png`;
- `proportion-final-{duel,scan,zoom,tiles,reel}-1294.png`;
- `proportion-release-tiles-1600.png`, `proportion-release-reel-1600.png`;
- `proportion-portrait-check.png` and three `proportion-before-*` images.

The20MB screenshot/compact-evidence storage preflight passed. Five superseded,
task-created screenshots were removed after the final renders were verified;
they are regenerable and contain no unique native input/result. Native custody,
all scientific evidence and earlier demo/presentation work remain untouched.
No large asset was added to Git, no new archive was built, and no commit/push
was requested or performed. Browser task45 retains the updated lab; earlier
user tasks42–44 were not claimed, navigated or refreshed. Current useful service
remains port53800/PID59641/session5138.

Affected rubric: demonstration readability, interaction usability and accurate
evidence presentation. Main owns implementation, actual browser verification
and integration; prior expert/theme/scientific/photo credits remain. Next step
is human laptop/projector acceptance and rehearsal, not new training. No timing,
full accessibility certification or physical-projection pass is claimed.
