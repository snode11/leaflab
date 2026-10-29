# Presenter client — real input experiments

For the current connected **saved-results review**, start with
[the teammate setup](../../docs/UNIFIED_WORKBENCH_TEAM.md). The review launcher
deliberately refuses native commands. The integration below describes the
optional native source and its separately provisioned prerequisites.

Source-only adoption of the verified vanilla-JavaScript presenter. No private
photograph, saved-data bundle, font binary, checkpoint or dependency is included
here. Main stages the private assets and publishes the optional same-origin
`/presenter/` mount; do not run this source directory as if it contained assets.

The authored design/code came from the read-only review root
`leaflab-final-presenter-review-vc441kpu/demo/`. Original SHA-256s:

| File | SHA-256 before adaptation |
|---|---|
| index.html | edc96c59c7bd6d6ab5905516ad9be85104fc250b61ea3061e396895a18442893 |
| app.js | e179bc7060a63973574cd128a2f17410dc0af9d9a6f6dd7f2270459a8f71fd6e |
| styles.css | 6330b28ff1e752c57f8081ec8e51d42fef54468b6e7c9c0159a22e1821e0bb3a |
| native-client.js | 28ea4927294f0b7652d684d06cb3dd95508e287b3bd638bd581d2752ed796725 |

The review root is unchanged. Upstream ZIP custody remains limited: its final
directory was missing; this does not claim recovery of the complete archive.

## Boundaries

- `window.LEAFLAB_DATA`, relative data/font/image paths, the accepted visual
  design, study values, correction/regression cases and negative findings stay.
- On startup/task selection only metadata/image GETs occur. No eager model load
  or POST. Saved replay is a labelled explicit mode, never an error fallback.
- One `PresenterSession` owns one `NativeClient` across both tasks. Known
  uncertainty blocks new jobs and recovers the same ID by GET only.
- Tomato uses `/api/demo/tomato-experiments`: original `region:null`; crops
  integer oriented `[left,top,right,bottom]`, at least32×32 and inside the original.
  A current completed original is required before a crop run. Model-returned
  crop bytes, SHA, bounds and all three scores remain bound to that request.
- Pointer drawing/moving, exact-coordinate inputs and focused arrows are draft
  operations only. Alt+arrows resize; Shift uses10px. Space/Enter operates the
  focused native button, never a global inference shortcut.
- Flowers Compare invokes the existing A17/B17 pair on identical photo bytes.
  Its current input receipt shows that pair's own ten equal A/B captures and
  request/input/checkpoint identities. New candidates have no current captures;
  the historical teaching explanation remains a separately labelled action.
  Own photos have no source label. Crop truth is unknown; a whole-photo source
  reference is not a verified crop diagnosis. No teacher or training runs.
- Completed records remain separate from changed candidates/drafts. Exports
  include candidate/draft and the retained actual request/input/result bindings.

## Generated verification

From the repository root, using existing Node (no install):

```sh
node --test apps/presenter/tests/*.test.mjs
node --check apps/presenter/app.js
node --check apps/presenter/native-client.js
node --check apps/presenter/crop-geometry.mjs
node --check apps/presenter/presenter-session.mjs
node --check apps/presenter/presenter-view.mjs
```

Tests use synthetic bytes, fake transport/DOM and fake client boundaries.
They are not native-model, image-decoding, clinical or empirical performance
evidence. Main owns actual CPU inference, browser operation, two desktop sizes,
keyboard/motion checks and the combined independent review. Physical projection
and human rehearsal remain unverified by this source-only work.

Rubric effects: correct VLM/specialist comparison framing, reproducible
request/input provenance and an inspectable demonstration/viva. No benchmark,
protocol or institutional approval is implied. Member B self-review covers
scope, explicit operation, stale binding, raw-score language and source custody.
Next handoff: Main integrates these text modules with the admitted private
bundle, then performs actual checks and the one combined review.
