# Code report: hey-jarvis

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_speaker_voice.py::test_the_wake_word_is_hey_jarvis_detected_on_the_speaker` |
| AC 2 | done | `tests/test_speaker_voice.py::test_the_wake_word_on_a_ready_speaker_starts_a_turn` |
| AC 3 | done | `tests/test_speaker_voice.py::test_the_wake_word_is_hey_jarvis_detected_on_the_speaker` |

## Verification

- `uv run pytest tests/test_speaker_voice.py`: before the firmware change, 6 tests failed on the old model and phrase; after it, 73 passed
- `uv run pytest`: the note's command, run once through the gate's preview after this report was written
- A case-insensitive search for the old wake word's `nabu` in `firmware/`, `tests/` and `src/` found nothing
- `uv run ruff check` and `uv run ruff format --check` on the two changed test files: passed
- `make firmware-check` was not run: the note does not list it and this step may not run it; CI runs it
- No board was flashed: whether the speaker hears "Hey Jarvis" is for the owner to check
- Specs read for behaviours the change could make false: `speaker-voice.spec.md`, `voice-gateway.spec.md` and `voice-turn.spec.md`; none found

## Deviations

- None
