# Connected light-table implementation plan

Goal: a single desktop demonstration connecting three manipulable, source-backed research instruments.
Architecture: new React light-table surface inside the existing application entry; existing application/session owners stay alive across detours, while instruments remount from held presentation state. Existing authenticated GET-only services and admitted result envelopes are reused. Shared presentation state is small and separate from scientific records. No new framework or large dependency/cache install.
Tech stack: React, TypeScript, scoped CSS, native Web Animations/SVG, existing Python read-only projections.
Global constraints: existing Sol 6.1 Max owners; publisher worktree only; no training/inference/GPU/provider changes; no scientific edits; no duplicate image/model archive; no autonomous push; old runtimes/tabs preserved.

## Parallel ownership and interface

Each instrument exports a typed selection, default selection and component. Props: `selection`, `onChange(nextSelection)`, `onObserve({title,detail,source})`, `replay:number`, `reducedMotion:boolean`. Source is a short string identity, never image bytes. Main owns integration; instrument owners do not edit App/main/global CSS or build output.

- A: `light-table/Surroundings.tsx`, `surroundings.css`, helper/tests; additive outline projection in `src/leaflab/app/context_demo.py` and its tests/context-trial typing as necessary. Export `SurroundingsSelection`, `DEFAULT_SURROUNDINGS`, `Surroundings`.
- B: `light-table/DecisionMicroscope.tsx`, `microscope.css`, helper/tests. Export `MicroscopeSelection`, `DEFAULT_MICROSCOPE`, `DecisionMicroscope`. Reuse strict saved-trials admission and actual captures.
- C: `light-table/FlowersMap.tsx`, `flowers-map.css`, helper/tests and only a small, justified source projection if existing API is insufficient. Export `FlowersSelection`, `DEFAULT_FLOWERS`, `FlowersMap`. Coordinate any server registration with Main; never copy a large data.js/base64 bundle into source.
- Main: `light-table/LightTable.tsx`, shared state/tests/CSS, app entry integration, runtime/browser/full-suite validation. Presentation owner conducts one combined review after integration.

## Tasks

- [x] Instrument owners write regression tests, observe intended failure, implement and run focused tests/typecheck.
- [x] Main tests bounded presentation state, restore/export and default desktop route before implementing the connected shell.
- [x] Integrate instruments and verify all current tests plus backend additions.
- [x] Build a bounded isolated preview and a new test workspace; preserve old served assets/user work.
- [x] Actual browser: all 12 surroundings, microscope captures/precision/E01, 102-class map/contrast/zero/control, slips/return/reload/export, keyboard/reduced motion/rapid selection/failure recovery.
- [x] Combined review, fix findings, final fresh verification. Acceptance: [LIGHT_TABLE_QA_20261027.md](../../LIGHT_TABLE_QA_20261027.md); Main retains the final user handback.

Storage preflight approved 128 MiB for source/build/limited QA; no model or scientific-data duplication. Current baseline is restored Flowers UI at bf5a857d, not rejected ed0f70f.
