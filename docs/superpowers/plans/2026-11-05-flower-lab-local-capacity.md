# Flower Lab local capacity implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans for a handed-off implementation. Steps use checkboxes.

**Goal:** Restore new local runs, including Zoom Ladder on the existing upload, without changing any saved result.

**Architecture:** Add one closed-journal grant to the existing Workshop adapter. The grant binds the terminal IDs and intent/result bytes in both task directories and the predecessor/closure receipts. The normal service reads it; only a separate offline command can issue it.

**Tech stack:** Existing Python/pytest Workshop adapter, macOS launch agent, JavaScript draft planner.

## Global constraints

128 → 160 only. Preserve all prior files and keep localhost port 53800. No model submission, GPU, training, production UI or deck changes. Keep native and storage guards. Leave the user's browser state alone. No Git staging or publishing.

## Task 1: Closed journal grant

- [x] In `tests/presentation/test_workshop_tomato.py`, build a generated 114 Flowers + 14 Tomato terminal journal using the real adapter. Assert `Workshop(..., resume=True, grant_upload_capacity=True)` adds only `limit-extension-160.json`, never constructs an engine, and returns the same grant on a repeat. Normal resume exposes 32 new slots and verifies both histories; a wrong terminal count, missing closure or changed terminal receipt refuses the operation. Run the focused tests and verify the unsupported option is the initial failure.
- [x] In `tools/serve_counterexample_workshop.py`, add `--grant-upload-capacity` (closed resume only, incompatible with `--extend-limit`), a v3 receipt, and the read-back gate. Regular resume must read but never issue the grant. Test publication interruption and refusal of a non-mixed history. Re-run `tests/presentation/test_counterexample_workshop.py` and `tests/presentation/test_workshop_*.py`; review the diff before touching the running service.

## Task 2: Apply and verify locally

- [x] Read the current launch agent and `/workshop/state`; require 128 terminal attempts, zero remaining, and no worker. Record file and key-response hashes before changing the service.
- [x] Gracefully close that exact owner once. Check `closure-16.json` and listener absence. Run the offline grant with the existing archive, assets and workspace, then start the same registered launch agent once. If grant issuance fails with no marker, ordinary resume still serves the old results and cap.
- [x] Verify all existing payloads are byte-identical and HTTP reports `128/160`, 32 remaining and both models ready. Fetch the exact stage and upload receipts by GET, and run the existing pure Zoom planner against the uploaded source and fresh state. Verify it admits four new crops plus two reused input records without POSTing, and record the handoff.

## Observed handoff

Generation 16 closed cleanly with 128 terminal records. The offline grant published once; the existing launch agent resumed generation 17 at port 53800 with 128 used and 32 remaining. All 551 historical non-appending journal files (299,037,011 bytes) matched their preflight SHA-256 inventory; the two append-only log prefixes also matched. The two stage receipts, the uploaded whole-photo receipt, served Flower Lab assets, study data, stage kit, slide PDF and PowerPoint file were unchanged. The uploaded photo's five-scale Zoom Ladder offers **Run A17 + B17** (four new inputs, two saved inputs reused). No model ran during the handoff. 208 generated Python tests and 117 Flower Lab tests passed. No UI, deck, model, storage cap, launch agent definition, or Git publication change.
