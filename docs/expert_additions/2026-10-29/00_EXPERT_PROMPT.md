# Add useful image tools to the accepted LeafLab demo

The owner likes this version. Preserve it. Your task is to propose additions
that make its research easier to demonstrate and more useful, without erasing
working tools, changing the Flowers identity or restarting the whole design.

## The experience we want

The presenter operates photographs while judges watch. A visible action should
lead to a visible, understandable result. Someone seeing the screen for five
seconds should know the photograph, what changed and why the result matters.
Judges may know little about the project. Explain the purpose through what the
tool does, without requiring them to learn an evidence-review workflow.

We want a technically interesting research demonstration with striking effects
where they help follow the input and its response. We do not want another
dashboard, a sequence of slides disguised as tools, many buttons, compulsory
guessing, review queues or repeated inspection steps. A meaningful demonstration
can finish early. Do not fill five minutes with fake computation or long pauses.

## What now works

Tomato opens first. We can run an original with an existing frozen three-class
Compact model, freely draw/move a crop and run that exact new input. The original
result stays pinned. Returned pixels, bounds and all three raw scores stay bound
to that run. Own photographs also work.

Flowers compares two trained compact students on identical photograph bytes.
A17 learned from ordinary teacher-output distillation. B17 additionally learned
from guidance matched to each student view. The app runs the completed students
locally on CPU. The teacher and optimizer do not run during this comparison.
The supplied examples include both a correction and a regression. The complete
official-test study is one action away, with an exact return to the photograph.

Current input captures, all102 class scores, native JSON export, explicit saved
replay, interrupted-request recovery and earlier research tools are available.
Actual screenshots and six real request receipts are included. The standalone
package has saved replay and source, not the private model weights/runtime.

## The research your additions should illuminate

Tomato supplies a practical recognition problem and clear limitations. Its
historical Compact/Qwen pipeline comparison used138 exposed development photos
and different input pipelines. A separate small public-photo screen matched5/10
source labels. Free cropping demonstrates input sensitivity, not validated
diagnosis or proof of a better answer. A source label for the whole image is not
ground truth for every crop. Scores are uncalibrated and closed-set.

Flowers supplies the main controlled teaching comparison. The same compact
architecture achieved mean macro recall86.82% versus91.21% for B versus A, a
4.40-percentage-point gain on6,149 official-test photos and three fitted seeds.
There are1,182 corrections and417 regressions counted as seed-photo records,
not distinct independent photographs. The relative term adds a smaller gain.
Its disrupted-pair control leaves the pairing explanation unresolved. Adaptive
and feature-transfer follow-ups include negative results and remain available.
Flowers gains must never become claims of measured Tomato improvement.

## Scope is open, the current build is the starting point

Current features and safety caps describe what exists, not the ceiling for
your proposal. New algorithms, models, tools, datasets or training are allowed
as proposals when they create a clearer useful demonstration. State the actual
data and labels needed, baseline/control, expected runtime, GPU/RAM/storage,
cost and stopping rule. Separate observed outcomes from hoped-for improvements.
Do not start training or rent compute on our behalf.

Possible starting points, not required answers:

- A region-response explorer that shows how measured class scores change when
  specific pixels are removed or retained. If using perturbations, label them
  as sensitivity measurements rather than attention, lesions or explanations
  of the model's internal reasoning. Let the presenter manipulate the image.
- A photograph-condition testbench for a useful concrete question such as
  framing or lighting. Run actual inputs, expose failures and give a practical
  next action. Do not promise robustness or an improvement without evaluation.
- A ten-view instrument that visibly shows the measured overview/detail/fused
  outputs or actual ablations. Explain how this relates to training guidance.
  Never change weights or scores by moving a decorative slider.

You may recommend something stronger. Prefer one memorable capability to five
small effects. The existing free-crop and paired-student tools must remain.

## Deliverables

1. Review the working flow. Identify one genuine missing capability and what
   a judge would understand after seeing it demonstrated.
2. Propose three distinct additions. For each, give the presenter's image
   action, visible result, research purpose, whether it uses existing models
   or new work, and the main risk. Rank them and recommend one.
3. Produce a small connected prototype or precise action/result storyboard of
   the recommended addition in the existing Flowers theme. Do not rebuild the
   application into a different product. Use actual included assets/results;
   label any unimplemented model response as a proposal, never a measurement.
4. Give a short engineering plan, scientific validity checks and a simple
   presenter script fitting the whole talk. Start with the existing tools,
   add the strongest new moment and retain a counterexample.
5. If new training is justified, give a bounded experiment and resource/cost
   estimate before any execution. If existing results suffice, say so.

## Presentation fit

The talk has three members at approximately110 words/minute. The current
structure has34 main pages and six backups, with a recommended23-minute route:
17 minutes of slide narration, five minutes of demonstration including its
commentary, and one minute of handovers/buffer. Tomato is the practical opening;
Flowers is the separate controlled teaching experiment. The slides explain the
method. The demo should let us operate it and reveal something useful, rather
than repeat the slides. Suggestions for a better demo/slide transition are welcome.

## Nonnegotiable boundaries

Keep the current app and results. No forced replacement or invented success.
Keep Tomato and Flowers identities, populations and class maps separate. Use
original photographs for evidence. No generated disease examples masquerading
as real observations, fabricated saliency, fake result animation or hidden
regressions. No public redistribution or clinical/treatment claims. Source
photograph rights remain those of the original publishers.
