# Triage: hey-jarvis

## Task

`docs/tasks/hey-jarvis.task.md`: the speaker's wake word changes from "Okay Nabu" to "Hey Jarvis" in the firmware and its tests. This run came back to triage from the code step: the firmware and the tests already use the new name, but no test asserts the second half of criterion 3, that nothing in `firmware/`, `tests/` or `src/` names the old wake word.

## Acceptance criteria

1. The speaker has one wake word model, `hey_jarvis`, and no other. The same model starts a voice turn and stops an answer that is playing.
2. A voice turn that the wake word starts is sent to the gateway with the phrase "Hey Jarvis".
3. The header of `firmware/speaker.yaml` credits the model `hey_jarvis`, and nothing in `firmware/`, `tests/` or `src/` names the old wake word any more.

## Intent

- Goal: the owner says "Hey Jarvis" to the speaker and it listens, as the spec and the guide already say it does
- In scope: the change of the wake word in `firmware/speaker.yaml`, the tests and the fake device, and a test for each criterion, including one that fails when a file in `firmware/`, `tests/` or `src/` names the old wake word
- Out of scope: a second wake word or a choice between wake words; tuning the probability cutoff or the microphone gain; any change to `src/`, to the specs or to the speaker guide; the phrase `say` of a `speak` turn; finished plans, notes, reports, reviews and research notes, which stay as records
- Assumptions:
  - A1: the exact phrase of a wake-word turn needs no spec behaviour: the gateway only asks whether the phrase is `say` (`src/homespeaker/gateway/service.py`, lines 108-127), so criterion 2 is proved by a test alone. If wrong: a behaviour and a criterion for the phrase are added to `docs/specs/speaker-voice.spec.md`
  - A2: criterion 3 is carried whole by tests, its absence half too: a search made once by hand is not enough. The test looks for `nabu` in any letter case, in file contents and file names under `firmware/`, `tests/` and `src/`, and leaves out what git does not track (`firmware/.esphome/`, `firmware/secrets.yaml`, `__pycache__/`). The test is itself under `tests/`, so it builds the searched word from parts and no test or comment spells it. If wrong: the test reads too much or too little and its file list or pattern changes
  - A3: the model is named `hey_jarvis` alone, with no cutoff or memory setting of the repository's own; the task says the model comes from the same collection with the same cutoff. If wrong: the model entry needs a full source path or extra settings

## Existing documents

- `docs/specs/speaker-voice.spec.md`: already says "Hey Jarvis"; SPK-B1 and SPK-AC1 cover the start of a voice turn, SPK-B9 and SPK-AC9 the stopping of an answer. SPK-B12 states the phrase `say` of a `speak` turn and no spec states the phrase of a wake-word turn (A1)
- `docs/specs/voice-turn.spec.md`: TURN-B1 and TURN-B14 act on a wake word without naming one
- `docs/speaker-guide.md`: already says "Hey Jarvis" and credits `hey_jarvis`
- `docs/adr/voice-connection-between-gateway-and-speaker.adr.md`: the interruption by the wake word; names no model or phrase, and no criterion contradicts it

## Uncertainties

None

## Gaps

None

## Owner decisions

None

## Route

- Deliver: code
- Route: plan
