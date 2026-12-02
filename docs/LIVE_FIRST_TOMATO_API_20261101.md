# Live-first Tomato API — Task1b handoff, 1 November 2026

Status: source implementation and generated verification complete; existing C
review, Main's deliberate deployment and real whole/crop browser acceptance
remain pending. This is not a ready-demo or scientific-result claim.

Owner: existing `[Support Supervisor] — Computer Vision and PyTorch`, under
Main's explicit bounded app-integration assignment and accepted design.
Main alone controls browser, native owner and launch. No replacement owner.

## What changed

The workshop now connects `GET /api/demo/readiness`,
`POST /api/demo/tomato-experiments` and
`GET /api/demo/tomato-experiments/<32-lowercase-hex-id>` to the **same existing
native engine**. Whole-photo requests require `region:null`; crops require the
existing integer `[left,top,right,bottom]` contract. Native model arithmetic,
checkpoint pins, image preprocessing and result validation are unchanged.

Native `/demo`, `/demo/`, `/demo-presenter/` and
`/demo-presenter/index.html` entries set a separate
`leaflab_native` HttpOnly/SameSite=Strict cookie scoped to `/api/demo`.
The existing `/workshop` cookie remains unchanged. Live API checks exact Host,
Origin, cross-site fetch rejection, cookie, method, JSON type and bounded body.
Queries and GET bodies refuse. Generic `/api/demo/jobs` and direct Flowers
POSTs are not exposed. Retained field-guide GET/HEAD assets remain read-only.

### Custody and cumulative accounting

New Tomato attempts live only in the existing private workspace's `tomato/`:

```text
tomato/<id>.intent.json   closed original request, original-input SHA/length
tomato/<id>.input         exact submitted original bytes, never overwritten
tomato/<id>.json          one completed/failed terminal receipt and native result
```

The directory is current-user-owned/private; new files are exclusive, private
and flushed before native acceptance. The parent does not decode Tomato images
or load models. An attempt is counted before custody writes; partial writes,
native refusal, uncertainty or result-save failure never refund it. Unresolved
or failed custody blocks new work across **both** tasks. A native POST exception
is not proof of refusal; GET404 alone does not clear unknown acceptance.

One Workshop lock protects shared serial admission, IDs and the unchanged
cumulative limit. Flowers and Tomato cannot use the same ID. Same-generation
identical Tomato POSTs reuse the existing command, never launch twice; a changed
photo/region refuses. After a closed resume, restored Tomato commands are
**GET-only recovery**, not new POSTs or replayed native jobs.

`state.rows` and export `results` remain Flowers-only for existing callers.
`tomato_rows` and `tomato_results` are separate additions. `used` and `remaining`
now count both histories; export still collects once under one lock and detaches
the snapshot. Native readiness describes model availability, not a reservation
of serial capacity or remaining quota; submission remains admission authority.

Closure's existing `commands` field is the combined count. Resume verifies all
Tomato intent/input/terminal triplets, hashes, identities and the aggregate
closure before constructing the native engine. Its fresh per-generation slice
is `max(1,min(64,limit-total_preserved))`; zero remaining is blocked by Workshop
admission, so the minimum constructor value cannot admit an extra attempt.
Old all-Flowers roots/closure/grants remain compatible. The bridge creates no
limit grant; an explicit extension with existing Tomato history refuses.

## Verification performed by this owner

- Storage preflight passed for a bounded16MiB source/generated-fixture budget.
- Observable RED reproduced the absent live route/cookie/custody interface.
  First run:33 failed/9 passed; a generated source-resolver fixture was repaired,
  then both previously affected quota/history tests failed only on the missing
  `submit_tomato` interface before implementation.
- Final focused new suite: **54 passed**.
- Final combined suite below: **199 passed, 2 deselected**. The two excluded
  pre-existing tests open HTTP sockets; new route tests invoke the actual
  Handler with in-memory HTTP I/O. No service was launched.
- Python3.11 AST and trailing-whitespace checks passed for all three code/test
  files. Tests ran under the existing Python3.11 environment, with no install,
  bytecode or pytest cache.
- Generated coverage includes scoped auth/routes/body limits, exact pre-native
  input/intent custody, terminal-once writes, both-task busy/quota/ID collisions,
  simultaneous admission, native refusal/lost-response/unknown acceptance,
  input/intent/result custody failures, link and malformed-history refusal,
  close gating, detached export and GET-only closed recovery.
- The mixed-history test creates the original legacy64→128 grants with74
  generated Flowers records, then adds one generated Tomato attempt. Every
  pre-existing root file stays byte-identical. Resume reports75used/53remaining,
  constructs only a fake engine with `max_jobs=53` and issues no native replay.

Reproduce from the exact implementation worktree:

```sh
cd /Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification
PYTHONPATH=src:tools:tests/presentation PYTHONDONTWRITEBYTECODE=1 \
  /Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/.worktrees/qwen-paired/.venv/bin/python -B \
  -m pytest tests/presentation/test_workshop_tomato.py \
  tests/presentation/test_counterexample_workshop.py \
  tests/presentation/test_workshop_sources.py \
  tests/presentation/test_workshop_paint.py \
  tests/presentation/test_workshop_tiles.py \
  -k 'not http_requires_cookie and not source_routes_enforce_auth_origin' \
  -q -p no:cacheprovider
```

## Main-only deployment and acceptance

Main supplied, not independently re-read by this owner: PID59601/session91692,
generation11/port53800; **74 complete Flowers attempts,54remaining,cap128**, no
pending. The prior222-file SHA inventory is
`/Users/virayatta/Library/Application Support/LeafLab-Presentation-20261029/.live-first-native-20261101/journal-before.json`.
This owner has not read/copied real input/result payloads or changed that root.

1. Obtain existing C's stable source/auth/quota/recovery review. Confirm74
   original input/intent/receipt hashes against Main's baseline, complete
   terminal custody and absence of a pending worker. Retain original inputs,
   records, grants and browser drafts. Do not create a replacement workspace.
2. Main alone gracefully closes the existing owner through its existing
   process/terminal control and verifies `native_closed:true`, `commands:74`
   in the correct generation11 closure. No fabricated closure, hotpatch or
   concurrent owner. If shutdown/custody fails, stop and investigate; do not
   manufacture proof or resubmit an uncertain command.
3. Resume **once** with the existing verified archive/assets arguments, same
   workspace/port and `--resume-closed` only. No `--extend-limit` or new root.
   Main supplied the exact unchanged process-verified arguments below. This
   owner did not inspect the live process or private assets. Main must first
   reconcile any uncertain markers, verify graceful closure11/nativeClosed
   and no owned child; the command is documentation, not an instruction to
   launch a concurrent owner.

```sh
cd /Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification
PYTHONPATH=src:tools PYTHONDONTWRITEBYTECODE=1 \
  /Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification/.worktrees/qwen-paired/.venv/bin/python -B \
  tools/serve_counterexample_workshop.py \
  --archive /Users/virayatta/Downloads/LeafLab_Open_Demo_Expert_Commission_2026-10-30.zip \
  --assets-root /Users/virayatta/Atlas/projects/vlm_vs_specialized_image_classification \
  --workspace '/Users/virayatta/Library/Application Support/LeafLab-Counterexample-20261030' \
  --port 53800 --resume-closed
```

4. Confirm startup preserves74used/54remaining/cap128 with no replay. Reload the
   actual native entry and `/workshop` entry to receive the rotated, separate
   scoped cookies; do not submit any model work as a startup test.
5. Main's explicitly operated whole-photo Tomato (`region:null`) and cropped
   Tomato runs must produce native request IDs, exact original/model-input SHAs,
   real bounded Compact outputs and new terminal Tomato receipts. Each new
   attempt consumes one shared allowance: after exactly two,76used/52remaining
   if no other attempt occurred. Readiness alone is not execution evidence.
6. Verify unchanged prior74 receipts, saved/live/failure distinctions and a
   changed-draft Tomato→Flowers→Tomato return. No saved fallback, automatic
   rerun, cap refund or replacement input. Cross-task running work must block
   new admission. Main owns remaining browser/PPT/final readiness acceptance.

## Provenance, limits and self-review

Sources: Main's explicit Task1b assignment/accepted design, current
`LIVE_FIRST_COMPLETION_CHECKPOINT_20261101.md`, the existing native service
contract and generated tests. Current74/54/cap128 and baseline custody are
Main-supplied observations, not this owner's runtime verification.

Assumptions: local POSIX private workspace; existing canonical verified archive,
assets and Python environment; the same native engine keeps validating actual
results. Fail-closed corruption or incomplete custody requires Main-led repair,
not automated deletion/replay. Runtime deployment, real Tomato availability,
whole/crop inference, browser behavior and real74-attempt/222-file preservation remain
unverified here. No new model quality, metric, grade, scientific gate, protocol,
benchmark or public/submission claim follows.

Affected rubric: proposed implementation/reproducibility support for Prototype
Demo and Demo / Implementation Efforts; no score or acceptance-status change.

Files changed by this owner only:

- `tools/serve_counterexample_workshop.py`
- `tools/workshop_tomato.py`
- `tests/presentation/test_workshop_tomato.py`
- `docs/LIVE_FIRST_TOMATO_API_20261101.md`

Self-review: same engine/lock; aggregate cap/no extra authority; explicit typed
requests and regions; exact private custody before native POST; once-only
terminal receipt; no uncertain retry; old all-Flowers compatibility; verified
mixed-history no-replay; no scientific/model/frontend edits. No real image,
model/tensor/inference, runtime launch, browser, SSH/provider/API/spend, install
or Git mutation was performed. The required read-only storage guard internally
inspects Git metadata; no direct Git command was used for this implementation.

Next handoff: **Main → existing C stable review → Main one deliberate closed
resume and real browser acceptance**. Leave this source/worktree in place.
