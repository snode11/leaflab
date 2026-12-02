# Flowers Presentation Focus Implementation Plan

> **For agentic workers:** Use the isolated domains below with superpowers:dispatching-parallel-agents, then review combined evidence. Main owns the live browser and existing server; no other owner may run models or use user browser tabs.

**Goal:** A 32-slide Flowers presentation and Flowers-first interactive demo with one consistent research story.

**Architecture:** Adapt the existing editable template deck by reusing its slides and immutable data. Keep the existing local workshop as the demo and simplify its presentation entry/navigation without removing capabilities. Scripts derive from one new numbered narration source.

**Tech Stack:** Existing Artifact Tool PPTX import/export, native OOXML preservation helpers, PDF export utilities, vanilla JavaScript frontend, Node tests, existing Python workshop, Ego browser.

## Global Constraints

- Source deck: `/Users/virayatta/Downloads/LeafLab_Aligned_Story_44_Slides_2026-11-02.pptx`; preserve unchanged.
- Exactly 32 visible slides; expert template and native editable objects retained; no hidden Q&A.
- No new training, dataset collection, GPU operation, model downloads, server restarts, or allowance extension.
- No deletion/reset of user results, browser state, earlier deliverables or unrelated dirty work.
- Existing server `com.leaflab.current-demo` on port 53800 remains running.
- Current scientific facts and new default scope follow the design spec in the adjacent specs directory.
- New outputs use `Flowers_Focus` names, not overwrite earlier editions.

## Domain 1: presentation and scripts

**Files:** new `tools/leaflab_flowers_focus_20261102.mjs`, `tools/build_leaflab_flowers_focus_20261102.mjs`, focused tests under `tests/presentation/`, `docs/presentation/LEAFLAB_FLOWERS_FOCUS_NARRATION_20261102.md`; private previews under a new task directory. Do not touch app files.

- [x] Inspect all source slides and immutable study contracts before selecting/revising.
- [x] Add failing manifest tests: 32 slides, no Tomato in visible/spoken material, complete mapping, all three roles, bounded timing, main numeric values and control intact.
- [x] Author the mapping/narration; run focused tests.
- [x] Reuse/import the existing template, edit necessary words/images, remove unselected slides, renumber and synchronize notes. Preserve source and editable evidence.
- [x] Export and validate deck; render every slide and inspect diagrams, font fit, links, and source/output match.
- [x] Deliver new PPTX and three Markdown scripts. Report exact files/QA limits to Main. Main handles PDF scripts/pack unless coordinated otherwise.

## Domain 2: Flowers-first demo presentation

**Files:** `apps/decision-playground/demo.html`, `demo.mjs`, `demo-model.mjs`, `demo.css`, relevant native navigation tests. Avoid app-level science/inference changes.

- [x] Add a failing entry test for Flowers default and no automatic call.
- [x] Change default entry to existing Flowers workshop. Update visible identity and move Tomato access under More without removing direct URLs.
- [x] Keep three primary jobs: image experiments, compare changes, inside the answer; retain all advanced tools and saved-source routing.
- [x] Add regression tests for clean entry, old Tomato access, source/context continuity and truthful model/execution labels.
- [x] Run affected/full frontend tests and regenerate/check presenter bundle only if authored bound sources changed.
- [x] Report source diff and tests; Main performs browser acceptance and owns any explicit bounded inference.

## Main: integration, verification, deliverables

- [x] Inspect owner identity/listener, HTTP and private completion counts without replacing owner.
- [x] Use one fresh Ego TaskSpace, leave existing user tabs untouched. Confirm new entry, controls, source library, exact saved result, manipulation, inspection, reel, full-study return, reduced-motion and readable desktop sizing.
- [x] Recheck clinical/field claims are absent from Flowers talk, demo uses A17/B17 and no teacher-at-use implication.
- [x] Produce a short Flowers presenter route and team story guide, separate Flowers Q&A, three script PDFs, deck preview PDF and compact ZIP with manifest.
- [x] Review full deck/render and PDFs and run final tests/HTTP/owner checks. Report actual results, no completion based on tests alone.
- [x] Preserve source and old output; do not push unless asked. Final handoff gives current PPT and demo link, scope change, evidence limits and any remaining human rehearsal requirement.
