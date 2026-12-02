# The five-minute operated demo

Open <http://127.0.0.1:59043/presenter/> for the readable presentation-aligned
saved entry. [Current verification and boundaries](READABLE_COHERENT_DEMO_QA_20261030.md).
The prior 53203 entry is preserved, not silently replaced in a user tab.

This follows slide41 of the final fifty-slide deck. Start the clock with its
short introduction. The audience watches the presenter operate images; it does
not need to learn the full evidence explorer. The app keeps the same saved
results and photographs. No model or training runs during this route.

## 0:00–0:45 — Tomato: one photograph, three labels

Show the original leaf photograph. Point to Early blight, Late blight and Leaf
mold in the result panel. Compare the returned category with the whole-photo
source label. Do not call the score diagnostic confidence.

Say: “This is the practical application: a small model reads a leaf photograph
and ranks three supported categories. Here the returned answer disagrees with
the source label. The model has no healthy or unknown option.”

## 0:45–1:30 — Change the recorded input

Choose the close crop, then whole/wider if useful. The actual selected pixels,
label and complete three-class vector should change together. Keep the source
and crop-truth distinction visible. The close result is a near tie (Late blight
50.01%, Early blight 49.98%), not the earlier unrelated 92.20% background crop.

Say: “The weights stayed fixed. Changing the pixels changed Early blight to
Late blight. That is input sensitivity, not a verified correction: we do not
have an independent label for this crop.”

## 1:30–2:15 — Flowers: two differently taught students

Select photograph74 and reveal A17/B17. Point to the source label Passion
flower, A's hard-leaved pocket orchid and B's Passion flower. The source photo
is identical, while the fitted weights reflect different earlier guidance.

Say: “Now we keep the image and student architecture fixed. A already learned
from labels and a global teacher. B also learned from matching views. B gets
this example right, even with a lower raw top score. Scores are not correctness.”

## 2:15–3:30 — Pull apart the answer

Drag or click Whole, Nine details and Together. The image area and the two
recorded output vectors update together. Point to the ten actual input captures,
the pooled detail result and fixed half-and-half combination.

Say: “These are the actual inputs, not an attention animation. The nine details
have one pooled output. Watch how each branch changes the class competition.
Together shows the recorded equal combination. We are inspecting a completed
model, not adjusting weights until it wins.”

For74, B's final answer matches even though its detail winner is wrong; A's
details overturn its correct whole-view answer. Use the exact visible labels
and scores rather than predicting what a highlighted crop must mean.

## 3:30–4:15 — Keep a regression visible

Choose photograph4. A17 matches Passion flower while B17 returns Great
masterwort. Both remain visible and source-bound. It is as easy to show this
case as the correction. Optionally inspect its branches without changing the
selected source.

Say: “The improved recipe does not win every time. This is a regression, and
it belongs in the demonstration. We need the complete study to measure whether
the improvement outweighs these harms.”

## 4:15–5:00 — Show what supports the research claim

Open the complete A/B study, point to86.82% and91.21% mean macro recall and
the independently rounded+4.40percentage-point difference. Show1182 corrections
and417 regressions as seed–photo outcomes across all18447 paired decisions,
not18447 independent photographs. The evaluation has6149 photographs,102 classes
and three fitted seeds. Scroll inside the focus sheet to show the correction
and regression labels; do not shrink it to fit everything. Use its persistent
return to the same image, then resume slide42.

Say: “The gain comes from the complete evaluation, not these selected pictures.
We improved how this compact Flowers model learned, without deploying the
teacher. The pairing explanation and Tomato reliability still have limits.”

## Detours and recovery

Explore keeps the background, Decision lab, historical/public Tomato results,
class map, teaching, controls, adaptive, Bridge, methods and research records.
They are optional during this five-minute route. Use Return to this stop to
rejoin without implying a new experiment. A missing receipt remains unavailable;
never substitute another photograph's scores. Saved mode and fresh inference
stay distinct. Export source bindings if asked. Reduced motion preserves the
same state and numbers. Presenter notes are optional in the header. The main
page scrolls on shorter desktops so the text stays large. Finish early rather
than adding empty waits.

Human rehearsal, laptop resolution and physical projector checks remain. The
final PowerPoint/scripts, original preview and scientific results are unchanged
by this operator guide. No new training is needed to perform this demo.
