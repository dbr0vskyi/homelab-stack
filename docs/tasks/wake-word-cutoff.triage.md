# Triage: wake-word-cutoff

## Task

Source: `docs/tasks/wake-word-cutoff.task.md` ("Hey Jarvis" is heard more often). The speaker's wake word cutoff goes from the model's own 0.97 to 0.90, the measurements behind the choice become a research note, and the speaker guide says how to tune the value. The task file holds the measurement tables and the method; the research note takes them from there.

## Acceptance criteria

1. The firmware's configuration sets the cutoff of "Hey Jarvis" to 0.90 and keeps the model and its 5 values, and a test reads this from `firmware/speaker.yaml`.
2. The same wake word with the same cutoff starts a turn and stops a playing answer.
3. A research note holds the tables above, the method, the choice and its limits, and says that the new cutoff was not measured on the speaker.
4. The speaker guide says which value to change, and in which direction, when the speaker wakes by itself or misses the phrase.
5. `make firmware-check` accepts the configuration.

## Intent

- Goal: the speaker hears "Hey Jarvis" more often without waking by itself much more often, and whoever runs it can tune that balance and see what the choice rests on
- In scope: `probability_cutoff` of 0.90 for the `hey_jarvis` model in `firmware/speaker.yaml`, with a short comment that says why and points to the research note; a test of it; a research note in `docs/research/`; one or two sentences in `docs/speaker-guide.md` on which value to change, in which direction, and that the speaker has to be flashed again
- Out of scope: another wake word model or another number of averaged values; a separate cutoff for stopping an answer; a change in `src/`, a new dependency or other firmware behaviour; the tools of the offline comparison in the repository; a setting that changes the cutoff without flashing; compiling, flashing or any claim of a result for 0.90 on the speaker; any change to `tests/test_trams_speed.py` or the tram code
- Assumptions:
  - A1: the measurements in the task are correct as given and are not repeated by the run. If wrong: the research note records wrong numbers and 0.90 may be the wrong choice
  - A2: the false alarms measured offline are enough to accept 0.90 while the speaker plays its own answer and while it records a follow-up turn too, where no measurement was made. If wrong: the speaker stops its own answers or takes over follow-up turns more often, and the value is raised and flashed again
  - A3: the voice names of the computer voices (the task quotes one) are product names and no personal data, so the research note may hold them. If wrong: the name is removed from the public repository's note and history
  - A4: the task's limit that `tests/test_trams_speed.py` can fail on a busy machine means such a failure is no defect of this change. If wrong: a real regression is passed over, though no tram code changes

## Existing documents

- `docs/specs/speaker-voice.spec.md`: the wake word starts a voice turn (SPK-B1), stops a playing answer (SPK-B9) and takes over a follow-up turn (SPK-B31); says nothing about how sure the detector must be
- `docs/specs/speaker-setup.spec.md`: what the speaker guide says (SPS-B14 to SPS-B23); nothing about tuning the wake word
- `docs/specs/dev-checks.spec.md`: `make firmware-check` validates the configuration with the pinned ESPHome and compiles nothing (DEV-B10, DEV-AC10)
- `docs/speaker-guide.md`: section "Using the speaker" describes "Hey Jarvis"; "Checks on the board" holds the tuning advice for other firmware values
- `docs/plans/hey-jarvis.plan.md`: the earlier change to this wake word; its row 1.5 set the model entry with no cutoff or memory setting

## Uncertainties

- U1 limits: criterion 1 asks that a test read "its 5 values" from `firmware/speaker.yaml`, where the file sets no number of values today. Does the test assert that the file does not override the model's number, or does the file state 5, and does the pinned ESPHome keep the model's 5 when only the cutoff is set? Detail of the configuration and its test; the behaviour is the same either way. Route: plan
- U2 scope: does the change also get an entry in `CHANGELOG.md`, which already tells of the wake word? Detail of the documents changed. Route: plan

## Gaps

- G1 spec update: how sure the speaker's detector must be that it heard the wake word (the average of its last 5 values over a cutoff of 0.90), which holds alike for starting a voice turn, stopping a playing answer and taking over a follow-up turn. The mechanism is owned by `docs/specs/speaker-voice.spec.md`. Searched `docs/specs/` for "cutoff", "probability", "sensitiv": no hit about the wake word. Findable
- G2 spec update: the speaker guide's advice on tuning the wake word (which value, which direction, flash again). The guide's content is owned by `docs/specs/speaker-setup.spec.md`. Searched it for "cutoff", "by itself", "Jarvis": only SPS-B19 and SPS-AC19, on talking on. Findable

## Owner decisions

None

## Route

- Deliver: code
- Route: discovery
