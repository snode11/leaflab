# LeafLab presentation refinement implementation plan

> **For agentic workers:** Use superpowers:executing-plans inline. Reuse the
> registered persistent Presentation owner for one combined read-only review;
> do not create replacement agents or duplicate decks.

**Goal:** Finish the existing editable presentation in the approved Flowers
theme with clear methods, honest results and speakable, timed narration.

**Architecture:** Apply identity-checked, bounded native edits to the same Page.
Keep original source/result objects and provenance, with compact content
overrides and a reproducible audit rather than rebuilding the whole deck.

**Tech stack:** Artifact Session, native presentation objects, JavaScript
metadata checks and Markdown rehearsal material.

## Global constraints

- 40 slides total, main 1-34, hidden backups 35-40, same ordered slide IDs.
- 23-minute route includes five-minute demo and one-minute buffer; 110 wpm.
- Exact evidence and sources remain unchanged. No model/demo/PPTX conversion or
  provider work, new training, inference, assets or ZIP extraction.
- Same saved deck, native editable objects and reference theme.
- Snapshot before edits; inspect saved state before any uncertain retry.

## Tasks

- [x] Inspect saved sequence 41, all 40 existing renders, expert theme references,
  source findings, original scripts and current demo limitations.
- [x] Create concise content/cue/demo overrides and failing acceptance checks.
  Check slide IDs/count/hidden state, unchanged result tables/chart values,
  plain-language recipe matrix, explicit Tomato rejection limitation and timing.
- [x] Apply small native batches with source/identity guards. Shorten long
  headings, clarify guidance and practical contribution, and replace slide 19's
  symbol-only table with an editable recipe comparison. Save speaker notes.
- [x] Render/inspect changed slides, then final 40-page flow and content checks.
  Generate the readable three-member script, cues and run-of-show from the same
  checked narration. No fabricated rehearsal claim.
- [x] Obtain one combined existing-Presentation review, resolve material findings,
  update compact project records and deliver the SAME live deck and rehearsal
  files. Keep the demo frozen until the user's later refinement request.
