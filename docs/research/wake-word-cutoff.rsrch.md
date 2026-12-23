# What cutoff should "Hey Jarvis" have?

## Problem statement

The wake word model gives a probability that "Hey Jarvis" was said, and the speaker wakes when the average of the last values is over a cutoff. With the model's own cutoff a first test on the speaker heard the phrase 12 times out of 20. The unknown is which cutoff the firmware should set, and what a lower one costs in false alarms. SPK-B34 rests on the answer (gap G1).

## Sources consulted

| Source | Type | Where |
|---|---|---|
| Measurements on the speaker and offline, made by the operator on 23 December 2026 | other | `docs/tasks/wake-word-cutoff.task.md` |
| Manifest of the model `hey_jarvis` | maintainer | https://raw.githubusercontent.com/esphome/micro-wake-word-models/main/models/v2/hey_jarvis.json |
| ESPHome 2026.12.2, wake word component: configuration | code | https://raw.githubusercontent.com/esphome/esphome/2026.12.2/esphome/components/micro_wake_word/__init__.py |
| ESPHome 2026.12.2, wake word component: detection | code | https://raw.githubusercontent.com/esphome/esphome/2026.12.2/esphome/components/micro_wake_word/streaming_model.cpp |
| How a spoken turn reaches Claude | docs | `docs/specs/voice-turn.spec.md` (TURN-B5, TURN-B19) |

## Key findings

### F1 The model's own cutoff is 0.97, over the last 5 values `confirmed`

The manifest of `hey_jarvis` holds `"probability_cutoff": 0.97` and `"sliding_window_size": 5`. The operator states the same two values.

### F2 The configuration can set the cutoff alone `supported`

ESPHome takes each of `probability_cutoff` and `sliding_window_size` from the model's entry in the configuration when the key is there and from the manifest when it is not (`__init__.py`: `model_parameters.get(CONF_PROBABILITY_CUTOFF, manifest[KEY_MICRO][CONF_PROBABILITY_CUTOFF])`, and the same for the window). An entry that sets only the cutoff keeps the model's 5 values.

### F3 The average must be over the cutoff, which is kept in 255ths `supported`

The detection is `sum > this->probability_cutoff_ * this->sliding_window_size_` (`streaming_model.cpp`), and the cutoff is stored as `int(probability_cutoff * 255)` (`__init__.py`). The comparison is strict: 0.90 acts as 229 of 255, about 0.898, and 0.97 as 247 of 255, about 0.969.

### F4 On the speaker at 0.97 about 6 tries in 10 were heard `supported`

Six computer voices of a Mac, played by its loudspeaker near the speaker, said 20 phrases: 12 were heard. With the misses repeated and three more tries, 39 in all:

| Mac's volume | Heard |
|---|---|
| 25 | 2 of 10 |
| 35 | 10 of 13 |
| 45 | 11 of 14 |
| 55 | 1 of 2 |

The second round held mostly phrases that had failed before, so these numbers are a little low. One voice ("Daniel") failed 6 of 6 times at normal and fast speed. Each time the phrase was heard, the average was 0.97 or more. 10.1 minutes of ordinary speech, with words such as "Travis" and "service", woke the speaker 0 times. "Okay Nabu" did nothing in 4 of 4.

### F5 Offline, a lower cutoff hears the phrase more often `supported`

Method: the firmware's model file (`hey_jarvis.tflite`, 52,272 bytes) in the Python packages pymicro-wakeword 2.5.0 and pymicro-features 2.0.2, fed with files, no sound played. As in the firmware, the average of 5 values is compared with the cutoff. "Hey Jarvis" in 17 computer voices at 3 speeds, in 10 simulated rooms with echo and noise, twice each: 1020 tries. The tools of this comparison are not in the repository.

Share of tries heard, in percent:

| Cutoff | 0.97 | 0.95 | 0.93 | 0.90 | 0.85 | 0.80 | 0.70 |
|---|---|---|---|---|---|---|---|
| all, 1020 | 59 | 63 | 64 | 68 | 70 | 72 | 76 |
| near, noise only, 510 | 69 | 72 | 74 | 79 | 82 | 84 | 87 |
| far, more echo, 306 | 58 | 63 | 65 | 68 | 70 | 72 | 75 |
| other speech in the background, 204 | 34 | 38 | 39 | 40 | 42 | 45 | 50 |

From 0.97 to 0.90 the tries heard rise from 598 to 691, 9.1 points more; resampling the voices gives 5 to 13 points. At 0.93 they are 657 and at 0.85 718. The gain is in some voices only: 8 of the 17 were at 75 percent or more before, and one was never heard at any cutoff down to 0.70.

### F6 A lower cutoff wakes more often without the phrase `supported`

The same voices read text that does not hold the name (this repository's documents) in one simulated room, and 30 short sentences made to sound like the phrase, each in the 17 voices, 510 in all. False alarms:

| Cutoff | 0.97 | 0.95 | 0.93 | 0.90 | 0.85 | 0.80 | 0.70 |
|---|---|---|---|---|---|---|---|
| text without the name, 18.99 hours | 1 | 1 | 1 | 2 | 4 | 4 | 7 |
| sentences that sound like the phrase, 0.32 hours | 5 | 7 | 7 | 7 | 7 | 8 | 10 |

From 0.97 to 0.80, all the alarms of the sentences came from three of the 30 sentences, such as "They jar this in autumn."

### F7 The detector hears after long text, and mostly not inside a sentence `supported`

Right after 4 different texts, 5 voices were heard 40 times out of 40. In the middle of a sentence the phrase is mostly not heard ("He said hey Jarvis to the speaker"), which is how the model was made and is no fault.

### F8 A false alarm sends the room's words to Claude `confirmed`

After the wake word the speaker records what is said, and the words written from that recording go to the text agent, a Claude model, as text; no audio leaves the home server's computer (TURN-B5, TURN-B19).

### F9 On the speaker at 0.90 the same 20 phrases were heard 18 times `supported`

The 20 phrases of F4 at the same volumes, in the same room on the same day, with the firmware at 0.90: 18 were heard, 12 before. By the Mac's volume: 6 of 7 at 25, 6 of 7 at 35 and 6 of 6 at 45. Both misses were the voice "Daniel", heard in 2 of its 4 tries. Of the 18, 14 were detected at an average under 0.97. In 28 conversations at volume 40 the phrase was heard in 28 of 30 tries, again with "Daniel" missed twice, and said over the speaker's own answer it was heard 10 times out of 10. 7.3 minutes of ordinary speech woke the speaker 0 times, and so did its own answers.

## Conclusions

1. The cutoff is 0.90, over the model's own 5 values (F1, F2). From 0.93 to 0.90 the share heard rises by about 3 points (657 to 691 tries) for one more false alarm in 19 hours; from 0.90 to 0.85 the false alarms in 19 hours of text double, from 2 to 4, while the share heard rises by less than 3 points (F5, F6).
2. A false alarm costs more than a miss (F8), so the cutoff stops at 0.90 and does not go lower for the few tries it would gain.
3. The numbers compare cutoffs and say little in absolute terms: computer voices and a simulated room are no people in a real one. The false alarms are few, so the difference between 1 and 2 may be chance.
4. On the speaker 0.90 hears more than 0.97 did, without a false alarm in a short test (F4, F9). These are computer voices too: the owner's own voice from the usual place decides, and the value is easy to change: `probability_cutoff` of the model in `firmware/speaker.yaml`, which takes effect when the speaker is flashed again.

## Open questions

- How often the speaker hears its owner's voice at 0.90 from the usual place: to be measured on the speaker.
- How often it wakes by itself at 0.90 in its own room over days: the test on the speaker lasted minutes (F9).
