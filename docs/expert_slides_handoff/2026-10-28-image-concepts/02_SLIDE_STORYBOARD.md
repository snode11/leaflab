# Proposed 30-slide storyboard

This is Main's recommended starting structure for the expert, not an approved slide design. Generate concepts and full specifications for all 30 slides. Slides01–24 form the main route;25–30 are question-only backups. Slide22 holds a five-minute app demonstration. No generated slides or new capabilities are delivered in this source packet.

The recommended order follows the research question, application problem, controlled method and result, limitations and a practical demonstration. A chronological experiment diary or dashboard tour would weaken the story. The expert can restructure it while preserving the facts, 110wpm rate and20–25minute total.

| Slide | Speaker | Title | Narration seconds | Word cap | Mode |
|---|---|---|---:|---:|---|
| 01 | Member 1 | LeafLab: visual inputs and teacher guidance | 18 | 33 | main |
| 02 | Member 1 | A different view can change the answer | 48 | 88 | main |
| 03 | Member 1 | Our research question | 54 | 99 | main |
| 04 | Member 1 | Tomato and Flowers answer different questions | 60 | 110 | main |
| 05 | Member 1 | Inside the compact recognizer | 60 | 110 | main |
| 06 | Member 1 | The Tomato comparison | 60 | 110 | main |
| 07 | Member 1 | Compact performs better on this retained cohort | 60 | 110 | main |
| 08 | Member 1 | The public-photo check reveals limits | 60 | 110 | main |
| 09 | Member 2 | A stronger teacher during training | 48 | 88 | main |
| 10 | Member 2 | What changes between ordinary and view-matched teaching | 42 | 77 | main |
| 11 | Member 2 | A controlled final comparison | 60 | 110 | main |
| 12 | Member 2 | View-matched teaching improves macro recall | 54 | 99 | main |
| 13 | Member 2 | The direction holds in all three fitted seeds | 54 | 99 | main |
| 14 | Member 2 | Gains still come with regressions | 48 | 88 | main |
| 15 | Member 2 | The relative term adds a smaller gain | 42 | 77 | main |
| 16 | Member 2 | The pairing-specific explanation remains unresolved | 42 | 77 | main |
| 17 | Member 2 | What the controlled study supports | 30 | 55 | main |
| 18 | Member 3 | The adaptive policy did not meet its benefit requirements | 30 | 55 | main |
| 19 | Member 3 | Follow-up studies changed the next decision | 30 | 55 | main |
| 20 | Member 3 | What the team built | 24 | 44 | main |
| 21 | Member 3 | Why the demonstration is useful | 18 | 33 | main |
| 22 | Member 3 | LeafLab in action | 0 | 0 | demo_hold +300s demo |
| 23 | Member 3 | Contribution and limits | 42 | 77 | main |
| 24 | Member 3 | Better teaching, the same compact recognizer | 36 | 66 | main |
| 25 | Question-dependent | All official-test arms and contrasts | 0 | 0 | backup |
| 26 | Question-dependent | Training objectives and evaluation | 0 | 0 | backup |
| 27 | Question-dependent | Adaptive requirements and Bridge supplement | 0 | 0 | backup |
| 28 | Question-dependent | Feature-transfer experiment | 0 | 0 | backup |
| 29 | Question-dependent | Tomato evidence and dataset limits | 0 | 0 | backup |
| 30 | Question-dependent | Research record and references | 0 | 0 | backup |

## 01 — LeafLab: visual inputs and teacher guidance

**Purpose:** Introduce the project in plain language.

**Content:** Compact image recognition: what the model sees, how it is taught, and what the evidence supports.

**Visual direction:** One authentic leaf and one historical flower capture in an editorial composition; title is dominant. Names remain Member 1/2/3 until supplied.

**Budget:** 18 seconds / up to 33 narration words.

**Sources:** [tomato_regions](evidence/frozen-source-data/tomato_regions/records.json), [flowers_methods](evidence/reports/FLOWERS102_FINAL_TEST_METHODS.md). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 02 — A different view can change the answer

**Purpose:** Give the audience a concrete reason to care about image inputs.

**Content:** E02/T013 full photograph and close crop have different saved top labels. This motivates testing; it is not a successful disease correction.

**Visual direction:** Large original/submitted-crop pair with a single relationship line and the actual recorded labels. Keep scope visible; no manufactured saliency.

**Budget:** 48 seconds / up to 88 narration words.

**Sources:** [tomato_regions](evidence/frozen-source-data/tomato_regions/records.json). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 03 — Our research question

**Purpose:** State the question the whole presentation will answer.

**Content:** Can compact recognition benefit from better use of its views and teacher guidance, and how should we test that benefit? The question has input, training and evaluation parts.

**Visual direction:** A single image-to-student schematic with two clearly separated intervention points: input at inference and guidance at training.

**Budget:** 54 seconds / up to 99 narration words.

**Sources:** [flowers_methods](evidence/reports/FLOWERS102_FINAL_TEST_METHODS.md), [tomato_regions](evidence/frozen-source-data/tomato_regions/records.json). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 04 — Tomato and Flowers answer different questions

**Purpose:** Explain why both tasks appear without implying pooled performance.

**Content:** Tomato is the application/diagnostic setting; Flowers is the controlled species-recognition benchmark. Dataset results do not transfer automatically.

**Visual direction:** Two authentic photographs anchor two research roles. A shared Compact concept connects them; no shared leaderboard.

**Budget:** 60 seconds / up to 110 narration words.

**Sources:** [tomato_historical](evidence/frozen-source-data/tomato_historical/summary.json), [flowers_official](evidence/frozen-source-data/flowers/canonical_test_analysis.json). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 05 — Inside the compact recognizer

**Purpose:** Make ten-view inference understandable.

**Content:** One overview and nine details share an encoder. Overview and pooled-detail branches form the final answer. Teacher execution is not part of student deployment.

**Visual direction:** One horizontal architecture illustration with a real historical Flowers contact strip and a clearly labelled schematic flow. Avoid ten independent teacher-vote depiction.

**Budget:** 60 seconds / up to 110 narration words.

**Sources:** [flowers_methods](evidence/reports/FLOWERS102_FINAL_TEST_METHODS.md), [historical_captures](evidence/frozen-source-data/flowers/retained_response_example.json). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 06 — The Tomato comparison

**Purpose:** Define the historical comparison before showing a strong score.

**Content:** 138 exposed development photos: 14 Early blight, 101 Late blight and 23 Leaf mold. Compact and Qwen A43 used different pipelines, so this compares retained pipelines rather than isolating architecture.

**Visual direction:** A clean cohort/support visual and two named pipelines with the same photo identity anchor. Keep development exposure and pipeline difference on-screen.

**Budget:** 60 seconds / up to 110 narration words.

**Sources:** [tomato_historical](evidence/frozen-source-data/tomato_historical/summary.json). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 07 — Compact performs better on this retained cohort

**Purpose:** Show the historical result and paired gains/harms together.

**Content:** 133/138 versus121/138. Paired outcomes119 both correct,14 Compact only,2 Qwen only,3 neither. This is not independent field accuracy.

**Visual direction:** Large paired correct-count numerals and one proportional four-outcome strip, labelled with all four counts. No universal-winner trophy.

**Budget:** 60 seconds / up to 110 narration words.

**Sources:** [tomato_historical](evidence/frozen-source-data/tomato_historical/summary.json). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 08 — The public-photo check reveals limits

**Purpose:** Show why the high retained score is not deployment proof.

**Content:** 5/10 correct in a small public screen. Late blight4/7, Early blight1/1, community-labelled Leaf mold0/2. Small purposive groups and source labels limit inference.

**Visual direction:** Authentic public images with one clear correct/total display and class counts. Use a representative failure with its exact ID, not a decorative successful example.

**Budget:** 60 seconds / up to 110 narration words.

**Sources:** [tomato_public](evidence/frozen-source-data/tomato_public/summary.json). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 09 — A stronger teacher during training

**Purpose:** Introduce distillation and the practical deployment distinction.

**Content:** Frozen DINOv2 plus a Flowers head supplies training guidance. The same Compact student is used at deployment without that teacher. DINOv2 is vision-only, not the Tomato Qwen VLM.

**Visual direction:** Training lane shows teacher and student; deployment lane keeps only the student. A clear boundary explains what is removed without inventing a latency claim.

**Budget:** 48 seconds / up to 88 narration words.

**Sources:** [flowers_methods](evidence/reports/FLOWERS102_FINAL_TEST_METHODS.md), [dino_history](evidence/reports/FLOWERS102_DINOV2_FINDINGS.md). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 10 — What changes between ordinary and view-matched teaching

**Purpose:** Show the actual intervention instead of duplicate pictures.

**Content:** A retains supervised learning and global teacher guidance. B adds a matching target for each of the ten views. The student inputs and inference architecture stay fixed.

**Visual direction:** One set of student inputs, a persistent global supervision edge and ten added matched-view edges in lilac. The changed connections carry the explanation.

**Budget:** 42 seconds / up to 77 narration words.

**Sources:** [flowers_methods](evidence/reports/FLOWERS102_FINAL_TEST_METHODS.md), [historical_captures](evidence/frozen-source-data/flowers/retained_response_example.json). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 11 — A controlled final comparison

**Purpose:** Make the comparison credible and explain the main metric.

**Content:** 1,020 train;1,020 validation for selection;6,149 official test.102 unequal-support classes;3 fitted seeds. Macro recall gives each class equal weight; it is not overall accuracy.

**Visual direction:** Split diagram with a lock at selected checkpoints and an equal-class-weight pictogram. Separate previous training from frozen test evaluation.

**Budget:** 60 seconds / up to 110 narration words.

**Sources:** [flowers_methods](evidence/reports/FLOWERS102_FINAL_TEST_METHODS.md), [flowers_official](evidence/frozen-source-data/flowers/canonical_test_analysis.json). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 12 — View-matched teaching improves macro recall

**Purpose:** Deliver the main measurable result.

**Content:** A86.82%, B91.21%, B−A+4.40pp.98.75% conditional interval[+3.6805,+5.1030]pp. All6,149 official-test photos,102 classes,three seeds.

**Visual direction:** Large arm means, one paired common-axis comparison and the interval next to the delta. Strong hierarchy, restrained annotations, no animated or invented number progression.

**Budget:** 54 seconds / up to 99 narration words.

**Sources:** [flowers_official](evidence/frozen-source-data/flowers/canonical_test_analysis.json). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 13 — The direction holds in all three fitted seeds

**Purpose:** Show the headline is not a handpicked seed.

**Content:** Plot all three A/B seed pairs from the exact CSV. Preserve each pair's values and the common axis; three models are not thousands of independent trials.

**Visual direction:** Three aligned dumbbells with direct labels17/29/43 and exact endpoints. A small note says conditional on these fitted models.

**Budget:** 54 seconds / up to 99 narration words.

**Sources:** [flowers_official](evidence/frozen-source-data/flowers/canonical_test_analysis.json). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 14 — Gains still come with regressions

**Purpose:** Make harms visible alongside improvement.

**Content:** B−A has1,182 corrections and417 regressions across three seed-photo sets, net765. Class outcomes86 gaining,11 zero-net,5 losing. These are not unique corrected photos.

**Visual direction:** One balanced gain/loss comparison with both counts prominent; optional class outcome strip. Do not use missing official-test photos as evidence thumbnails.

**Budget:** 48 seconds / up to 88 narration words.

**Sources:** [flowers_official](evidence/frozen-source-data/flowers/canonical_test_analysis.json), [flowers_classes](evidence/source-pins/fixed-class-source.json). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 15 — The relative term adds a smaller gain

**Purpose:** Separate the incremental result from the total benefit.

**Content:** C−B+0.4756pp;98.75% interval[+0.1001,+0.8439]pp. C mean91.69%. This is a modest additional recipe effect, not the entire4.87pp C−A gain.

**Visual direction:** A tightly labelled interval comparison with zero visible, and a small recipe annotation showing the added relative term.

**Budget:** 42 seconds / up to 77 narration words.

**Sources:** [flowers_official](evidence/frozen-source-data/flowers/canonical_test_analysis.json), [flowers_methods](evidence/reports/FLOWERS102_FINAL_TEST_METHODS.md). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 16 — The pairing-specific explanation remains unresolved

**Purpose:** Explain the control without hiding it or declaring equivalence.

**Content:** C−D+0.1764pp;98.75% interval[−0.0692,+0.4194]pp. D disrupts the relative pairing but keeps matched-view supervision.

**Visual direction:** One zero-crossing interval, with a small schematic highlighting only the disrupted component. The negative/positive range and the uncertainty must be legible.

**Budget:** 42 seconds / up to 77 narration words.

**Sources:** [flowers_official](evidence/frozen-source-data/flowers/canonical_test_analysis.json), [flowers_methods](evidence/reports/FLOWERS102_FINAL_TEST_METHODS.md). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 17 — What the controlled study supports

**Purpose:** Summarize the positive finding and its boundary before follow-ups.

**Content:** Added view supervision improves recognition under this protocol. The relative term has a smaller benefit; the intended pairing mechanism remains uncertain. No universal-best or novelty claim.

**Visual direction:** A single decision/claim hierarchy: observed recipe gain, narrower incremental result, unresolved explanation. Avoid a second results dashboard.

**Budget:** 30 seconds / up to 55 narration words.

**Sources:** [flowers_official](evidence/frozen-source-data/flowers/canonical_test_analysis.json), [flowers_methods](evidence/reports/FLOWERS102_FINAL_TEST_METHODS.md). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 18 — The adaptive policy did not meet its benefit requirements

**Purpose:** Present the completed negative study proportionately.

**Content:** Separate exposed-validation study. Measurement, selection, fixed-recognition and cost requirements did not establish overall adaptive benefit. The tiny qualifying-interaction counts are not accuracy.

**Visual direction:** A clear extra-machinery-versus-demonstrated-benefit illustration with a concise negative finding. Reserve threshold arithmetic for backup27.

**Budget:** 30 seconds / up to 55 narration words.

**Sources:** [adaptive](evidence/reports/PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 19 — Follow-up studies changed the next decision

**Purpose:** Show that later experiments were considered honestly.

**Content:** Bridge VM/REL improved over Nested on exposed validation, with no established extra REL accuracy benefit. Feature-transfer F−C was−0.4575pp and did not earn promotion. Keep studies separate.

**Visual direction:** Two separated research decision lines with population labels: fixed-teaching supplement and feature-transfer test. No pooled performance axis.

**Budget:** 30 seconds / up to 55 narration words.

**Sources:** [bridge](evidence/reports/FLOWERS_BRIDGE_VM_REL_RESULTS_20261021.md), [feature_transfer](evidence/feature-transfer/feature-transfer-report.md). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 20 — What the team built

**Purpose:** Connect the experiments to a tangible research tool.

**Content:** A compact recognizer, input/score inspection, saved paired comparisons and traceable study records. Current demo usability is being redesigned; do not imply every new idea is implemented.

**Visual direction:** One actual interface/image reference and one simplified data-to-visible-result path. Label the source build; keep QA test counts out of the research headline.

**Budget:** 24 seconds / up to 44 narration words.

**Sources:** [demo_reference](reference/IMAGE_FIRST_EXPERT_PROMPT.md). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 21 — Why the demonstration is useful

**Purpose:** Give judges a clear question before operating the app.

**Content:** We will change an image view, observe a recorded response, and connect that behaviour to a controlled teaching comparison. A visible response is not proof of a correct diagnosis.

**Visual direction:** One large image and an obvious proposed action/result relationship. No navigation tour, quiz, review envelope or multi-step instructions.

**Budget:** 18 seconds / up to 33 narration words.

**Sources:** [tomato_regions](evidence/frozen-source-data/tomato_regions/records.json), [flowers_official](evidence/frozen-source-data/flowers/canonical_test_analysis.json), [demo_reference](reference/IMAGE_FIRST_EXPERT_PROMPT.md). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 22 — LeafLab in action

**Purpose:** Provide a calm transition/return screen for the five-minute app demonstration.

**Content:** Five minutes included in the total. Presenter operates; audience watches. Actual final demo or explicitly saved fallback only.

**Visual direction:** Minimal LeafLab/image anchor that can stay behind the app. The generated image is a slide concept, not a manufactured screenshot of a new feature.

**Budget:** 0 seconds / up to 0 narration words; plus300seconds for the complete demo, with its own maximum275spoken words.

**Sources:** [demo_reference](reference/IMAGE_FIRST_EXPERT_PROMPT.md). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 23 — Contribution and limits

**Purpose:** State what is actually contributed and what still needs work.

**Content:** Controlled implementation/evaluation and a usable research demonstration. Tomato reliability, pairing explanation, broad generalisation and some asset/runtime gaps remain open. Do not invent individual member contributions.

**Visual direction:** An evidence-to-usefulness composition with concise measured contribution and unresolved boundary. Use the limits to define next work, not a wall of caveats.

**Budget:** 42 seconds / up to 77 narration words.

**Sources:** [flowers_official](evidence/frozen-source-data/flowers/canonical_test_analysis.json), [tomato_public](evidence/frozen-source-data/tomato_public/summary.json), [feature_transfer](evidence/feature-transfer/feature-transfer-report.md). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 24 — Better teaching, the same compact recognizer

**Purpose:** End with an understandable finding and concrete next step.

**Content:** View-matched teaching improves macro recall by4.40pp in the official-test comparison. Teacher-free student inference is the practical design point; stronger Tomato evidence and a clearer image-first demo are next steps.

**Visual direction:** Return to the opening photo/student motif, one large4.40pp figure with its population, and one bounded next step. No new training gain claim.

**Budget:** 36 seconds / up to 66 narration words.

**Sources:** [flowers_official](evidence/frozen-source-data/flowers/canonical_test_analysis.json), [flowers_methods](evidence/reports/FLOWERS102_FINAL_TEST_METHODS.md), [tomato_public](evidence/frozen-source-data/tomato_public/summary.json). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 25 — All official-test arms and contrasts

**Purpose:** Answer detailed outcome questions without crowding the main story.

**Content:** All12 seed endpoints, four arm means, primary contrast intervals and paired counts are in the included CSV/source. Macro recall and accuracy remain separate.

**Visual direction:** Readable table/interval figure with direct labels; full data is also in the spec. If too dense, show the four means and contrasts, with seed table in notes.

**Budget:** 0 seconds / up to 0 narration words. Not spoken in the normal23minute route.

**Sources:** [flowers_official](evidence/frozen-source-data/flowers/canonical_test_analysis.json). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 26 — Training objectives and evaluation

**Purpose:** Answer how A/B/C/D differ and how the metrics are constructed.

**Content:** Use exact formulas/weights from methods, teacher at training only, mean-over-ten matching term, relative term and disruption, selected-checkpoint rule and conditional uncertainty.

**Visual direction:** One legible method diagram and exact equation block, with evaluation notes in the spec. Never decorate the formula or swap terms to simplify it incorrectly.

**Budget:** 0 seconds / up to 0 narration words. Not spoken in the normal23minute route.

**Sources:** [flowers_methods](evidence/reports/FLOWERS102_FINAL_TEST_METHODS.md). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 27 — Adaptive requirements and Bridge supplement

**Purpose:** Keep the negative gate details and supplementary comparison available.

**Content:** Adaptive qualifying counts1/756,0/1020,0/1020;20% each-stage and30distinct-anchor requirements. Separate Bridge N/VM/REL validation figures and interval definitions.

**Visual direction:** Separate panels only where the different studies demand separation. Clearly label qualifying episodes versus recognition and avoid shared-rate pooling.

**Budget:** 0 seconds / up to 0 narration words. Not spoken in the normal23minute route.

**Sources:** [adaptive](evidence/reports/PHASE_II_TEACHING_NORMALIZED_STUDY_RESULTS_20261020.md), [bridge](evidence/reports/FLOWERS_BRIDGE_VM_REL_RESULTS_20261021.md). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 28 — Feature-transfer experiment

**Purpose:** Answer what the latest training did and whether it improved the model.

**Content:** B/C/F/F_shuffle×3 seeds, exposed validation. F is B plus features. Primary F−C−0.457516pp,95% interval[−1.111111,+0.196078]; all seeds negative, no promotion.

**Visual direction:** Small faithful recipe diagram and interval across zero; include three seed direction markers from data if used. Not a new official-test result.

**Budget:** 0 seconds / up to 0 narration words. Not spoken in the normal23minute route.

**Sources:** [feature_transfer](evidence/feature-transfer/feature-transfer-report.md). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 29 — Tomato evidence and dataset limits

**Purpose:** Keep case provenance and all small-screen outcomes available.

**Content:** Historical138, public10 in7groups, crop2selectedcases/6responses, background12photos/36inputs/0flips. Each population answers a different question.

**Visual direction:** Cohort map plus exact public outcomes or case identifiers. Do not hide failures, claim unknown rejection or call traced outlines lesions.

**Budget:** 0 seconds / up to 0 narration words. Not spoken in the normal23minute route.

**Sources:** [tomato_historical](evidence/frozen-source-data/tomato_historical/summary.json), [tomato_public](evidence/frozen-source-data/tomato_public/summary.json), [tomato_regions](evidence/frozen-source-data/tomato_regions/records.json), [tomato_context](evidence/frozen-source-data/tomato_context/summary.json). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.

## 30 — Research record and references

**Purpose:** Give a concise route to the complete work and method attribution.

**Content:** 38catalogued historical stages plus later feature-transfer addendum. Group baseline/coverage/fusion, teacher/distillation, final evaluation, adaptive/bridge and application diagnostics without pooling their claims. Cite original methods.

**Visual direction:** Readable research-family map with a short bibliography; complete38-stage list and all report references live in the specification/notes, not tiny text on one slide.

**Budget:** 0 seconds / up to 0 narration words. Not spoken in the normal23minute route.

**Sources:** [research_catalogue](evidence/frozen-source-data/research_inventory.json), [flowers_methods](evidence/reports/FLOWERS102_FINAL_TEST_METHODS.md), [dino_history](evidence/reports/FLOWERS102_DINOV2_FINDINGS.md), [feature_transfer](evidence/feature-transfer/feature-transfer-report.md). Use EVIDENCE_INDEX.json for all supporting files. Follow the population/claim rules in03_RESEARCH_EVIDENCE_MAP.md.

**Expert adds:** exact on-slide copy, complete narration, source fields/plot data, layout dimensions, generation prompt and corrected image. Do not use this outline's word cap as the on-slide text allowance.
