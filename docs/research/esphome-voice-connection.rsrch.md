# What does ESPHome's voice assistant offer a client that is not Home Assistant?

## Problem statement

The voice gateway and the speaker's firmware are built at the same time and meet only on ESPHome's native API. Three needs of the two tasks are not plainly documented: stopping an answer on a new wake word, speaking without a wake word (`homespeaker say`), and what a second client may do.

## Sources consulted

| Source | Type | Where |
|---|---|---|
| ESPHome 2026.12.2, voice assistant | code | wheel `esphome==2026.12.2`, `esphome/components/voice_assistant/voice_assistant.cpp` (VA below) |
| ESPHome 2026.12.2, native API and microphone | code | same wheel, `esphome/components/api/api_connection.cpp`, `esphome/components/microphone/` |
| aioesphomeapi 46.34.0 | code | wheel `aioesphomeapi==46.34.0`, `aioesphomeapi/client.py` |
| ESPHome 2026.12.2, voice assistant at its tag | code | https://raw.githubusercontent.com/esphome/esphome/2026.12.2/esphome/components/voice_assistant/voice_assistant.cpp (VA) and `__init__.py` beside it |

The code was read on 2026-12-22, and for F12 on 2026-12-23. Nothing was tried on a board.

## Key findings

### F1 Audio goes both ways on the API connection, with no other port `confirmed`

`subscribe_voice_assistant` answers a start request with the number its `handle_start` returns; 0 makes the device use the API connection (`on_voice_assistant_response`). `None` is an error to the device.

### F2 The client's events drive the device's states `supported`

VA `on_event`: `STT_VAD_END` stops the microphone and waits for the answer. `RUN_END` while it waits ends the turn in silence. `TTS_END` moves to playing, only if it carries a non-empty `url`, which a device with a `speaker` output never fetches. `TTS_STREAM_START` makes the device play until `TTS_STREAM_END`. `TTS_START` and `STT_END` with an empty text are ignored with a warning, and their texts are written to the device's log at DEBUG.

### F3 The device keeps 16 KiB of answer audio and drops what does not fit `supported`

VA `on_audio` logs "Cannot receive audio, buffer is full" and drops the message. 16 KiB is about 0.5 s at 16 kHz, 16 bit, mono.

### F4 With a `speaker` output, nothing stops an answer that plays `supported`

VA `cancel_response_` is compiled for `media_player` only, so `voice_assistant.stop` does nothing while the answer streams and tells the client nothing. `voice_assistant.start` acts only when the assistant is idle. While the device waits for the answer, `voice_assistant.stop` does send a stop request (`handle_stop`), and the device stays there until the client sends an event that ends the turn.

### F5 A `media_player` output needs a URL to fetch `supported`

VA `on_event` and `on_announce` hand the player a URL. The client would have to serve it on a port.

### F6 Audio sent outside a turn is dropped `supported`

The speaker buffer exists from `START_MICROPHONE` until the assistant is idle again (VA `allocate_buffers_`, `deallocate_buffers_`). So speech without a wake word needs a turn that the device starts, and a turn starts with the microphone.

### F7 A muted microphone sends zeros `supported`

`microphone.mute` keeps the microphone running and zeroes its data (`microphone.h`).

### F8 The first subscriber keeps the voice assistant `supported`

VA `client_subscription` refuses a second client with a log line on the device only. Requests go to the first one. Any client with the key may still call the device's actions and read its entities.

### F9 A start request carries a phrase `supported`

The `wake_word` field of `voice_assistant.start` reaches `handle_start` as `wake_word_phrase`.

### F10 After `TTS_STREAM_START`, a playing answer ends only on `TTS_STREAM_END` or a lost connection `supported`

VA `loop()` in the playing state: once `TTS_STREAM_START` has arrived it cancels its playback watchdog and waits for `TTS_STREAM_END`. Without that event, a watchdog of 2 seconds (`PLAYBACK_STALL_TIMEOUT_MS`) ends the turn after the speaker stops. `RUN_END` leaves the playing state as it is, and `request_start` acts only from idle.

### F11 The optional `wake_word_audio` sends sound from before the wake word `supported`

The block is off unless the configuration sets it. With it, and a client that asks for it, the device sends the audio buffered up to the detection, which holds the wake word (`buffer_duration`, 1.5 s by default), and ends the turn itself when no verdict on the wake word comes in time (`timeout`, 2 s by default). VA arms no other timer that ends a turn while it records or waits for the answer.

### F12 With `continue_conversation`, the device starts the next turn by itself `supported`

VA `on_event` sets the flag from the data of `VOICE_ASSISTANT_INTENT_END` when its value is "1". Once the answer has played, `loop()` goes on to `START_MICROPHONE` without a wake word. The request it sends carries the wake word phrase that the last `voice_assistant.start` set (`__init__.py` sets the phrase on every start, to "" when none is given), so it does not tell this turn from the one before it. (inferred)

## Conclusions

1. The gateway can hold a whole turn on the one connection, and must pace the answer's audio (F1, F2, F3).
2. Stopping a playing answer needs a signal that the firmware adds, and the gateway must end the stream (F4).
3. `say` needs an action that the firmware adds (F6), and can tell its turn from a spoken one by the phrase (F9).
4. `homespeaker say` cannot hold the voice assistant while the gateway does (F8).
5. With the order of events that sends `TTS_STREAM_START`, the firmware's public actions cannot end a playing answer's turn, so a new turn after an interruption waits for the client or for another means in the firmware (F4, F10). (inferred)
6. With `wake_word_audio` left unset, the device sends no sound from before the wake word and sets no time limit of its own on a recording or on the wait for an answer (F10, F11). (inferred)
7. With `continue_conversation` the next turn starts without any action of the firmware's configuration, and its phrase does not tell it from the turn before it (F12). (inferred)

## Open questions

- How the board behaves in each of these cases: to be tried after flashing.
