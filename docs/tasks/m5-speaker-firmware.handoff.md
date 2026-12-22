# Hand-off: m5-speaker-firmware

## Problem

The repository has no firmware for the speaker (Waveshare ESP32-S3-AUDIO-Board) and no spec of what it does. The task asks for an ESPHome configuration with an on-device "Okay Nabu" wake word, its check in `make` and CI, an example secrets file and a guide; the speaker talks only to the voice gateway of `docs/tasks/m4-voice-gateway.task.md`, built at the same time.

## Gaps closed

- G1: `docs/specs/speaker-voice.spec.md` (SPK-B1, SPK-B2, SPK-B3, SPK-B5, SPK-B9, SPK-B11)
- G2: `docs/specs/speaker-voice.spec.md` (SPK-B3 to SPK-B13), on the contract of `docs/adr/voice-connection-between-gateway-and-speaker.adr.md` and `docs/research/esphome-voice-connection.rsrch.md`
- G3: `docs/specs/speaker-voice.spec.md` (SPK-B14 to SPK-B21)
- G4: `docs/specs/speaker-voice.spec.md` (SPK-B22 to SPK-B27)
- G5: `docs/specs/speaker-setup.spec.md` (SPS-B6 to SPS-B13)
- G6: `docs/specs/speaker-setup.spec.md` (SPS-B3 to SPS-B5)
- G7: `docs/specs/dev-checks.spec.md` (DEV-B1, DEV-B5, DEV-B10) and `docs/specs/speaker-setup.spec.md` (SPS-B1, SPS-B2)
- G8: covered by DEV-B6 and DEV-AC6 in `docs/specs/dev-checks.spec.md`; nothing changed for it
- G9: `docs/specs/speaker-setup.spec.md` (SPS-B14 to SPS-B18)
- G10: `docs/research/waveshare-audio-board-facts.rsrch.md` (F1 to F12; F11 and F12 cover the two community troubles)
- G11: `docs/adr/esphome-in-its-own-uv-project.adr.md`
- G12: `docs/research/speaker-firmware-licences.rsrch.md`

## Uncertainties closed

- U1: Answered: yes, the speaker plays speech outside a spoken turn: the gateway calls the action `speak` and the speaker runs a voice turn with the phrase `say` (`docs/adr/voice-connection-between-gateway-and-speaker.adr.md`, line 45, point 4). A muted speaker still plays it (default of U9), and the ring shows speaking while it plays (SPK-B15).
- U2: Answered: audio goes both ways on the API connection and the client's events drive the states; a `speaker` output offers no way to stop an answer and drops audio outside a turn (`docs/research/esphome-voice-connection.rsrch.md`, F1 to F6 and F10; the contract is points 1 to 4 of the connection record, lines 42-45).
- U3: Answered: a project's small test on this board heard no wake word over music without echo cancellation and all of them with it (`docs/research/waveshare-audio-board-facts.rsrch.md`, F8, F9 `uncertain`, conclusion 3). SPK-B9 and SPK-B11 state criterion 4; the plan brings echo cancellation and the board check confirms it.
- U4: Answered: ESPHome 2026.12.2 allows Python 3.12 to 3.15 and pins `PyYAML==6.0.4` against the project's `pyyaml>=6.0.5`, so one lock cannot hold both (https://pypi.org/pypi/esphome/2026.12.2/json, `pyproject.toml` line 15). Decided in `docs/adr/esphome-in-its-own-uv-project.adr.md`.
- U5: Answered: Improv Serial on the USB port; a network given that way replaces the configured one until a firmware with another configuration or ESPHome version is installed (`docs/research/waveshare-audio-board-facts.rsrch.md`, F10). Stated in SPS-B7 and SPS-B8.
- U6: Assumed: the speaker keeps ESPHome's restart after 15 minutes without a client holding its key, which also fires without Wi-Fi (SPS-B13; `esphome/components/api/api_server.cpp` of 2026.12.2). If wrong: the speaker restarts now and then while the gateway or the network is down, and each USB provisioning has 15 minutes per boot; turning it off changes SPS-B13 and two settings.
- U7: Answered: "gateway" is the client that has subscribed to the voice assistant, not any API client; a log reader also uses the API (connection record, point 5; `docs/research/esphome-voice-connection.rsrch.md`, F8). Stated in the Purpose of the voice spec and in SPK-B17.
- U8: Assumed: default a: the voice turn ends with no sound when the connection is lost, and the speaker has no time limit of its own, since ESPHome has none while it records or waits for an answer unless `wake_word_audio` is set (`docs/research/esphome-voice-connection.rsrch.md`, F11; SPK-B7, SPK-B8). If wrong: a hung gateway leaves the speaker listening or thinking until it disconnects.
- U9: Assumed: default a: recording stops at once, answers and other speech still play (SPK-B5, SPK-B24). If wrong: audio is sent after the owner muted, or a wanted answer is cut off.
- U10: Assumed: default a: mute is kept over a restart and a power cut (SPK-B25). If wrong: the owner finds the speaker deaf after a power cut.
- U11: Assumed: default a: speaking first, then no Wi-Fi or no gateway, then muted (SPK-B15 to SPK-B18). If wrong: the owner cannot tell at a glance that the speaker is muted.
- U12: Assumed: default a: CI validates only; the compile is run by hand before merge (DEV-B10). If wrong: a change that no longer builds reaches `main`.
- U13: Assumed: default a: `make firmware-check` is apart from `make check`, and CI runs both (DEV-B1, DEV-B5). If wrong: a green `make check` can still fail in CI.

## Changed documents

- `docs/specs/speaker-voice.spec.md`: new
- `docs/specs/speaker-setup.spec.md`: new
- `docs/specs/dev-checks.spec.md`: DEV-B1 retitled, DEV-B5 and DEV-AC5 cover the firmware check, DEV-B10 and DEV-AC10 new, Purpose and Depends on
- `docs/specs/overview.spec.md`: Purpose names the speaker and its two specs
- `docs/adr/esphome-in-its-own-uv-project.adr.md`: new
- `docs/adr/python-project-at-the-repository-root.adr.md`: pointer line only
- `docs/adr/python-version-3-14.adr.md`: pointer line only
- `docs/adr/voice-connection-between-gateway-and-speaker.adr.md`: pointer line only
- `docs/research/esphome-voice-connection.rsrch.md`: F10, F11, a source and conclusions 5 and 6 added
- `docs/research/waveshare-audio-board-facts.rsrch.md`: F11, F12, sources and conclusions added
- `docs/research/speaker-firmware-licences.rsrch.md`: new

## Decisions

- U8: default taken a
- U9: default taken a
- U10: default taken a
- U11: default taken a
- U12: default taken a
- U13: default taken a

## Inferred behaviours

- SPK-B4, SPK-B6: connection record, point 2 (the gateway ends the recording and the turn)
- SPK-B7, SPK-B8: default of U8; `docs/research/esphome-voice-connection.rsrch.md`, F11
- SPK-B10, and the 2 seconds of SPK-B11: connection record, point 3
- SPK-B12, SPK-B13: connection record, point 4; that `speak` needs a gateway is ESPHome's own, as a start with no subscriber returns to idle (`voice_assistant.cpp` of 2026.12.2, `request_start`)
- SPK-B15 to SPK-B18 (the order between states): default of U11
- SPK-B24: default of U9
- SPK-B25: default of U10, and point 4 of the connection record (a `say` turn leaves the mute as it was)
- SPS-B4 (the build's files, beyond the secrets file): inferred from criterion 8, since a build carries the values it was built with
- SPS-B6: criterion 8 read as what the secrets file is for
- SPS-B8: `docs/research/waveshare-audio-board-facts.rsrch.md`, F10 (`wifi_component.cpp`)
- SPS-B13: ESPHome's default restart, U6
- DEV-B10 ("compiling nothing"): default of U12

## Open questions

- Should the speaker restart while it is offline (U6)? Options: a) keep ESPHome's restart after 15 minutes without a client; b) never restart for want of a network or a client. Until answered: a

## Left to the plan

- Settle first, SPK-B9 and SPK-B11: the connection record sends `TTS_STREAM_START`, after which a playing answer ends only on the gateway's `TTS_STREAM_END` or a lost connection; `voice_assistant.stop` does nothing then, and `voice_assistant.start` acts only when idle (`esphome-voice-connection.rsrch.md`, F4, F10). The configuration has to silence the speaker by other means. With a silent gateway, the new turn at 2 seconds (SPK-B11) needs a way to end the old one, and discovery found none among the public actions. Without `TTS_STREAM_START` a 2-second watchdog ends the turn, but that changes point 2 of the record, which the gateway follows
- SPK-B9 needs echo cancellation: `aec_speexdsp` pinned to a commit, which takes over the I2S bus, with credit (`waveshare-audio-board-facts.rsrch.md`, F7, F9; `speaker-firmware-licences.rsrch.md`, F5)
- `wake_word_audio` stays unset: it sends sound from before the wake word and ends turns on its own limit (`esphome-voice-connection.rsrch.md`, F11; SPK-B2, SPK-B8)
- Volume step, range and first-start value, and whether the lowest step is silent (U14)
- Which button does what, and each state's colour or animation (U15): the plan chooses. The triage note expects the guide to record them, which no behaviour asks for, so the plan puts them in the guide or says why not
- Host name and the secrets file's name and keys; the connection record fixes `api_encryption_key` (U16)
- Microphone gain (U17; `waveshare-audio-board-facts.rsrch.md`, F12)
- The placeholder key is one non-zero byte repeated (SPS-B5), since ESPHome rejects an all-zero key (`esphome/components/noise/__init__.py` of 2026.12.2); check that gitleaks passes it (U18)
- A wake word while the speaker listens or thinks, or in a `say` turn before its speech: no criterion says, and `voice_assistant.start` acts only when idle
- From an interrupting wake word to the new turn (up to 2 seconds): what is said then is not sent, and no behaviour says what the ring shows
- What the ring shows while a `say` turn records, and in a pause between two pieces of an answer
- `speak` with no gateway (no turn starts), or called by another client that holds the key; ESPHome refuses a second voice subscriber
- A gateway that never ends the recording keeps receiving audio until it disconnects or mute is pressed (SPK-B8)
- The speaker holds 16 KiB of answer audio; the gateway paces (`esphome-voice-connection.rsrch.md`, F3)
- A wrong password given over USB: ESPHome clears the configured networks until the next restart (`improv_serial_component.cpp`, `clear_sta()` on failure)
- Any configuration or ESPHome change drops a network given over USB (SPS-B8); the guide says so
- Improv needs the logger on the board's USB serial port; expander pins EXIO6 and EXIO7 are not driven (`waveshare-audio-board-facts.rsrch.md`, F6)
- ESPHome writes saved values to flash every minute by default (`preferences`, `flash_write_interval`), so a power cut just after a press can lose a mute (SPK-B25) or a volume
- First start: a speaker never muted and never set in volume
- A build with the example's values gives a speaker whose key is public: the guide warns, or the build refuses
- The firmware check must not need, change or remove a developer's own secrets file (DEV-B10)
- The wake word's manifest and external components come over the network, so a test cannot run the check (DEV-B7)
- The model is fetched from the models repository's `main` branch; a URL at a commit would pin it
- OTA: ESPHome now prefers encryption to a password and does not combine them; criterion 7 asks for the password (SPS-B11)
- `.gitignore` names neither a secrets file nor ESPHome's `.esphome/` folder (SPS-B4)
- `check-yaml` in `.pre-commit-config.yaml` may refuse ESPHome's `!secret` tag (not verified)
- The guide says where to keep the flash copy, which may hold secrets; `.gitignore` already leaves out `*.bin`
- Text taken from an MIT configuration keeps its notice; nothing is copied from GPL-3.0 pages (`speaker-firmware-licences.rsrch.md`, conclusions 2 and 3)
- `esphome compile` runs once by hand before merge (U12), which also checks the decision record's assumption on Python 3.13
- Lines the change makes false: `CLAUDE.md` line 17, `Makefile` lines 1-2, `README.md` line 63; `README.md` also lacks `firmware/` in its layout and the guide in its list
- `docs/adr/scan-for-secrets-with-gitleaks.adr.md` line 50 says keys live only in `.env` on the Pi; the speaker's secrets file on the build machine is a second place. That record is accepted and was not edited

## Reach

- `Makefile` (lines 1-6): the `check` target and the comment that says it is everything CI runs
- `.github/workflows/ci.yml` (lines 17-30): the job that runs `make check`
- `tests/test_dev_checks.py` (lines 56-78): reads the CI workflow (DEV-AC5)
- `.pre-commit-config.yaml` (lines 14-23): its YAML and file hooks run on every new file
- `.gitignore` (lines 58-70): what git leaves out
- `tempergraph.commands.json` (lines 1-15): command list without `make firmware-check`
- `CLAUDE.md` (lines 15-22): the commands it lists
- `README.md` (lines 47-85): layout, change process and documentation list

## Reading list

- `docs/specs/speaker-voice.spec.md` (SPK-B1 to SPK-B27): what the speaker does in voice turns, on the ring and with its buttons
- `docs/specs/speaker-setup.spec.md` (SPS-B1 to SPS-B18): the pin, secrets, network, access and guide
- `docs/specs/dev-checks.spec.md` (DEV-B1, DEV-B5, DEV-B10, DEV-AC5, DEV-AC10): the firmware check and CI
- `docs/adr/voice-connection-between-gateway-and-speaker.adr.md` (lines 38-47): the contract the configuration implements
- `docs/adr/esphome-in-its-own-uv-project.adr.md` (Decision, A1): where ESPHome and its lock go
- `docs/research/esphome-voice-connection.rsrch.md` (F1 to F11): the voice assistant's limits
- `docs/research/waveshare-audio-board-facts.rsrch.md` (F1 to F12): pins, addresses, USB, echo cancellation, troubles
- `docs/research/speaker-firmware-licences.rsrch.md` (conclusions 1 to 4): what may be copied and credited
- `docs/tasks/m5-speaker-firmware.task.md` (line 5): the board's wiring
- `Makefile` (lines 1-29): where `firmware-check` goes
- `.github/workflows/ci.yml` (lines 17-53): the jobs CI has and how actions are pinned
- `tests/test_dev_checks.py` (lines 45-78): how the checks' configuration is tested
- `tests/test_stack.py` (lines 72-88): how a placeholder rule is tested
- `.gitignore` (lines 38-91): where the new ignore lines go
- `.pre-commit-config.yaml` (lines 14-24): hooks a new YAML file passes
- `pyproject.toml` (lines 1-33): the root project that stays as it is
- `README.md` (lines 47-89): where the guide is linked and `make check` is described
- `CLAUDE.md` (lines 13-22): the command list that says `make check` is all CI runs
- `tempergraph.commands.json` (lines 1-15): where a new check command would be listed
