# Code report: wake-word-cutoff

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_speaker_voice.py::test_the_wake_word_has_a_cutoff_of_090` |
| AC 2 | done | `tests/test_speaker_voice.py::test_one_wake_word_with_one_cutoff_serves_every_reaction` |
| AC 3 | done | No test, because criterion 3 asks what the research note `docs/research/wake-word-cutoff.rsrch.md` holds, the note itself meets it, and a test that repeats its text would prove nothing about the speaker. |
| AC 4 | done | `tests/test_speaker_setup.py::test_the_guide_says_how_to_tune_the_wake_word` |
| AC 5 | done | `tests/test_speaker_setup.py::test_the_firmware_check_validates_the_wake_words_cutoff` |

## Verification

### AC 5

The proof of criterion 5 is the operator's, who ran these outside the run:

- `make firmware-check` on commit `1a974ea` exited 0 with `Configuration is valid!`.
- The firmware was also compiled from that commit, not flashed. The generated code gives the model a cutoff of 229 of 255 over 5 values.

This step ran neither. When this visit started, `git diff 1a974ea HEAD --stat` listed only the plan and this report, so the firmware configuration was the one the operator checked. The test named in the AC 5 row runs `scripts/firmware-check.sh` with a stand-in `uv`: it shows which configuration the check hands to ESPHome, not that ESPHome accepts it.

### Test runs of the phases

- Phase 1, before row 1.5: `uv run pytest tests/test_speaker_voice.py tests/test_speaker_setup.py -q`: 3 failed, 147 passed. The tests of rows 1.1, 1.2 and 1.4 failed on the missing `probability_cutoff`.
- Phase 1, after row 1.5: the same command: 150 passed.
- Phase 2, before row 2.2: `uv run pytest tests/test_speaker_setup.py -q`: 1 failed (the test of row 2.1), 22 passed.
- Phase 2, after rows 2.2 and 2.3: the same command: 23 passed.
- After the test of row 1.3 was removed: `uv run pytest tests/test_speaker_voice.py -q`: 127 passed.

### The plan's commands

Run once after this report was written (the gate runs them itself):

- `uv run pytest tests/test_speaker_voice.py tests/test_speaker_setup.py tests/test_readme.py tests/test_dev_checks.py tests/esphome_yaml.py`
- `make check`

0.90 was not tried on the speaker.

## Specs read outside the plan

A search of `docs/specs/` for `speaker.yaml`, `micro_wake_word`, "wake word", "Jarvis", "probability", "cutoff", the speaker guide and `CHANGELOG` found lines in `follow-up-turn.spec.md`, `overview.spec.md`, `question-cases.spec.md`, `question-journal.spec.md`, `text-agent.spec.md`, `voice-hand-over.spec.md` and `voice-turn.spec.md`, beside the specs the plan names. Their matching behaviour lines and the matching Purpose lines say what follows once a wake word is reported or missing, and none states how sure the detector must be, so the change makes none of them false.

## Deviations

- Row 1.3: its test, `test_the_research_note_holds_the_measurements_behind_the_cutoff`, was removed on the operator's instruction, because a test that repeats a document's text proves nothing about the speaker. The row keeps its mark from the visit that built it, although its change is no longer in `tests/test_speaker_voice.py`. The plan's proof table still names that file for AC 3.
- Two tests that stay in `tests/test_speaker_voice.py` carry the comment `AC 3` from an earlier task. They are about the wake word's name and do not prove this task's criterion 3.
