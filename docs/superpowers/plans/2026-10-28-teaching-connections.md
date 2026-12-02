# A-090 Teaching Connections Implementation Plan

> Execute with the existing registered project team and
> `superpowers:executing-plans`; do not create replacement temporary agents.
> Use test-driven-development for each behavior change.

**Goal:** Make A/B guidance visibly different without duplicated teacher photos.

**Architecture:** Replace only the teaching instrument's presentation, preserving
its controlled selection and private retained reader. A symbolic graph changes
guidance edges; actual input data and all measured study values remain fixed.

**Tech stack:** Existing React/TypeScript, scoped native CSS/SVG/Web Animations,
Node tests, read-only local service and actual desktop browser.

## Global constraints

Follow [approved design](../specs/2026-10-28-teaching-connections-design.md).
No training/inference/assets/dependency download, authority weakening, Git
stage/commit/push/merge, provider action or modification of existing user builds.
Keep Tomato first, Flowers theme, all result/negative/control evidence and v1 notes.
32 MiB storage preflight passed. Existing worktree is already isolated; reuse
installed canonical dependencies, not a new worktree/environment.

## 1 — B: bounded method support, parallel with implementation

- [x] Read existing textual A/B method/claim records and current teaching source.
  Write only `docs/TEACHING_CONNECTIONS_METHOD_20261028.md`: global-to-fused in
  both, B's ten corresponding targets, safe symbolic labels, absent per-view
  teacher outputs/captures, fixed result cue and limits. No scientific replay.

## 2 — A: replace the rejected composition

**Owned files:** `apps/contact/src/light-table/FlowersTeaching.tsx`,
`teaching.css`, `apps/contact/tests/flowers-teaching.test.tsx`.

**Interface unchanged:** `TeachingSelection`, `DEFAULT_TEACHING`,
`FlowersTeaching`, `FlowersTeachingBody`, existing common props and callbacks.
Keep `loadTeachingExample`/the source pin unchanged.

- [x] Add failing controlled-view assertions before source changes. Example:
  ```ts
  const a = nodes(FlowersTeachingBody({...props('A'), example}));
  const b = nodes(FlowersTeachingBody({...props('B'), example}));
  assert.equal(a.filter(n => n.props['data-teaching-photo']==='teacher-illustration').length,0);
  assert.equal(a.filter(n => n.props['data-teaching-photo']==='student').length,1);
  assert.equal(a.filter(n => n.props['data-teaching-target-view']!==undefined).length,0);
  assert.deepEqual(b.filter(n => n.props['data-teaching-target-view']!==undefined)
    .map(n => n.props['data-teaching-target-view']),[0,1,2,3,4,5,6,7,8,9]);
  ```
  Keep the global path assertions in both, immutable input/source identity,
  recorded geometry, controlled callbacks and all existing admission/recovery tests.
- [x] Run focused tests and record expected RED failures, not module/setup errors.
  Replace the teacher image with a labelled method diagram: shared global path,
  ten student views, A's absent per-view targets, B's corresponding target chips
  and connections. Never plot fabricated target probabilities. One real selected
  input plus thumbnails; no second large photo disguised as teacher evidence.
- [x] Keep source/notation, exact observation identity, keyboard, bounded
  recovery and finite/cancelled/reduced-motion behavior. Update note wording to
  describe schematic guidance, not duplicated teacher pixels. Style within the
  current theme and first-fold desktop budget; prune obsolete paired-card CSS.
- [x] Run focused GREEN and typecheck. Return exact files, RED→GREEN, remaining
  limits and next Main handoff; no own full-suite/build/browser/commit cycle.

## 3 — Main: bind the result action to its actual A/B study

**Files:** `apps/contact/src/light-table/LightTable.tsx` and
`apps/contact/tests/light-table-shell.test.ts`.

- [x] Preserve the fresh baseline. Write failing tests for the pure helper:
  ```ts
  assert.deepEqual(teachingComparisonSelection({contrast:'c-d',classId:20,
    recordId:'c-d:29:6801',order:'change',scrub:50}),
    {contrast:'b-a',classId:20,order:'change',scrub:50});
  assert.equal(teachingComparisonSelection({contrast:'b-a',classId:2,
    recordId:'b-a:17:6622'}).recordId,'b-a:17:6622');
  ```
- [x] Implement and use the helper only for the explicit result action:
  ```ts
  export function teachingComparisonSelection(s:FlowersSelection):FlowersSelection {
    const {recordId,...rest}=s;
    return {...rest,contrast:'b-a',...(s.contrast==='b-a'&&recordId?{recordId}:{})};
  }
  // onContinue: store.select('flowers', cleanSelection(teachingComparisonSelection(flowers)));
  //             go('flowers');
  ```
  Header Compare navigation and existing observations remain untouched.
- [x] Run focused GREEN, integrate A/B and inspect for incorrect method claims.

## 4 — Main + existing C/Presentation: proportional final gate

- [x] One inclusive frontend suite, `tsc --noEmit`, isolated Vite build and
  existing manifest writer; static cap unchanged. Preserve current62610 build.
- [x] New private read-only preview and one new browser task space. Exercise
  Tomato → Teach, A/B and all view indices, one large real input/no teacher image,
  shared global route/ten B-only connections, unchanged source, explicit B−A
  continuation from C−D, class loss/zero/control, notes/refresh/recovery/motion.
  Inspect actual 1280/1440 images and wording; no opaque overlays or hidden action.
- [x] One combined review each: C source/compatibility, Presentation actual
  comprehension. Reject a technically labelled but still content-free screen.
  Resolve material findings without reopening experiments or a routine review loop.
- [x] Verify the served final build, GET-only/no-model runtime and once-only
  fresh Tomato-first browser handback. Preserve all user-owned tabs/results.
- [x] Update compact status/next/contribution/weekly/registry/demo/QA records,
  retain only useful QA/build evidence and remove the task-owned dependency link.
  Report the actual preview and checks; human rehearsal/publication stay separate.
