# Research Question Teaching Contrast Implementation Plan

> **For agentic workers:** Execute inline, preserving the current deck and application.

**Goal:** Make slide 5 explain the training difference between A and B instead of repeating their identical deployment architecture.

**Architecture:** Import the latest dataset-updated 41-slide deck. Replace only slide 5's diagram and speaker notes with editable native objects, then merge those authored parts into the original package to preserve all other slides, formulas, charts, notes and template assets.

**Tech Stack:** Artifact Tool, native PowerPoint PDF export, ZIP/XML preservation checks, PDF rendering.

## Global Constraints

- Preserve the Flowers theme, 41-slide sequence and 20:15 planning allocation.
- A includes hard-label learning and global teacher guidance to the combined student answer.
- B keeps A and adds matching teacher targets to all ten individual student views, overview plus nine details.
- Both models use the same student architecture and input recipe, but learn separate weights. Teacher guidance applies during training only.
- Keep the demo, dataset slide additions and all research results unchanged.
- No training, model execution, remote compute, dependency installation or Git publishing.

## Tasks

- [x] Check the current slide and exact A/B method definitions.
- [x] Author a native training-supervision comparison with shared conditions stated once.
- [x] Replace slide 5's speaking notes and synchronize the Member 1 script.
- [x] Check 40 unchanged slide bodies, all other notes, formula counts, chart/workbook assets and native editability.
- [x] Export the full PDF, inspect slide 5 at presentation size and compare unchanged PDF pages.
- [x] Deliver the revised editable deck, PDF and matched script.

## Verification

Native PowerPoint export completed. Final slide 5 was visually reviewed after correcting a wrapped box label. All other 40 PDF pages are pixel-identical to the previous dataset-updated deck at the same render scale. Only slide 5 and its speaker-note part differ in the PPTX package. Four attached teaching arrows, 16 OfficeMath objects, eight tables, and three chart/workbook pairs remain native. The new slide 5 speech has 50 words; its timing allocation remains unchanged.

Private evidence: `tmp/ppt-question-20261111/build/final-proof.json` and `final-validation-r2.json`.

Delivered under `/Users/virayatta/Downloads/LeafLab_Teaching_Clarified_2026-11-11/`. No demo files or model results were changed by this task.
