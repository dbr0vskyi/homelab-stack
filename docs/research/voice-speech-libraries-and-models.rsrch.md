# Which speech libraries, models and voice fit the voice gateway on the Raspberry Pi 5?

## Problem statement

The voice gateway needs a speech detector, speech-to-text that can be given place names, and text-to-speech at the device's 16 kHz, all running on the Pi 5 (arm64) with Python 3.14. No spec or record names a library, a model or a voice, and no time has been measured. This is gap G16 of `docs/tasks/m4-voice-gateway.triage.md`.

## Sources consulted

| Source | Type | Where |
|---|---|---|
| Release files and metadata on PyPI: pipecat-ai 1.19.0, onnxruntime 1.32.0, ctranslate2 4.9.4, faster-whisper 1.2.1, av 19.1.0, tokenizers 0.23.1, sentencex 1.0.38, piper-tts 1.9.2, moonshine-voice 0.1.6, aioesphomeapi 46.34.0 | docs | `https://pypi.org/pypi/pipecat-ai/1.19.0/json` and the same address for each other package and version |
| Pipecat 1.19.0: its Whisper, Moonshine and Piper services, its Silero analyser and its detector settings | code | `https://github.com/pipecat-ai/pipecat/tree/v1.19.0/src/pipecat` (`services/whisper/stt.py`, `services/moonshine/stt.py`, `services/piper/tts.py`, `audio/vad/silero.py`, `audio/vad/vad_analyzer.py`) |
| faster-whisper 1.2.1, the model class | code | `https://github.com/SYSTRAN/faster-whisper/blob/v1.2.1/faster_whisper/transcribe.py` |
| Moonshine: key terms, options and benchmarks | docs | `https://moonshine-voice.readthedocs.io/en/latest/` (`models/domain-customization/`, `api/options/`, `using/benchmarks/`) |
| Moonshine: README | docs | `https://github.com/moonshine-ai/moonshine` |
| Moonshine: thread setting, main branch | code | `https://github.com/moonshine-ai/moonshine/blob/main/core/ort-utils/ort-utils.cpp` |
| Piper 1.9.2: command line, voice loading and licence | code | `https://github.com/OHF-Voice/piper1-gpl/tree/v1.9.2` (`src/piper_tts/__main__.py`, `src/piper_tts/voice.py`, `COPYING`) |
| Piper 1.9.0 release notes, as mirrored | other | `https://newreleases.io/project/github/OHF-Voice/piper1-gpl/release/v1.9.0` |
| Piper's guide to voice licences | docs | `https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/LICENSING.md` |
| Model cards and configurations of the voices ryan, lessac and kathleen (low) and ljspeech (medium) | docs | `https://huggingface.co/rhasspy/piper-voices` under `en/en_US/` |
| Licence of the Lessac Blizzard 2013 recordings | docs | `https://www.cstr.ed.ac.uk/projects/blizzard/2013/lessac_blizzard2013/license.html` |
| File sizes of `Systran/faster-whisper-base.en` and of the ryan voice | docs | `https://huggingface.co/api/models/Systran/faster-whisper-base.en/tree/main` and `https://huggingface.co/api/models/rhasspy/piper-voices/tree/main/en/en_US/ryan/low` |
| aioesphomeapi 46.34.0, the connection | code | `https://github.com/esphome/aioesphomeapi/blob/v46.34.0/aioesphomeapi/connection.py` |

The sources were read on 2026-12-22. Nothing was installed or run.

## Key findings

### F1 The libraries ship wheels for Python 3.14 on Linux arm64 and macOS arm64 `supported`

onnxruntime, ctranslate2 and sentencex have `cp314` wheels, and piper-tts, av and tokenizers have `abi3` wheels that 3.14 accepts. aioesphomeapi 46.34.0 has `cp314` wheels for both platforms. moonshine-voice 0.1.6 ships platform wheels only, for Linux arm64 with glibc 2.31 or newer and for macOS 15 arm64, so it cannot be installed on a musl image. pipecat-ai 1.19.0 accepts Python 3.11 or newer and has no mandatory dependency on torch. The other transitive dependencies were not checked.

### F2 Neither speech-to-text service of Pipecat takes both hints and a thread count `supported`

Pipecat's Whisper service passes `hotwords` and `initial_prompt` to the transcription, and builds the model with a device and a compute type only, without a thread count. Its Moonshine service has settings for the model and the language only, with none for key terms.

### F3 faster-whisper takes hints and a thread count `supported`

The model class takes `cpu_threads`, and its transcription takes `hotwords`, described as hint phrases, and `initial_prompt`.

### F4 Moonshine takes hints with its streaming models only `supported`

Key terms are given when the model is loaded or with `set_keyterms`, and the older Tiny and Base models raise an error. Their strength is set by `keyterm_boost`, default 2.0, and the guide warns against values above 4.0. The guide says they cannot produce a spelling the model's tokenizer cannot produce. The README says the library does work while the user is still talking, to keep the delay low.

### F5 Moonshine offers one thread or the runtime's own choice `supported`

The options page lists no thread option. In the main branch the environment variable `MOONSHINE_ORT_SINGLE_THREAD` limits the runtime to one thread. The released 0.1.6 was not checked.

### F6 Silero comes inside Pipecat `supported`

Pipecat's analyser loads `silero_vad.onnx` from its own package, accepts 8 or 16 kHz audio and runs on one thread. Its defaults are a confidence of 0.7, 0.2 seconds to start, 0.2 seconds to stop and a minimum volume of 0.6.

### F7 Piper is GPL-3.0-or-later, and its command line can run as a program of its own `supported`

With no text argument the command reads one text per line from standard input. With `--output-raw` it writes 16-bit audio to standard output and flushes after each piece, and it loads the voice once, before the first line. It creates the model session with default options and offers no thread setting. Version 1.9.0 renamed the Python package to `piper_tts` and added a `piper-tts` command.

### F8 Pipecat's Piper service loads Piper into its own process `supported`

The in-process service imports the voice class from `piper_tts`. The other service sends requests to a Piper HTTP server that runs separately.

### F9 The 16 kHz voices differ in the licence of their recordings `supported`

| Voice | Sample rate | Recordings | Trained |
|---|---|---|---|
| `en_US-ryan-low` | 16 kHz | CC BY-NC-SA 4.0 | from scratch |
| `en_US-lessac-low` | 16 kHz | Blizzard 2013, research and exploration only | from scratch |
| `en_US-kathleen-low` | 16 kHz | CC0 | on top of `ryan-low` |
| `en_US-ljspeech-medium` | 22.05 kHz | public domain | from scratch |

Piper's guide says that every licence in a voice's chain of base voices may apply.

### F10 Model sizes `supported`

The weights of Whisper `base.en` for faster-whisper are 145 MB, and the `ryan-low` voice is 63 MB.

### F11 The ESPHome client writes whole messages to its debug log `supported`

When debug logging is on, the connection of aioesphomeapi 46.34.0 logs every message it sends and receives with its content. Audio messages of the voice assistant are messages like any other, so their audio reaches the log.

## Conclusions

1. Nothing found prevents installing these libraries with Python 3.14 on arm64, on an image with glibc (F1). An install is still to be run.
2. Both speech-to-text engines take hints, Moonshine with its streaming models only, and Pipecat's service for neither passes both hints and a thread count, so the gateway needs a speech-to-text step of its own (F2, F3, F4).
3. faster-whisper takes any thread count, and Moonshine can be held to one thread (F3, F5).
4. Silero needs no further dependency (F6). Its default of 0.2 seconds to stop counts any longer pause as the end of speech, so the gateway has to set its own (F6).
5. Keeping Piper outside the gateway's process rules out Pipecat's in-process service (F8). The command line over pipes returns raw audio from one loaded voice without a network port (F7).
6. `ryan-low` is a 16 kHz voice whose recordings may be used for a non-commercial purpose, and the licence of `lessac-low` names research only (F9).
7. A debug run of the gateway would put speech into its log unless the client's messages are kept out of it (F11).

## Open questions

- No time was measured. Each speech-to-text candidate and the voice are to be timed on the run's Mac, idle and under CPU load, and later on the Pi.
- Whether a candidate writes the listed place names right is not known.
- Moonshine's speed figures for the Pi 5 could not be read from its benchmark page, which says the Pi column predates a build fix and reads pessimistically.
- Whether the released moonshine-voice reads the thread variable as its main branch does.
- Whether moonshine-voice needs the system's PortAudio library to be imported, since it depends on `sounddevice`.
