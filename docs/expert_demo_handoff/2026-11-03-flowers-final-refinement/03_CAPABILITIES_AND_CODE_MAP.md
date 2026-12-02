# Capabilities, ownership and code map

This is a 3 November snapshot of current functions, not a requirement to retain their current UI. Avoid reimplementing the native scientific engine during a visual restructure.

## Keep, reorganize, add

| Capability | Today | Proposed home | What must be preserved |
| --- | --- | --- | --- |
| Real A17/B17 inference | Working local CPU pair | Persistent named model cards | Checkpoint/class-map/input identity and actual execution state |
| Source library | 204 training-reference photos, retained reviewed examples, local uploads | Photograph picker | Origin, exposure, label status and original proportions |
| Whole photo and crop/cover | Working; explicit Run or exact Load | Main editor / Crop | Original/control checks and recorded submitted pixels |
| Pixel Reveal | Working Keep/Hide brush and Undo | Main editor / Paint | Exact manual mask, fill pixels, draft identity |
| Keep / Remove | Working complementary-region comparison | Paint secondary option | Matching same-canvas region and both outcomes |
| Zoom Ladder | Working declared nested-crop batch | Crop / Explore scales | Actual crop geometry and finite completed positions |
| Region Scanner | Working declared region-removal batch | Stress / Response map | Measured positions only, explicit plan and allowance |
| Tile Lab | Working 3×3 rearrangement | Stress / Rearrange | Its own intact-grid control, exact order, Undo |
| Blur / black-and-white | Working bounded transformations | Stress options | Actual transform and same-source controls |
| A/B comparison and class lens | Working separate surface | Always-visible response area | Same class across inputs, same model across changes |
| Actual ten-view inspection | Working actual captures and spatial bounds | In-place input breakdown | No invented teacher pixels or per-tile scores |
| Branch calculator | Working stored-probability calculation | Optional calculation inside breakdown | Original 50/50 benchmark distinguished from what-if |
| Response Reel | Working play, pause, scrub and saved input handoff | Persistent compact filmstrip | No new execution, all outcomes, source-specific selection |
| Complete-study report | Working supporting view | Research secondary action | Full test and later validation studies remain distinct |
| Export | Existing full attempt trail and selected IDs | History / Export | Do not silently filter failures or discard raw values |

**New interface engineering proposed:** unified persistent workspace, reduced navigation, one execution entry, shared-class before/after lens, linked source/trace emphasis and recorded-result opening scene.

**New optional engineering:** a unified response-map presentation over existing Scanner/Zoom measurements; presentation bookmarks; clear immutable comparison snapshots. These require integration and browser tests. They are not new trained methods.

**Not currently claimed:** arbitrary composition of every transform into one input; real-time model answers while dragging; new C/D deployment; automatic unknown-image rejection; object segmentation; causal explanations; adaptive student training; live teacher comparison; GPU acceleration. Propose these separately if useful.

## Frontend map

Paths are relative to the existing repository. The selected files are copied into `Current source/apps/decision-playground/` for inspection.

| Files | Responsibility |
| --- | --- |
| `demo.html`, `demo.mjs`, `demo-model.mjs`, `demo.css` | Entry shell, primary routing, identity and current Flowers-first behavior |
| `demo-lab-bridge.mjs` | Connection between shell and native workshop without duplicating ownership |
| `workshop.html`, `workshop.mjs`, `workshop.css` | Main workshop, existing data loading, source/result state and execution UI |
| `workshop-execution.mjs`, `workshop-transport.mjs` | Declared plans, cache reuse, request recovery and truthful status |
| `workshop-model.mjs`, `workshop-protocols.mjs` | Input plans, exact controls, result scope and experiment grouping |
| `workshop-picker.mjs` | Source IDs/hashes, 204-photo catalogue, source validation and image decoding |
| `workshop-navigation.mjs` | Current tool lifecycle and source-bound draft persistence |
| `workshop-paint*.mjs`, `workshop-paint.css` | Brush masks, Keep/Hide, actual plan and recorded-paint restore |
| `workshop-tiles*.mjs`, `workshop-tiles.css` | Tile layout, intact-grid baseline, drag/keyboard swap and restore |
| `workshop-experiments*.mjs`, `workshop-experiment-view.mjs` | Scanner/Zoom/Keep-Remove instruments |
| `workshop-reel*.mjs`, `workshop-reel.css` | Recorded-input playback, shared comparison, class lens and branch inspection |

Tests named beside these modules demonstrate important contracts. The complete application also depends on runtime routes, asset metadata, retained data and files outside this curated snapshot. Do not claim this snapshot is independently runnable or that its tests constitute complete deployment verification.

## Observed local service contract

Read-only routes seen in the existing source:

- `GET /workshop/state`: availability, current allowance, source metadata and attempt metadata.
- `GET /workshop/jobs/{id}`: exact request and returned result.
- `GET /workshop/inputs/{id}`: actual submitted image.
- `GET /workshop/library`: existing 204-image training-reference catalogue.
- `GET /workshop/export`: retained attempt/export records.

Mutating routes exist, including `POST /workshop/jobs` and source registration. A design reviewer must not call them simply to explore the design. The actual implementation must preserve the existing request ID, admission, concurrency, recovery, asset and byte-identity guards rather than adding a second unmanaged inference path.

The final audit snapshot showed local availability, 25 remaining inputs of 128 and no pending job. Counters are time-specific, not permission to consume them. They must be refreshed before any authorized execution. Model weights and tensors are not in this pack.
