# Firmware of the home speaker

The home speaker is a Waveshare ESP32-S3-AUDIO-Board. This task adds its firmware as an ESPHome configuration in this repository, with the wake word detected on the device. It talks only to the voice gateway (`m4-voice-gateway.task.md`, built at the same time), which connects to it over ESPHome's native API and exchanges audio on that connection. There is no Home Assistant.

What is known of the board, from its ESPHome device page and to be checked against Waveshare's wiki and schematic: ESP32-S3R8, 16 MB flash, 8 MB octal PSRAM; I2C SCL GPIO10, SDA GPIO11; I2S MCLK GPIO12, BCLK GPIO13, LRCLK GPIO14, microphone data in GPIO15, speaker data out GPIO16; ES7210 (0x40) for two microphones, ES8311 (0x18) for the speaker, one I2S bus shared by both; TCA9555 (0x20) with the amplifier enable on pin 8 and three buttons, active low, on pins 9 to 11; a ring of 7 WS2812 LEDs on GPIO38. Known troubles from the community: `micro_wake_word` failing to allocate its tensors, fixed by the ESPHome version or an `esp-nn` pin, and low microphone gain.

This task delivers the configuration, its checks and its guide. Flashing the owner's board happens after it, by the operator. An existing public configuration may be used only where its licence allows, with credit.

Acceptance criteria:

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
