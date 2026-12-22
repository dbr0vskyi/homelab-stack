# Code report: m5-speaker-firmware

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | No test runs `esphome config` or `esphome compile`, because both need ESPHome to fetch its components and toolchain and the tests block the network. |
| AC 2 | done | `tests/test_speaker_voice.py::test_the_wake_word_on_a_ready_speaker_starts_a_turn` |
| AC 3 | done | The gateway's speech is played by ESPHome's voice assistant on the board, so no test here can observe the playing. |
| AC 4 | done | `tests/test_speaker_voice.py::test_one_new_turn_starts_when_the_gateway_ends_the_old_one` |
| AC 5 | done | `tests/test_speaker_voice.py::test_the_ring_shows_the_first_state_that_holds` |
| AC 6 | done | `tests/test_speaker_voice.py::test_the_mute_button_switches_between_muted_and_unmuted` |
| AC 7 | done | Refusing a client without the key or an update without the password is done by ESPHome on the board, so no test here can observe it. |
| AC 8 | done | `tests/test_speaker_setup.py::test_git_ignores_the_secrets_and_the_build` |
| AC 9 | done | Joining a network and taking another one over USB are done by ESPHome on the board, so no test here can observe them. |
| AC 10 | done | `tests/test_dev_checks.py::test_firmware_check_validates_with_the_example_secrets` |
| AC 11 | done | `tests/test_speaker_setup.py::test_the_guide_saves_the_flash_before_it_writes_to_the_board` |

The speaker tests read `firmware/speaker.yaml` and walk its actions with a pretend device. What the board then does is the operator's check after flashing (triage A1).

## Verification

What the test runs of the phases showed. Both commands of the plan are run once, after this report is written.

- `make check`: not run by any phase.
- `uv run pytest tests/test_speaker_setup.py tests/test_speaker_voice.py tests/test_dev_checks.py tests/test_stack.py tests/test_readme.py tests/conftest.py tests/fake_feeds.py`: not run as one command by any phase.
- Phase 1: `tests/test_speaker_setup.py` and `tests/test_dev_checks.py` passed, 25 tests.
- Phase 2: `tests/test_speaker_voice.py` passed, 43 tests.
- Phase 3: `tests/test_speaker_voice.py` passed, 69 tests; ruff, the format check and mypy were clean on that file.
- Phase 4: `tests/test_speaker_setup.py` passed, 21 tests; the 6 guide tests failed before the guide existed.
- After the task's criterion ids were added to the tests: `tests/test_speaker_setup.py`, `tests/test_speaker_voice.py` and `tests/test_dev_checks.py` passed, 100 tests; ruff and the format check were clean on `tests/`.
- After the case tables of the tests named for AC 5 and AC 8 were moved into constants, so that each `# AC` comment sits above a one-line decorator: `tests/test_speaker_voice.py` and `tests/test_speaker_setup.py` passed, 90 tests; the format check was clean on `tests/`.
- `make firmware-check` and `esphome compile`: no run of this code step ran them, and no gate does. The operator reported in phase 2 that the check was valid and the compile succeeded. Phase 3 changed `firmware/speaker.yaml` afterwards, so both are still to be run on the final file.

## Before merge, by hand

- `make firmware-check`.
- `esphome compile`, with the example secrets copied as `firmware/secrets.yaml` (SPS-AC2).
- Add an unknown option to the configuration once and see the check fail (DEV-AC8).
- The guide's commands have not been run against ESPHome or a board.

## Specs outside the plan's front matter

- `docs/specs/overview.spec.md` (SYS-B1 to SYS-B4), `docs/specs/settings.spec.md` (CFG-B1 to CFG-B6), `docs/specs/tram-departures.spec.md` (TRAM-B32, for the change to `README.md`), and `docs/specs/text-agent.spec.md` and `docs/specs/evaluation.spec.md` (searched for the commands, files and names the change gives): none of their behaviours is made false.

## Deviations

- Row 2.17: the wake word is configured with the `models:` list, not `model:`, as the schema of ESPHome 2026.12.2 asks.
- Row 2.17: `mic_muted` also has `optimistic: true`.
- Row 4.7: the guide moves `speaker-flash.bin` to `~/speaker-backup` after the size check and copies it back to restore, which keeps the copy out of the public repository.
- Not a difference from the plan, but open: the header of `firmware/speaker.yaml` calls `matt123p/esphome-aec` "the fork pinned below", while the pinned address is `MichalZaniewicz/esphome-aec`. Only the comment is affected.
