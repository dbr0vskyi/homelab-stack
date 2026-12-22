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

What the test runs of the phases showed. Both commands of the plan, `make check` and `uv run pytest tests/test_speaker_setup.py tests/test_speaker_voice.py tests/test_dev_checks.py tests/test_stack.py tests/test_readme.py tests/conftest.py tests/fake_feeds.py tests/esphome_yaml.py`, are run once, after this report is written.

- `uv run pytest tests/test_speaker_voice.py`: passed, 71 tests.
- `uv run pytest tests/test_speaker_setup.py`: passed, 19 tests.
- `uv run pytest tests/test_speaker_setup.py tests/test_dev_checks.py tests/esphome_yaml.py`: passed, 29 tests.
- `make firmware-check` and `esphome compile`: not run by this code step, and no gate runs them. The operator reported that `make firmware-check` says "Configuration is valid!", that `esphome config` rejects an unknown option, and that `esphome compile` succeeds. That report is older than the `has_buffered_data()` condition of the 100 ms interval, so run `make firmware-check` and `esphome compile` again before merge.

## Not checked

- SPS-AC2 (compiling the configuration exits 0) has no test. It is proven by the hand run of `esphome compile` before merge, with the example copied as `firmware/secrets.yaml`.
- `has_buffered_data()` is part of ESPHome's `speaker` interface (`speaker.h`), but the source of `aec_speexdsp`, which implements it, was not read. On the board, check that the ring shows thinking until the answer is heard, then speaking.

- The guide's commands for the board (save, flash, update, logs, restore) and the speaker's behaviour on hardware are the operator's check after flashing.

## Specs outside the plan's front matter

Read by earlier visits of the code step; the last visit changed no source file.

- `docs/specs/overview.spec.md` (SYS-B1 to SYS-B4), `docs/specs/settings.spec.md` (CFG-B1 to CFG-B6), `docs/specs/tram-departures.spec.md` (TRAM-B32, for the change to `README.md`), and `docs/specs/text-agent.spec.md` and `docs/specs/evaluation.spec.md` (searched for the commands, files and names the change gives): none of their behaviours is made false.

## Review finding 1

`speech_playing` was set before any speech played. The 100 ms interval of `firmware/speaker.yaml` asks `has_buffered_data()` in place of `speaker.is_playing`, and `tests/test_speaker_voice.py::test_speech_plays_only_once_its_audio_is_there` covers a running loudspeaker with and without audio. Checked against `speaker.h` and `voice_assistant.cpp` of the pinned ESPHome: `is_running()` also holds with nothing to play, and the speaker is started on `TTS_START`. The fix was already in place when this finding came back. With the condition put back to `speaker.is_playing` for one run, the case without audio of that test failed (the ring showed speaking, not thinking); the condition was then restored.

## Deviations

- Every row but 1.27: the phases found the change already in its file and only marked the row, so the tests were not seen failing first. Row 1.27 changed `tests/test_speaker_setup.py`, and its new assertions were not seen failing either, since the configuration and the example already satisfy them.
- Row 2.15: phase 2 fixed a review finding by asserting in the SPK-AC13 test that `turn_limit` does not start. It was seen failing with that step of `speak` moved outside the condition, which was then undone.
- Phase 2 did not check the keys of `aec_speexdsp` again against the component's documentation.
- The restore step of the guide copies the saved `speaker-flash.bin`, which may hold secrets, into the repository root until it removes it. `*.bin` in the root `.gitignore` keeps git from seeing it.
- Rows 1.7 and 1.12: SPS-AC10 and SPS-AC7 have no test of their own. The test of the four secrets and the test of the Wi-Fi settings carry them.
- Row 2.13: the test of the echo canceller's pin carries no criterion id, and the test of its reference input carries SPK-AC9. The test of the amplifier proves SPK-AC29.
- Row 3.9: the test of the buttons' wiring carries no criterion id. The test of the mute button carries SPK-AC22.

## By hand after the second review

The operator changed the firmware, its tests, the spec and the guide.

- Review 2, finding 1: once the gateway has had its time, `interrupt` empties the loudspeaker until the old turn is over, so a gateway that keeps sending cannot hold up the new turn. It also gives `RUN_END`, which ends a turn that still waits for an answer.
- Review 2, finding 2: the gateway gets 1800 ms instead of 1200 ms to end the old turn.
- Review 2, finding 3: mute pressed during an interruption starts no new turn.
- SPK-B8 is new in substance: the speaker gives up on a silent gateway after 30 seconds of recording or of waiting. Before, a hung gateway would have received the microphones' sound without end.
- Review 1, findings 4 and 6: SPK-B20 names the time after an interruption, and the guide says that an Intel Mac cannot build the firmware.
- After the last code check: the 30 seconds run on until the answer is heard, not only until its stream opens, so a gateway that hangs between the two is given up on too. The operator then ended the run at its code step, with every check passing on the final files, and landed it by hand.
- After a third review by hand, of the final file against ESPHome's source: every turn clears the mark that ESPHome keeps of an earlier answer's end (`forget_old_stream`); audio on its way is dropped while the gateway is given its time, so a new turn starts at once; the amplifier stays off until the next answer.
- Known limit: a gateway that answers an interruption later than 1.8 seconds ends the new turn, because its events do not say which turn they mean. The owner says the wake word again.

## On the board

- The first start after flashing over USB crashed in a loop: the chip's download mode leaves interrupts of the USB port on (`INT_ENA` read 0x304), the restart keeps them, and ESP-IDF 6.1.1's driver never clears the ones it does not expect. `firmware/usb_after_flashing.h` switches them off before the driver starts. After that, three flashes in a row started cleanly.
- The start-up log lists the chips at 0x18, 0x20, 0x40 and 0x51, 8 MB of PSRAM and no crash. The speaker joined the 2.4 GHz network, a client connected with the key, and an update over the air worked.
- Wake word, spoken by ten voices of a Mac at 45% volume: 20 of 20. During an answer: 7 of 10 at 45%, 10 of 10 at 60%. An interrupted answer gave way to a new turn after 0.12 to 0.15 s, and after 1.9 s with a gateway that did not react. Three answers of 16 s played to their end and none woke the speaker.
- The microphones' sound was too quiet for the gateway's speech detector: at 25% volume it missed 2 of 3 questions that the wake word had started. `gain_factor: 8` for the voice assistant makes it 18 dB louder; after that it noticed 6 of 6 at 45% and 25%.
- An answer that broke off halfway held the speaker for ever, as SPK-B8 did not cover it. The limit of 30 seconds now runs from the last speech that played; measured: 30.5 s.
