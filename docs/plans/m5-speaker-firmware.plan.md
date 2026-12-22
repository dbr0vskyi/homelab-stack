---
task: m5-speaker-firmware
complexity: complex
status: completed
specs: [docs/specs/speaker-voice.spec.md, docs/specs/speaker-setup.spec.md, docs/specs/dev-checks.spec.md]
---

# Plan: firmware of the home speaker

## 0. Hand-off

- Triage note: `docs/tasks/m5-speaker-firmware.triage.md`; discovery hand-off: `docs/tasks/m5-speaker-firmware.handoff.md`
- Specs read: `docs/specs/speaker-voice.spec.md`, `docs/specs/speaker-setup.spec.md`, `docs/specs/dev-checks.spec.md`
- Why this design: one ESPHome file, `firmware/speaker.yaml`, in a uv project of its own, implements the connection record with documented features plus lambdas that call `on_event` for a silent gateway (`turn_limit` and Interruption, below). With no board and no network in tests, the tests read the configuration and run the check script against a stand-in `uv`.
- Files opened beyond the reading list: the rule files (the format); `tests/test_readme.py` (it reads `README.md`, which changes); `CHANGELOG.md` and `docs/plans/` (earlier plans add a changelog entry); `.python-version` (uv would read 3.14 for `firmware/`); `scripts/check-shell-syntax.sh` (it parses the new script); `docs/specs/overview.spec.md` (edited by discovery, pinned by `tests/test_stack.py`); `docs/tasks/m4-voice-gateway.task.md` (the other end); `docs/adr/scan-for-secrets-with-gitleaks.adr.md` (named by the hand-off).

**For the code step**

- Every Completed cell is empty, and most rows describe what their file already holds: check each row against its file, change the file only where the two differ, and mark the row. Row 1.27 asks for a change that no file holds yet (the check of the example's values); rows 1.2 and 1.27 share tests that `tests/test_speaker_setup.py` already has.
- SPS-AC2 (compiling exits 0): no test proves it, so no test carries the id. The test of row 1.27 reads what a compile takes from the repository and does not compile, since a compile fetches ESPHome's toolchain and tests do not touch the network, so it passes on a configuration whose compile fails. The exit code itself is shown by the hand run (next bullet; triage U12), and the test's comment says so.
- `make firmware-check` and `esphome compile` are not in `tempergraph.commands.json`, so no gate runs them. They are run by hand before merge, with the example copied as `firmware/secrets.yaml` for the compile (SPS-AC2); also add an unknown option once and see the check fail (DEV-AC10).
- The compile shows that the `on_event` call under Interruption compiles, the board that it ends the turn. The component is never patched (rejected by the connection record).
- Files opened on the trips back: the review and code reports (which rows the code changed, and the changes made by hand after the second review), `firmware/speaker.yaml`, `tests/test_speaker_voice.py` and `docs/speaker-guide.md` (what those changes hold), `tests/test_speaker_setup.py` (the test of what a compile reads), `tests/esphome_yaml.py` (the loader that test uses), `tempergraph.commands.json` (no command compiles).

**Files and names**

- `firmware/pyproject.toml`: project `homespeaker-firmware`, `requires-python = "==3.13.*"`, `dependencies = ["esphome==2026.12.2"]`, no build system, uv `environments` for Linux and Apple-silicon macOS only. `firmware/.python-version`: `3.13`. `firmware/uv.lock`.
- `firmware/.gitignore`: `/.esphome/` and `/secrets.yaml`. ESPHome writes such a file itself when there is none, so it is committed. The root `.gitignore` stays.
- `firmware/speaker.yaml`: host name `homespeaker` (`homespeaker.local`), friendly name `Home speaker`. `firmware/secrets.example.yaml`: `wifi_ssid: "your_wifi_name"`, `wifi_password: "change_me_wifi_password"`, `ota_password: "change_me_ota_password"`, `api_encryption_key: "AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE="` (32 bytes of 0x01; low entropy, so gitleaks is expected to pass it, which the pre-commit hook confirms).
- `scripts/firmware-check.sh`: `set -euo pipefail`; find `firmware/` from the script's own path; `mktemp -d` with a `trap` that removes it; copy `speaker.yaml`, and the example as `secrets.yaml`, into it; `uv run --project <firmware> --locked esphome config <copy>/speaker.yaml`. `Makefile`: target `firmware-check`, apart from `check`, runs the script; fix the comment on lines 1-2.
- `.github/workflows/ci.yml`: a second job `firmware` with the same pinned checkout and setup-uv steps, then `make firmware-check`.
- `.pre-commit-config.yaml`: `check-yaml` gets `exclude: ^firmware/speaker\.yaml$` (it refuses `!secret` and `!lambda`).

**Tests** (no board, no network, never run ESPHome)

- `tests/esphome_yaml.py`: a typed `yaml.SafeLoader` subclass that keeps `!secret` and `!lambda` as tagged values.
- `tests/test_speaker_setup.py` (SPS ids), `tests/test_speaker_voice.py` (SPK ids), `tests/test_dev_checks.py` (DEV-AC5 also wants `make firmware-check`; DEV-AC10). Every SPK-AC, every SPS-AC, DEV-AC5 and DEV-AC10 is carried by a test on the configuration, the files or the guide; behaviour on hardware is the operator's check (triage A1), and the compile's exit code is the hand run.
- DEV-AC10: run a copy of the script and `firmware/` in `tmp_path`, with a developer's `secrets.yaml` there, and a stand-in `uv` first on `PATH` that records its arguments and the copied files and exits with a chosen code. Assert `config` (not `compile`), the example's values, `--locked`, the code passed on, the developer's file unchanged.
- SPS-AC4: `git check-ignore` on `firmware/secrets.yaml` and a path under `firmware/.esphome/`.

**Board and access** (`firmware/speaker.yaml`, phase 1)

- `esp32`: board `esp32-s3-devkitc-1`, variant `esp32s3`, `flash_size: 16MB`, framework `esp-idf`. `psram`: `octal`, `80MHz`. `logger`: `hardware_uart: USB_SERIAL_JTAG` (Improv needs it). `i2c`: SDA 11, SCL 10, `scan: true`. No `esp-nn` pin.
- `wifi`: `ssid` and `password` by `!secret`, no `ap`; no `captive_portal`, `esp32_improv` or `web_server`. `improv_serial:`.
- `api`: `encryption.key` by `!secret`, `reboot_timeout: 15min` written out. `ota`: platform `esphome`, `password` by `!secret`, no `encryption`.
- `tca9555` at 0x20: pin 8 a `gpio` switch `amplifier` (`restore_mode: ALWAYS_ON`); pins 9 to 11 the buttons (inverted, `delayed_on: 20ms`). Pins 6 and 7 are never configured (USB would be lost).
- Every switch, number, binary sensor and light is `internal: true`. The API shows only the event `barge_in` and the action `speak`.

**Audio and turns** (phase 2)

- Pins: MCLK 12, BCLK 13, LRCLK 14, data in 15, data out 16. `es7210` at 0x40 (`tdm: true`, `channel_gains` 24, 24, 30 and 0 dB, tuned on the board) and `es8311` at 0x18. `aec_speexdsp`, pinned as above, owns the bus, takes the third ES7210 input as reference and gives the one microphone and speaker that the two voice components use, 16 kHz, 16 bit, mono. That speaker names the `es8311` as its `audio_dac`, since `aec_speexdsp` applies no volume of its own (read in its source). The codec's volume is 0 dB at 0.75 and clips above about 0.8 (`es8311.cpp`), so step n of 10 is 0.50 + 0.03 n.
- The file header credits the model (`okay_nabu`, Apache-2.0, Open Home Foundation, by Kevin Ahrendt), `aec_speexdsp` (MIT, SpeexDSP BSD) and the MIT configuration; text copied from it keeps its copyright and permission notice. Nothing comes from the ESPHome device pages.
- `micro_wake_word`: `models:` list with `okay_nabu` (the schema of the pinned ESPHome), `stop_after_detection: false`, started on boot. `voice_assistant`: that microphone and speaker; no `use_wake_word`, `wake_word_audio`, `media_player`, sounds or timeout.
- Flags (globals, not restored): `turn_recording`, `turn_is_say`, `stream_open`, `speech_playing`.
- Script `turn_limit` (SPK-B8), `mode: restart`: after `delay: 30s`, if a turn still runs, `voice_assistant.stop`, then a lambda passes a `VOICE_ASSISTANT_RUN_END` response to `on_event`, which alone ends a turn that waits for an answer. If the stream of an answer is open, the lambda first passes `VOICE_ASSISTANT_TTS_STREAM_END`. `start_wake_turn`, `speak` and `on_stt_vad_end` run it; the 100 ms interval runs it again while the answer plays, so an answer is never cut, and one that breaks off is given up on.
- Script `start_wake_turn`: `turn_is_say` false, `turn_recording` true, `voice_assistant.start` with `wake_word: "Okay Nabu"`.
- On wake word: if `speech_playing` and not muted, run `interrupt`; else, if `voice_assistant.connected`, no turn runs, `interrupt` is not running and not muted, run `start_wake_turn`; else nothing (also while listening, thinking, or in a `say` turn before its speech).
- `speak` (no arguments): only if connected, no turn runs and `interrupt` is not running: set both turn flags, run `apply_mute`, `voice_assistant.start` with `wake_word: "say"`.
- Script `apply_mute`: `microphone.mute` when the mute switch is on or (`turn_recording` and `turn_is_say`), else `microphone.unmute`.
- `on_stt_vad_end`: `turn_recording` false, `apply_mute`. `on_tts_stream_start`: `stream_open` true. `on_client_disconnected`: `speaker.stop`.
- `interval` of 100 ms: when `stream_open` and the loudspeaker holds audio (`has_buffered_data()`; `speaker.is_playing` also holds with nothing to play), `speech_playing` true; when no turn runs and a flag is set, clear all four and run `apply_mute`.

**Interruption** (script `interrupt`, `mode: single`)

- ESPHome cannot stop a streaming answer, and `speaker.stop` alone is undone by the next audio, so the amplifier is what silences. In order: `switch.turn_off: amplifier`; clear `speech_playing` and `stream_open`; `event.trigger` `barge_in` (entity named `barge_in`, type `wake_word`); then `speaker.stop` every 10 ms until no turn runs, at most 1800 ms, so audio on its way does not hold up the end of the turn.
- If the turn still runs (a silent gateway), a lambda builds an `esphome::api::VoiceAssistantEventResponse` and passes it to the assistant's `on_event` with `VOICE_ASSISTANT_TTS_STREAM_END`, then with `VOICE_ASSISTANT_RUN_END`, which ends a turn that still waits for an answer. This is a public C++ method and not a documented feature: an ESPHome upgrade can break it. It is what meets SPK-B11's 2 seconds.
- Then, while a turn runs, `speaker.stop` every 10 ms, so a gateway that keeps sending cannot hold the old turn. If connected and not muted run `start_wake_turn`. The amplifier stays off until `on_tts_stream_start` of the next answer.
- Every turn first runs `forget_old_stream`, which clears ESPHome's `stream_ended_` through `firmware/forget_stream.h` (the field is protected, and no action clears it): ESPHome keeps it when a turn ends without playing to its end, and would cut the next answer at its first gap.
- Risk for the gateway's side: events of the old turn sent after it received the new start request would act on the new turn. Check on the board with the gateway.

**Ring, buttons, volume** (phase 3)

- `esp32_rmt_led_strip` on GPIO38, 7 LEDs, `WS2812`, `GRB`, with `pulse` effects. The 100 ms interval runs the script `update_ring`, which computes the state, first match wins, and on a change runs `show_state`, which has one `light.turn_on` per state:

| Order | State | Condition | Look |
|---|---|---|---|
| 1 | speaking | `speech_playing`, pauses between pieces included | solid green |
| 2 | no Wi-Fi | not `wifi.connected` | red, slow pulse |
| 3 | no gateway | not `voice_assistant.connected` | orange, slow pulse |
| 4 | muted | mute switch on | solid red |
| 5 | listening | a turn runs, `turn_recording`, not `turn_is_say`, `interrupt` not running | solid blue |
| 6 | thinking | any other running turn (a `say` turn before its speech, the up to 2 seconds after an interruption) | purple, fast pulse |
| 7 | ready | otherwise | dim white |

- After an interruption the ring shows thinking, not listening, because what is said then is not sent.
- Mute: template switch `mic_muted`, `optimistic: true`, `restore_mode: RESTORE_DEFAULT_OFF`, on either change `apply_mute`. Volume: template number `volume_step`, 1 to 10, step 1, `initial_value: 6`, `restore_value: true`; on value `speaker.volume_set` to 0.50 + 0.03 × step. The lowest step is not silent.
- On boot (priority -100): `apply_mute`, set the volume, then `micro_wake_word.start`.
- `preferences: flash_write_interval: 0s`, so a power cut just after a press loses nothing.
- Buttons: Key1 (pin 9) toggles mute, Key2 (pin 10) volume down, Key3 (pin 11) volume up, with `cycle: false` on increment and decrement.

**Guide** (phase 4): `docs/speaker-guide.md`, in this order

1. Set up: secrets file from the example, a new key (`openssl rand -base64 32`), and the warning that a build with the example's values has a public key. The same key is `SPEAKER_API_KEY` at the gateway, and `SPEAKER_HOST` is `homespeaker.local`.
2. Save the flash: `uv run --project firmware --locked esptool --chip esp32s3 --port <port> read-flash 0 0x1000000 speaker-flash.bin`, check 16777216 bytes, keep it outside the repository (it may hold secrets). Download mode (BOOT and reset) if the port does not answer.
3. Build (`esphome compile`) and flash over USB (`esphome upload --device <port>`); update over the air (`--device homespeaker.local`); logs (`esphome logs`); restore (`esptool ... write-flash 0 speaker-flash.bin`). Commands run through `uv run --project firmware --locked`.
4. Another network over USB with Improv Serial (https://www.improv-wifi.com/): dropped by any configuration or ESPHome change; after a wrong password restart the speaker; it restarts every 15 minutes while no client is connected.
5. Buttons, ring looks, credits, and the board checks: I2C scan shows 0x18, 0x20, 0x40; LED colour order; microphone gain; wake word during an answer; a silent gateway after an interruption; the answer has no gap or cut end (connection record A1).

**What needs no row, and why**

- Hand-off `Left to the plan` is settled above (U14 to U18 included), except: `speak` from another key holder behaves as SPK-B12 says, and ESPHome itself refuses a second voice subscriber; a gateway that never ends the recording or never answers is ended after 30 seconds (SPK-B8, R7); pacing the 16 KiB buffer is the gateway's; the model stays fetched by name from its `main` branch, since no commit hash is known here and the criteria pin ESPHome only.
- `Reach`: `tempergraph.commands.json` is not changed: what a run may execute is the owner's choice (adding `make firmware-check` would let a gate run it). The root `.gitignore` is covered by `firmware/.gitignore`; `pyproject.toml` is unchanged.
- `docs/adr/scan-for-secrets-with-gitleaks.adr.md` says keys live only in `.env` on the Pi; the speaker's secrets file is a second place. An accepted record is not edited.
- No file under `.claude/` changes.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | `firmware/` is a uv project on Python 3.13 that pins `esphome==2026.12.2` with its lock, every command of the repository runs that ESPHome, and `firmware/speaker.yaml` validates and compiles for the board | SPS-B1, SPS-B2, SPS-AC1, SPS-AC2 |
| R2 | AC 8 | The four secrets come from `firmware/secrets.yaml`, which git ignores with every build file, and the committed example holds placeholders that validate and pass gitleaks | SPS-B3, SPS-B4, SPS-B5, SPS-AC3, SPS-AC4, SPS-AC5 |
| R3 | AC 7 | The API needs the encryption key, an update over the air needs the password, there is no web server, and the speaker restarts after 15 minutes without a client holding the key | SPS-B10, SPS-B11, SPS-B12, SPS-B13, SPS-AC10, SPS-AC11, SPS-AC12, SPS-AC13 |
| R4 | AC 9 | The speaker joins the configured network, takes another over USB with Improv Serial and keeps it, and opens no network of its own | SPS-B6, SPS-B7, SPS-B8, SPS-B9, SPS-AC6, SPS-AC7, SPS-AC8, SPS-AC9 |
| R5 | AC 10 | `make firmware-check` validates the configuration with the example secrets, compiles nothing and leaves a developer's secrets alone, and CI runs it beside `make check` | DEV-B1, DEV-B5, DEV-B10, DEV-AC5, DEV-AC10 |
| R6 | AC 2 | "Okay Nabu", detected on the device, starts a voice turn when there is a gateway and the speaker is idle and unmuted; only such a turn sends sound, until the gateway ends the recording | SPK-B1, SPK-B2, SPK-B3, SPK-B4, SPK-AC1, SPK-AC2, SPK-AC3, SPK-AC4 |
| R7 | AC 3 | The speaker plays the gateway's speech, muted or not, ends the turn as the gateway does or when it is lost, gives up on a connected gateway that for 30 seconds does not end the recording or sends no speech after it, and never cuts an answer by a time limit | SPK-B5, SPK-B6, SPK-B7, SPK-B8, SPK-AC5, SPK-AC6, SPK-AC7, SPK-AC8, SPK-AC25 |
| R8 | AC 4 | The wake word during playback silences the answer at once, fires `barge_in` with `wake_word`, and starts one new turn when the old one ends and at the latest 2 seconds later; the wake word is heard during playback through echo cancellation | SPK-B9, SPK-B10, SPK-B11, SPK-AC9, SPK-AC10, SPK-AC11, SPK-AC29 |
| R9 | AC 3 | The action `speak` starts a turn with the phrase `say` and a muted microphone when there is a gateway and no turn runs, and does nothing otherwise | SPK-B12, SPK-B13, SPK-AC12, SPK-AC13 |
| R10 | AC 5 | The LED ring has a different look for no Wi-Fi, no gateway, muted, listening, thinking, speaking and ready | SPK-B14, SPK-B15, SPK-B16, SPK-B17, SPK-B18, SPK-B19, SPK-B20, SPK-B21, SPK-AC14, SPK-AC15, SPK-AC16, SPK-AC17, SPK-AC18, SPK-AC19, SPK-AC20, SPK-AC21 |
| R11 | AC 6 | One button mutes and unmutes the microphones; muted, they start no turn and send nothing; the state is kept over a restart and a power cut | SPK-B22, SPK-B23, SPK-B24, SPK-B25, SPK-AC22, SPK-AC23, SPK-AC24, SPK-AC26 |
| R12 | AC 6 | Two buttons move the volume one step within its limits, and the volume is kept over a restart | SPK-B26, SPK-B27, SPK-AC27, SPK-AC28 |
| R13 | AC 11 | `docs/speaker-guide.md` saves a full copy of the flash before any write, builds and flashes over USB, updates over the air, reads the logs and restores the copy | SPS-B14, SPS-B15, SPS-B16, SPS-B17, SPS-B18, SPS-AC14, SPS-AC15, SPS-AC16, SPS-AC17, SPS-AC18 |

## 2. Phases

### Phase 1: Pinned ESPHome, the board, access and the firmware check

Goal: `make firmware-check` validates `firmware/speaker.yaml` (board, Wi-Fi with USB provisioning, encrypted API, password updates, secrets from one ignored file) with the pinned ESPHome and the example secrets, and CI runs it.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 1.1 | test | R1, R2, R3, R4 | `tests/esphome_yaml.py` | SPS-AC3 | New typed helper for the configuration tests: a `yaml.SafeLoader` subclass that keeps `!secret` and `!lambda` as tagged values, and a function that loads a file with it | ✓ 2026-12-22 | |
| 1.2 | test | R1 | `tests/test_speaker_setup.py` | SPS-AC1 | New file: `firmware/pyproject.toml` pins exactly `esphome==2026.12.2` and Python `==3.13.*`, `firmware/.python-version` is `3.13`, `firmware/uv.lock` locks esphome 2026.12.2, and `scripts/firmware-check.sh` runs `uv run --project <firmware> --locked esphome` | ✓ 2026-12-22 | |
| 1.27 | test | R1 | `tests/test_speaker_setup.py` | | `test_the_configuration_is_for_the_board` gets a comment that says it reads what a compile takes from the repository and does not compile, which is run by hand before merge. It checks the board (`esp32-s3-devkitc-1`, variant `esp32s3`, `flash_size: 16MB`, framework `esp-idf`, `psram` `octal` at `80MHz`, `logger` on `USB_SERIAL_JTAG`, `i2c` on SDA 11 and SCL 10), and that the example, copied as secrets, fills every `!secret` name of the configuration with a value of the form ESPHome takes: `wifi_ssid` of 1 to 32 characters, `wifi_password` of 8 to 64, a non-empty `ota_password`, and `api_encryption_key` base64 of 32 bytes | ✓ 2026-12-22 | |
| 1.4 | test | R2 | `tests/test_speaker_setup.py` | SPS-AC3 | `wifi` `ssid` and `password`, `api` `encryption.key` and the `ota` `password` are `!secret` tags naming `wifi_ssid`, `wifi_password`, `api_encryption_key` and `ota_password`, with no literal value for any, and the example holds every name the configuration reads | ✓ 2026-12-22 | |
| 1.5 | test | R2 | `tests/test_speaker_setup.py` | SPS-AC4 | `git check-ignore` reports `firmware/secrets.yaml` and a path under `firmware/.esphome/` as ignored | ✓ 2026-12-22 | |
| 1.6 | test | R2 | `tests/test_speaker_setup.py` | SPS-AC5 | Every value of `firmware/secrets.example.yaml` is a placeholder: names and passwords start with `your_` or `change_me`, and the key is base64 of 32 equal non-zero bytes | ✓ 2026-12-22 | |
| 1.7 | test | R3 | `tests/test_speaker_setup.py` | SPS-AC10 | `api` has an `encryption.key`, so no unencrypted API is configured | ✓ 2026-12-22 | |
| 1.8 | test | R3 | `tests/test_speaker_setup.py` | SPS-AC11 | `ota` is the platform `esphome` with a `password` and no `encryption`, and no other update platform is configured | ✓ 2026-12-22 | |
| 1.9 | test | R3 | `tests/test_speaker_setup.py` | SPS-AC12 | The configuration has no `web_server` and no `captive_portal` | ✓ 2026-12-22 | |
| 1.10 | test | R3 | `tests/test_speaker_setup.py` | SPS-AC13 | `api` `reboot_timeout` is `15min` | ✓ 2026-12-22 | |
| 1.11 | test | R4 | `tests/test_speaker_setup.py` | SPS-AC6 | `wifi` joins the one network of the secrets `wifi_ssid` and `wifi_password` | ✓ 2026-12-22 | |
| 1.12 | test | R4 | `tests/test_speaker_setup.py` | SPS-AC7 | `improv_serial` is configured and the logger is on `USB_SERIAL_JTAG` | ✓ 2026-12-22 | |
| 1.13 | test | R4 | `tests/test_speaker_setup.py` | SPS-AC8 | What keeps a network given over USB and drops it on a changed build is left to ESPHome: `improv_serial` is configured, and `wifi` has no setting or lambda of its own that saves or restores a network | ✓ 2026-12-22 | |
| 1.14 | test | R4 | `tests/test_speaker_setup.py` | SPS-AC9 | `wifi` has no `ap`, and there is no `captive_portal` and no `esp32_improv` | ✓ 2026-12-22 | |
| 1.15 | code | R1 | `firmware/pyproject.toml` | | New project `homespeaker-firmware`, `requires-python = "==3.13.*"`, `dependencies = ["esphome==2026.12.2"]`, no build system; `[tool.uv]` `environments` holds Linux and Apple-silicon macOS only, with a comment that ESPHome 2026.12.2 cannot be installed on an Intel Mac | ✓ 2026-12-22 | |
| 1.16 | chore | R1 | `firmware/.python-version` | | `3.13`, so uv does not take the root's 3.14 | ✓ 2026-12-22 | |
| 1.17 | chore | R1 | `firmware/uv.lock` | | Written by `uv lock --project firmware` only, never by hand | ✓ 2026-12-22 | |
| 1.18 | code | R2 | `firmware/.gitignore` | | Ignore `/.esphome/` and `/secrets.yaml` | ✓ 2026-12-22 | |
| 1.19 | code | R2 | `firmware/secrets.example.yaml` | | `wifi_ssid: "your_wifi_name"`, `wifi_password: "change_me_wifi_password"`, `ota_password: "change_me_ota_password"`, `api_encryption_key: "AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE="`, with a comment that says to copy the file to `secrets.yaml` | ✓ 2026-12-22 | |
| 1.20 | code | R1, R2, R3, R4 | `firmware/speaker.yaml` | | New configuration as under Board and access: host name `homespeaker`, friendly name `Home speaker`, `esp32`, `psram`, `logger`, `i2c` with `scan: true`, `wifi` by `!secret` with no `ap`, `improv_serial:`, `api` with the key by `!secret` and `reboot_timeout: 15min`, `ota` with the password by `!secret`, and `tca9555` at 0x20 with the `gpio` switch `amplifier` on pin 8 (`restore_mode: ALWAYS_ON`, `internal: true`); pins 6 and 7 are never configured | ✓ 2026-12-22 | |
| 1.21 | test | R5 | `tests/test_dev_checks.py` | DEV-AC10 | Run a copy of `scripts/firmware-check.sh` and `firmware/` in `tmp_path`, with a developer's `secrets.yaml` there and a stand-in `uv` first on `PATH` that records its arguments and the copied files and exits with a chosen code: assert the command is `esphome config` and not `compile`, it has `--locked`, the copied secrets are the example's values, the exit code is passed on and the developer's file is unchanged; assert too that the `Makefile` target `firmware-check` runs the script and `check` does not depend on it | ✓ 2026-12-22 | |
| 1.22 | test | R5 | `tests/test_dev_checks.py` | DEV-AC5 | The CI test also asserts that a step of the workflow runs `make firmware-check`, keeping the triggers and `make check` assertions | ✓ 2026-12-22 | |
| 1.23 | code | R5 | `scripts/firmware-check.sh` | | New script: `set -euo pipefail`; find `firmware/` from the script's own path; `mktemp -d` with a `trap` that removes it; copy `speaker.yaml`, and the example as `secrets.yaml`, into it; `uv run --project <firmware> --locked esphome config <copy>/speaker.yaml` | ✓ 2026-12-22 | |
| 1.24 | code | R5 | `Makefile` | | Add the target `firmware-check` (also in `.PHONY`), apart from `check`, running `bash scripts/firmware-check.sh`; rewrite the comment on lines 1-2 so it says CI runs `make check` and `make firmware-check` | ✓ 2026-12-22 | |
| 1.25 | code | R5 | `.github/workflows/ci.yml` | | Add a job `firmware` with the same pinned checkout and setup-uv steps as `check`, then `make firmware-check` | ✓ 2026-12-22 | |
| 1.26 | chore | R1 | `.pre-commit-config.yaml` | | Give `check-yaml` `exclude: ^firmware/speaker\.yaml$`, since it refuses `!secret` and `!lambda` | ✓ 2026-12-22 | |

### Phase 2: Voice turns

Goal: the configuration holds a spoken turn with the gateway: wake word on the device, playback, interruption by the wake word, and `speak`.
Weight: heavy (large-context)

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 2.1 | test | R6 | `tests/test_speaker_voice.py` | SPK-AC1 | New file, reading the configuration with `tests/esphome_yaml.py`: `micro_wake_word` has the model `okay_nabu`, `stop_after_detection: false`, and is started on boot; on a wake word `start_wake_turn` runs only when `voice_assistant.connected`, no turn runs, `interrupt` is not running and the speaker is not muted, and it calls `voice_assistant.start` with `wake_word: "Okay Nabu"` | ✓ 2026-12-22 | |
| 2.2 | test | R6 | `tests/test_speaker_voice.py` | SPK-AC2 | `voice_assistant` has no `use_wake_word` and no `wake_word_audio`, and `voice_assistant.start` appears only in `start_wake_turn` and in the action `speak` | ✓ 2026-12-22 | |
| 2.3 | test | R6 | `tests/test_speaker_voice.py` | SPK-AC3 | The microphone that `voice_assistant` and `micro_wake_word` use is the one of `aec_speexdsp`, at 16000 Hz, 16 bit, mono | ✓ 2026-12-22 | |
| 2.4 | test | R6 | `tests/test_speaker_voice.py` | SPK-AC4 | `on_stt_vad_end` sets `turn_recording` false and runs `apply_mute`, which mutes the microphone only when the mute switch is on or the turn is a recording `say` turn; no script but `turn_limit` stops a turn in the gateway's place, so the end of the recording is left to the voice assistant and the gateway | ✓ 2026-12-22 | |
| 2.5 | test | R7 | `tests/test_speaker_voice.py` | SPK-AC5 | The speaker of `voice_assistant` is the one of `aec_speexdsp` at 16000 Hz, 16 bit, mono, with the `es8311` as its `audio_dac`; there is no `media_player`, and nothing but `interrupt` and `on_client_disconnected` cuts playback | ✓ 2026-12-22 | |
| 2.6 | test | R7 | `tests/test_speaker_voice.py` | SPK-AC6 | The 100 ms interval clears `turn_recording`, `turn_is_say`, `stream_open` and `speech_playing` and runs `apply_mute` once no turn runs and a flag is set, and `voice_assistant` has no sounds | ✓ 2026-12-22 | |
| 2.7 | test | R7 | `tests/test_speaker_voice.py` | SPK-AC7 | `on_client_disconnected` runs `speaker.stop` and plays nothing | ✓ 2026-12-22 | |
| 2.8 | test | R7 | `tests/test_speaker_voice.py` | SPK-AC8 | `turn_limit` is `mode: restart` and waits 30 s; a wake turn, a `say` turn and a turn whose recording has ended are each ended by it when the gateway sends nothing, also when it has opened the stream of an answer and sends no audio, and while an answer plays it is run again and again, so it ends only one that broke off | ✓ 2026-12-22 | |
| 2.9 | test | R7 | `tests/test_speaker_voice.py` | SPK-AC25 | Neither `apply_mute` nor the mute switch touches the speaker or the amplifier, so speech reaches a muted speaker | ✓ 2026-12-22 | |
| 2.10 | test | R8 | `tests/test_speaker_voice.py` | SPK-AC9 | On a wake word `interrupt` runs only when `speech_playing` and not muted, and its first step is `switch.turn_off: amplifier`, followed by clearing `speech_playing` and `stream_open`; with the stream open and no audio in the loudspeaker yet, `speech_playing` stays false, so nothing is interrupted and the ring shows thinking | ✓ 2026-12-22 | |
| 2.11 | test | R8 | `tests/test_speaker_voice.py` | SPK-AC10 | The event entity named `barge_in` has the type `wake_word`, and `interrupt` triggers it | ✓ 2026-12-22 | |
| 2.12 | test | R8 | `tests/test_speaker_voice.py` | SPK-AC11 | `interrupt` is `mode: single`; it waits at most 1800 ms for the turn to end; only if the turn still runs it passes `VOICE_ASSISTANT_TTS_STREAM_END` and `VOICE_ASSISTANT_RUN_END` to `on_event` and drops the audio that still arrives until no turn runs; it runs `start_wake_turn` once, only if connected and not muted | ✓ 2026-12-22 | |
| 2.13 | test | R8 | `tests/test_speaker_voice.py` | SPK-AC29 | `interrupt` leaves the amplifier off, and `on_tts_stream_start` of the next answer turns it on; every turn first clears the mark of an earlier stream (SPK-AC5); `aec_speexdsp` is pinned to a 40-character commit and takes the third ES7210 input as its reference | ✓ 2026-12-22 | |
| 2.14 | test | R9 | `tests/test_speaker_voice.py` | SPK-AC12 | The API action `speak` has no arguments and, only when connected, with no turn running and `interrupt` not running, sets `turn_recording` and `turn_is_say`, runs `apply_mute` and calls `voice_assistant.start` with `wake_word: "say"` | ✓ 2026-12-22 | |
| 2.15 | test | R9 | `tests/test_speaker_voice.py` | SPK-AC13 | Every step of `speak` is under the condition that no turn runs, so a call during a turn does nothing | ✓ 2026-12-22 | |
| 2.16 | code | R8 | `firmware/speaker.yaml` | | Audio as under Audio and turns: `es7210` at 0x40 (`tdm: true`, `channel_gains`) and `es8311` at 0x18; `external_components` with `aec_speexdsp` from https://github.com/MichalZaniewicz/esphome-aec at the full 40-character hash of commit 3b167408, its keys taken from the component's documentation at that commit and the board configuration at commit 5adbf06d; it owns the bus on MCLK 12, BCLK 13, LRCLK 14, data in 15, data out 16, takes the third ES7210 input as reference and gives one microphone and one speaker, 16 kHz, 16 bit, mono, with the `es8311` as `audio_dac` of the speaker; the file header credits `okay_nabu` (Apache-2.0, Open Home Foundation, Kevin Ahrendt), `aec_speexdsp` (MIT, SpeexDSP BSD) and the MIT configuration, keeping the notices of copied text | ✓ 2026-12-22 | |
| 2.17 | code | R6, R7, R9 | `firmware/speaker.yaml` | | Turns: `micro_wake_word` (a `models:` list with `okay_nabu`, `stop_after_detection: false`, started on boot), `voice_assistant` on that microphone and speaker with no `use_wake_word`, `wake_word_audio`, `media_player`, sounds or timeout; the four globals, not restored; scripts `start_wake_turn`, `apply_mute` and `turn_limit` (`mode: restart`: after 30 s a running turn gets `voice_assistant.stop` and a `VOICE_ASSISTANT_RUN_END` through `on_event`; run by `start_wake_turn`, `speak` and `on_stt_vad_end`, run again by the 100 ms interval while an answer plays); the template switch `mic_muted` with `optimistic: true`, `restore_mode: RESTORE_DEFAULT_OFF`, `internal: true`; the wake word handler; the action `speak`; `on_stt_vad_end`, `on_tts_stream_start`, `on_client_disconnected`; the 100 ms interval that sets `speech_playing` when `stream_open` and `loudspeaker` has buffered data, and clears the flags | ✓ 2026-12-22 | |
| 2.18 | code | R8 | `firmware/speaker.yaml` | | Interruption: the `event` entity `barge_in` with type `wake_word` and the script `interrupt` (`mode: single`): amplifier off, clear `speech_playing` and `stream_open`, trigger the event, `speaker.stop` every 10 ms until no turn runs for at most 1800 ms; if the turn still runs a lambda passes a `VoiceAssistantEventResponse` to `on_event` with `VOICE_ASSISTANT_TTS_STREAM_END`, then with `VOICE_ASSISTANT_RUN_END`; while a turn runs, `speaker.stop` every 10 ms; amplifier on, and if connected and not muted run `start_wake_turn` | ✓ 2026-12-22 | |

### Phase 3: Ring, mute and volume

Goal: the ring shows the seven states, the mute button mutes the microphones and is kept, and the volume buttons set a kept volume.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 3.1 | test | R10 | `tests/test_speaker_voice.py` | SPK-AC14 | `show_state` has one `light.turn_on` for each of the seven states, and no two have the same colour and effect | ✓ 2026-12-22 | |
| 3.2 | test | R10 | `tests/test_speaker_voice.py` | SPK-AC15 | The state computation tests `speech_playing` first and gives speaking (solid green), muted or not | ✓ 2026-12-22 | |
| 3.3 | test | R10 | `tests/test_speaker_voice.py` | SPK-AC16 | Second in order, not `wifi.connected` gives no Wi-Fi (red, slow pulse), ahead of muted | ✓ 2026-12-22 | |
| 3.4 | test | R10 | `tests/test_speaker_voice.py` | SPK-AC17 | Third, not `voice_assistant.connected` gives no gateway (orange, slow pulse), which a log reader does not change | ✓ 2026-12-22 | |
| 3.5 | test | R10 | `tests/test_speaker_voice.py` | SPK-AC18 | Fourth, the mute switch on gives muted (solid red), ahead of listening and thinking | ✓ 2026-12-22 | |
| 3.6 | test | R10 | `tests/test_speaker_voice.py` | SPK-AC19 | Fifth, a running turn with `turn_recording`, not `turn_is_say` and `interrupt` not running gives listening (solid blue) | ✓ 2026-12-22 | |
| 3.7 | test | R10 | `tests/test_speaker_voice.py` | SPK-AC20 | Sixth, any other running turn gives thinking (purple, fast pulse) | ✓ 2026-12-22 | |
| 3.8 | test | R10 | `tests/test_speaker_voice.py` | SPK-AC21 | Last, otherwise gives ready (dim white), and the ring is `esp32_rmt_led_strip` on GPIO38 with 7 LEDs, updated by the 100 ms interval on a change of state | ✓ 2026-12-22 | |
| 3.9 | test | R11 | `tests/test_speaker_voice.py` | SPK-AC22 | Key1, expander pin 9, inverted with `delayed_on: 20ms`, toggles `mic_muted`, and either change of the switch runs `apply_mute` | ✓ 2026-12-22 | |
| 3.10 | test | R11 | `tests/test_speaker_voice.py` | SPK-AC23 | The wake word handler starts no turn while `mic_muted` is on | ✓ 2026-12-22 | |
| 3.11 | test | R11 | `tests/test_speaker_voice.py` | SPK-AC24 | `apply_mute` runs `microphone.mute` whenever `mic_muted` is on, in a turn or not, and nothing else unmutes the microphone | ✓ 2026-12-22 | |
| 3.12 | test | R11 | `tests/test_speaker_voice.py` | SPK-AC26 | `mic_muted` has `restore_mode: RESTORE_DEFAULT_OFF`, `preferences` has `flash_write_interval: 0s`, boot at priority -100 runs `apply_mute` before `micro_wake_word.start`, and the end of a turn runs `apply_mute` | ✓ 2026-12-22 | |
| 3.13 | test | R12 | `tests/test_speaker_voice.py` | SPK-AC27 | `volume_step` goes from 1 to 10 in steps of 1 with `initial_value: 6`, a change sets `speaker.volume_set` to 0.50 + 0.03 × step, and Key2 (pin 10) decrements and Key3 (pin 11) increments with `cycle: false` | ✓ 2026-12-22 | |
| 3.14 | test | R12 | `tests/test_speaker_voice.py` | SPK-AC28 | `volume_step` has `restore_value: true`, `preferences` writes at once, and boot sets the volume from it | ✓ 2026-12-22 | |
| 3.15 | code | R10 | `firmware/speaker.yaml` | | Ring as under Ring, buttons, volume: `esp32_rmt_led_strip` on GPIO38, 7 LEDs, `WS2812`, `GRB`, `internal: true`, with `pulse` effects; the 100 ms interval runs the script `update_ring`, which computes the state by the table, first match wins, and on a change runs the script `show_state` with one `light.turn_on` per state | ✓ 2026-12-22 | |
| 3.16 | code | R11, R12 | `firmware/speaker.yaml` | | The internal template number `volume_step` (1 to 10, step 1, `initial_value: 6`, `restore_value: true`, on value `speaker.volume_set`); `mic_muted` runs `apply_mute` on either change; the three internal buttons on expander pins 9 to 11 (inverted, `delayed_on: 20ms`) for mute, volume down and volume up with `cycle: false`; on boot at priority -100 `apply_mute`, set the volume, then `micro_wake_word.start`; `preferences: flash_write_interval: 0s` | ✓ 2026-12-22 | |

### Phase 4: Guide and documents

Goal: the guide takes the owner from a saved flash copy to a flashed, updated, read and restored speaker, and the repository's documents describe the firmware and its check.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 4.1 | test | R13 | `tests/test_speaker_setup.py` | SPS-AC14 | `docs/speaker-guide.md` gives `read-flash 0 0x1000000` with the size check of 16777216 bytes before the first `esphome upload` and the first `write-flash` | ✓ 2026-12-22 | |
| 4.2 | test | R13 | `tests/test_speaker_setup.py` | SPS-AC15 | The guide gives `write-flash 0 speaker-flash.bin` | ✓ 2026-12-22 | |
| 4.3 | test | R13 | `tests/test_speaker_setup.py` | SPS-AC16 | The guide gives `esphome compile` and `esphome upload --device` with a serial port | ✓ 2026-12-22 | |
| 4.4 | test | R13 | `tests/test_speaker_setup.py` | SPS-AC17 | The guide gives `esphome upload` with `--device homespeaker.local` | ✓ 2026-12-22 | |
| 4.5 | test | R13 | `tests/test_speaker_setup.py` | SPS-AC18 | The guide gives `esphome logs` | ✓ 2026-12-22 | |
| 4.6 | test | R1 | `tests/test_speaker_setup.py` | SPS-AC1 | Every `esphome` and `esptool` command of the guide runs through `uv run --project firmware --locked` | ✓ 2026-12-22 | |
| 4.7 | docs | R13 | `docs/speaker-guide.md` | | New guide in the order under Guide: set up the secrets file (new key, warning about the example's public key, `SPEAKER_API_KEY` and `SPEAKER_HOST`); save the flash, keeping the copy outside the repository; build, flash over USB, update over the air, read logs, restore; another network with Improv Serial and its limits; buttons, ring looks, the 30 seconds after which a hung gateway is given up, credits and the board checks; that an Intel Mac cannot build the firmware; every command through `uv run --project firmware --locked` | ✓ 2026-12-22 | |
| 4.8 | docs | R13, R5 | `README.md` | | Line 6: the current state names the speaker's firmware; line 63: `make firmware-check` and CI running it; the layout lists `firmware/`; the documentation list links the speaker guide | ✓ 2026-12-22 | |
| 4.9 | docs | R5 | `CLAUDE.md` | | Line 17 no longer calls `make check` everything CI runs, and the command list gains `make firmware-check` | ✓ 2026-12-22 | |
| 4.10 | docs | R1, R5, R13 | `CHANGELOG.md` | | The Unreleased `Added` list gains the speaker's firmware, `make firmware-check` in CI and the speaker guide | ✓ 2026-12-22 | |

## 3. Verification

- `make check`
- `uv run pytest tests/test_speaker_setup.py tests/test_speaker_voice.py tests/test_dev_checks.py tests/test_stack.py tests/test_readme.py tests/conftest.py tests/fake_feeds.py tests/esphome_yaml.py`

`make check` runs the lint, the format check, the types, the shell syntax of the new script and the whole test suite.

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_speaker_setup.py` | `uv run pytest tests/test_speaker_setup.py tests/test_speaker_voice.py tests/test_dev_checks.py tests/test_stack.py tests/test_readme.py tests/conftest.py tests/fake_feeds.py tests/esphome_yaml.py` |
| AC 2 | `tests/test_speaker_voice.py` | `uv run pytest tests/test_speaker_setup.py tests/test_speaker_voice.py tests/test_dev_checks.py tests/test_stack.py tests/test_readme.py tests/conftest.py tests/fake_feeds.py tests/esphome_yaml.py` |
| AC 3 | `tests/test_speaker_voice.py` | `uv run pytest tests/test_speaker_setup.py tests/test_speaker_voice.py tests/test_dev_checks.py tests/test_stack.py tests/test_readme.py tests/conftest.py tests/fake_feeds.py tests/esphome_yaml.py` |
| AC 4 | `tests/test_speaker_voice.py` | `uv run pytest tests/test_speaker_setup.py tests/test_speaker_voice.py tests/test_dev_checks.py tests/test_stack.py tests/test_readme.py tests/conftest.py tests/fake_feeds.py tests/esphome_yaml.py` |
| AC 5 | `tests/test_speaker_voice.py` | `uv run pytest tests/test_speaker_setup.py tests/test_speaker_voice.py tests/test_dev_checks.py tests/test_stack.py tests/test_readme.py tests/conftest.py tests/fake_feeds.py tests/esphome_yaml.py` |
| AC 6 | `tests/test_speaker_voice.py` | `uv run pytest tests/test_speaker_setup.py tests/test_speaker_voice.py tests/test_dev_checks.py tests/test_stack.py tests/test_readme.py tests/conftest.py tests/fake_feeds.py tests/esphome_yaml.py` |
| AC 7 | `tests/test_speaker_setup.py` | `uv run pytest tests/test_speaker_setup.py tests/test_speaker_voice.py tests/test_dev_checks.py tests/test_stack.py tests/test_readme.py tests/conftest.py tests/fake_feeds.py tests/esphome_yaml.py` |
| AC 8 | `tests/test_speaker_setup.py` | `uv run pytest tests/test_speaker_setup.py tests/test_speaker_voice.py tests/test_dev_checks.py tests/test_stack.py tests/test_readme.py tests/conftest.py tests/fake_feeds.py tests/esphome_yaml.py` |
| AC 9 | `tests/test_speaker_setup.py` | `uv run pytest tests/test_speaker_setup.py tests/test_speaker_voice.py tests/test_dev_checks.py tests/test_stack.py tests/test_readme.py tests/conftest.py tests/fake_feeds.py tests/esphome_yaml.py` |
| AC 10 | `tests/test_dev_checks.py` | `uv run pytest tests/test_speaker_setup.py tests/test_speaker_voice.py tests/test_dev_checks.py tests/test_stack.py tests/test_readme.py tests/conftest.py tests/fake_feeds.py tests/esphome_yaml.py` |
| AC 11 | `tests/test_speaker_setup.py` | `uv run pytest tests/test_speaker_setup.py tests/test_speaker_voice.py tests/test_dev_checks.py tests/test_stack.py tests/test_readme.py tests/conftest.py tests/fake_feeds.py tests/esphome_yaml.py` |

For AC 1 the tests prove the pinned ESPHome (SPS-AC1) and what a compile reads from the repository (row 1.27). That `esphome config` accepts the configuration and `esphome compile` exits 0 is shown only by the hand runs under For the code step.

`tests/conftest.py` and `tests/fake_feeds.py` carry ids of the dev-checks spec, and `tests/esphome_yaml.py` carries `SPS-AC3`; none holds tests of its own, and they are named beside the test files, so pytest loads them in the same run.

`tests/test_eval_sample.py` is not listed on its own: it reads `evals/README.md`, not the root `README.md` that a row changes, and `make check` runs it with the whole suite.

## 4. Docs to update

- `docs/speaker-guide.md`: new, the guide of SPS-B14 to SPS-B18
- `README.md`: line 6 (current state), line 63 (what must pass and what CI runs), and the layout and documentation lists lack `firmware/` and the guide
- `CLAUDE.md`: line 17 calls `make check` everything CI runs, and the command list lacks `make firmware-check`
- `CHANGELOG.md`: the Unreleased `Added` list lacks the firmware, its check and its guide
