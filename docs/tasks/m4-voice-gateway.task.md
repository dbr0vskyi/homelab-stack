# Voice gateway: spoken question in, spoken answer out

The text agent answers typed questions. This task adds the voice around it: a service, `homespeaker gateway`, that takes speech from the home speaker, turns it into text on the Raspberry Pi, asks the agent, and speaks the answer. It is built on Pipecat, with speech-to-text (Whisper `base.en` or Moonshine) and text-to-speech (Piper) running locally; the Claude API stays the only paid provider. English only, with the language kept as a setting. The spec and decision records say why each model is chosen, with times measured on the machine at hand.

The speaker is a Waveshare ESP32-S3-AUDIO-Board running ESPHome (`m5-speaker-firmware.task.md`, built at the same time). The wake word is detected on the device, so no audio reaches the gateway before it. The gateway connects to the device with ESPHome's native API (`aioesphomeapi`, `subscribe_voice_assistant`, audio in both directions over that one encrypted connection), so the gateway opens no port. Audio is 16 kHz, 16 bit, mono in both directions.

The Pi 5 has 16 GB of memory, is arm64, and also runs Tempergraph. Python 3.14 wheels for arm64 exist for the current `pipecat-ai`, `faster-whisper`, `moonshine-voice`, `onnxruntime` and `piper-tts`; `kokoro-onnx` does not support 3.14. Piper is GPL-3.0 and this repository is MIT, so how it is used is a decision to record.

Tests never touch the network, a sound device or a real model; the device is a fake that speaks the same API. A test with real models is separate, marked, and off by default.

Acceptance criteria:

1. When the device reports a wake word, the gateway receives the speech that follows, finds its end by silence, and answers with speech on the same device.
2. The answer comes from the text agent with all its tools, and the turn's trace holds the transcript, the answer and the time taken by speech-to-text, the agent and text-to-speech, and never audio.
3. The first sentence of an answer starts to play before the last one has been turned into speech.
4. When no speech follows the wake word within 5 seconds, the turn ends without an answer and without a call to Claude.
5. A turn records at most 15 seconds of speech.
6. When the agent or a speech model fails, or a turn takes longer than 20 seconds to give its first sound, the speaker says one short sentence that it cannot answer now, and the next turn works.
7. A wake word during an answer stops the answer and starts a new turn.
8. When the connection to the device is lost, the gateway connects again by itself, waiting at most 30 seconds between tries, and logs each loss once.
9. The device's address and its encryption key are settings; the key is a secret, is never printed, and the gateway refuses to start without it.
10. `homespeaker say "<text>"` speaks a text on the device, and `homespeaker voice-check <file.wav>` runs a recording through speech-to-text, the agent and text-to-speech without a device and prints the transcript, the answer and the time of each stage.
11. The gateway runs as a service of `docker-compose.yml` under its own profile, with a memory limit, no published port, a health check, a user that is not root, and its models in a named volume so that a restart downloads nothing.
12. Speech recordings are never written to disk or sent anywhere, and transcripts appear in logs only at the DEBUG level.
13. Place names the user asks about, such as Salwator, Rondo Mogilskie and Bronowice, are given to speech-to-text as hints where the chosen model supports it, and the list is a file in the repository.
