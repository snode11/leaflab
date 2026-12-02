# Engineering and asset map

## Try the review snapshot

Open START_HERE.html for the index and screenshot gallery. To interact, run
`python3 RUN_REVIEW.py` from the extracted package, then open the loopback URL it
prints. No pip/npm installation, model, credentials or GPU is needed. Stop that
review server with Ctrl+C. It does not connect to the original project/server.

The compiled A-090 frontend is unchanged. RUN_REVIEW.py is a small review-only
adapter serving the copied build and captured read-only API responses. It can
filter/paginate retained teaching records but does not calculate predictions.
All mutations and uncaptured APIs are unavailable. Browser-local observations
are temporary review notes; they do not write to the owner's workspace.

## Editable frontend

source/apps/contact contains the current frontend source, tests, public assets,
package-lock.json and build configuration. It is a current working-tree snapshot,
including uncommitted work, not a claim that these files were published to GitHub.
For frontend development use npm ci and the package's documented test/build
scripts, with your development API proxy pointed at the review server if needed.
RUN_REVIEW.py is enough for review; a development install is optional.

| Location within source/apps/contact/src | Responsibility |
| --- | --- |
| light-table/LightTable.tsx | Three-step shell, navigation, observation notebook, rejoin |
| light-table/DecisionMicroscope.tsx, microscope-* | Saved Tomato cases, geometry, reveal, captured inputs, hypothetical lens |
| light-table/FlowersTeaching.tsx, teaching-data.ts, teaching.css | A-090 method illustration and switch |
| light-table/FlowersMap.tsx, FlowersStudyResult.tsx, flowers-data.ts | Whole-study numbers, four contrasts, 102-class map, seed/record inspection |
| light-table/Surroundings.tsx, surroundings-* | Optional 12-photo background sensitivity |
| light-table/state.ts, focus.ts | Browser-local state, identity and keyboard/return behavior |
| demo-experience/ | Detailed teaching, paired cases, adaptive findings and exports |
| walk/ | Pinned retained captures, source/readback validation, evidence/export |
| evidence/, studies/, claim-test/ | Completed studies, explanation and saved-trial paths |
| App.tsx, navigation.ts, live.ts | Routing and boundary with authenticated local runtime |

Relevant original read-only backend implementations are under source/src/leaflab.
They are reference code, not a complete standalone native deployment. Model
weights, target caches, private workspace databases and inference runtime are
intentionally not bundled. Requirements for a future genuine live deployment
must be listed separately, never silently simulated.

## Evidence assets

- replay/request-map.json maps captured GET routes to exact response files,
  status, type, length and SHA-256. No cookies or response authentication headers.
- replay/teaching/ contains full correction/regression record exports for every
  fixed contrast; record IDs and class labels are source-bound.
- frontend retained captures are included with their original pin records.
- original/source images already available to the saved demo are included as
  captured same-origin image responses. Missing images stay missing.
- evidence/reports provides scientific interpretation and study limits.
- evidence/feature-transfer includes only the small final report and analysis,
  not its model archive or GPU operations.
- verification/current-build provides actual A-090 engineering QA records.
- screenshots and GALLERY.html show actual current rendered interface states.

There are no numerical teacher distributions for the displayed historical
flower, no per-tile measured class predictions and no official-test photographs
for exact changed-case records. Treat these as explicit dependencies if your
design requires them; do not synthesize substitutes as evidence.

## Review flow to exercise

Opening Tomato → reveal selected saved crop → inspect captured inputs → Teach A
and B → Continue to B−A → inspect a losing/zero/gaining class → C−D control →
retain and restore an observation → optional adaptive/evidence detour → return.
Test missing data, focus restoration, keyboard use and reduced motion. Compare
the result scope before/after every animation and selection change.
