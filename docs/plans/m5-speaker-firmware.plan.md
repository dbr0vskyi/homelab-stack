---
task: m5-speaker-firmware
complexity: complex
status: planned
specs: [docs/specs/speaker-voice.spec.md, docs/specs/speaker-setup.spec.md, docs/specs/dev-checks.spec.md]
---

# Plan: firmware of the home speaker

## 0. Hand-off

- Triage note: `docs/tasks/m5-speaker-firmware.triage.md`; discovery hand-off: `docs/tasks/m5-speaker-firmware.handoff.md`
- Specs read: `docs/specs/speaker-voice.spec.md`, `docs/specs/speaker-setup.spec.md`, `docs/specs/dev-checks.spec.md`
- Why this design: one ESPHome file, `firmware/speaker.yaml`, in a uv project of its own, implements the connection record with documented features plus one lambda (Interruption, below). With no board and no network in tests, the tests read the configuration and run the check script against a stand-in `uv`.
- Files opened beyond the reading list: the rule files (the format); `tests/test_readme.py` (it reads `README.md`, which changes); `CHANGELOG.md` and `docs/plans/` (earlier plans add a changelog entry); `.python-version` (uv would read 3.14 for `firmware/`); `scripts/check-shell-syntax.sh` (it parses the new script); `docs/specs/overview.spec.md` (edited by discovery, pinned by `tests/test_stack.py`); `docs/tasks/m4-voice-gateway.task.md` (the other end); `docs/adr/scan-for-secrets-with-gitleaks.adr.md` (named by the hand-off).

**Before the code step (not verified by this run)**

- `firmware/uv.lock` is written by `uv lock --project firmware` only, never by hand; it needs the network. Without it the lock row stays open.
- The keys of `aec_speexdsp` were not read. Take them from the component's own documentation at commit 3b167408 (https://github.com/MichalZaniewicz/esphome-aec) and the board's MIT configuration at commit 5adbf06d (research note). `ref:` takes the full 40-character hash of that commit. Without access to them the echo-cancellation row stays open.
- The `on_event` call under Interruption was not read in ESPHome's source. `esphome compile` shows that it compiles, the board that it ends the turn. If it does not compile, leave the row open and say so; do not patch the component (rejected by the connection record).
- `make firmware-check` and `esphome compile` are not in `tempergraph.commands.json`, so no gate runs them. They are run by hand before merge, with the example copied as `firmware/secrets.yaml` for the compile (SPS-AC2); also add an unknown option once and see the check fail (DEV-AC8).

**Files and names**

- `firmware/pyproject.toml`: project `homespeaker-firmware`, `requires-python = "==3.13.*"`, `dependencies = ["esphome==2026.12.2"]`, no build system. `firmware/.python-version`: `3.13`. `firmware/uv.lock`.
- `firmware/.gitignore`: `/.esphome/` and `/secrets.yaml`. ESPHome writes such a file itself when there is none, so it is committed. The root `.gitignore` stays.
- `firmware/speaker.yaml`: host name `homespeaker` (`homespeaker.local`), friendly name `Home speaker`. `firmware/secrets.example.yaml`: `wifi_ssid: "your_wifi_name"`, `wifi_password: "change_me_wifi_password"`, `ota_password: "change_me_ota_password"`, `api_encryption_key: "AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE="` (32 bytes of 0x01; low entropy, so gitleaks is expected to pass it, which the pre-commit hook confirms).
- `scripts/firmware-check.sh`: `set -euo pipefail`; find `firmware/` from the script's own path; `mktemp -d` with a `trap` that removes it; copy `speaker.yaml`, and the example as `secrets.yaml`, into it; `uv run --project <firmware> --locked esphome config <copy>/speaker.yaml`. `Makefile`: target `firmware-check`, apart from `check`, runs the script; fix the comment on lines 1-2.
- `.github/workflows/ci.yml`: a second job `firmware` with the same pinned checkout and setup-uv steps, then `make firmware-check`.
- `.pre-commit-config.yaml`: `check-yaml` gets `exclude: ^firmware/speaker\.yaml$` (it refuses `!secret` and `!lambda`).

**Tests** (no board, no network, never run ESPHome)

- `tests/esphome_yaml.py`: a typed `yaml.SafeLoader` subclass that keeps `!secret` and `!lambda` as tagged values.
- `tests/test_speaker_setup.py` (SPS ids), `tests/test_speaker_voice.py` (SPK ids), `tests/test_dev_checks.py` (DEV-AC5 also wants `make firmware-check`; DEV-AC8). Every SPK-AC, SPS-AC, DEV-AC5 and DEV-AC8 is carried by a test on the configuration, the files or the guide; behaviour on hardware is the operator's check (triage A1).
- DEV-AC8: run a copy of the script and `firmware/` in `tmp_path`, with a developer's `secrets.yaml` there, and a stand-in `uv` first on `PATH` that records its arguments and the copied files and exits with a chosen code. Assert `config` (not `compile`), the example's values, `--locked`, the code passed on, the developer's file unchanged.
- SPS-AC4: `git check-ignore` on `firmware/secrets.yaml` and a path under `firmware/.esphome/`.

**Board and access** (`firmware/speaker.yaml`, phase 1)

- `esp32`: board `esp32-s3-devkitc-1`, variant `esp32s3`, `flash_size: 16MB`, framework `esp-idf`. `psram`: `octal`, `80MHz`. `logger`: `hardware_uart: USB_SERIAL_JTAG` (Improv needs it). `i2c`: SDA 11, SCL 10, `scan: true`. No `esp-nn` pin.
- `wifi`: `ssid` and `password` by `!secret`, no `ap`; no `captive_portal`, `esp32_improv` or `web_server`. `improv_serial:`.
- `api`: `encryption.key` by `!secret`, `reboot_timeout: 15min` written out. `ota`: platform `esphome`, `password` by `!secret`, no `encryption`.
- `tca9555` at 0x20: pin 8 a `gpio` switch `amplifier` (`restore_mode: ALWAYS_ON`); pins 9 to 11 the buttons (inverted, `delayed_on: 20ms`). Pins 6 and 7 are never configured (USB would be lost).
- Every switch, number, binary sensor and light is `internal: true`. The API shows only the event `barge_in` and the action `speak`.

**Audio and turns** (phase 2)

- Pins: MCLK 12, BCLK 13, LRCLK 14, data in 15, data out 16. `es7210` at 0x40 (`mic_gain: 30DB`, tuned on the board) and `es8311` at 0x18. `aec_speexdsp`, pinned as above, owns the bus, takes the third ES7210 input as reference and gives the one microphone and speaker that the two voice components use, 16 kHz, 16 bit, mono. Name no `audio_dac` on that speaker, so its volume is in software and 1.0 adds no gain.
- The file header credits the model (`okay_nabu`, Apache-2.0, Open Home Foundation, by Kevin Ahrendt), `aec_speexdsp` (MIT, SpeexDSP BSD) and the MIT configuration; text copied from it keeps its copyright and permission notice. Nothing comes from the ESPHome device pages.
- `micro_wake_word`: `model: okay_nabu`, `stop_after_detection: false`, started on boot. `voice_assistant`: that microphone and speaker; no `use_wake_word`, `wake_word_audio`, `media_player`, sounds or timeout.
- Flags (globals, not restored): `turn_recording`, `turn_is_say`, `stream_open`, `speech_playing`.
- Script `start_wake_turn`: `turn_is_say` false, `turn_recording` true, `voice_assistant.start` with `wake_word: "Okay Nabu"`.
- On wake word: if `speech_playing` and not muted, run `interrupt`; else, if `voice_assistant.connected`, no turn runs, `interrupt` is not running and not muted, run `start_wake_turn`; else nothing (also while listening, thinking, or in a `say` turn before its speech).
- `speak` (no arguments): only if connected, no turn runs and `interrupt` is not running: set both turn flags, run `apply_mute`, `voice_assistant.start` with `wake_word: "say"`.
- Script `apply_mute`: `microphone.mute` when the mute switch is on or (`turn_recording` and `turn_is_say`), else `microphone.unmute`.
- `on_stt_vad_end`: `turn_recording` false, `apply_mute`. `on_tts_stream_start`: `stream_open` true. `on_client_disconnected`: `speaker.stop`.
- `interval` of 100 ms: when `stream_open` and the speaker is running, `speech_playing` true; when no turn runs and a flag is set, clear all four and run `apply_mute`.

**Interruption** (script `interrupt`, `mode: single`)

- ESPHome cannot stop a streaming answer, and `speaker.stop` alone is undone by the next audio, so the amplifier is what silences. In order: `switch.turn_off: amplifier`; clear `speech_playing` and `stream_open`; `event.trigger` `barge_in` (entity named `barge_in`, type `wake_word`); wait until no turn runs, at most 1200 ms.
- If the turn still runs (a silent gateway), a lambda builds an `esphome::api::VoiceAssistantEventResponse` with `event_type` `VOICE_ASSISTANT_TTS_STREAM_END` and passes it to the assistant's `on_event`. This is a public C++ method and not a documented feature: an ESPHome upgrade can break it. It is what meets SPK-B11's 2 seconds.
- Then wait until no turn runs, turn the amplifier on, and if connected run `start_wake_turn` (muted meanwhile or not; a muted microphone sends zeros).
- Risk for the gateway's side: events of the old turn sent after it received the new start request would act on the new turn. Check on the board with the gateway.

**Ring, buttons, volume** (phase 3)

- `esp32_rmt_led_strip` on GPIO38, 7 LEDs, `WS2812`, `GRB`, with `pulse` effects. The 100 ms interval computes the state, first match wins, and on a change runs `show_state`, which has one `light.turn_on` per state:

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
- Mute: template switch `mic_muted`, `restore_mode: RESTORE_DEFAULT_OFF`, on either change `apply_mute`. Volume: template number `volume_step`, 1 to 10, step 1, `initial_value: 6`, `restore_value: true`; on value `speaker.volume_set` to step / 10. The lowest step is not silent.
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

- Hand-off `Left to the plan` is settled above (U14 to U18 included), except: `speak` from another key holder behaves as SPK-B12 says, and ESPHome itself refuses a second voice subscriber; a gateway that never ends the recording is what SPK-B8 states; pacing the 16 KiB buffer is the gateway's; the model stays fetched by name from its `main` branch, since no commit hash is known here and the criteria pin ESPHome only.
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
| R5 | AC 10 | `make firmware-check` validates the configuration with the example secrets, compiles nothing and leaves a developer's secrets alone, and CI runs it beside `make check` | DEV-B1, DEV-B5, DEV-B8, DEV-AC5, DEV-AC8 |
| R6 | AC 2 | "Okay Nabu", detected on the device, starts a voice turn when there is a gateway and the speaker is idle and unmuted; only such a turn sends sound, until the gateway ends the recording | SPK-B1, SPK-B2, SPK-B3, SPK-B4, SPK-AC1, SPK-AC2, SPK-AC3, SPK-AC4 |
| R7 | AC 3 | The speaker plays the gateway's speech, muted or not, ends the turn as the gateway does or when it is lost, and puts no time limit on a turn that had no interruption | SPK-B5, SPK-B6, SPK-B7, SPK-B8, SPK-AC5, SPK-AC6, SPK-AC7, SPK-AC8, SPK-AC25 |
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

### Phase 2: Voice turns

Goal: the configuration holds a spoken turn with the gateway: wake word on the device, playback, interruption by the wake word, and `speak`.
Weight: heavy (large-context)

### Phase 3: Ring, mute and volume

Goal: the ring shows the seven states, the mute button mutes the microphones and is kept, and the volume buttons set a kept volume.
Weight: light

### Phase 4: Guide and documents

Goal: the guide takes the owner from a saved flash copy to a flashed, updated, read and restored speaker, and the repository's documents describe the firmware and its check.
Weight: light

## 3. Verification

- `make check`
- `uv run pytest tests/test_speaker_setup.py tests/test_speaker_voice.py tests/test_dev_checks.py tests/test_stack.py tests/test_readme.py`

## 4. Docs to update

- `docs/speaker-guide.md`: new, the guide of SPS-B14 to SPS-B18
- `README.md`: line 6 (current state), line 63 (what must pass and what CI runs), and the layout and documentation lists lack `firmware/` and the guide
- `CLAUDE.md`: line 17 calls `make check` everything CI runs, and the command list lacks `make firmware-check`
- `CHANGELOG.md`: the Unreleased `Added` list lacks the firmware, its check and its guide
