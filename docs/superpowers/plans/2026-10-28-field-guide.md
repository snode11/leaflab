# A-093 Field Guide Implementation Plan

> **For agentic workers:** Use the registered persistent team; no replacement
> agents. Follow the test-first and executing-plans skills within owned paths.

**Goal:** One usable Tomato-first/Flowers desktop image demo with actual frozen
recognition, paired Flowers outputs and honest visual references.

**Architecture:** Existing React app and authenticated loopback server. Reuse
canonical trained weights and the CPU runtime; pair A/B within the existing
bounded serial child-worker service. Main integrates a compact image catalogue
without adding data/model bulk to Git or disturbing old user sessions.

**Tech Stack:** Existing React19/TypeScript7/Vite8, Python3.11, pinned
Torch2.11/torchvision0.26/NumPy1.26.4/Pillow12.2 CPU inference.

## Global constraints

- Approved design: `docs/superpowers/specs/2026-10-28-field-guide-design.md`.
- Tomato first; Flowers permanently visible; old tools/links/notes preserved.
- No training, rented compute, new teacher extraction or scientific promotion.
- Same exact input bytes for A/B, original model/preprocessing/flags/fusion.
- Reuse canonical assets; keep 25GiB reserve and static10MiB cap.
- No existing user tab reload/navigation/closure or result reset.
- Main owns actual browser/native checks and final handoff; no automatic push.

## Task1 — frozen paired Flowers execution (registered A)

Files: `src/leaflab/demo/flower_guide.py`, narrow additions to
`src/leaflab/demo/assets.py`, `src/leaflab/demo/runtime.py`,
`src/leaflab/app/demo.py`; focused tests under `tests/leaflab/`.

Interface: `flower_guide_readiness(root)`,
`predict_flower_guide(root, raw: bytes, request_id: str) -> dict`,
`validate_flower_guide(result, request_id, input_sha256) -> None`.
HTTP interfaces and closed payloads are in the approved design. Existing B
prediction validation defaults stay compatible; A is an explicit pinned arm.

- [x] Add failing tests for A identity/epoch/checkpoint admission, paired input
  binding, two actual forward declarations, no teacher and altered payload
  refusal. Generated fixtures must not deserialize scientific models.
- [x] Run the focused tests and confirm the missing behavior fails.
- [x] Implement the minimal original-checkpoint selection and shared serial
  endpoint, including idempotent exact-ID recovery and bounded worker closure.
- [x] Run generated tests plus existing demo runtime/service tests. Report
  exact commands/results, files and integration limits; return to Main/freeze.

## Task2 — connected image workspace (registered B)

Files: new `apps/contact/src/field-guide/` components/session/CSS and focused
`apps/contact/tests/field-guide*.test.*`. Main alone changes App/router/entry.

Interface: export `FieldGuide({task, navigate, session, parentBusy})`; the session
uses existing `Api` from `live.ts` and is owned for the App lifetime,
with subscribe/getSnapshot, exact-ID recovery and no auto-retry. Coordinate
catalogue type with Main before binding example/reference controls.

- [x] Write failing tests for Tomato default/task separation, real paired
  result validation, input-generation races, uncertain POST recovery, focused
  Space/button behavior, failed-request retained result and export identity.
- [x] Verify RED, then implement the approved simple image/result/reference
  composition using existing fonts/theme and no new dependency.
- [x] Keep supplied examples separate from live requests; display actual A/B
  labels/scores, complete-class expansion, explicit catalogue references and
  unavailable assets. Make method/research links secondary, not a control tour.
- [x] Run focused tests/typecheck; return owned paths and contract details.

## Task3 — catalogue, runtime and app integration (Main)

Files: `src/leaflab/app/field_guide_assets.py`, routing in
`src/leaflab/app/server.py`, frontend App/navigation/entry, tests and compact
operator asset metadata outside Git.

- [x] Inventory exact canonical model/image/runtime availability; preflight
  each material write. Reuse existing assets rather than duplicate packages.
- [x] Admit existing photographs against original source/record pins;
  select class references from declared training membership, preserving rights.
- [x] Add failing bounded catalogue/image-route tests, implement allowlisted
  metadata/bytes serving and provide the exact client type to B.
- [x] Integrate the new field-guide route and fresh Tomato entry while keeping
  all explicit old deep links and observation notes. Rebalance the static build
  by eliminating redundant payload inclusion, not raising its cap.
- [x] Run baseline and affected tests/typecheck/build in the existing worktree,
  using existing dependencies and an isolated new runtime/build/workspace.
- [x] Execute A/B on admitted images and compare existing retained outputs;
  record actual latency/input/model IDs and no teacher/training. Keep native
  application predictions separate from frozen benchmark findings.

## Task4 — final independent review and actual browser handoff

- [x] Request one combined source/contract/scientific-boundary review from
  registered C on requested6.1SolMax; resolve demonstrated defects together.
- [x] Exercise Tomato-first→Flowers, newly chosen images, both labels/scores,
  references, failure/uncertain recovery, source/research return, exports and
  reduced-motion/focus in one new task-owned browser workspace.
- [x] Verify final build size, served byte/hash/MIME identity and full affected
  test suite. Document any unperformed checks without implying acceptance.
- [x] Open a clean final Tomato page for user tryout, preserving prior tabs.
  Keep useful final runtime only; close task-owned QA resources and remove
  redundant temporary inputs/caches. Maintain compact status/next/contribution/
  weekly/registry and one honest QA/handoff record.

## Self-review

The chosen flow, runtime contracts, missing-asset behavior, storage limits and
scientific claims are explicit. Original study protocols/results do not change.
The user's approval and corrected two-task brief resolve the design decision;
do not stop at another plan or request a redundant approval.
