# "Hey Jarvis" is heard more often

In a first test with sound the speaker heard "Hey Jarvis" 12 times out of 20. The model reports a probability, and the firmware wakes when the average of its last 5 values is over a cutoff. The model's own cutoff is 0.97. This task lowers it to 0.90.

## What to build

`firmware/speaker.yaml` sets the wake word model's `probability_cutoff` to 0.90 itself, with a short comment that says why and points to the research note. Nothing else about the wake word changes: the same model, the same 5 values, and the same model stops an answer that is playing.

A research note in `docs/research/` holds the measurements below, how they were made and what they do not show. The speaker guide says in one or two sentences what to do when the speaker wakes by itself too often or misses the phrase too often: which value to change, in which direction, and that the speaker has to be flashed again.

## Measurements, made by the operator before this task

### On the speaker, 23 December 2026

Six computer voices of a Mac, played by its loudspeaker near the speaker, 20 phrases: 12 heard. With the misses repeated and three more tries, 39 in all, by the Mac's volume: 2 of 10 at 25, 10 of 13 at 35, 11 of 14 at 45, 1 of 2 at 55. The second round held mostly phrases that had failed before, so these numbers are a little low. One voice ("Daniel") failed 6 of 6 times at normal and fast speed. Each time the phrase was heard, the average was 0.97 or more.

10.1 minutes of ordinary speech, with words such as "Travis" and "service", woke it 0 times. "Okay Nabu" did nothing in 4 of 4.

### Offline, the same day

The same model file as in the firmware (`hey_jarvis.tflite`, 52,272 bytes) in the Python packages pymicro-wakeword 2.5.0 and pymicro-features 2.0.2, fed with files, no sound played. As in the firmware, the average of 5 values is compared with the cutoff.

"Hey Jarvis" in 17 computer voices at 3 speeds, in 10 simulated rooms with echo and noise, twice each, 1020 tries. Share of tries heard, in percent:

| Cutoff | 0.97 | 0.95 | 0.93 | 0.90 | 0.85 | 0.80 | 0.70 |
|---|---|---|---|---|---|---|---|
| all, 1020 | 59 | 63 | 64 | 68 | 70 | 72 | 76 |
| near, noise only, 510 | 69 | 72 | 74 | 79 | 82 | 84 | 87 |
| far, more echo, 306 | 58 | 63 | 65 | 68 | 70 | 72 | 75 |
| other speech in the background, 204 | 34 | 38 | 39 | 40 | 42 | 45 | 50 |

From 0.97 to 0.90 is 598 to 691 tries (0.93: 657, 0.85: 718), 9.1 points more; resampling the voices gives 5 to 13 points. The gain is in some voices only: 8 of the 17 were at 75 percent or more before, and one was never heard at any cutoff down to 0.70.

False alarms, with the same voices reading 19 hours of text that does not hold the name (this repository's documents), in one simulated room:

| Cutoff | 0.97 | 0.95 | 0.93 | 0.90 | 0.85 | 0.80 | 0.70 |
|---|---|---|---|---|---|---|---|
| in 18.99 hours | 1 | 1 | 1 | 2 | 4 | 4 | 7 |

510 short sentences made to sound like the phrase, 0.32 hours: 5, 7, 7, 7, 7, 8 and 10. All false alarms from 0.97 to 0.80 came from three of the 30 sentences, such as "They jar this in autumn."

The detector is not deaf in long texts: right after 4 different texts, 5 voices were heard 40 times out of 40. In the middle of a sentence the phrase is mostly not heard ("He said hey Jarvis to the speaker"), which is how the model was made and is no fault.

### Why 0.90

Between 0.93 and 0.90 the share heard rises by 3 points for one more false alarm in 19 hours. Below 0.90 the false alarms double while the share heard rises by less than 3 points. A false alarm costs more than a miss: the speaker then sends to Claude, as text, what is said in the room.

### What this does not show

Computer voices and a simulated room are no people in a real one. The absolute numbers say little; the comparison between cutoffs is what counts. The number of false alarms is small, so the difference between 1 and 2 may be chance. The owner's own voice from the usual place decides, and the value is easy to change.

## Limits

- No new dependency, no change in `src/`, and no other part of the firmware's behaviour changes.
- The tools of the offline comparison stay outside the repository; the note describes the method.
- `tests/test_trams_speed.py` can fail when the machine is busy. Neither it nor the tram code is changed.
- Nothing is flashed. The operator compiles the firmware and measures on the speaker afterwards; the documents do not claim a result for the new cutoff on the speaker.
- This repository is public: no names of networks, hosts, users or people, and no hint at where the home is.

## Acceptance criteria

1. The firmware's configuration sets the cutoff of "Hey Jarvis" to 0.90 and keeps the model and its 5 values, and a test reads this from `firmware/speaker.yaml`.
2. The same wake word with the same cutoff starts a turn and stops a playing answer.
3. A research note holds the tables above, the method, the choice and its limits, and says that the new cutoff was not measured on the speaker.
4. The speaker guide says which value to change, and in which direction, when the speaker wakes by itself or misses the phrase.
5. `make firmware-check` accepts the configuration.
