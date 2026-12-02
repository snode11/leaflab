# Visual direction and image-generation rules

## Style, with room for the expert

Retain the Flowers identity: warm ivory (#F4F1E8), forest green (#204B3D), restrained lilac (#D9CEE8), terracotta (#B84E35) and dark ink. These are proposed art-direction tokens, not claims of exact current CSS. Included Instrument Serif/Sans and IBM Plex Mono files retain their licences; font names are reference targets for image generation. Large editorial headings and strong data numerals should feel coherent with LeafLab without copying app navigation or panels.

Create slides, not dashboard screenshots. Vary photo-led, explanatory diagram, paired comparison, single-result, failure-case and closing compositions. One dominant visual and one message per main slide. Avoid 30 identical two-column cards, excessive badges, needless section labels, tiny footnotes, decorative AI brains, holographic dashboards or fake controls. A large honest graph can be more impressive than effects.

Aim for 16:9 at 1920×1080 or better if the image tool supports it. Report actual dimensions. Titles roughly equivalent to 36–48pt, central results 64–100pt, body 24–28pt, footnotes at least18pt in a later 16:9 deck. Keep most slides below35–45 visible words, excluding necessary short labels/citations. Speaker notes hold the explanation. Do not reduce every label to illegibility to fit a requested sentence.

## Only image-generated slide concepts at this stage

Use a genuine image-generation tool for each slide composition and for corrections. Keep the exact generation/edit prompt and reference asset list for every image. Do not produce a PPTX/Google Slides/Canva file, screenshot programmatically rendered slides, or draw charts in code and describe the whole slide as image-generated.

Code may package files, build a simple viewer/contact sheet, count dimensions and verify outputs; it must not be the slide-rendering method. An image-only review PDF may collect the generated images but is optional. This commission is the art direction/specification stage before editable slides.

If your environment lacks an image-generation tool, state that limitation. Do not silently switch to a code-rendered deck or claim you generated the images.

## Science-safe visuals

- Use the supplied authentic photograph as an explicit reference where needed. In the spec, name the original file and its manifest hash. Never present a generated replacement as an actual experimental photograph.
- Image-generation outputs are design concepts. Even when a reference photo looks similar, they do not certify pixel preservation. The future deck must place the untouched source photograph from assets; generated concepts must not become substitute evidence.
- If a real official-test image is absent, use a clearly labelled layout placeholder or abstract class/result graphic. Do not fabricate a representative flower and label it an actual corrected test record.
- For charts, give the image generator the exact values/axis/units and verify labels and geometry afterward. Return the data table and rebuild specification alongside the image. Re-generate a wrong label or scale; list any unresolved defect.
- Generated confusion matrices, class thumbnails, feature/saliency maps, crop truth, teacher outputs and learning curves are forbidden unless an exact supplied source supports them. A schematic must say schematic.
- For B−A, use a common scale and readable endpoints. A labelled 84–94% detail axis is acceptable for paired points when accompanied by an honest scale cue; no unlabelled truncated bars suggesting a several-fold change. Interval slides must show the zero line.
- Graph colours identify methods consistently. Outcome colour is a separate encoding, never swapped to make every candidate look successful.
- Show all relevant arms/seeds in the backing spec. Show correction and regression counts together on the main comparison story.

## Suggested generation-prompt skeleton

“Create a single 16:9 research-presentation slide concept in LeafLab's warm-ivory, forest-green and restrained-lilac visual family. Main point: [one sentence]. Exact visible title: [text]. Composition: [dominant visual, hierarchy, whitespace]. Exact numeric labels and units: [source values]. Required scope label: [population]. Reference assets: [files, use/identity restrictions]. No UI cards/navigation. No additional statistics, text or biological claims. This is a generated design concept; actual research images will use the specified original assets in the future editable deck.”

The expert should improve the art direction, not mechanically reuse this prompt 30 times. Preserve the exact data and intended reading order while changing composition to fit each slide.

## Per-image review

Inspect every image at full size and at a simulated room-view size. Check reading order, title, method identity, percentage/pp units, decimal points, denominators, axis direction, negative signs, intervals, legends, case identity, population, source note, text clipping and spelling. Correct image defects through image generation, retain only final images plus concise edit history, and avoid flooding the delivery with every discarded large revision.
