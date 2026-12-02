# LeafLab - shared story contract

2 November 2026. Applies to the aligned team guide, 44-slide talk, three member scripts and separate Q&A. This is a refinement of the accepted presentation, not a redesign of the demo or the research.

## The one story everyone must understand

**We started with a practical recognition problem in Tomato. We then used Flowers to test how better teaching could improve the same small model. We built an image workbench to inspect the trained models, including their mistakes.**

The compact model, the teaching experiment and the workbench are three connected outputs. They are not three independent projects. Tomato and Flowers remain separate tasks: a Flowers gain is not a measured Tomato improvement.

The main question is: **Can more specific teacher guidance improve a compact recognizer without requiring the large teacher when it is used?**

## Narrative spine

1. **Problem:** A useful small recognizer needs both a practical task and reliable evidence. Tomato supplies the application motivation, not a solved disease-diagnosis claim.
2. **Model:** One photograph becomes one overview and nine overlapping details. A shared small encoder processes the views. Class-specific attention pools detail logits; the final model averages the two branch probability vectors.
3. **Change:** A already has a teacher. B keeps its global teaching and adds view-matched guidance. C adds a relative term. D keeps matched guidance and disrupts only the relative pairing.
4. **Test:** Same student design, input procedure, split roles and fitted seeds. Twelve 20-epoch fits, with selected checkpoints evaluated on the 6,149-photo official Flowers test.
5. **Result:** A 86.82% versus B 91.21% mean macro recall, with independently rounded B-A +4.40 percentage points. Corrections, regressions and the uncertain C-D contrast stay visible.
6. **Decision:** Keep the supported view-guidance result; do not promote failed adaptive/feature-transfer claims. Separate exposed-validation follow-ups from the official test.
7. **Use:** The demo changes input pixels and inspects actual completed responses from frozen models. It is an experimental workbench, not a new accuracy benchmark or a disease-advice product.

## Coverage without bloating the talk

- Keep 44 main slides in the current order and expert's editable Flowers template. Do not reinsert Q&A or backup slides.
- Member 1: slides 1-18, problem and recognizer. Member 2: 19-36, teaching and evaluation. Member 3: 37-44, limits and five-minute operated demo.
- Target 20-25 minutes including the demo. Timings are rehearsal estimates, not measured performance.
- Slides show one point at a time. Speaker notes say it in short, ordinary sentences. The team guide explains why. The separate Q&A supplies exact detail and defensible limits.
- The study-history appendix preserves the 38 retained catalogue stages and distinguishes later follow-ups. Not every historical number belongs in the main talk.
- Every member learns the whole one-minute story and the task/model distinctions, not only their assigned pages.

## Facts that must stay aligned

- Tomato specialist: Early blight, Late blight and Leaf mold only; no validated healthy/background/unknown category. Qwen A43 is a historical comparator, not the Flowers teacher or a live default demo model.
- Flowers student: Compact, shared MobileNetV3-Small; one overview and nine detail views. Teacher: frozen DINOv2 ViT-B/14 with a Flowers linear head, used for training guidance, not student deployment.
- A=G; B=G+0.25V; C=G+0.25V+0.10R; D=G+0.25V+0.10R_pi. G includes labels and global distillation; D does not remove view guidance.
- Split roles: 1,020 train / 1,020 validation / 6,149 official test, 102 classes; three seeds 17/29/43. The main fixed-teaching study uses 20 epochs. The separate adaptive/Bridge studies use their own 60-epoch endpoints.
- Official-test means: A 86.8187; B 91.2143; C 91.6900; D 91.5136 (% macro recall). B-A +4.3956 pp; C-B +0.4756; C-D +0.1764 with interval crossing zero. Intervals are conditional on the fitted models and class set; not general training-seed uncertainty.
- B versus A: 1,182 corrections and 417 regressions are seed-photo pairs across three runs, not unique photographs. Class outcomes: 86 improve, 11 tie, 5 worsen.
- DINO's 99.61% is a separate validation result, not this official-test student comparison.
- Adaptive qualification 1/756, 0/1,020, 0/1,020 concerns measurement, not recognition accuracy. All four benefit requirements were not met.
- Feature transfer F adds features to B; F-C mean -0.4575 pp on exposed validation, interval includes zero, all seed differences negative. No promotion.
- Tomato historical comparison 133/138 versus 121/138 uses exposed development photographs and different pipelines. Public screen 5/10 is a small selected diagnostic screen, not field accuracy. Do not pool populations.
- Default Flowers demo compares A17 and B17, not all twelve fits. Run means actual inference; Load means an exact completed result; editing a draft alone is neither. Inspecting branch scores is not causal explanation. CPU inference is still real model execution.

## Source authority

Use the current research methods/findings, `docs/WHOLE_DEMO_PRESENTATION_AUDIT_20261102.md`, and the complete separate Q&A for exact bindings. The research catalogue records history. Older dated statuses do not override completed studies. No new scientific result, model execution, app change, or dataset access is authorized by this presentation task.

## Completion gates

One 44-slide editable deck; all three notes/scripts synchronized; no hidden Q&A slides; short handovers; a shared timed demo route; a plain-English illustrated team guide; standalone Q&A; a coverage/claim crosswalk; source and arithmetic checks; PDF rendering review; native PowerPoint inspection of changed slides. Preserve existing source decks and the user's demo state.
