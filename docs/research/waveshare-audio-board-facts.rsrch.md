# Which facts about the ESP32-S3-AUDIO-Board does its schematic confirm?

## Problem statement

The firmware task gives the board's wiring from a community page and asks for a check against Waveshare's schematic. Whether the wake word can be heard while the board plays decides how criterion 4 is met.

## Sources consulted

| Source | Type | Where |
|---|---|---|
| Waveshare schematic, version 1.1 | docs | https://files.waveshare.com/wiki/ESP32-S3-AUDIO-Board/ESP32-S3-AUDIO-Board_1.1.pdf, read as an image on 2026-12-22 |
| ESPHome 2026.12.2 | code | wheel `esphome==2026.12.2`, `esphome/components/{i2s_audio,es7210,wifi}` |
| Configuration for this board, commit 5adbf06d | other | https://github.com/MichalZaniewicz/esphome-waveshare-esp32-s3-audio-va (MIT) |
| Echo canceller `aec_speexdsp`, commit 3b167408 | other | https://github.com/MichalZaniewicz/esphome-aec (MIT, with parts of SpeexDSP under BSD) |
| Test with and without echo cancellation | other | https://github.com/bigbabol1/esphome-waveshare-s3-audio-afe (MIT) |

## Key findings

### F1 The pins of the task are right `confirmed`

I2C SCL GPIO10 and SDA GPIO11; I2S MCLK 12, SCLK 13, LRCK 14, microphone data 15, speaker data 16; LED data GPIO38 with seven WS2812B-0807.

### F2 The two codecs' addresses are 0x40 and 0x18 `supported`

The ES7210's A0 and A1 are tied to ground (0x40 is printed beside them) and the ES8311's CE is pulled to ground.

### F3 The expander's address is 0x20 `uncertain`

The TCA9555's address resistors are drawn as options for either level. The community pages say 0x20.

### F4 The amplifier is on when expander pin 8 is high `supported`

`PA_CTRL` goes to the CTRL pin of an NS4150B with a 10 kΩ resistor to ground, so it is off until the pin is driven.

### F5 The three buttons are low when pressed `supported`

Key1 to Key3, on expander pins 9 to 11, connect to ground and have 10 kΩ pull-ups.

### F6 Two expander pins can cut the USB connection `supported`

The schematic notes that with EXIO7 low the USB function of GPIO19 and GPIO20 is unavailable and every flash then needs the download mode. EXIO7 is high by default. `Camera_SEL` is drawn on EXIO6.

### F7 The speaker's signal comes back to the ES7210 `supported`

A network named AEC leads the ES8311's output to the third microphone input.

### F8 The board can record while it plays `supported`

ESPHome 2026.12.2 has `full_duplex` for a shared I2S port and `tdm` for the ES7210.

### F9 Without echo cancellation the wake word is not heard during playback `uncertain`

One project's small test on this board found 0 of 8 wake words over music without it and 8 of 8 with it. The MIT configuration interrupts a reply by the wake word with `aec_speexdsp`, which owns the bus and takes F7 as its reference.

### F10 A network given over USB replaces the configured one until the firmware changes `supported`

`wifi_component.cpp` loads a saved network with `set_sta`, which clears the configured ones. The saved entry's key contains the hash of the configuration and version.

## Conclusions

1. The task's wiring can be used as it is, with the expander's address to be confirmed by the I2C scan at start (F1 to F5).
2. EXIO6 and EXIO7 must not be driven, or USB flashing and logs are lost (F6).
3. Criterion 4 needs echo cancellation (F8, F9). `aec_speexdsp` pinned to a commit is usable under its licence, with credit.

## Open questions

- The order of the LEDs' colours, the microphone gain and the wake word's hit rate during playback: to be tried on the board.
