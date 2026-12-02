# Keep / Remove experiment and smooth interaction

## Intent and decision

The user likes the additive workshop but asks for smoother operation and a more
ambitious image-operated demonstration. Keep the current theme, tools, Tomato
demos, PPT and results. Standing direction is to proceed without routine approval
questions, use the existing team, no new training/rental/downloads. Main chooses
the bounded implementation below; no new scientific benefit claim is implied.

Alternatives: more transform presets are cheap but repeat the same gesture;
another cohort/results explorer adds depth but returns to the slide/dashboard
problem. Recommended: one complementary-pixel experiment with several rounds.

## Experience

**Keep / Remove** asks: “Is this part enough—and what happens without it?” The
presenter draws or moves one rectangle. Two large same-canvas previews update:
keep only the rectangle (grey outside), and remove it (grey inside). An explicit
Run compares both inputs on the frozen A17/B17 pair. No automatic inference on
drag, resize, selection, replay, restore or page load.

The whole-photo PNG control stays the reference. For each side, name both actual
winning categories and scores plus the change in each model's own original
winning class. Unknown crop truth stays explicit. This is not attention,
segmentation, a causal explanation or an accuracy/robustness claim.

After a completed round, Tighten window produces a smaller **draft** around the
same centre. Move it or compare again. All declared rounds remain in measured
history; no selected best outcome or hidden search. A different draft may show
its pixels immediately but cannot inherit the last completed response. Failed,
pending, unavailable and zero are distinct. Previously completed exact inputs
are reused without spending another native pair.

Use large serif headings, forest/ivory/lilac/terracotta, 18px main controls,
44px targets, visible keyboard/focus and reduced motion. Keep Run/Stop/Recover
reachable in the footer. Do not add a wizard, scoring game, fake progress,
synthetic confidence, animated numerical counting or a forced presentation route.

## Exact data contract

Extend existing `createProtocol(kind, source, options)` with kind `duel`.
For duel only, `options` is exactly `{bounds:[x1,y1,x2,y2]}`. All bounds are
integer, source-oriented, inside the image, at least32px in each dimension.
Existing scan/zoom option objects and canonical serialized plans stay unchanged.

The normal protocol identity fields/schema stay the same. Steps:

```js
{id:'duel-keep',label:'Keep only this window',bounds,area_fraction,skipped:false,
 request:{case_id,kind:'keep',bounds}}
{id:'duel-cover',label:'Remove this window',bounds,area_fraction,skipped:false,
 request:{case_id,kind:'cover',bounds}}
// requests: original(null), control(null), keep(bounds), cover(bounds), deduped.
// area_fraction describes the selected window, not a claim about visible signal.
```

Native `keep` is full original width/height RGB PNG, fill[128,128,128] outside
the exact rectangle, source pixels inside. `cover` is its existing complement.
No crop stretching. Full-frame keep equals the PNG control. Full-frame cover is
all grey; present the forced102-class choice honestly, not an unknown rejection.
`protocolView` verifies exact source/request/dimensions and uses actual vectors.
Export always derives from the same complete fetched server receipt snapshot.

View keeps the existing mount contract. For `duel`, call
`onConfigure('duel',{bounds})` and route through the existing single serial owner.
Main supplies `snapshot.duelRounds` (source-bound history entries with index,
protocol,view), `activeExperiment`, and callback `onRestore(index)` if needed.
No native/API/persistence code in view. No second queue, token, owner or cap.

## Smoothness contract

Preserve the actual native input and pointer target during dragging. Commit
source-bound geometry once a gesture completes; local draft visuals follow
requestAnimationFrame during the gesture. No full dialog replacement per frame.
Respect xMidYMid letterboxing and don't interpret margin clicks as source pixels.
Keyboard arrows move10px; Shift resizes; source geometry always stays valid.
Tighten scales each side by0.7, minimum32, clamped around the same centre.

For existing scan/zoom selections, preserve stable image/graph DOM and scroll/
focus rather than replacing the full dialog. Preload only bounded completed
input images as needed for replay; transitions are120–280ms and never queued.
State/number changes remain immediate. Reduced motion gives identical outcomes.

## Custody and operation

Fresh read-only actual state is **50 completed / 14 remaining / no unresolved**,
not the previous46/18. Preserve all50 receipts/inputs and browser spaces≤40.
Main alone actual CPU/browser/service. Use a new owned space41 only. All models,
targets and cached assets reused. Before material writes, admit320MiB upper
bound (at most4 new17MiB pair reservations, a~108MiB QA export plus its transient
browser download copy, code/screens). Initial192MiB admission was increased
before native/export writes to include that browser transport copy explicitly.

At stabilization and actual quiescence, close the existing service once, verify
native closure and resume its same journal with no cap extension/replay. Test
two complementary rounds on the reviewed flowers74; reuse an existing centre
cover so QA should need only3 new pairs, never exceed4. Stop if a new user run
or uncertain request owns the runtime. Do not reset cap64 or replay completed
custody. Keep only canonical results and compact proofs, remove redundant QA
export after verification. No Git publication or provider action this turn.

## Acceptance, review and boundary

Generated TDD checks cover complement pixels, keep journal/resume, input
identity, all old plans byte-compatible, strict source/geometry refusal,
per-model baseline deltas, rounds, fresh-snapshot export, pointer stability,
draft-vs-completed separation, keyboard and reduced motion.
Main operates actual multi-round CPU results, every selection, history/reload,
Stop after accepted pair, complementary-input inspector, export and both desktop
sizes. One existing C combined review after stabilization. Internal AI review is
not human acceptance or scientific approval. Record rubric impact (clear
implemented method demonstration and reproducibility), provenance, gains and
harms, limitations and handoff. Human rehearsal/projector acceptance remains.

## Self-review

One complementary experiment, one existing owner and one bounded milestone.
No new architecture/framework or dependency. Scope preserves earlier tools and
science. Old options stay byte-compatible; new model admission remains Main-only.
No unresolved placeholder or permission request is needed for in-scope work.
