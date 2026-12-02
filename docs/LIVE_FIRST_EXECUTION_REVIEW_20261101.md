# Live-first execution review — 1 November 2026

Owner: [Member C] — Evaluation and Reproducibility. Outcome: **ACCEPT for stable Task 2; open P1: 0, P2: 0.** Both prior P2 findings are closed by the source corrections and independent generated probes below.

Scope: Main's execution/status changes, experiment-opening helper and scan/zoom Run/Load wording, against the [design](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/docs/superpowers/specs/2026-11-01-live-first-completion-design.md) and [plan](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/docs/superpowers/plans/2026-11-01-live-first-completion.md). This closure checks the prior findings only; Member B's moving entry/session repair and the presentation candidate remain excluded.

## Closed findings

### P2-1 — Zero cost was incorrectly labelled completed: CLOSED

The original actual-controller probe offered an enabled “Load completed painted input” with zero completed receipts. Rerunning it now produces **“Recorded failure · see history,” disabled**, with zero execution calls.

[commandPlanState](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/apps/decision-playground/workshop-execution.mjs:3) separates new, completed, failed, pending/custody-failed and status-less recorded owners without changing attempt cost. Paint, tile and bench labels/guards consume that state; the experiment controller passes it to scan/zoom. Canonical failed-only scan and zoom probes now both return `phase=failed, blocked=true, completed=0`, without a “Load completed” label. Completed-only, mixed, unresolved and status-less cases are covered by the focused regressions.

### P2-2 — Busy was incorrectly called running: CLOSED

The original pre-admission paint probe now says **“Preparing this comparison,”** not that an accepted input is running. Actual-controller refreshes also produce **“Loading stored responses,” “Accepted · waiting for the models,” “Running A17 + B17,”** and **“Checking the accepted request”** for reuse, queued, running and custody-failed states respectively. Every probe made zero execution calls.

[executionActivity](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/apps/decision-playground/workshop-execution.mjs:11) drives paint/tile activity text. The bench [scanning effect](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/apps/decision-playground/workshop.mjs:39) appears only for the actual running notice; [result headings](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/apps/decision-playground/workshop.mjs:157) explicitly distinguish queued, running, failed, uncertain and custody-failed receipts. Busy remains an interaction lock, not evidence of inference.

## Independent verification and provenance

- Fresh command: `node --test apps/decision-playground/workshop-execution.test.mjs apps/decision-playground/workshop-experiments.test.mjs apps/decision-playground/workshop-experiment-view.test.mjs apps/decision-playground/workshop-paint.test.mjs apps/decision-playground/workshop-tiles.test.mjs` — **72 passed, 0 failed**, exit 0.
- Original generated-controller and canonical failed-plan probes rerun with corrected assertions: passed, zero execution calls. No browser, socket, model or native asset was used.
- Fresh syntax checks passed for all six scoped production modules.
- Computed/reused attribution, server deduplication, pending ownership, Stop, parity refusal and failed-owner no-retry remain covered. No new automatic inference was found in this slice.
- Main reports 229 workshop passes and actual browser/native checks, including retained source-switch drafts, navigation without new calls and a tile layout with 1 new / 3 reused inputs. These are attributed evidence, not independently replayed here. Earlier test counts overlap and are not added to 72.

## Limits, self-review and handoff

Assumptions: server receipts and frozen model identities remain authoritative. Review used current shared dirty source, not a Git revision; browser layout, native results, the deck and Member B's moving scope are not accepted by this file.

Rubric relevance: Prototype Demo, Demo / Implementation Efforts and reproducibility/claim accuracy only; no empirical result, grade or institutional approval changes.

Files changed: only this review. No production/test edits, Git, browser/service/native jobs, transport changes or scientific-owner wakes. Self-review confirms the original symptoms were exercised through the actual paint controller and canonical scan/zoom plans, not helper assertions alone.

Next handoff: Main Supervisor owns integration and actual acceptance. Task 2 source review is closed and frozen; no second broad review or routine follow-on wake. Review Member B's surfaces only when Main supplies stable final bounds.
