# The wake word is "Hey Jarvis"

The speaker starts listening when someone says "Okay Nabu". The owner wants "Hey Jarvis" instead.

`docs/specs/speaker-voice.spec.md` and `docs/speaker-guide.md` already say "Hey Jarvis": they were changed with this task, so no spec changes in the run. What is left is the firmware and its tests.

The model `hey_jarvis` comes from the same collection as `okay_nabu` (https://github.com/esphome/micro-wake-word-models, `models/v2/hey_jarvis.json`): version 2, the same author, the same licence (Apache-2.0) and the same probability cutoff of 0.97. It needs 22,860 bytes of working memory instead of 26,080.

In `firmware/speaker.yaml` the name stands in three places: the credit in the header, the model of `micro_wake_word`, and the phrase that `voice_assistant.start` sends to the gateway. In `tests/test_speaker_voice.py` and `tests/fake_device.py` the tests and the fake device use the old phrase. No program in `src/` depends on it: the gateway compares the phrase only with the one of a `say` turn.

Finished plans, triage notes, reports, reviews and research notes are records and stay as they are.

Acceptance criteria:

1. The speaker has one wake word model, `hey_jarvis`, and no other. The same model starts a voice turn and stops an answer that is playing.
2. A voice turn that the wake word starts is sent to the gateway with the phrase "Hey Jarvis".
3. The header of `firmware/speaker.yaml` credits the model `hey_jarvis`, and nothing in `firmware/`, `tests/` or `src/` names the old wake word any more.
