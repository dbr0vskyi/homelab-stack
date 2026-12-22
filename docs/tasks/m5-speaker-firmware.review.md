# Review: m5-speaker-firmware

## Findings

1. `firmware/speaker.yaml:586` blocking: wrong result, `speech_playing` is set before any speech plays. `speaker.is_playing` is ESPHome's `is_running()`, which also holds for a speaker that runs with nothing to play (`speaker.h`, `STATE_RUNNING` or `STATE_IDLE`), and the voice assistant starts the speaker already on `TTS_START` (`voice_assistant.cpp`, `case VOICE_ASSISTANT_TTS_START`). So with the contract's order (`TTS_START`, `TTS_STREAM_START`, `TTS_END`, audio) the next 100 ms tick after `TTS_STREAM_START` marks the turn as playing, whether or not a byte of audio has arrived. Until the audio comes, the ring shows speaking instead of thinking (SPK-B20, SPK-AC20), and "Okay Nabu" interrupts an answer that has not started (SPK-B9 applies to speech that plays). The test at `tests/test_speaker_voice.py:362` sets "playing" by hand, so it cannot see this.
2. `firmware/speaker.yaml:430` not blocking: the injected `TTS_STREAM_END` ends the turn only from the playing states. If the wake word lands after `TTS_STREAM_START` but before `TTS_END` (reachable through finding 1) and the gateway then sends nothing, the assistant stays waiting for the response, the `wait_until` with no limit at line 431 never ends, the amplifier stays off, and the wake word and `speak` are ignored until the gateway disconnects.
3. `firmware/speaker.yaml:419` not blocking: a gateway that answers `barge_in` later than 1.2 s, but after the device has injected its own end, has its `TTS_STREAM_END` and `RUN_END` land on the new turn. `RUN_END` stops the new recording, and a `TTS_STREAM_END` outside playback leaves ESPHome's `stream_ended_` set, which would cut the next answer short. The events carry no turn id, and the guide lists this only as a check on the board (`docs/speaker-guide.md:136`).
4. `docs/specs/speaker-voice.spec.md:144` not blocking: no behaviour says what the ring shows after an interruption while the old turn still runs. SPK-B20 covers only a turn in which no speech has played, and SPK-B21 only no turn, yet the code shows thinking there and `tests/test_speaker_voice.py:563` files that case under SPK-AC20.
5. `.github/workflows/ci.yml:41` not blocking: nothing automated compiles the firmware. CI and the tests only validate the configuration, so a broken lambda (`firmware/speaker.yaml:427`, which calls a method the file's own comment says an upgrade can break) or a broken external component passes every check, although criterion 1 asks that `esphome compile` builds it.
6. `docs/speaker-guide.md:5` not blocking: the guide asks only for uv and a USB cable, but `firmware/pyproject.toml:12` says ESPHome 2026.12.2 cannot be installed on a Mac with an Intel processor. A reader with such a Mac learns this from a failing command.

## Examined


1. `firmware/pyproject.toml:10` pins `esphome==2026.12.2`, and `scripts/firmware-check.sh` runs `esphome config` with the locked version. Neither `config` nor `compile` was run in this review, and I saw no test or CI step that compiles.
2. `firmware/speaker.yaml:349` the wake word starts `start_wake_turn` only when connected, idle, not interrupting and not muted. `use_wake_word` and `wake_word_audio` are unset, and the only other start is the action `speak`, which mutes the microphone first.
3. `firmware/speaker.yaml:354` the voice assistant plays through the `loudspeaker` speaker on the API connection. The external `aec_speexdsp` component's source is not in the repository, so its playback behaviour was not read.
4. `firmware/speaker.yaml:401` `interrupt` turns the amplifier off, fires `barge_in`, waits for the old turn to end and starts a new one. See findings 1 to 3 for the detection of playback and the race cases.
5. `firmware/speaker.yaml:443` `update_ring` picks one of the seven states and `show_state` gives each its own colour or effect. When "speaking" is chosen is wrong, see finding 1.
6. `firmware/speaker.yaml:147` KEY1 toggles the mute switch, `apply_mute` zeroes the microphone, and lines 159 to 177 step a restored volume number. The ring shows muted only while there is Wi-Fi and a gateway and no speech plays, as SPK-B18 says.
7. `firmware/speaker.yaml:72` the API has an encryption key and line 103 the OTA password. No `web_server` or second OTA platform is configured.
8. `firmware/.gitignore:3` ignores `secrets.yaml`, the root `.gitignore` ignores `*.bin`, and `firmware/secrets.example.yaml` holds placeholders. gitleaks was not run in this review.
9. `firmware/speaker.yaml:64` `wifi` has no `ap`, `improv_serial` is on, and the logger uses the USB port.
10. `Makefile:24` `firmware-check` runs the script, which checks a temporary copy with the example secrets, and `.github/workflows/ci.yml:41` runs it in CI.
11. `docs/speaker-guide.md:33` the flash is saved and its size checked before any write, and the guide then gives build, USB flash, OTA update, logs and restore. The `*.bin` ignore rule covers the copy while it lies in the repository.
