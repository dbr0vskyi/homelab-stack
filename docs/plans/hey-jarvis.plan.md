---
task: hey-jarvis
complexity: simple
status: completed
specs: [docs/specs/speaker-voice.spec.md]
---

# Plan: the wake word is "Hey Jarvis"

## 0. Hand-off

- Triage note: `docs/tasks/hey-jarvis.triage.md`. Discovery did not run, so there is no hand-off note.
- Specs read: `docs/specs/speaker-voice.spec.md`. No spec changes in this run.
- Also read: the task, the earlier code report `docs/tasks/hey-jarvis.report.md`, `tests/test_speaker_voice.py`, `tests/fake_device.py` (lines 180-204), `tests/test_stack.py` (lines 48-70, how a test lists tracked files), `pyproject.toml`, `Makefile` and `tempergraph.commands.json`.
- Where the work stands: an earlier visit of the code step in this run already put the new name into `firmware/speaker.yaml`, `tests/fake_device.py` and the tests of rows 1.1 and 1.2. The code step checks each of those rows against its file and marks it. Row 1.3, the test that no file names the old wake word, is the part still to write.
- Why this design: the change is a rename in the one firmware file and its tests. The absence half of AC 3 is a test over the files git tracks, so that CI keeps it true and build output and secrets stay out of the search.
- Assumptions of the triage note: A1 (no spec behaviour for the phrase) is R2, proved by row 1.2 alone. A2 (what the absence test reads) is row 1.3. A3 (the model is named alone, with no setting of the repository's own) is row 1.5. The note has no uncertainty rows.
- For the owner or CI: `make firmware-check` is not a command of `tempergraph.commands.json`; CI runs it. Whether a flashed board hears "Hey Jarvis" is checked by the owner.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | The speaker has one wake word model, `hey_jarvis`, started on boot, and its detection both starts a voice turn and stops an answer that is playing | SPK-B1, SPK-B9, SPK-AC1, SPK-AC9 |
| R2 | AC 2 | A voice turn that the wake word starts, the one after an interruption included, reaches the gateway with the phrase "Hey Jarvis" | SPK-B1, SPK-B11, SPK-AC1, SPK-AC11 |
| R3 | AC 3 | The header of `firmware/speaker.yaml` credits the model `hey_jarvis`, and no tracked file under `firmware/`, `tests/` or `src/` names the old wake word, in its contents or its path | SPK-B1, SPK-AC1 |

## 2. Phases

### Phase 1: The wake word

Goal: the speaker listens for "Hey Jarvis", and tests fail when it does not or when the old wake word is named in `firmware/`, `tests/` or `src/`.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 1.1 | test | R1, R3 | `tests/test_speaker_voice.py` | SPK-AC1 | `test_the_wake_word_is_hey_jarvis_detected_on_the_speaker`, commented `# SPK-AC1, AC 1, AC 3`, asserts that the models of `micro_wake_word` are exactly `["hey_jarvis"]`, that `stop_after_detection` is false, that it is started on boot and that the file holds `# - Wake word model hey_jarvis: Apache-2.0`. That the same detection stops an answer stays asserted by `test_the_wake_word_silences_an_answer_first` (`# SPK-AC9, AC 1`) | ✓ 2026-12-22 |
| 1.2 | test | R2 | `tests/test_speaker_voice.py` | AC 2 | `test_the_wake_word_on_a_ready_speaker_starts_a_turn`, commented `# SPK-AC1, AC 1, AC 2`, asserts that `device.starts()` is `["Hey Jarvis"]`; the tests of the turn after an interruption (`test_one_new_turn_starts_when_the_gateway_ends_the_old_one`, `test_a_silent_gateway_is_not_waited_for`, `test_the_amplifier_stays_off_until_the_next_answer`) assert the same list | ✓ 2026-12-22 |
| 1.3 | test | R3 | `tests/test_speaker_voice.py` | AC 3 | Add `test_nothing_names_the_old_wake_word`, commented `# AC 3`, after the test of row 1.1, and `import subprocess`. Set `old = "na" + "bu"`; no name, string or comment in the file spells the word whole. List the files with `subprocess.run(["git", "ls-files", "-z", "firmware", "tests", "src"], cwd=REPO_ROOT, capture_output=True, text=True, check=True)`, split on `"\0"` without the empty last item. Assert that `firmware/speaker.yaml` is in the list, so that an empty search cannot pass. Assert that the list of paths where `old in path.lower()` or `old.encode() in (REPO_ROOT / path).read_bytes().lower()` is `[]`, so that a failure names the files | ✓ 2026-12-22 |
| 1.4 | chore | R2, R3 | `tests/fake_device.py` | | The default `phrase` of `FakeDevice.wake` is `"Hey Jarvis"`; the type of the signature stays, and no test pins another default | ✓ 2026-12-22 |
| 1.5 | code | R1, R2, R3 | `firmware/speaker.yaml` | | The header credit reads `# - Wake word model hey_jarvis: Apache-2.0, Open Home Foundation, by Kevin Ahrendt`; `micro_wake_word.models` is the one entry `- model: hey_jarvis` with no cutoff or memory setting; the `voice_assistant.start` of the script `start_wake_turn` sends `wake_word: "Hey Jarvis"` | ✓ 2026-12-22 |

## 3. Verification

- `uv run pytest`
- `make check`

`uv run pytest` runs the whole suite, so every test that reads `firmware/speaker.yaml` or uses the fake device is run.

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_speaker_voice.py` | `uv run pytest` |
| AC 2 | `tests/test_speaker_voice.py` | `uv run pytest` |
| AC 3 | `tests/test_speaker_voice.py` | `uv run pytest` |

## 4. Docs to update

- None: the spec, the speaker guide and `CHANGELOG.md` already say "Hey Jarvis", and finished plans, notes, reports, reviews and research notes stay as records.
