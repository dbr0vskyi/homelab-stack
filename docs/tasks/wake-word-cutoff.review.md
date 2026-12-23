# Review: wake-word-cutoff

## Findings

1. `docs/research/wake-word-cutoff.rsrch.md:80` not blocking: "below 0.90 the false alarms double while the share heard rises by less than 3 points" holds only for the step to 0.85. By the note's own tables, at 0.80 the share heard is 4 points over 0.90 and at 0.70 it is 8 points over, and the alarms of the sentences that sound like the phrase do not double at 0.85 (7 and 7).
2. `docs/research/wake-word-cutoff.rsrch.md:68` not blocking: line 61 speaks of 510 short sentences and this line of "the 30 sentences". The note does not say how the two relate (for example 30 sentences read by each of the 17 voices).
3. `docs/specs/speaker-voice.spec.md:250` not blocking: SPK-B34 says the average is over the cutoff of 0.90, but by finding F3 of the research note 0.90 is kept as 229 of 255, about 0.898, so an average between about 0.898 and 0.90 also wakes the speaker. The difference is very small.
4. `tests/test_speaker_setup.py:86` not blocking: the test name says the firmware check validates the cutoff, but the check runs with a stand-in `uv`, so the test shows only that the copy handed to the check holds the value. It would pass if ESPHome refused the key or the value. The acceptance by ESPHome rests on the `make firmware-check` job in CI.

## Examined


1. `firmware/speaker.yaml:414` the entry of `hey_jarvis` sets `probability_cutoff: 0.90` and no other key, so the model and its 5 values stay; `tests/test_speaker_voice.py:354` reads this from the file
2. `firmware/speaker.yaml:411` there is one wake word model with one cutoff, and `on_wake_word_detected` below it serves all reactions; `tests/test_speaker_voice.py:675` runs a turn start, a silenced answer and a follow-up takeover, with the wake word event simulated rather than the cutoff applied
3. `docs/research/wake-word-cutoff.rsrch.md:83` the note holds tables (lines 35, 50 and 63), the method (line 46), the choice and its limits (lines 80 to 83) and says 0.90 was not measured on the speaker; the tables were not compared with those of the task's own text, which this review did not open
4. `docs/speaker-guide.md:107` the guide says to raise `probability_cutoff` in `firmware/speaker.yaml` when the speaker wakes by itself, to lower it when it misses the phrase, and to flash again; `tests/test_speaker_setup.py:254` checks these words
5. `.github/workflows/ci.yml:41` CI runs `make firmware-check`; no command was run in this review, so acceptance of the configuration was not observed here
