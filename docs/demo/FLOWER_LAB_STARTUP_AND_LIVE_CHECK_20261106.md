# Flower Lab startup and connected-results check

Completed overnight 6–7 November 2026. Scope: the user's requested startup fix, connected image/results and one real live experiment. Existing Flowers theme, all tools and the presentation were retained.

## Open the demo

- App: http://127.0.0.1:53800/flower-lab
- If it is not running, double-click `/Users/virayatta/Downloads/Open LeafLab Flower Lab.command`.
- The opener starts or reuses this Mac's existing service. It never runs a model, resets saved results or extends the allowance. An uncertain prior shutdown is reported rather than silently overwritten.

## What changed

The selectable outcomes of Zoom Ladder, Region Scanner, Keep/Remove, Tile Lab and crop sweeps are immediately beneath the image. Selecting a measured outcome loads that exact saved image and both answers in place. Keyboard focus and vertical scroll stay put. Run/Load can reveal its selected card with horizontal scrolling only, and leaves the strip alone if the user is interacting with it. Drafts and completed inputs retain the same stage height, including the 1000px breakpoint.

Startup now reserves the port before touching the journal, rejects a second owner, verifies the service's identity and listener, and writes a clean closure on a normal stop. The offline service's earlier exit cause was not established; its journal was audited before a labelled post-exit assessment. A genuine stop/start then tested the new closure path.

## One genuine live experiment

Input: the user's `images-4.jpeg`, 447×447px. New crop bounds `[128,112,351,335]`, 223×223px. The browser submitted the new crop once; two exact control records were reused.

| Student | Actual predicted class | Top-class score |
| --- | --- | ---: |
| A17 — ordinary teaching | Bird of Paradise | 99.88040328025818% |
| B17 — view-matched teaching | Bird of Paradise | 96.4772641658783% |

Receipt: `6c8aee67dc3149049323506be305f9b5`. CPU float32, two student forwards, zero teacher/controller calls. Worker wall time 2.679 seconds; this excludes browser interaction time. Both students received the same ten 224×224 captures. Scores are uncalibrated, not confidence or accuracy. This one upload has no verified reference label and does not establish that either method is generally better.

The saved whole-image Bird of Paradise score was 46.58% for A17 and 97.37% for B17. In this crop it rose for A and fell slightly for B; both changes remain visible. The original A top class was Purple Coneflower. No result was selected or altered to make B look universally superior.

## Browser checks actually performed

| Flow | Observed result |
| --- | --- |
| Start, reuse, normal stop, reopen | Existing journal retained; one owner on53800; no inference on open |
| Own uploads and library search | Both supplied photos accepted; square447×447 and portrait387×516 retained; no automatic experiment |
| Crop | Explicit new A17/B17 request, running state, then actual completed pixels and scores |
| Keep/Remove | Region can move; keep/hide preview changes; both unmeasured positions remain explicit |
| Pixel Reveal | Keyboard paint enables Run; hide and Undo respond; no experiment submitted |
| Region Scanner | Clicking bottom-right selects preview9; all9 planned positions visible as unmeasured |
| Zoom Ladder | All5 saved levels displayed; selected80%/40% image matches358×358/179×179 and exact two answers |
| Tile Lab | Two keyboard-selected tiles swap; intact+edited plan appears; Undo restores it |
| Stress test | Blur/grayscale preview changes without changing a completed answer |
| Linked outcomes | Keyboard selection preserves focus and page scroll; Load reveals the selected20% card horizontally |
| Pull apart | Exact10 captures, selected detail geometry, saved branch values and input receipt available |
| Branch calculator |80/20 changes labelled what-if only;50/50 restores the recorded construction; final model answers untouched |
| Whole study | Complete study, corrections and regressions stay separate from this upload; return preserves the experiment |
| Response Reel | Playback/pause and7-row history work; selecting records never reruns models |
| Export | Browser downloaded strict JSON containing119 Flowers and14 Tomato attempts; native images stay in the journal |
| Desktop and motion | Actual1440×900 and1280×720 screenshots inspected; no horizontal page overflow;1000×720 draft/saved heights identical; reduced-motion toggle works |

Only Crop was run as a new native experiment in this pass. Other tools were checked through their actual browser gestures and existing results, not by spending more test allowance. Browser verification used a separate workspace; the user's other tabs were not changed. Physical projector readability and other browsers are not claimed by this check.

## Preservation and verification

- 132 earlier attempts, 450 files and 268,184,882 bytes are byte-for-byte unchanged.
- Exactly one new paired input; 133 attempts now, 27 of the existing 160-command allowance remain.
- Final team ZIP SHA256 remains `644916f8362e8f4dc59bf09d58f037abe06c722309d3d23fcc319c8f95111db3`. PPT, scripts and presentation demo were not edited.
- 559 frontend tests and 224 related backend tests passed. Focused implementation reviews accepted the final changes.
- No training, new teacher extraction, GPU rental, Git commit or push.

Screenshots, compact score export and machine-readable verification are in `/Users/virayatta/Downloads/LeafLab_Live_Check_2026-11-06/`. The original team ZIP was intentionally not rebuilt, so it does not contain these later local startup/UI refinements.
