# LeafLab demo and presentation update

2 November 2026

## Open the demo

On the presentation computer, open **http://127.0.0.1:53800/demo** while the existing LeafLab local service is running. Tomato opens first. Your older browser work and saved results have been kept.

This ZIP contains the presentation and speaking materials. It is **not a standalone copy of the model runtime or the entire application**. Do not expect the localhost link to work on another computer without the existing LeafLab setup.

## Start with these files

1. Open `LeafLab_Updated_Editable_50_Slides_2026-11-02.pptx` in desktop PowerPoint.
2. Give each speaker their numbered `Speaking_Script` file.
3. Rehearse the `LeafLab_Demo_Operator_Route_2026-11-02.md` together.

The deck keeps the expert's editable Flowers theme, 44 main slides and six hidden Q&A slides. The hidden slides are backups, not deleted material. The planned talk is 23 minutes including a five-minute demonstration and one minute for handovers. Actual speaking time still needs a team rehearsal.

The included `fonts` folder contains the expert's original Instrument Serif and Instrument Sans files and licenses. If they are already installed, no reinstall is needed. Otherwise, install them and restart PowerPoint before judging the layout. Photographs remain separate picture objects; text, tables, chart and method diagrams remain editable.

## One connected operating sequence

**Tomato:** run a whole photograph, edit a crop and run the crop. The result appears beside the exact completed input. A new drawing is a draft until explicitly run.

**Flowers:** identify A17 and B17, change the image with an image tool, then run a missing input or load its exact completed response. Follow that response into **Compare changes** and **Inside the answer**. Response Reel plays completed inputs without running the models again.

**Whole Flowers study:** open the aggregate comparison, include corrections and regressions, then return to the same image. Resume the slides at slide 42.

Use the original controls beside the image. Plain instructions and status text are not extra buttons. Changing an image, selecting a capture or navigating does not silently run inference.

## What runs

- Tomato Compact: the existing fixed three-disease recognizer, using local CPU inference.
- Flowers A17 and B17: separately trained compact students with the same architecture and seed. A17 uses ordinary teaching; B17 adds view-matched teaching. Each submitted Flowers input goes to both.
- DINOv2: a training teacher, not a model running in this demo.
- Qwen: a historical saved Tomato comparison, not live inference here.

Run, exact saved loading, image editing and branch-score arithmetic remain distinct. The inspection tools show actual submitted/captured inputs and outputs; they do not establish a causal explanation of a prediction.

## Interpretation and practical limits

Tomato has no validated healthy/background rejection class. It can choose a disease even for an unsuitable crop. Whole-image labels are not verified crop labels, and the scores are not calibrated diagnostic confidence.

The Flowers result of 86.82% versus 91.21% mean macro recall belongs to the complete three-seed study. It is not the accuracy of whichever picture is open in the demo. Training-reference images, selected illustrations and local uploads must keep their own source labels and limitations.

No training or GPU rental was used for this update. Keep failures and unfavorable examples visible. If a request is uncertain, use Recover rather than submitting it again. If a run is unavailable, announce saved playback and load a response for the exact input.

## Before the talk

The updated app was exercised in a real browser, and the final deck was opened and rendered in desktop PowerPoint. The remaining checks are yours: rehearse the complete handover once, enter your names, and check readable size on the actual projector. Software checks do not replace those checks.

Keep the source attribution and research boundaries in the slides and scripts. This private educational handoff does not grant new public redistribution rights for photographs or research assets.
