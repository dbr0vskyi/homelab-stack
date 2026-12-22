# Review: hey-jarvis

## Findings

1. `docs/research/speaker-firmware-licences.rsrch.md:27` not blocking: the header of `firmware/speaker.yaml` now credits `hey_jarvis` to Kevin Ahrendt, but this note, which covers the licence and credit of the wake word model, records as read only `models/v2/okay_nabu.json` and names an author only for "Okay Nabu" (lines 5, 11, 27 and 31). No source recorded in the note supports the new author credit; reading the `hey_jarvis` manifest and recording it here would.
2. `tests/test_speaker_voice.py:80` not blocking: the new test permanently forbids the four letters of the old wake word, in any case and anywhere in a path or file under `firmware/`, `tests/` or `src/`. A later legitimate mention, such as the company name "Nabu Casa" behind ESPHome, or a longer word that contains those letters, would fail it with no wake word involved.

## Examined


1. `firmware/speaker.yaml:338` `hey_jarvis` is the only entry under `models`, with `stop_after_detection: false`; the one `on_wake_word_detected` handler (lines 340 to 360) runs `interrupt` while speech plays and `start_wake_turn` on a ready speaker. `tests/test_speaker_voice.py:282` asserts the model list, and the test at line 524 covers stopping an answer.
2. `firmware/speaker.yaml:404` `start_wake_turn` passes `wake_word: "Hey Jarvis"` to `voice_assistant.start`; `tests/test_speaker_voice.py:313` asserts that phrase for a wake word on a ready speaker, and lines 557, 574 and 598 assert it for the turn after an interruption. The gateway only compares the phrase with the `say` phrase (`src/homespeaker/gateway/service.py:120`).
3. `firmware/speaker.yaml:7` the header credits `hey_jarvis`; a case-insensitive search for the old name in `firmware/`, `tests/` and `src/` found no match. `tests/test_speaker_voice.py:286` asserts the credit line and the test at line 290 searches the tracked files.
