# Timing and speaker plan

## Working assumptions

The user specified about 30 slides, three members, 20–25 minutes total, 110 words/minute and five minutes of demo inside that total. They did not specify member names, a university template or whether Q&A consumes the slot. Use Member 1/2/3 as role labels, never invented personal contributions. Assume Q&A is separate for planning and flag this for the final rehearsal. If Q&A is included, shorten the talk rather than silently extending it.

The design recommendation is 24 main slides and six question-only backups. This avoids both cramming research into a fast slideshow and spending 30 minutes reading 30 slides. Generate concepts for all 30, but do not narrate backups in the normal route. No extra cover/thank-you page outside the count.

## Target: 23:00

| Presenter | Main slides | Narrative | Narrative words at 110/min | Other time | Total |
|---|---|---:|---:|---:|---:|
| Member 1 | 01–08: motivation, system, Tomato and limits | 7:00 | 770 | 0:20 pauses/handover | 7:20 |
| Member 2 | 09–17: teacher/student, controlled experiment and findings | 7:00 | 770 | 0:20 pauses/handover | 7:20 |
| Member 3 | 18–24: follow-ups, usefulness, demonstration and conclusion | 3:00 | 330 | 5:00 demo + 0:20 pauses | 8:20 |
| Total | 24 main slides | 17:00 | 1,870 | 6:00 | **23:00** |

The demo belongs to Member 3's allocated time, not to an uncounted fourth segment. Its commentary is at most about 275 words (2:30 at 110/min) to leave roughly 2:30 for pointer movement, visual attention, waiting and transitions. The entire script can therefore contain up to about 2,145 spoken words, but 1,870 of them belong to the slide narration and up to 275 to the demo. Do not divide all words by 110 and then add a second full demo.

Pause allocation is 20 seconds after slide 08, 20 seconds after slide 17, and 20 seconds split around the app/slide switch. These are planning buffers, not speech. Main slides average about 44 seconds of non-demo narration; their individual budgets are unequal.

The per-slide seconds and word caps are in SLIDE_PLAN.json and 02_SLIDE_STORYBOARD.md. The integer caps sum to 1,870. Shorter natural notes are preferable to padding; rehearse aloud because equations and percentages take longer to say than their written token count suggests. Count spoken number phrases, not just whitespace tokens.

## 20-minute cut and 25-minute ceiling

| Version | Slide narration | Words outside demo | Demo | Pauses | Total |
|---|---:|---:|---:|---:|---:|
| Short | 14:00 | 1,540 | 5:00 | 1:00 | 20:00 |
| Recommended | 17:00 | 1,870 | 5:00 | 1:00 | 23:00 |
| Maximum | 19:00 | 2,090 | 5:00 | 1:00 | 25:00 |

For the short version, remove 30 seconds of secondary explanation from each of slides 05, 06, 09, 11, 13 and 14 (three minutes, 330 words total). Keep the scope on slide 06, every regression count on slide 14, the main gain, the control uncertainty and the negative findings. Change those six slide word caps accordingly. Do not speak faster or skip disclosure of harms.

For the maximum version, add at most two minutes of helpful explanation across the existing main slides; do not automatically present six backups. If a live interruption uses that time, cut explanation instead. Do not depend on the audience operating the demo.

## Handover cues for the expert to polish

- Member 1 to Member 2: “The Tomato checks show why inputs and evaluation matter. We next tested whether changing the teaching helps the same small recognizer.”
- Member 2 to Member 3: “The main recipe improved recognition, but the control limits our explanation. Here is how the follow-up studies and demo make that distinction useful.”
- Member 3 after demo: reconnect to the measured research finding, the remaining limitation and one concrete next step.

These are suggested speaker roles, not a claim about who performed each historical experiment. Include an attribution question in the delivery gaps rather than inventing team biographies.
