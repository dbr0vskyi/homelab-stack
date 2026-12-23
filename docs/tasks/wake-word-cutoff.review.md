# Review: wake-word-cutoff

## Findings

1. `docs/research/wake-word-cutoff.rsrch.md:98` not blocking: "below 0.90 the false alarms double while the share heard rises by less than 3 points" holds only for the step to 0.85 and the text without the name. The note's own tables show 4 points more heard at 0.80 and 8 at 0.70, and the alarms of the look-alike sentences stay at 7 at 0.85. The conclusion should name 0.85.
2. `docs/research/wake-word-cutoff.rsrch.md:86` not blocking: "three of the 30 sentences" does not fit line 79, which speaks of "510 short sentences". The note does not say that these are 30 sentences in 17 voices, if that is what was done, so a reader cannot tell what the 0.32 hours of line 84 hold.
3. `tests/test_speaker_setup.py:86` not blocking: the test marked `AC 5` runs the firmware check with a stand-in `uv` that exits with the 0 the test passes in, so ESPHome never reads the configuration. It shows only that the check is handed a copy with the cutoff, and would still pass if ESPHome refused `probability_cutoff`. Its name and mark claim more than that; a real `make firmware-check` run (here or in CI) is what proves criterion 5.

## Examined


1. `firmware/speaker.yaml:414` the one model entry, `hey_jarvis`, sets `probability_cutoff: 0.90` and no window size, so the model's 5 values stay, as the note's F2 reports of ESPHome (ESPHome's source was not read here). `tests/test_speaker_voice.py:354` reads this from the file.
2. `firmware/speaker.yaml:416` one `on_wake_word_detected` of the one model interrupts playing speech, takes over a recording follow-up turn or goes on to start a turn. `tests/test_speaker_voice.py:675` runs the three paths and reads the single cutoff; the detection at the cutoff itself is ESPHome's and no test runs it.
3. `docs/research/wake-word-cutoff.rsrch.md:101` the note says 0.90 was not measured on the speaker; it holds the method (line 64), three tables (lines 53, 68, 81), the choice (line 98) and its limits (lines 100 to 107). The counts and shares agree with each other apart from findings 1 and 2. The tables were not compared with the task's own text, which is a note of the run that was not opened.
4. `docs/speaker-guide.md:107` names `probability_cutoff` in `firmware/speaker.yaml`, says raise it when the speaker wakes by itself and lower it when it misses the phrase, then compile and flash again.
5. `tests/test_speaker_setup.py:86` read the test and its stand-in (`tests/test_dev_checks.py`, `run_firmware_check`); no command was run in this review, so whether `make firmware-check` accepts the configuration was not observed (finding 3).
