# Triage: m5-speaker-firmware

## Task

`docs/tasks/m5-speaker-firmware.task.md`: add the ESPHome firmware of the home speaker (Waveshare ESP32-S3-AUDIO-Board), its checks and its guide, talking only to the voice gateway of `docs/tasks/m4-voice-gateway.task.md`, built at the same time.

## Acceptance criteria

1. `esphome config` accepts the configuration and `esphome compile` builds it, with the ESPHome version pinned in the repository.
2. After the wake word "Okay Nabu", detected on the device, the device sends the audio that follows to the connected gateway; before it, no audio leaves the device.
3. The device plays the speech that the gateway sends over the same connection.
4. A wake word during playback stops the playback and starts a new turn.
5. The LED ring shows different states for: no Wi-Fi, no gateway, ready, listening, thinking, speaking, and microphones muted.
6. One button mutes and unmutes the microphones, and while they are muted no wake word is detected and the ring shows it; the other two buttons change the volume, which survives a restart.
7. The native API needs an encryption key and over-the-air updates need a password; the device offers no web server and no unencrypted API.
8. The Wi-Fi name and password, the API key and the update password are read from a secrets file that git ignores; the repository holds an example with placeholders, and gitleaks stays green.
9. When the configured Wi-Fi cannot be joined, the device can be given another one over USB, and it never opens a Wi-Fi network without a password.
10. `make firmware-check` validates the configuration with placeholder secrets, and CI runs it.
11. A guide explains how to save a full copy of the board's present flash first, how to build and flash over USB, how to update over the air, how to read the logs, and how to put the saved copy back.

## Intent

- Goal: the owner has a speaker that hears its wake word by itself, holds a spoken turn with the owner's own gateway, shows what it is doing, and can be flashed and restored safely
- In scope: the ESPHome configuration, the pinned ESPHome version, the configuration check in `make` and CI, the example secrets file, the guide
- Out of scope: the voice gateway and anything on the Pi (`m4-voice-gateway.task.md`); Home Assistant; flashing the owner's board; a wake word other than "Okay Nabu"; speech-to-text or text-to-speech on the device; a camera, display or battery the board may support
- Assumptions:
  - A1: this run has no board, so criteria 2 to 6 and 9 are proven by checks on the configuration and its build, and their behaviour on the hardware is confirmed by the operator after flashing. If wrong: the task cannot be accepted without a board in the loop
  - A2: the pin and chip list in the task is a lead, and Waveshare's wiki and schematic win where they differ. If wrong: the configuration drives wrong pins and the board stays silent or deaf
  - A3: exactly one gateway connects to one speaker. If wrong: behaviour is needed for a second client that asks for audio
  - A4: criteria 2 to 4 need only the audio format the gateway task states (16 kHz, 16 bit, mono, both directions). If wrong: the device and the gateway do not understand each other's audio

## Existing documents

- `docs/specs/dev-checks.spec.md`: covers `make check`, CI and the gitleaks scans (DEV-B1, DEV-B4 to DEV-B6); says nothing about a firmware check
- `docs/specs/overview.spec.md`: names the parts of the stack and requires placeholders in `.env.example` (SYS-B4); says nothing about a speaker device or its secrets file
- `docs/specs/settings.spec.md` (read in the capability list only): settings of `homespeaker` on the Pi, not of the device
- `docs/adr/scan-for-secrets-with-gitleaks.adr.md`: gitleaks before commit and over the full history in CI; a false positive needs a reviewed exception
- `docs/adr/python-version-3-14.adr.md`: the project targets Python 3.14, which bears on how ESPHome can be installed
- `docs/adr/python-project-at-the-repository-root.adr.md`: one uv project and lock file at the root, to be split when two parts need conflicting versions of a dependency
- `docs/tasks/m4-voice-gateway.task.md`: a task, not a spec; states the other end of the connection (`subscribe_voice_assistant`, audio format, end of speech found by silence on the gateway, `homespeaker say`)

## Uncertainties

- U1 actors: `homespeaker say` of the gateway task speaks with no wake word; must the device play speech the gateway sends outside a turn? Shapes whether criterion 3 covers unasked speech and what the ring and the mute do then. Route: docs
- U2 dependencies: what does the pinned ESPHome voice assistant offer a client that is not Home Assistant: audio both ways on the API connection, the events that end recording and mark thinking and speaking, and playback outside a turn? Shapes the turn and state behaviours. Route: source
- U3 dependencies: can the board, on one shared I2S bus, record and play at once well enough for the wake word to be detected during playback, with or without echo cancellation? Shapes criterion 4 and whether it can be met. Route: source
- U4 dependencies: does a current ESPHome release install on Python 3.14, and do its own pins (such as `aioesphomeapi`) conflict with the gateway's in one lock file? Shapes how the version of criterion 1 is pinned and whether a decision record is needed. Route: source
- U5 dependencies: which USB provisioning does ESPHome offer on this board's USB port, and does a network given that way win over the secrets file after a restart? Shapes the behaviours of criterion 9. Route: source
- U6 existing behaviour: by default ESPHome restarts a device that has no Wi-Fi or no API client for some minutes; should the speaker do so while it shows "no Wi-Fi" or "no gateway"? Shapes the offline behaviours and the time open for USB provisioning. Route: source
- U7 terms: is "gateway" connected when any API client is (a log reader also uses the native API), or only when a client has subscribed to the voice assistant? Shapes the "no gateway" and "ready" states of criterion 5 and where audio may go under criterion 2. Route: source
- U8 failures: what does the device do when the gateway is lost during a turn, or never answers a turn? Shapes the failure behaviours and how long "thinking" or "listening" may last. Route: owner
- U9 side effects: what does pressing mute during a turn or during playback do to that turn, and is speech from the gateway still played while muted? Shapes the mute behaviours. Route: owner
- U10 life cycle: does the mute state survive a restart, as the volume does? Shapes whether a restarted speaker can listen after the owner muted it. Route: owner
- U11 data: which state does the ring show when several hold at once (muted with no Wi-Fi or no gateway, muted while speaking)? Shapes the ring behaviours, since criterion 6 says the ring shows mute. Route: owner
- U12 scope: must CI also run `esphome compile`, or is criterion 1's build proven once outside CI while CI only validates (criterion 10)? Shapes the CI behaviour. Route: owner
- U13 scope: is `make firmware-check` part of `make check`, or a separate target with its own CI step? Shapes DEV-B1 and DEV-B5. Route: owner
- U14 limits: the volume step, its range and the volume of a first start. Detail of the volume buttons. Route: plan
- U15 names: which of the three buttons is mute, volume up and volume down, and the colour or animation of each ring state. Detail that the guide records. Route: plan
- U16 names: the device's host name, the names of the secrets file and its keys, which the guide and the gateway's address and key settings rely on. Detail of naming. Route: plan
- U17 limits: whether low microphone gain needs a set value. Detail of audio tuning, confirmed on the board. Route: plan
- U18 failures: placeholder secrets must pass `esphome config` (the API key has a required form) without gitleaks reporting them. Detail of the example file. Route: plan

## Gaps

- G1 spec gap: a spoken turn on the speaker device: wake word on the device, when audio leaves it, playback and interruption. No spec owns it; a new speaker firmware capability would. Searched `docs/specs/` and `.tempergraph/capabilities.md` for "wake word", "ESPHome", "speaker", "firmware": nothing. Findable
- G2 spec gap: the conversation between the device and the gateway over the native API (who ends recording, what marks thinking, speaking and failure). Owner: the speaker firmware capability for the device's side, unless a gateway spec states it first; none does yet. Searched `docs/specs/` for "ESPHome", "gateway": only the overview's mention of the gateway. Findable
- G3 spec gap: showing the device's state on the LED ring. Owner: the speaker firmware capability. Searched `docs/specs/` for "LED", "ring", "muted": nothing. Findable
- G4 spec gap: muting the microphones and setting the volume by button, and what is kept over a restart. Owner: the speaker firmware capability. Searched `docs/specs/` for "mute", "volume", "button": nothing about a device. Findable
- G5 spec gap: access to the device over the network and USB: encrypted API, update password, no web server, Wi-Fi provisioning, no open network. Owner: the speaker firmware capability. Searched `docs/specs/` for "encrypt", "Wi-Fi", "over the air": only the Wi-Fi monitor's alerts (SYS-B3). Findable
- G6 spec gap: the device's secrets file, ignored by git, and its placeholder example. Owner: the speaker firmware capability. SYS-B4 in `docs/specs/overview.spec.md` covers `.env.example` only. Findable
- G7 spec update: checking the firmware configuration with placeholder secrets, on a developer's machine and in CI, with a pinned ESPHome. `docs/specs/dev-checks.spec.md` owns the checks and states none of this. Findable
- G8 spec update: a secret in a commit or in the history fails the scan. `docs/specs/dev-checks.spec.md` states it. Covered by DEV-B6 and DEV-AC6
- G9 spec gap: the guide to back up, build, flash, update, read logs and restore. Owner: the speaker firmware capability. Searched `docs/specs/` for "guide", "flash", "backup": only the README items of other capabilities (EVAL-B29, TRAM-B32). Findable
- G10 research needed: the board's pins, chips, amplifier enable, buttons and LEDs checked against Waveshare's wiki and schematic, and the known `micro_wake_word` allocation and microphone gain troubles. No research note covers them: `docs/research/` holds only the GTFS note. Findable
- G11 decision needed: how ESPHome is installed and pinned beside the Python project. Searched `docs/adr/` by file name and for "esphome": nothing. Findable
- G12 research needed: whether an existing public configuration and the wake word model may be used in this MIT repository, and what credit they need. Searched `docs/` for "licence", "license": no document on it. Findable

## Owner decisions

- U8: When the gateway is lost during a turn, or does not answer it, what should the speaker do?
  - Options: a) end the turn silently after ESPHome's own behaviour or time limit and show the resulting state; b) end it after a set 30 seconds and show an error on the ring; c) end it and play a short error sound stored on the device
  - Default: a
  - If wrong: a failed turn may leave the speaker looking busy, or give the owner no sign that the question was lost
- U9: When mute is pressed during a turn or an answer, what happens?
  - Options: a) recording stops at once, and answers and other speech from the gateway still play; b) the whole turn and any playback stop; c) only wake word detection stops, and the running turn finishes
  - Default: a
  - If wrong: audio is sent after the owner muted, or an answer the owner wanted is cut off
- U10: Should the speaker stay muted after a restart or power cut?
  - Options: a) yes, mute is kept; b) no, it starts unmuted
  - Default: a
  - If wrong: the owner finds the speaker deaf after a power cut and has to unmute it
- U11: When the microphones are muted and another state also holds, what does the ring show?
  - Options: a) speaking first, then no Wi-Fi or no gateway, then muted; b) muted over every other state; c) mute on one LED and the other state on the rest
  - Default: a
  - If wrong: the owner cannot tell at a glance that the speaker is muted or why it does not answer
- U12: Should CI also compile the firmware, or only validate its configuration?
  - Options: a) CI validates only, and the compile is run by hand before merge; b) CI validates and compiles on every pull request; c) CI compiles only when firmware files change
  - Default: a
  - If wrong: a change that no longer builds reaches `main` and is found at flashing time
- U13: Should the firmware check be part of `make check`?
  - Options: a) no, `make firmware-check` is a separate target that CI also runs; b) yes, `make check` runs it too
  - Default: a
  - If wrong: a green `make check` on a developer's machine can still fail in CI

## Route

- Deliver: code
- Route: discovery
