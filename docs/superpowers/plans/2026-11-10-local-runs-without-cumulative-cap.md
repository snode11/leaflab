# Local runs without a cumulative cap

> Execute inline in this side conversation. Do not delegate, commit, push, or modify the parent conversation's presentation work.

**Goal:** Remove the artificial lifetime input quota from the local Flower Lab server while preserving every existing input and result.

**Architecture:** The local server explicitly selects `unlimited_local=True`; historical bounded adapters remain available for their existing tests. The native worker accepts `max_jobs=None` in that mode. State exposes `run_policy: local_unlimited` and null limit/remaining values, interpreted consistently by Flower Lab and the earlier workbench. Request identity, exact-result reuse, one active job, timeout, input validation, disk reserve, and durable receipts remain unchanged.

**Tech stack:** Existing Python HTTP adapter and native worker, browser ES modules, pytest, Node's test runner.

## Constraints

- No training, GPU rental, record deletion, history reset, model changes, or presentation changes.
- Preserve all completed and failed receipts and uploaded photographs.
- Restart only the exact local server after verified idle state and native closure.

## Implementation and verification

- [x] Add failing regression tests for uncapped workshop resume/admission, worker admission beyond 64 terminal jobs, and browser action/service capacity handling. Retain bounded-mode tests.
- [x] Implement the explicit local policy in `tools/serve_counterexample_workshop.py` and optional native cap in `src/leaflab/app/demo.py`.
- [x] Add shared capacity helpers in `apps/decision-playground/workshop-capacity.mjs`; update both interfaces' eligibility checks and quota labels, without changing scientific inputs or results.
- [x] Run focused tests, then the related Python and browser-module suites.
- [x] Verify the current journal inventory, gracefully close the idle owner, check its closure receipt, and resume the same owner through the existing local launcher.
- [x] In an isolated browser tab, verify the no-cap status and one new explicit real A17/B17 input. Check that all previous receipts remain byte-identical and completed responses stay attached to their exact input.
- [x] Report the observed result and preserved history. Do not clear any records.

## Executed verification

- 762 browser-module tests passed; 366 related Python tests passed. Newly added regression tests were observed failing before implementation.
- The idle 160-result owner closed cleanly with `closure-19.json` confirming `native_closed: true` and `commands: 160`. The existing launch service resumed the same journal without any model replay or configuration change.
- Live status now advertises `run_policy: local_unlimited`, `limit: null`, and `remaining: null`, while retaining actual usage counts.
- All 646 pre-existing JSON, input and PNG files were rehashed after restart and the live test: every size and SHA-256 remained unchanged. All 160 previous results remain completed.
- A real new 223 × 223 crop ran through the visible browser action: request `28cf3d2bc6e940a3be787125a675bb26`, source `images-4.jpeg`, oriented bounds `[112,112,335,335]`. Both students returned class 7 (bird of paradise): A17 top-class score 50.25%, B17 99.12%. These are uncalibrated exploratory scores, not new accuracy measurements.
- The native receipt confirms two student forwards and zero teacher forwards; its request and exact submitted image hash match the stored input. Usage increased from 160 to 161.
- Moving the Zoom Ladder focus on that upload produces a four-new-input plan with an enabled Run button and no quota warning. That additional plan was not run.
- Only the isolated verification browser workspace was closed. Existing user tabs, model weights, presentation files, prior scripts and saved study results were not edited. An already-open page needs reloading to load the updated interface modules.
- Source changes remain local and uncommitted; no GitHub operation was requested in this side conversation.
