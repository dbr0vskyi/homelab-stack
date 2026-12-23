---
task: wake-word-cutoff
complexity: simple
status: completed
specs: [docs/specs/speaker-voice.spec.md, docs/specs/speaker-setup.spec.md, docs/specs/dev-checks.spec.md]
---

# Plan: a cutoff of 0.90 for "Hey Jarvis"

## 0. Hand-off

- Triage note: `docs/tasks/wake-word-cutoff.triage.md`. Discovery hand-off: `docs/tasks/wake-word-cutoff.handoff.md`.
- Specs read: `docs/specs/speaker-voice.spec.md` (SPK-B34), `docs/specs/speaker-setup.spec.md` (SPS-B24), `docs/specs/dev-checks.spec.md` (DEV-B10). Research note: `docs/research/wake-word-cutoff.rsrch.md`. The two speaker specs link no decision record, and a search of `docs/adr/` found none that states a cutoff.
- Opened beyond the reading list: the task file (the tables that row 1.3 checks); `tests/test_dev_checks.py` (the helper row 1.4 uses) and `tests/esphome_yaml.py`; `tests/test_readme.py` and `scripts/firmware-check.sh` (named under Reach); `Makefile` and `tempergraph.commands.json` (the commands); `docs/plans/hey-jarvis.plan.md` (how an earlier plan treated `make firmware-check`); other lines of `tests/test_speaker_voice.py` and `tests/test_speaker_setup.py` (the helpers the new tests call); searches of `tests/` for what reads the changed files; on the trip back from the code step, the code report and `.github/workflows/ci.yml` (where the real firmware check runs).
- Why this design: the change is one key and a comment on the one model entry, which already feeds all three reactions, so no logic changes. The entry sets no `sliding_window_size`, so ESPHome takes the model's 5 (research note F2). The guide points to the research note and names no value, so tuning the value does not make the guide stale.
- The research note is already written, by discovery. Row 1.3 keeps what criterion 3 asks of it.
- The firmware keeps the cutoff in 255ths, so the configured 0.90 acts as 229 of 255, about 0.898 (research note F3). Requirements and tests speak of the configured value; the scenarios of SPK-B34 (0.92 and 0.88) lie clear of that step.
- Criterion 5 is not proven inside the run. `make firmware-check` is not a command of `tempergraph.commands.json`, so neither the code step nor the gate can run it. Row 1.4 stands in a `uv` that exits 0: it shows that the configuration handed to `esphome config` holds the new entry, not that ESPHome accepts it. A test cannot show that: the real check installs ESPHome, and tests never touch the network. Research note F2 read in ESPHome's source that it takes `probability_cutoff` in the model's entry, which is evidence and not a run. Acceptance is shown when `make firmware-check` passes: CI runs it on the pull request (`.github/workflows/ci.yml`), and a person can run it on this branch. If a person adds `make firmware-check` to `tempergraph.commands.json`, section 3 takes it as a third command and the plan stays `simple`; this plan does not widen that list itself.
- Test files: the first verification command names the tests that carry an id of the two speaker specs or name a changed file by its path. `tests/esphome_yaml.py` holds no test of its own: it is the YAML loader that carries `SPS-AC3`, named beside the test files that import it, so it is loaded in the same run. `make check` runs the whole suite. Nothing is flashed or compiled, and neither `tests/test_trams_speed.py` nor the tram code is touched; a failure of that test on a busy machine is no defect of this change (triage A4).
- No type or signature changes. The one test that reads the model entry today (`test_the_wake_word_is_hey_jarvis_detected_on_the_speaker`) reads only the model names and still passes.

The hand-off's `Left to the plan` and `Reach`, and the triage note's `Detail` rows:

| Item | Settled by |
|---|---|
| U1, the 5 values | R1, rows 1.1 and 1.5: the test asserts the whole entry, so it has no `sliding_window_size`; the ESPHome version is pinned (SPS-B1) |
| U2, `CHANGELOG.md` | R1, row 2.3: it gets an entry, as it tells of the other changes to what the speaker does |
| A speaker flashed earlier runs 0.97 | R4, rows 2.2 and 2.3 say to flash again; this run flashes nothing |
| A tuned value differs from SPK-B34 and its test | No row: committing another value is a change of SPK-B34, SPK-AC37 and the tests; a failing test on a local edit is what pinning the value means |
| Flashing drops a network given over USB | No row: section 4 of the guide says so (SPS-B8) |
| Whether the guide names the value | R4, row 2.2: no value, a link to the research note |
| ESPHome resets the model after a detection | No row: the change moves only the level, and no criterion asks for this |
| 0.90 kept as 229 of 255 | R1, row 1.1 compares the configured value |
| The three measurements the research note lists as open (the owner's voice, waking by itself, the speaker's own answer and follow-up turns) | No row: each is measured on a flashed speaker, which the task leaves to the operator; the note holds them |
| Reach: `tests/test_speaker_voice.py` | Rows 1.1 to 1.3 |
| Reach: `tests/test_speaker_setup.py` | Rows 1.4 and 2.1; row 2.2 puts the text before "Checks on the board" and adds no `esphome` command |
| Reach: `tests/test_readme.py` | No row: it asserts words that stay in section 5 of the guide |
| Reach: `scripts/firmware-check.sh` | Unchanged; row 1.4 runs it with the stand-in `uv` |

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | The one wake word model entry, `hey_jarvis`, sets a cutoff of 0.90 and leaves the model's 5 values, with a comment that says why and points to the research note | SPK-B34, SPK-AC37 |
| R2 | AC 2 | That one entry and its one cutoff serve for starting a voice turn, silencing speech and taking over a follow-up turn | SPK-B34, SPK-B1, SPK-B9, SPK-B31, SPK-AC38 |
| R3 | AC 3 | The research note holds the measurement tables, the method, the choice and its limits, and says that 0.90 was not measured on the speaker | SPK-B34 |
| R4 | AC 4 | The speaker guide says to raise `probability_cutoff` in `firmware/speaker.yaml` when the speaker wakes without "Hey Jarvis", to lower it when it misses the phrase, and to flash the speaker again | SPS-B24, SPS-AC24 |
| R5 | AC 5 | `make firmware-check` accepts the configuration with the new cutoff | DEV-B10, DEV-AC10 |

## 2. Phases

### Phase 1: The cutoff in the firmware

Goal: the speaker's configuration takes "Hey Jarvis" as said over a cutoff of 0.90, and tests hold the value, its one use and the measurements behind it.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 1.1 | test | R1 | `tests/test_speaker_voice.py` | SPK-AC37 | Add `test_the_wake_word_has_a_cutoff_of_090` after `test_the_wake_word_is_hey_jarvis_detected_on_the_speaker`, commented `# SPK-AC37, AC 1`. Assert `speaker()["micro_wake_word"]["models"] == [{"model": "hey_jarvis", "probability_cutoff": 0.9}]`, with a comment that no `sliding_window_size` means the model's own 5 values. Assert that `CONFIG.read_text(encoding="utf-8")` holds `docs/research/wake-word-cutoff.rsrch.md` | ✓ 2026-12-23 |
| 1.2 | test | R2 | `tests/test_speaker_voice.py` | SPK-AC38 | Add `test_one_wake_word_with_one_cutoff_serves_every_reaction` after `test_the_wake_word_leaves_an_answer_to_a_muted_speaker`, commented `# SPK-AC38, AC 2`. Take `(model,) = speaker()["micro_wake_word"]["models"]` and assert `model["probability_cutoff"] == 0.9`. Assert: on `ready = Device()`, after `ready.wake_word()`, `ready.starts() == ["Hey Jarvis"]`; `interrupted().log[0] == ("script.execute", "interrupt")`; on `follow_up = follow_up_turn()`, after `follow_up.log.clear()` and `follow_up.wake_word()`, `("event.trigger", {"id": "barge_in", "event_type": "wake_word_in_follow_up"})` is in `follow_up.log` | ✓ 2026-12-23 |
| 1.3 | test | R3 | `tests/test_speaker_voice.py` | AC 3 | Add `test_the_research_note_holds_the_measurements_behind_the_cutoff`, commented `# AC 3`, after the test of row 1.1. Read `REPO_ROOT / "docs" / "research" / "wake-word-cutoff.rsrch.md"` as UTF-8 and assert that each of these is in it, copied exactly from the note (split a long string over lines to fit the line limit): the four volume rows `\| 25 \| 2 of 10 \|`, `\| 35 \| 10 of 13 \|`, `\| 45 \| 11 of 14 \|`, `\| 55 \| 1 of 2 \|`; the header `\| Cutoff \| 0.97 \| 0.95 \| 0.93 \| 0.90 \| 0.85 \| 0.80 \| 0.70 \|`; the four offline rows that start `\| all, 1020 \|`, `\| near, noise only, 510 \|`, `\| far, more echo, 306 \|` and `\| other speech in the background, 204 \|`, each whole; the two false alarm rows that start `\| text without the name, 18.99 hours \|` and `\| sentences that sound like the phrase, 0.32 hours \|`, each whole; `Method:`; `The cutoff is 0.90`; `computer voices and a simulated room are no people in a real one`; `the difference between 1 and 2 may be chance`; `0.90 was not measured on the speaker`. The note itself is not edited | ✓ 2026-12-23 |
| 1.4 | test | R5 | `tests/test_speaker_setup.py` | AC 5 | Add `test_the_firmware_check_validates_the_wake_words_cutoff(tmp_path: Path) -> None`, commented `# AC 5`. Call `run = run_firmware_check(tmp_path, 0)`, assert `run.exit_code == 0`, load `load_esphome_yaml(run.checked / "speaker.yaml")` and assert that its `["micro_wake_word"]["models"]` is `[{"model": "hey_jarvis", "probability_cutoff": 0.9}]`. `Path`, `run_firmware_check` and `load_esphome_yaml` are imported there already | ✓ 2026-12-23 |
| 1.5 | code | R1, R2, R5 | `firmware/speaker.yaml` | | Under `micro_wake_word.models`, give the entry `- model: hey_jarvis` the key `probability_cutoff: 0.90`, a number and not a string, preceded by the two comment lines `# Under the model's own 0.97, which misses the phrase too often.` and `# Measurements: docs/research/wake-word-cutoff.rsrch.md`, both indented as the key. Set no `sliding_window_size`. Nothing else in the file changes | ✓ 2026-12-23 |

### Phase 2: How to tune it

Goal: whoever runs the speaker reads in the guide which value to change, in which direction, and that the speaker is flashed again.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 2.1 | test | R4 | `tests/test_speaker_setup.py` | SPS-AC24 | Add `test_the_guide_says_how_to_tune_the_wake_word` after `test_the_guide_says_what_goes_to_claude_and_what_is_not_kept`, commented `# SPS-AC24, AC 4`. Assert `guide_says(...)` with these four parts, so that one paragraph holds them all: `wakes by itself, without "hey jarvis", raise` followed by a space and `probability_cutoff` in backticks; `firmware/speaker.yaml`; `misses "hey jarvis", lower it`; `flash the speaker again` | ✓ 2026-12-23 |
| 2.2 | docs | R4 | `docs/speaker-guide.md` | | In "## 5. Using the speaker", add this paragraph of its own, on one line, after the paragraph that starts `Say **"Hey Jarvis"**`: ``If the speaker wakes by itself, without "Hey Jarvis", raise `probability_cutoff` in `firmware/speaker.yaml`, and if it misses "Hey Jarvis", lower it; then compile and flash the speaker again ([section 3](#3-build-flash-update-and-read-the-logs)). The [research note](research/wake-word-cutoff.rsrch.md) shows what a higher or lower value changes.`` | ✓ 2026-12-23 |
| 2.3 | docs | R1 | `CHANGELOG.md` | | Under `## [Unreleased]`, in the first `### Changed` list, add as its first item: `The speaker's wake word cutoff for "Hey Jarvis" is 0.90 instead of the model's 0.97, chosen by offline measurement and not yet measured on the speaker; flash the speaker again to get it` | ✓ 2026-12-23 |

## 3. Verification

- `uv run pytest tests/test_speaker_voice.py tests/test_speaker_setup.py tests/test_readme.py tests/test_dev_checks.py tests/esphome_yaml.py`
- `make check`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_speaker_voice.py` | `uv run pytest tests/test_speaker_voice.py tests/test_speaker_setup.py tests/test_readme.py tests/test_dev_checks.py tests/esphome_yaml.py` |
| AC 2 | `tests/test_speaker_voice.py` | `uv run pytest tests/test_speaker_voice.py tests/test_speaker_setup.py tests/test_readme.py tests/test_dev_checks.py tests/esphome_yaml.py` |
| AC 3 | `tests/test_speaker_voice.py` | `uv run pytest tests/test_speaker_voice.py tests/test_speaker_setup.py tests/test_readme.py tests/test_dev_checks.py tests/esphome_yaml.py` |
| AC 4 | `tests/test_speaker_setup.py` | `uv run pytest tests/test_speaker_voice.py tests/test_speaker_setup.py tests/test_readme.py tests/test_dev_checks.py tests/esphome_yaml.py` |
| AC 5 | `tests/test_speaker_setup.py` | `uv run pytest tests/test_speaker_voice.py tests/test_speaker_setup.py tests/test_readme.py tests/test_dev_checks.py tests/esphome_yaml.py` |

## 4. Docs to update

- `docs/speaker-guide.md`: it says nothing about tuning the wake word, which SPS-B24 asks for
- `CHANGELOG.md`: its list of unreleased changes would not tell of the new cutoff
