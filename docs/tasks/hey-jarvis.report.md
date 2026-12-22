# Code report: hey-jarvis

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_speaker_voice.py::test_the_wake_word_is_hey_jarvis_detected_on_the_speaker` |
| AC 2 | done | `tests/test_speaker_voice.py::test_the_wake_word_on_a_ready_speaker_starts_a_turn` |
| AC 3 | done | `tests/test_speaker_voice.py::test_nothing_names_the_old_wake_word` |

## Verification

- `uv run pytest tests/test_speaker_voice.py`: 74 passed
- `test_nothing_names_the_old_wake_word` was seen to fail, naming `tests/test_speaker_voice.py`, while that file held the old name in a temporary comment, removed afterwards
- `uv run pytest`: run once through the gate's preview after this report was written
- `make check`: run once through the gate's preview after this report was written
- `make firmware-check` was not run: the plan does not list it and this step may not run it; CI runs it
- No board was flashed: whether the speaker hears "Hey Jarvis" is for the owner to check
- Specs read outside the plan's front matter, for behaviours the change could make false: `voice-turn.spec.md` (TURN-B1, TURN-B14, TURN-B32) and `voice-gateway.spec.md` (GATE-B13); none found

## Deviations

- None
