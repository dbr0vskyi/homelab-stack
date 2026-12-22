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

- `uv run pytest tests/test_speaker_voice.py`: passed, 69 tests.
- `uv run pytest tests/test_speaker_setup.py`: passed, 19 tests. The 6 guide tests failed before the guide existed.
- `uv run pytest tests/test_dev_checks.py`: passed, 10 tests.
- `make firmware-check` and `esphome compile`: not run by this code step, and no gate runs them. The operator reported that `make firmware-check` says "Configuration is valid!", that `esphome config` rejects an unknown option, and that `esphome compile` succeeds. That report is older than the `has_buffered_data()` condition of the 100 ms interval, so run `make firmware-check` and `esphome compile` again before merge.

## Not checked

- SPS-AC2 (compiling the configuration exits 0) has no test. It is proven by the hand run of `esphome compile` before merge, with the example copied as `firmware/secrets.yaml`.
- `has_buffered_data()` is part of ESPHome's `speaker` interface (`speaker.h`), but the source of `aec_speexdsp`, which implements it, was not read. On the board, check that the ring shows thinking until the answer is heard, then speaking.

- The guide's commands for the board (save, flash, update, logs, restore) and the speaker's behaviour on hardware are the operator's check after flashing.

## Specs outside the plan's front matter

- `docs/specs/overview.spec.md` (SYS-B1 to SYS-B4), `docs/specs/settings.spec.md` (CFG-B1 to CFG-B6), `docs/specs/tram-departures.spec.md` (TRAM-B32, for the change to `README.md`), and `docs/specs/text-agent.spec.md` and `docs/specs/evaluation.spec.md` (searched for the commands, files and names the change gives): none of their behaviours is made false.

## Deviations

- Row 2.17: the wake word is configured with the `models:` list, not `model:`, as the schema of ESPHome 2026.12.2 asks.
- Row 2.17: `mic_muted` also has `optimistic: true`.
- Row 2.17: the 100 ms interval sets `speech_playing` when `stream_open` and the loudspeaker holds audio (`has_buffered_data()`), not when the speaker is running as under Audio and turns. ESPHome starts the speaker on `TTS_START` and `speaker.is_playing` also holds with nothing to play, so the plan's condition showed speaking, and let the wake word interrupt, before any speech (SPK-B9, SPK-B20).
- Row 4.7: the guide moves `speaker-flash.bin` to `~/speaker-backup` after the size check and copies it back to restore, which keeps the copy out of the public repository.
- Rows 1.7 and 1.12: SPS-AC10 and SPS-AC7 have no test of their own. The test of the four secrets and the test of the Wi-Fi settings carry them.
- Row 1.3: the plan says the test of the board's settings proves SPS-AC2, but it passes when the compile fails, so it carries no criterion id. No test here can prove SPS-AC2: a compile fetches ESPHome's toolchain and the tests block the network. The plan is at fault, and the gate's `ts-code-proof` check fails on this row until the plan stops asking a test for SPS-AC2.
- Row 2.13: the test of the echo canceller's pin carries no criterion id, and the test of its reference input carries SPK-AC9. The test of the amplifier proves SPK-AC29.
- Row 3.9: the test of the buttons' wiring carries no criterion id. The test of the mute button carries SPK-AC22.
