# Code report: wake-word-cutoff

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_speaker_voice.py::test_the_wake_word_has_a_cutoff_of_090` |
| AC 2 | done | `tests/test_speaker_voice.py::test_one_wake_word_with_one_cutoff_serves_every_reaction` |
| AC 3 | done | `tests/test_speaker_voice.py::test_the_research_note_holds_the_measurements_behind_the_cutoff` |
| AC 4 | done | `tests/test_speaker_setup.py::test_the_guide_says_how_to_tune_the_wake_word` |
| AC 5 | done | `tests/test_speaker_setup.py::test_the_firmware_check_validates_the_wake_words_cutoff` |

## Verification

The phases' own test runs:

- Phase 1, before row 1.5: `uv run pytest tests/test_speaker_voice.py tests/test_speaker_setup.py -q`: 3 failed, 147 passed. The tests of rows 1.1, 1.2 and 1.4 failed on the missing `probability_cutoff`. The test of row 1.3 passed, since discovery had already written the research note.
- Phase 1, after row 1.5: the same command: 150 passed.
- Phase 2, before row 2.2: `uv run pytest tests/test_speaker_setup.py -q`: 1 failed (the test of row 2.1), 22 passed.
- Phase 2, after rows 2.2 and 2.3: the same command: 23 passed.

The plan's commands, run once after this report was written (the gate runs them itself):

- `uv run pytest tests/test_speaker_voice.py tests/test_speaker_setup.py tests/test_readme.py tests/test_dev_checks.py tests/esphome_yaml.py`
- `make check`

`make firmware-check` was not run: it is not among the commands this step may run. The test of AC 5 runs `scripts/firmware-check.sh` with a stand-in `uv`, so it shows which configuration the check hands to ESPHome, not that ESPHome accepts it. CI runs the real check on the pull request.

Nothing was compiled or flashed, and 0.90 was not tried on the speaker.

## Specs read outside the plan

A search of `docs/specs/` for `speaker.yaml`, `micro_wake_word`, "wake word", "Jarvis" and "probability" found lines in `follow-up-turn.spec.md`, `overview.spec.md`, `question-cases.spec.md`, `question-journal.spec.md`, `text-agent.spec.md`, `voice-hand-over.spec.md` and `voice-turn.spec.md`. The behaviour lines it showed say what follows once a wake word is reported or missing, and none states how sure the detector must be, so the change makes none of them false. The long Purpose lines it cut off were not read.

## Deviations

- None. The test of row 1.3 searches the research note's text, which the code step's own rules advise against; it is built as the plan says.
