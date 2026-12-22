# May this MIT repository use public speaker configurations and the wake word model?

## Problem statement

The firmware task allows an existing public configuration only where its licence allows, with credit, and names the wake word "Okay Nabu". The repository is public and MIT. Which sources may the firmware copy or fetch, and what credit do they need?

## Sources consulted

| Source | Type | Where |
|---|---|---|
| Wake word models, licence, notice and manifest | maintainer | https://github.com/esphome/micro-wake-word-models (`LICENSE`, `NOTICE`, `models/v2/okay_nabu.json`) |
| Wake word component, documentation and code | docs | https://esphome.io/components/micro_wake_word/ and `esphome/components/micro_wake_word/__init__.py` of tag 2026.12.2 |
| ESPHome licence | code | https://raw.githubusercontent.com/esphome/esphome/2026.12.2/LICENSE |
| Device pages of ESPHome | maintainer | https://github.com/esphome/devices.esphome.io |
| Configuration for this board (Christian Jensen) | other | https://github.com/jensenbox/waveshare-esp32-s3-audio (`LICENSE`) |
| Configuration for this board (Michał Zaniewicz) | other | https://github.com/MichalZaniewicz/esphome-waveshare-esp32-s3-audio-va (`LICENSE`) |
| Echo canceller `aec_speexdsp` | other | https://github.com/MichalZaniewicz/esphome-aec |
| SpeexDSP licence | code | https://raw.githubusercontent.com/xiph/speexdsp/master/COPYING |
| This repository's licence | code | `LICENSE` |

All were read on 2026-12-22.

## Key findings

### F1 The wake word models are Apache-2.0 `confirmed`

`LICENSE`, `NOTICE` and the README of the models repository say Apache License 2.0, and the README says it covers the trained weights and their manifests. The notice names the Open Home Foundation, 2024 to 2026, and gives no right to third-party trademarks. The manifest of "Okay Nabu" names Kevin Ahrendt as its author.

### F2 A model named in a configuration is fetched at build time `supported`

A model given by name, such as `okay_nabu`, is downloaded from the models repository (its `main` branch) and built into the firmware. The configuration holds only the name.

### F3 ESPHome is GPL-3.0 for its C++ and MIT for the rest `supported`

The licence file puts the C++ runtime under GPL-3.0 and the Python code and everything else under MIT.

### F4 The public configurations have different terms `supported`

The repository of ESPHome's device pages is GPL-3.0 and states no other terms for the configurations in it. The two configurations for this board named above are MIT, each with its author's copyright line.

### F5 The echo canceller is MIT with BSD-licensed SpeexDSP inside `supported`

`aec_speexdsp` is released under MIT and built on Xiph's SpeexDSP, whose licence is the three-clause BSD one: its notice stays with source and binary copies.

## Conclusions

1. A configuration written for this repository that names the model and fetches external components at build time copies no third-party text, so the repository stays MIT (F2, F3). It says where the model and each component come from. (inferred)
2. Text copied from an MIT configuration keeps that configuration's copyright and permission notice (F4).
3. Nothing is copied from the device pages' repository, whose GPL-3.0 terms this MIT repository cannot take on (F4). (inferred)
4. Publishing a built firmware image would carry the terms of ESPHome's C++ (GPL-3.0), the model (Apache-2.0, with its notice) and SpeexDSP (BSD). The repository holds configuration, not images (F1, F3, F5). (inferred)

## Open questions

- The licence of Waveshare's demo code was not checked; nothing is copied from it until it is.
