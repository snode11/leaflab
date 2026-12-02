# LeafLab: understand the whole project

Aligned team edition - 2 November 2026

This is the reading guide for our 44-slide presentation, three speaking scripts, five-minute demo and separate Q&A. It explains the connections between them. It does not change the demo or add a research result.

## 01. Start with the whole story

**Our question:** Can better teaching improve a small image recognizer without needing the large teacher when we use it?

**Our answer:** In the controlled Flowers study, adding view-matched guidance improved the same compact model's mean macro recall from 86.82% to 91.21%. The larger teacher was used for training guidance, not for the student's predictions in the demo.

**Why Tomato is here:** Tomato supplied the original practical problem: recognizing leaf conditions. Its reliability problems motivated careful evaluation. Flowers supplied a separate, defined benchmark for testing the teaching change. We did not measure that Flowers teaching improved Tomato diagnosis.

**What we built:** A compact recognizer, controlled teaching experiments, and an image workbench that exposes actual inputs, outputs and mistakes.

[DIAGRAM: story]

### Say it in one minute

We started by comparing small specialist models and larger vision-language models on Tomato leaves. The small model was useful in our development comparisons, but public images exposed important limits. We then used Flowers to ask a more controlled question: could a stronger teacher help the same small model learn better? Every student kept the same ten-view design. We changed its training guidance. Matching that guidance to each view improved the full Flowers test result. An extra relative term added a smaller gain, but its intended explanation remains uncertain. Our demo lets us change images and inspect real responses. It explains the models; the complete test, not a few demo images, supports the research claim.

**Remember:** Tomato motivates. Flowers tests. The workbench lets us inspect.

## 02. Why the project took this path

The project evolved. The table below is the reasoned path supported by its records, not a claim that every early experiment was planned as one sequence.

| Question we faced | What the evidence told us | Decision |
| --- | --- | --- |
| Can a general VLM replace or help the Tomato specialist? | Particular specialist/VLM, referral and voting comparisons did not establish a universal winner or a reliable automatic override. | Keep their conditions and failures. Do not promise that more model calls mean better answers. |
| Can the old Tomato examples confirm each new idea? | The development photographs had been examined repeatedly. Fresh data intakes also had unresolved suitability or integrity issues. | Keep Tomato as the application track; use a defined Flowers benchmark for the teaching experiment. |
| Can changing Compact's aggregation help? | Coverage and adaptive fusion candidates did not beat their matched reference under their advance rules. | Retain the original shared encoder and equal branch mixture. |
| Is stronger guidance available? | Frozen DINOv2 with a fitted head gave a strong separate validation result. Ordinary distillation improved its matched student control. | Study the teacher's guidance more directly. |
| Should each view get a matching lesson? | B exceeded A on the full official test across all three fitted seeds. | Keep the supported recipe result and report its harms too. |
| Does every more complex follow-up improve it? | Relative pairing remained unresolved; adaptive and feature-transfer candidates did not meet their own benefit requirements. | Keep the negative findings. Do not replace the stronger evidence with a more attractive story. |

**The research contribution is the implemented comparison and evidence, not a claim that we invented every component.** MobileNetV3, DINOv2, distillation and consistent-view teaching have prior work. Our contribution includes implementing the system, testing specific changes with controls, recording failures and making the model's behavior inspectable. [S1-S4, S8-S12]

## 03. Know which model we mean

| Name you hear | What it is | When it is used |
| --- | --- | --- |
| Tomato Compact | Our fixed three-category specialist: Early blight, Late blight, Leaf mold | Tomato recognition and input experiments |
| Flowers Compact | Small recognizer with a shared MobileNetV3-Small encoder and 102 flower classes | All main A/B/C/D student recipes |
| A17 / B17 | Two separately trained Flowers students, both using seed 17; A has ordinary teaching and B adds view-matched guidance | The default Flowers demo comparison |
| DINOv2 ViT-B/14 plus Flowers head | The frozen visual teacher and fitted class head | Supplies training guidance; absent from student inference |
| Qwen A43 | A particular historical vision-language comparison condition | Saved Tomato evidence, not the Flowers teacher or a live default demo call |

The Flowers student has 1,114,194 total parameters; 953,474 were trainable in the original A/B/C/D fits. These are not the parameter counts of Tomato, Qwen or DINO. The generic DINO encoder has 86,580,480 frozen parameters. Counts explain scale, not a guaranteed speed advantage. [S2-S4]

### Three distinctions to say clearly

**Architecture versus weights:** A and B use the same design, but their learned weights differ. Switching between them is not a cosmetic change to the same model.

**Teacher versus human presenter:** The teacher is a model supplying numerical guidance during training. It is not the teammate explaining the slides.

**Training versus deployment:** Training changes weights. Inference runs fixed weights on pixels. CPU inference is still a real model execution; it is not a mock-up.

## 04. Understand the data before the numbers

| Flowers population | Size | Job |
| --- | --- | --- |
| Training | 1,020 photographs; ten per class | Update the student; supply the image IDs for teacher targets |
| Validation | 1,020 photographs; ten per class | Development, declared setting choices and checkpoint selection |
| Official test | 6,149 photographs across 102 classes | Evaluate the already selected and frozen models |

[DIAGRAM: data]

There was no final train-plus-validation refit. The main four-recipe study trained for 20 epochs per fit. The selected checkpoint was the earliest epoch with maximum validation accuracy. Final testing added no training. [S2-S3]

Generic pretraining matters: Compact starts from ImageNet weights and DINO starts from generic pretrained weights. Ten labeled training images per class means limited downstream supervision, not that the models learned all vision from ten images.

The test images had been decoded during integrity checks, so say **held from model-outcome development**, not never accessed. Fixed sensitivity analyses also used 6,145 and 6,111 photos after recorded overlap exclusions. Those checks do not certify the absence of every related plant, unknown duplicate or pretraining exposure.

**Keep the populations separate.** The main official test, exposed validation follow-ups, historical Tomato development set, selected public-photo screen and demo library have different roles. Their scores must not become one leaderboard or one combined accuracy.

## 05. How one photograph becomes an answer

One photograph supplies **one overview and nine overlapping details**. Each detail covers half the source width and half its height, at fixed positions on a three-by-three grid. Each student view is resized directly to 224 x 224. These windows are not detected petals or diseased regions. [S3-S4]

[DIAGRAM: model]

**Overview:** The shared encoder turns the whole-photo view into features. A classifier turns them into scores for the 102 classes, then probabilities.

**Details:** The same encoder processes each of the nine views. Detail features feed two heads: one produces raw class scores, the other produces class-specific attention weights. The attention head does not receive the class scores as its input.

**Pool:** For each class, attention weights across the nine details sum to one. The model first combines the raw detail scores with these weights. Softmax is applied after pooling, not separately averaged from each tile.

**Fuse:** For every class, take half its overview probability and half its pooled-detail probability. The highest combined class is the final label. We average whole score vectors, not just two winning labels.

**Keep clear:** Attention is a calculation, not a verified explanation. The inspector shows captured inputs and branch outputs, not invented per-tile predictions or attention values.

## 06. What changes in the teaching

A already uses the teacher and all ten student views. B does not gain its result by receiving ten views while A receives one. The change is the training guidance attached to those views. [S2-S4]

[DIAGRAM: recipes]

| Recipe | Easy explanation | What it tests |
| --- | --- | --- |
| A - Ordinary | Learn from labels and the teacher's global answer | Existing distillation reference |
| B - View matched | Keep A; add teacher guidance for each corresponding view | Does the added view-guidance recipe help? |
| C - Relative | Keep B; add guidance about detail-to-overview score changes | Does the extra relative term help? |
| D - Disrupted control | Keep B; disrupt only the teacher-detail pairing in C's extra term | Does that relative pairing explain the increment? |

Teacher and student use corresponding source regions, but at different resolutions: 448 x 448 for the aligned teacher and 224 x 224 for the student. The earlier global teacher target has its own center-crop preprocessing. Same source region does not mean identical processed pixels.

The relative term teaches how class preferences change between a detail and the overview. It couples information already supplied by view guidance; it is not a new teacher source. D still receives B's correctly matched view guidance.

**Three questions, three comparisons:** B minus A tests the main recipe. C minus B tests the extra relative lesson. C minus D tests its particular pairing explanation. Do not answer all three with the same headline gain.

## 07. What makes the test a controlled comparison

Four recipes times three fitted seeds gives **twelve trained students**. Seeds 17, 29 and 43 produce separate fits, not twelve new datasets or a twelve-model voting system.

Within each seed, the methods shared initial common parameters and training order. They used the same images, student architecture, ten-view input procedure, optimizer settings, 20-epoch budget, batch size 12 and validation selection rule. Each fit had 1,700 optimizer updates. The initial shared setup was matched; the trained weights were allowed to differ. [S2-S4]

After selecting the twelve checkpoints, the evaluation reproduced their earlier validation outputs before admitting the official test. Then it produced predictions for every official-test photo, sealed the predictions and scored them. Test scores did not choose a preferred checkpoint or seed.

### Fair does not mean every effect is isolated

B adds more specific teacher guidance and a new loss. Its comparison with A does not isolate every effect of additional teacher information from correspondence itself. D is a control for the relative term, not an equal-information control that removes view correspondence from B.

Training preparation also costs work. Aligned teacher targets were prepared for 10,200 training views. The deployed student still uses the same architecture and inference procedure. That supports **no teacher call at student inference**, not a universal latency, energy or price advantage.

### Engineering success is not scientific success

Checks of model state, score reproduction, input identities and result files show that the experiment executed as intended. They do not turn a negative comparison into a positive finding. Internal AI reviews are not independent human or scientific approval.

## 08. Read the headline correctly

The headline is **mean macro recall over three fitted seeds on the 6,149-photo official test**. Macro recall measures recall within each class and averages the 102 classes equally. Overall accuracy instead weights every photograph equally. The test classes have unequal sizes. [S1-S2]

| Recipe | Mean macro recall | Mean overall accuracy |
| --- | --- | --- |
| A - Ordinary | 86.8187% | 84.8322% |
| B - View matched | 91.2143% | 88.9792% |
| C - Relative | 91.6900% | 89.4292% |
| D - Disrupted | 91.5136% | 89.3804% |

**The main gain: B minus A = +4.3956 percentage points, displayed as +4.40.** Calculate the difference before rounding the endpoint values. That is why 91.21 minus 86.82 on the slide appears to give 4.39.

| Comparison | Mean macro-recall difference | 98.75% conditional interval |
| --- | --- | --- |
| B minus A | +4.3956 pp | +3.6805 to +5.1030 pp |
| C minus A | +4.8712 pp | +4.1566 to +5.5825 pp |
| C minus B | +0.4756 pp | +0.1001 to +0.8439 pp |
| C minus D | +0.1764 pp | -0.0692 to +0.4194 pp |

The intervals use 20,000 paired within-class bootstrap draws under the recorded clustering rules, with four-comparison adjustment. They keep the trained models and class set fixed. They do not describe uncertainty over all new training runs, all future tasks or the correctness of one image prediction.

**Say:** Matching-view teaching improved the same compact recognizer under this test. The extra relative term gave a smaller increment, while its pairing explanation remained unresolved.

## 09. Keep gains, harms and uncertainty together

B improved over A in all three fitted seeds. Across the repeated seed-photo records, it corrected **1,182** A errors and introduced **417** new errors. Those are not 1,182 distinct photographs: the same photo can contribute in several runs. [S1]

Across mean class recall, **86 classes improved, 11 stayed the same and 5 worsened**. A better aggregate does not guarantee a better label for every flower or class.

### Why D is still strong

D keeps the powerful matched-view lesson from B. It only disrupts the extra relative pairing. Its strong result is therefore not evidence that it had no teacher or no view guidance.

C minus D has an interval crossing zero. We cannot confirm the planned relative-pairing explanation. We also cannot conclude that the methods are equivalent or that the true difference is exactly zero.

### Why the old 99.61% is not the headline

That number is DINO's earlier validation result: 1,016 of 1,020 labels matched. DINO was not a fifth arm in the official-test table. Comparing its validation score with a student's test score would mix populations and selection histories.

### How we avoid cherry-picking

The main finding uses all twelve selected checkpoints, all 102 classes and all official-test photos. The demo deliberately shows both a favorable and an unfavorable example. We identify them as examples and return to the complete study. Neither a successful live crop nor a replayed correction becomes an accuracy estimate.

**Remember:** A real improvement can still make some answers worse. Reporting that is part of the result, not an embarrassment to hide.

## 10. What the follow-ups asked

These are separate studies evaluated on already-examined validation photos, not extra arms of the official test. Adaptive teaching and Bridge used 60-epoch endpoints; feature transfer used its own matched 20-epoch B/C/F/F-shuffle fits. Keep their controls and results separate. [S8-S12]

| Study | Question and outcome | Decision |
| --- | --- | --- |
| Adaptive teaching | Could a controller select useful teaching-view sets? Random, Additive, Nested and Cubic completed twelve fixed trajectories and the required time-matched controls. The four benefit requirements were not met. | Do not promote the adaptive claim. |
| Bridge VM / REL | How do fixed view-matched and relative recipes compare at the adaptive study's 60-epoch endpoints? Nested 90.654%, VM 92.647%, REL 92.712% on exposed validation. REL minus VM was only about +0.065 pp with an interval crossing zero. | Keep it as a supplement, not a rescue of failed adaptive requirements. |
| Feature transfer | Would matching internal teacher features help? Twelve B/C/F/F-shuffle fits. F is B plus features, not C plus features. F minus C averaged -0.4575 pp, with all three seed differences negative and an interval spanning zero. | No supported replacement or retry for a favorable chart. |

### Explain the near-zero adaptive chart

The counts **1/756, 0/1,020 and 0/1,020** count episodes passing a measurement rule. They are not the model's classification accuracy. The requirement was at least 20% in each stage and 30 distinct qualifying anchors; only one anchor qualified. Fixed recognition scores were around 91%, not zero.

A later saved-data audit found no arithmetic or denominator error. Saturated training probes and a limited temporary-update measurement suggest a weak assay, not a proven exclusive cause. A redesigned assay needs a new fixed protocol; lowering the threshold after the outcome would not establish the old claim.

**Naming trap:** Adaptive A means Additive and C means Cubic. In the main teaching experiment A means Ordinary and C means Relative. Say the full study and name, not the letter alone.

## 11. What Tomato does and does not establish

| Population | Recorded finding | Correct interpretation |
| --- | --- | --- |
| Historical 138 development photos | Compact 133/138; Qwen A43 121/138 | Exposed development comparison with different input pipelines, not a universal small-versus-large model verdict |
| Selected public-photo screen | Five of ten source labels matched; seven known groups | A small diagnostic warning, not an estimate of field accuracy |
| Twelve-photo background check | 36 saved inputs; no category flips | Labels stayed fixed under those saved edits; scores could still move |
| Arbitrary crop or upload | Actual model output when a request completes | Behavior on that input; generally no verified crop-level truth |

The three supported classes are Early blight, Late blight and Leaf mold. There is no validated Healthy, Background or Unknown response. The model can assign a disease name to unsuitable pixels because it must choose among its available classes. A high score is not calibrated diagnostic certainty. [S7]

The public-photo screen included seven late-blight photos and matched four source labels. It is too small and selective to settle general late-blight reliability. Public availability does not guarantee absence from generic pretraining.

### What actually needs fixing

First check the problem: label mapping, preprocessing, image source, confusion pattern and reference-label quality. Then obtain an independent evaluation with clear suitable and unsuitable populations. Test any rejection rule separately. Training may be needed after diagnosis, but a prettier interface or an arbitrary confidence threshold does not repair the model.

**We do not need new training to explain the completed project.** A new claim of reliable disease recognition, better late-blight performance or validated refusal needs new evidence. Flowers teaching results alone cannot supply it.

## 12. The demo is an experiment bench, not a new test set

The audience should always know **what input changed, which model will run, and whether the answer is new or saved**. The active model names and request state are the authority; do not announce a result before it completes.

[DIAGRAM: states]

| Action | What happens | What to say |
| --- | --- | --- |
| Select, draw, paint or rearrange | Changes a draft input only | This is the input we are preparing. |
| Run | Explicitly submits pixels to the frozen checkpoint or paired Flowers checkpoints | This input has been submitted. We will inspect the answer once it completes. |
| Load completed input | Retrieves an existing answer for exactly those pixels | This result was saved earlier for this exact input. |
| Compare / Inside the answer | Inspects completed inputs, scores and captures | We are examining the measured response, not making a new prediction. |
| Branch calculator | Recombines recorded branch probabilities | This is arithmetic on saved numbers; the tested model used the equal mix. |

Tomato runs its three-class specialist. Flowers normally runs A17 and B17 on the same submitted input. DINO and Qwen do not secretly run behind that path. The local CPU executes real trained student weights. Device choice affects speed, not whether the model is real.

The Flowers library contains 204 training-reference photos. They are not an unseen test sample. User uploads generally have unknown truth. A teacher-free live demonstration and a complete benchmark answer different questions.

If a request is pending or uncertain, preserve its identity and use status/recovery rather than repeated submission. If it fails, say so. Use an explicitly labelled saved result only with its exact original input. Do not reuse an old answer as if it belonged to a new unfinished drawing. [S13-S14]

## 13. How all the tools fit one purpose

The tools change or inspect image evidence. They do not require seven independent stories. Choose one useful experiment, follow its actual result, then return to the complete comparison. [S13-S14]

| Tool | Operation | Useful question |
| --- | --- | --- |
| Image bench | Whole photo, crop or recorded input transformation | What happens when context or scale changes? |
| Pixel Reveal | Keep or hide hand-painted pixels | Can the models still answer with this visible information? |
| Keep / Remove | Complementary edits of the same rectangle | How do responses differ when this region is retained versus covered? |
| Region Scanner | Inspect measured covered-region inputs | Where did a specified intervention change the score? |
| Zoom Ladder | Inspect completed nested crops | How does changing crop size/context affect the response? |
| Tile Lab | Test a rearranged grid against its compatible intact-grid control | Does changing spatial arrangement affect these students? |
| Response Reel | Replay completed, source-bound experiments | Can we compare the sequence without rerunning it? |

**Compare changes** keeps two input versions and both model identities visible. **Inside the answer / Pull apart** follows the exact completed input into its overview, nine details and branch outputs. The chosen image and receipt should remain the same through these inspection steps.

A scanner is an intervention-response map, not a lesion or attention map. A tile preview is not a measured per-tile class prediction. A changed label does not prove that we isolated the biological reason. Some edits change scale, background and context at once.

The five-minute route should demonstrate a real input change, two student responses, an internal calculation and an unfavorable example. Do not fill time with unnecessary clicks, staged loading or a tour of every button. The longer workshop is available for questions, not compulsory during the short talk.

## 14. How to present it as one team

| Speaker | Slides | Their job in the story |
| --- | --- | --- |
| Member 1 | 1-18 | Explain the practical problem, why Flowers is separate, the small recognizer and the training-only teacher. |
| Member 2 | 19-36 | Explain A/B/C/D, the controlled test, gains/harms, the unresolved control and adaptive/Bridge follow-ups. |
| Member 3 | 37-44 plus demo | Finish feature-transfer and Tomato limits; operate the models; return to what the evidence supports. |

These are speaking roles, not automatically claims of personal implementation ownership. Each member must verify their own contribution statement and institutional citation/AI-assistance requirements.

### Handovers

After slide 18: **My teammate will compare four teaching methods while keeping this same student design.**

After slide 36: **We kept the supported view-guidance result. My teammate will connect the remaining limits to the workbench.**

Before the demo: **I will show the trained models working on the laptop. We can run a new input or load its exact saved answer. Changing the picture alone does not run the model.**

After the demo: **The workbench helps us inspect model behavior, not measure overall accuracy.** Return to slide 42 and its scoped conclusion. Use the exact Say text in your member script.

### Rehearsal that reveals gaps

First, each member explains section 01 without reading. Then swap roles: Member 1 explains B versus A; Member 2 explains the Tomato failure; Member 3 explains pooling. If a phrase is unclear, simplify the explanation before memorizing it.

Use the member PDF's short **Say** text, its memory cue and the visible slide. Do not read every technical note aloud. Time a complete rehearsal with the five-minute demo included. The planned 20-25-minute slot is a target, not evidence that the team has rehearsed it successfully.

## 15. The storyline across all 44 slides

| Slide block | Audience question | What they should leave knowing |
| --- | --- | --- |
| 1-7 | What did you build, and why? | One project: practical problem, controlled teaching and inspectable behavior. Preview the scoped gain. |
| 8-15 | How does the small model make one answer? | One overview, nine details, shared encoding, learned detail pooling and equal branch fusion. |
| 16-18 | What is a teacher, and is it needed later? | Training guidance is separate from student prediction. |
| 19-24 | What did you change? | A already has teaching; B adds matched guidance; C adds a relation; D tests only that relation's pairing. |
| 25-28 | Was the comparison fair? | Fixed data roles, settings, selection rule, three fits per recipe and the correct metric. |
| 29-34 | What did the evidence show? | Large recipe gain, smaller relative increment, harms retained and mechanism unresolved. |
| 35-37 | Why did you stop or retain later ideas? | Each follow-up had its own question and did not replace the main claim. |
| 38-40 | Does this solve Tomato recognition? | No: historical development success and public/crop limits remain separate. |
| 41 | What can the software really do? | Operate pixels, run or load exact responses, compare students and inspect the calculation. |
| 42-44 | What is useful, and what comes next? | Teacher-free compact inference and a supported Flowers recipe; independent Tomato reliability and stronger mechanism tests remain open. |

Detailed questions stay in the separate Q&A guide. The presentation contains 44 main slides and no hidden Q&A slides. The research-history index preserves all 38 retained catalogue entries and separately lists later work. It is a navigation record, not 38 independent positive experiments.

## 16. Keep these claims straight

| Say this | Do not replace it with |
| --- | --- |
| B improves mean macro recall by +4.40 pp on the official Flowers test. | We improved Tomato diagnosis by 4.40%, or every image got better. |
| A already has global teaching and ten student views. | A has no teacher, or B simply receives more input views. |
| D keeps correct matched guidance and disrupts the relative term. | D receives random labels or no matching guidance. |
| The selected models work without a teacher call at inference. | Compact is always faster or cheaper than every larger model. |
| The C-D contrast leaves the pairing explanation unresolved. | We proved a new mechanism, or C and D are equivalent. |
| These input tools expose real behavior and failures. | The highlighted rectangle is a detected lesion or a causal explanation. |
| New independent evidence is needed for stronger Tomato claims. | We can fix reliability by changing a warning, threshold or slide. |

### What is complete, and what is still open

**Complete:** the reported studies, their retained gains and harms, the editable presentation materials, and the implemented image tools within their documented tested scope.

**Still human work:** agree who did which work, rehearse out loud, check the actual projector, and follow the institution's rules. Automated checks cannot guarantee a grade or replace human scientific review.

**Still research work if pursued:** independent Tomato evaluation, validated unsuitable-input rejection and a properly controlled successor for unresolved teaching mechanisms. These are not silently solved by this pack.

## 17. Plain-English vocabulary

| Term | Meaning in this project |
| --- | --- |
| Architecture | The model's structure and calculation. |
| Weights / checkpoint | Learned numbers, and a saved copy of them. |
| Feature | A learned numerical description of visual patterns. |
| Logit | A raw class score before softmax. |
| Softmax | Converts a vector of raw scores into normalized class preferences. Not a guarantee of correctness. |
| Distillation | Training with a teacher's outputs as well as reference labels. |
| Loss | The penalty minimized during training. |
| Seed | Controls random choices in a fit; not a new dataset. |
| Epoch | One pass through the declared training set. |
| Macro recall | Average class recall, giving each class equal weight. |
| Percentage point | Difference between two percentages. |
| Regression | A correct reference answer that the candidate makes wrong. |
| Control | A comparison designed to test a particular explanation. |
| Conditional interval | Uncertainty under stated fixed-model and sampling assumptions. |
| Closed set | The model must choose among supported labels, even for unsuitable input. |
| Replay | Read an earlier completed result; no new model call. |
| Provenance | The recorded identity and origin linking input, model, settings and result. |

## 18. Sources and the complete record

Paths below are relative to the repository. The bundle includes the compact source reports in its `Evidence` folder so a teammate can inspect them offline. Exact source records govern details; simplified speaking text is not a substitute for the methods.

S1. `docs/research/FLOWERS102_FINAL_TEST_FINDINGS.md` - all official-test results, contrasts and limitations; its companion class appendix retains all 102 classes.

S2. `docs/research/FLOWERS102_FINAL_TEST_METHODS.md` - split roles, controls, fixed evaluation, sensitivity and interval procedure.

S3. `docs/research/FLOWERS102_VIEW_TRANSFER_METHODS.md` - student architecture, objectives, view preprocessing and attribution.

S4. `docs/research/FLOWERS102_RESEARCH_REVIEW.md` - development sequence, failed alternatives and why the project moved to Flowers.

S5. `docs/research/FLOWERS102_DINOV2_FINDINGS.md` - the earlier teacher validation study.

S6. `docs/research/FLOWERS102_DISTILLATION_FINDINGS.md` - ordinary distillation and its own matched control.

S7. `docs/expert_demo_handoff/2026-10-30-ambitious/02_RESEARCH_AND_EVIDENCE.md` - separate Tomato populations, public screen, examples and data limitations.

S8. `docs/research/PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md` - completed adaptive recognition, measurement, selection and cost outcomes.

S9. `docs/research/ADAPTIVE_MEASUREMENT_DIAGNOSIS_20261026.md` - saved-data measurement audit and remaining uncertainty.

S10. `docs/research/FLOWERS_BRIDGE_VM_REL_RESULTS_20261021.md` - separate 60-epoch supplementary comparison.

S11. `docs/research/FLOWERS_FEATURE_TRANSFER_FINAL_HANDOFF_20261027.md` - feature-transfer results and closeout.

S12. `catalog/research-studies.json` - 38 retained historical records, including negative findings, failed attempts and engineering resolutions. The accompanying research-history index retains their identities; later feature transfer and public/input demonstrations are listed separately.

S13. `docs/WHOLE_DEMO_PRESENTATION_AUDIT_20261102.md` - the latest bounded actual-browser/native-model audit. Its old 50-slide delivery references are historical; this aligned pack has 44 slides with Q&A separate.

S14. `docs/presentation/LEAFLAB_STORY_CONTRACT_20261102.md` - the common structure and boundaries for this refinement. The current member scripts govern the timed route; the app's current completed state governs what may be claimed during a demonstration.

Read the sources for precision, the guide for understanding, the scripts for practice, and the Q&A for questions. **Do not try to memorize every archive number. Understand the decision, know its evidence, and know the limit.**
