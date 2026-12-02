# Live-first final combined review — 1 November 2026

Owner: [Member C] — Evaluation and Reproducibility. **ACCEPT for the stable frontend/source/claim slice — open P1: 0, P2: 0.** The single Task 1 geometry finding is closed; Task 2's acceptance is preserved. This does not accept actual-ready runtime or the unfinished backend slice.

## P2-1 — Restore trusted stored geometry without a completion: CLOSED

The original generated probe restored a valid 64×64 PNG as width 65 after changing only stored metadata before the first Run. That demonstrated that SHA/count and completion checks alone could not validate unrun-input geometry.

The correction's [default decoder](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/apps/presenter/presenter-session.mjs:15) reads the rebuilt exact data URI through the same browser Image/natural-dimension boundary as normal preparation. Every current/captured candidate passes the [decoded-versus-stored dimension check](/Users/virayatta/.codex/worktrees/team-demo-publish/vlm_vs_specialized_image_classification/apps/presenter/presenter-session.mjs:116) before the staged target is published; returned geometry comes from the decode, not stored metadata.

Independent closure probes exercised the production default decoder with a generated-byte Image fake: the original unrun width corruption and a pending-capture-only height corruption now both refuse with the exact target snapshot unchanged, zero listener publications, no client/pending ownership installed and zero transport calls. Three decodes confirmed that both the current candidate and the separate capture were checked. Added regressions cover unrun/pending width and height changes, portrait PNG, generated EXIF-6 JPEG, stored-axis mismatch and decode failure. Browser Image/EXIF execution remains Main's actual-QA responsibility, not something the Node fake proves.

## Verified source and flow

- Fresh closure command: `node --test apps/presenter/tests/presenter-display-session.test.mjs apps/presenter/tests/presenter-session.test.mjs` — **25 passed, 0 failed**, exit 0. Original source/flow review passed 84 generated tests before this correction; those are not a post-correction broad rerun or an additive total.
- Fresh syntax checks pass for the changed session, generated entry and restore test. The original eight-module syntax/source review covered same-ID GET-only recovery, no restored readiness/running authority, pinned model/result validation, staged completion rejection, quota/corruption blocking departure, explicit Run, retained drafts/results and saved compatibility. No automatic POST/training was found; the closure did not reopen unchanged scope.
- Independently verified corrected served entry: **226,005 bytes**, SHA-256 `7196b72fed827431e24fdcbbaa9ba4f7ce8db1fe5187e9bd2819222456e25350`; all **12** embedded authored-source hashes match current files, with no relative runtime imports. Session SHA-256: `0b79954906c9d7412743fe98388f104b584d673a6214f4dedfc873b72187ba59`. No build/deployment was performed. Main/B's 92 neighboring and 468 combined passes are attributed, not replayed.

## Presentation claims and operating limits

Read both owner handoffs plus Member 3's script and the operator route. They consistently distinguish live Tomato Compact and Flowers A17/B17, training-only DINOv2, historical Qwen, reused/saved results, unknown transformed truth and separate study populations. The five-minute demo/23-minute talk remain plans, not measured rehearsal. No additional material claim finding was identified in those texts.

PPT candidate SHA `5318644dae461d30099a45437648748c84dfd58eda99b7383fd91191aaff9dbb`, native 50-page rendering, unchanged 42-image/order comparison, eight inspected changes and Notes41 fit are Main-supplied verification, not independent PowerPoint inspection here. Official empirical facts were not recalculated or reapproved.

Main's latest integration note controls runtime status: the frontend bundle serves, but Tomato's backend bridge/deployment is pending and Tomato correctly reports unavailable. **This review does not accept actual-ready runtime or the forthcoming shared-cap backend slice.** That slice requires Main's separate stabilized safety packet.

## Self-review and handoff

Assumptions: existing native validation/model pins remain authoritative; browser display storage is temporary, tab/origin-scoped custody, not scientific publication. Limits include browser quota/close behavior, physical projection and human rehearsal.

Rubric relevance: Prototype Demo, Implementation Efforts, Presentation/Demo/Viva and reproducible input/result identity; no grade or institutional approval implied. Files changed: only this review. No production/test edits, browser, service/native jobs, model/image-data access, Git, rebuild or deployment; the probe used generated in-memory pixels only.

Next: frontend/source review is closed and frozen; Main owns actual browser/deployment acceptance. Preserve accepted Task 2 and review the backend only after its explicit stable packet. No routine scientific-owner wake or second broad frontend review is requested.
