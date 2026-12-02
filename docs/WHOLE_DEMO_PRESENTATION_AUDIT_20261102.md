# Whole demo and presentation: verified handoff

2 November 2026. Main integration milestone, following the user's request to repair the complete interface and keep the presentation consistent with it.

## Outcome and delivery

The bounded audit is complete. Reproducible crop-state, saved-response, comparison-control and navigation defects were repaired. The existing Flowers theme, Tomato default, seven image tools, complete results and original controls remain. No new wrapper or proxy action card was added.

- Demo: **http://127.0.0.1:53800/demo** on the existing local presentation computer.
- Editable deck: `/Users/virayatta/Downloads/LeafLab_Updated_Editable_50_Slides_2026-11-02.pptx`.
- Team pack: `/Users/virayatta/Downloads/LeafLab_Demo_Presentation_Update_2026-11-02.zip`.
- The pack contains the deck, three speaking scripts, one operator route, reading instructions, original template fonts/licenses and a checksum manifest. It does **not** contain an app runtime, models, datasets or result archives.

The owned browser workspace 17 was finished once with its result page retained at `/demo-presenter/#tomato`. The completed whole-photo and crop results remain visible. Workspaces 1–16, earlier unsaved user work and the existing useful service were not claimed, refreshed or closed. The editable deck remains open in PowerPoint at slide 41.

## Defects repaired

| Surface | Reproduced problem | Repair and acceptance |
|---|---|---|
| Tomato crop | Invalid coordinates, an undersized/cancelled gesture or a no-op edit could disturb a valid selection/result binding | Invalid or cancelled changes preserve the previous valid crop. Identical bounds do not invalidate a completed result. Actual browser checks covered invalid Apply, same-bounds Apply and an undersized gesture after a real completed crop. Pointer cancellation and clamped/no-op states have focused regression tests. |
| Tomato result language | A not-yet-run crop could be described as an unavailable ranking | The empty state says no completed crop prediction yet. Pending, failed and malformed output states remain distinct. The real Run path visibly progresses to its exact response. |
| Flowers saved loading | A compatible completed input could be blocked by live-checkpoint readiness intended for a new run | Bench, Scanner and Zoom can load an exact stored response without requiring a new model execution. Missing inputs and active requests retain their guards. |
| Response Reel | A tile experiment could be paired with the whole-photo control instead of its actual intact-grid control | Each frame carries its own compatible comparison control. A missing compatible control is unavailable, not silently substituted. Browser playback showed the intact-grid control and its exact saved deltas. |
| Paint and Tile continuity | The completed response already displayed by the tool could be lost when moving to Compare or Inside unless manually loaded again | The displayed source-bound receipt now follows the user directly. Hidden tool state cannot override it. Both paths were checked in the browser without an extra Load. |
| Whole Flowers study | A training-reference photo could incorrectly block aggregate evidence, and Back could replace the original photo | Aggregate evidence uses its own retained study context. Back restores the same source and tool. Source-specific teaching evidence keeps its explicit unsupported-source guard. |
| Shared allowance copy | Input allowance could be described as if every request were a paired Flowers experiment | The shared count is inputs across Tomato and Flowers. Each Flowers input runs A17 and B17; Tomato runs its single recognizer. Saved loading and calculation use no new input allowance. |

Root causes, test-first work and bounded ownership are recorded in [Tomato audit](DEMO_FULL_AUDIT_TOMATO_20261102.md), [Flowers audit](DEMO_FULL_AUDIT_FLOWERS_20261102.md) and [presentation audit](PRESENTATION_WHOLE_DEMO_ALIGNMENT_20261102.md).

## Actual browser coverage

Main alone operated the task browser and local inference controls. No review agent operated the browser or models.

| Path | Observed checks |
|---|---|
| Tomato | Model/status disclosure, whole-photo Run, crop Run, keyboard draft edits, invalid coordinate recovery, same-bounds completed retention, undersized gesture, task return, transparent crop hover and complete evidence return. |
| Image bench | Source chooser, 204 training-reference categories/search, compatible whole/region loading, completed outputs and actual-input inspection. Selection alone made no inference call. |
| Pixel Reveal | Paint, Space, Undo, empty-selection guard, one explicit real CPU input, correct pending/completed state and automatic receipt continuity. |
| Keep / Remove | Complete saved complementary inputs, keyboard draft movement, partial/missing indication and exact compatible restoration. |
| Region Scanner | Nine completed cells, keyboard selection, corresponding A/B output and cached loading. |
| Zoom Ladder | Five completed levels, changed-center draft and exact saved restoration. |
| Tile Lab | Click-to-swap, Undo, restoration, an existing completed permutation and direct Compare/Inside continuity without manual reload. |
| Response Reel | Seven saved frames, correct intact-grid control for the tile frame, fixed recorded values, selected response carried into Compare. No inference. |
| Compare changes | Two input versions with both model identities, divider endpoints, same named class across versions, full 102-class selection and exact receipt. |
| Inside the answer | Ten actual captures, selected-capture geometry, overview/details/final outputs, keyboard navigation and recorded 50/50 restoration after optional arithmetic. No new inference from inspection or calculation. |
| Study detours | Aggregate access from an arbitrary training reference, exact source/tool return, explicit source-specific saved-teaching guard, genuine A/B recipe explanation and separate Tomato evidence. |
| Layout and accessibility | Main checked key views at 1280×900 and 1440×1000, hover/focus, keyboard operation, emulated reduced motion and 125% CSS text/layout enlargement. Tested pages had no horizontal overflow. Emulation was restored. This is not a claim of physical-projector or native-browser-zoom acceptance. |

Error/pending/cancellation/transport recovery also have automated regressions. Main did not deliberately interrupt the useful native service to manufacture a real network failure. Human first-use testing and other browser/device combinations remain outside this bounded acceptance.

## Actual model calls and final operating state

The task started at **85 admitted inputs, 43 left**. Main made exactly three explicit fixed-weight local CPU inputs to verify real execution and completed-state continuity:

| Input | Request | Observed result |
|---|---|---|
| Tomato whole T013 | `8e69f96d2dd04a84b42c33ccb0afc832` | Early blight 48.0587%; runner-up Leaf mold 45.0341%; gap 3.0246 pp. |
| Flowers painted Keep, source flowers-74 | `44a9556c98144c9fbbbcec6c454e1d66` | Both A17 and B17 returned actual outputs for the same 2.12%-visible draft. Unfavorable label/score changes were retained. |
| Tomato crop `[215,132,629,382]` | `6f381266e2a64d8a865ac6be9ee647d0` | Late blight 50.0111%; runner-up Early blight 35.4201%; gap 14.5911 pp. Crop truth remains unknown. |

Final read immediately before handing back the browser: **88 used / 40 left / cap 128**, comprising **76 Flowers inputs and 12 Tomato inputs**, with **zero active requests**. No automatic retry, cap extension, service restart, new checkpoint, training, teacher extraction or GPU work occurred. All other interactions used saved outputs, draft editing or arithmetic.

Tomato uses the frozen three-disease Compact recognizer. Flowers uses separately fitted ordinary-teaching A17 and view-matched B17 students with the same architecture and seed. DINOv2 remains training-only; Qwen remains historical saved Tomato evidence. These implementation checks do not establish better model accuracy, crop diagnosis, validated healthy/background rejection or a causal explanation of a decision.

## Presentation alignment and native verification

The entire 50-slide story and notes were reviewed against the final app: **44 main slides and six hidden Q&A backups (45–50)**. The expert's template, order, visual composition, exact evidence and attribution remain. Only slide **41** needed visible wording changes, while notes **29 and 41** and all three operating scripts were aligned. Unchanged pages were intentionally preserved rather than redesigned.

- 2 custom masters and 11 layouts retained.
- 17 editable native tables, 1 native chart with its original workbook and 50 bound native connectors retained.
- All scientific values, chart/workbook/media bytes and cited source blocks preserved.
- Main opened the final candidate in **desktop Microsoft PowerPoint** without a repair prompt and exported all **50 native PNGs at 1600×900**.
- **49 of 50 native PNGs are byte-identical** to the previously accepted native render. Only slide41 changes visually. Main inspected it and slides11/14/19/20/23/29/30 at full size, confirming diagram junctions, proportions and readable evidence.
- Main inspected slide41's native Notes Page. Its 3,734-character operator script and citations fit on the page. PowerPoint was returned to Normal view without modifying the delivered file.
- The 23-minute schedule and speaker allocations **7:20 / 7:20 / 8:20** remain planned timings, not measured rehearsal. The five-minute demo is included in that total.

The deck distinguishes input changes from model differences, exact saved loading from fresh execution, and the selected A17/B17 demonstration from the complete three-seed Flowers study. The 86.82% versus 91.21% result and independently rounded +4.40 pp stay attached to that study. Negative follow-ups and regressions are unchanged.

## Verification results

- Main complete frontend suite: **607 passed**, zero failures/skips/cancellations, 6.091 seconds.
- Main proportional backend suite: **201 passed**, 3.39 seconds, generated fixtures/fake engines only.
- Presenter generated entry check: **241,283 bytes**, SHA256 `7c50a79c3724de189f6f8f8474cc2b5691ef8e55aacc9b96daba8289792df005`, 12 bindings verified.
- Presentation owner: **21 content tests + 5 chart-custody tests**, final package/layout/import and all50 render checks passed.
- Existing C: **ACCEPT, Critical 0 / Important 0 / Minor 0**, 115 overlapping focused tests, 15 syntax checks and bounded source/presentation preservation review. This is an internal AI engineering review, not independent human/scientific approval. No additional production source changed after that review.

The normal bundled Python lacked pytest. Main used the already-existing project pytest environment; nothing was installed. No unrelated dirty worktree changes were removed, staged or committed.

## Final file verification and storage

| Deliverable | Bytes | SHA256 |
|---|---:|---|
| Editable PPTX | 4,309,681 | `5e1fa7026216d251b13e5fb532c070cd5f7e502838dbbf5ee196daebe6d1e043` |
| Team ZIP | 4,422,814 | `e4eee2aa08c9f098629acab2039f4646c4e75272ef973a0d829210f0225dd0bb` |

ZIP integrity, **15 members**, byte-for-byte payload comparison, sizes/hashes and strict JSON manifest readback passed. The deck copy matches the native-checked candidate. Packaging was issued once with exclusive output creation; no prior delivery was overwritten. Fonts/licenses were reused from the original expert template, not downloaded. No expanded duplicate package or model/data tree was made.

Storage admission passed for the original bounded 256 MiB milestone and 16 MiB final delivery allowance. Presentation removed its verified redundant intermediate exports (13,257,868 bytes); unique final files, useful verification previews and earlier user artifacts were preserved.

Main's browser/native screenshots and delivery receipt are private under `/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.whole-demo-20261102.EkWwFL/`. Presentation's full structural proof is under `.whole-presentation-20261102/` in the same parent. Do not regenerate these outputs merely to re-confirm them.

## Ownership, self-review and next handoff

Existing GPT-6-Astra/Max owners were reused: B for Tomato, CV for Flowers lifecycle/control identity, Presentation for the deck/scripts, C for one final read-only review. Main handled shared routing, actual browser/model checks, native PowerPoint, packaging and records. All owners are finished/frozen, with no replacement team or routine wake queued.

Design/UX guidance informed truthful control hierarchy and accessible states without introducing a new theme. Debugging and test-first workflows bound each repair to a reproduced cause. Presentation/template guidance preserved native editability and required visual checking instead of treating code tests as sufficient.

Affected rubric areas: implementation effort, reproducibility, demonstration operation, presentation clarity and critical interpretation. These checks support engineering readiness, not novelty, medical usefulness, institutional approval or a guaranteed grade. Prior research, expert-template, photograph and software attribution remains.

Next: the three human speakers rehearse the complete handover and inspect the actual projector. Tomato's closed-set model-quality limitation is still genuine; it is not an interface bug and was not repaired by this update. No new training is needed for the completed interface work. No new experiment, GPU rental, Git push or automatic build is queued.
