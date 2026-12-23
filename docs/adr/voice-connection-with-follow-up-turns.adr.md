# Let the gateway ask the speaker to listen again after an answer

## Context

After an answer the speaker is to listen again for a few seconds without "Hey Jarvis" (`docs/tasks/talking-on.task.md`). The connection between gateway and speaker has no signal for that, and its record holds that no sound leaves the device without a wake word. Both change together. This record replaces `docs/adr/voice-connection-between-gateway-and-speaker.adr.md`: it restates what of it still holds and says what changes.

## Current state

The firmware adds to ESPHome's voice events one `event` entity, `barge_in`, of type `wake_word`, and one API action, `speak`, without arguments (`firmware/speaker.yaml`, `api.actions` and `event`). The gateway finds both by name (`src/homespeaker/gateway/connection.py`, lines 31-54), serves a start with the phrase `say` as a `say` turn and any other as a question (`src/homespeaker/gateway/service.py`, lines 117-129), and ends the turn under way on the type `wake_word` only (`src/homespeaker/gateway/service.py`, lines 147-150). The speaker ignores the wake word while a voice turn runs and plays nothing (`firmware/speaker.yaml`, `on_wake_word_detected`). Every ESPHome turn starts the microphone, sound sent outside a turn is dropped and a muted microphone sends zeros (`docs/research/esphome-voice-connection.rsrch.md`, F6 and F7). ESPHome can start the next turn by itself after an answer (`docs/research/esphome-voice-connection.rsrch.md`, F12).

## Forces

- C1 (constraint): the gateway opens no port. Source: `docs/tasks/m4-voice-gateway.task.md`
- C2 (constraint): sound of the microphones leaves the device only in a voice turn of the wake word or a follow-up turn. Source: `docs/tasks/talking-on.task.md`, criterion 11
- C3 (constraint): after a mute press in the pause or in a follow-up turn, nothing heard leaves the device. Source: `docs/tasks/talking-on.task.md`, criterion 9
- C4 (constraint): what is said after "Hey Jarvis" in a follow-up turn is recorded from its beginning. Source: `docs/tasks/talking-on.task.md`, criterion 8
- C5 (constraint): gateway and firmware are updated at different times, and each goes on with an older other. Source: `docs/tasks/talking-on.task.md`, "What to build"
- F1: a new ESPHome release should not break the connection
- F2: either side should be easy to change without the other
- F3: a wake word should silence the answer at once
- F4: a person should be able to talk on without the wake word
- F5: sound should leave the speaker no more than the use needs, and a client of its API should not open the microphones at will
- F6: the speaker should not hear the end of its own answer
- F7: the gateway has to tell a follow-up turn from one of the wake word

## Options considered

### Keep the wake word before every question

How it works: nothing changes.
For: sound leaves only after a wake word (F5), and nothing new is built (F1, F2, C5). Against: nobody can talk on (F4).

### ESPHome's continued conversation

How it works: the gateway sets `continue_conversation` in the intent's end, and the device starts the next turn by itself.
For: nothing new in the firmware (F1). Against: the turn goes around the firmware's own handling, so the ring does not show it; there is no pause (F6) and no phrase of its own (F7); and the client alone decides when the microphones open (F5).

### An action, a phrase and a further event type

How it works: an API action `listen` asks the device to listen once more after the turn. The device starts that turn with a phrase of its own and reports a wake word heard in it as a further type of `barge_in`.
For: documented features only (F1), names as the whole contract (F2), and the device keeps the rule of when to listen (F5), waits the pause (F6), marks the turn (F7) and goes on with it (C4). Against: more firmware logic and more names to keep in step (F2).

### A new turn on the wake word during a follow-up turn

How it works: as above, but the device ends the follow-up turn and starts one of the wake word.
Against: breaks C4, as the first words are lost.

## Decision

We will add the action `listen`, the phrase `follow-up` and the event type `wake_word_in_follow_up`, and keep the rest of the connection. The contract, for ESPHome 2026.12.2 and `aioesphomeapi` 46.34.0:

1. **Audio**: 16 kHz, 16 bit, mono, both ways, on the API connection. The gateway answers a start request with port 0 and never sends more than the device can hold.
2. **A turn**, events from the gateway: `RUN_START`; `STT_VAD_END` when the speech has ended; `TTS_START` with a fixed text that is not the answer; `TTS_STREAM_START`; `TTS_END` with a fixed, non-empty `url` that nothing fetches; the audio; `TTS_STREAM_END`; `RUN_END`. A turn without an answer is `STT_VAD_END`, then `RUN_END`.
3. **Wake word during an answer**: the device silences its speaker and fires the `event` entity with object id `barge_in`, type `wake_word`. The gateway stops sending, then sends `TTS_STREAM_END` and `RUN_END`. When idle, or after 2 seconds, the device starts the new turn. A stop request, or a start request during a turn, also ends the old turn.
4. **Speech without a question**: the gateway calls the action `speak`, without arguments. An idle device starts a turn with the phrase `say` and keeps its microphone muted until the recording has ended, so only zeros leave it. The gateway ignores that audio, sends `STT_VAD_END` at once and speaks. A busy device does nothing. A `say` turn that nobody asked for is ended without an answer.
5. **One client**: the gateway service holds the voice assistant. `homespeaker say` gives its text to a gateway on the same machine through a Unix socket, and connects to the device only when none runs.
6. **Shared settings**: `SPEAKER_HOST` is the device's address and `SPEAKER_API_KEY` its encryption key, which the firmware's secrets file holds as `api_encryption_key`.
7. **Listening again**: before the `RUN_END` of a turn whose whole answer it has sent, the gateway calls the action `listen`, with one argument, `pause_ms`, in whole milliseconds. The device decides whether it takes the call (SPK-B28 to SPK-B30) and, once the turn is over and the pause has passed, starts a turn with the phrase `follow-up`. One that nobody asked for is ended without an answer (GATE-B13).
8. **Wake word in a recording follow-up turn**: the device fires `barge_in` with the type `wake_word_in_follow_up` and goes on with the turn (SPK-B31), which the gateway from then on takes as one of the wake word (FUP-B10).
9. **An older side**: the gateway acts only on names and types it knows, and never asks a device without `listen`.

## Decision rationale

C1 holds, since everything uses the connection the gateway opens. C2 holds: only the wake word and a `listen` taken after an answer start a turn that carries sound, and a `say` turn carries zeros. The promise is weaker than the replaced record's: sound now leaves without a wake word, right after an answer, from whoever is in the room, a television included, with the ring showing it (SPK-B32) and never after a mute press (C3, SPK-B30, SPK-B33). It goes only to the gateway, which writes it down on the same computer. The text, not the audio, goes to Claude, also when it was not meant for the speaker, as the model decides that. Speech not meant is in no log, trace or conversation (FUP-B13, FUP-B14, TURN-B33). C4 is met by going on with the same turn and C5 by point 9. F1 and F2 are met with documented features and more names to keep in step, F3 as before, and F4 is met. F5 is given up in part, bounded by the window, the limit on turns in a row and `listen` being taken only after an answer. F6 is met by the pause and F7 by the phrase.

## Consequences

The fake device of the gateway's tests has to follow the contract. A device without the entity or an action still answers questions, but cannot be interrupted, cannot `say` or does not listen again. The promise about the microphones is that of SPK-B2. What the Claude API's provider keeps of a request is outside this system's control.

## Risks

- The speaker answers a television or people talking. Limited by: the window, the dropped noise words, the words of ending, the word of silence and the turn limit (`docs/specs/follow-up-turn.spec.md`). Noticed by: answers that nobody asked for.
- The device behaves differently from its source. Limited by: both sides depend on few events. Noticed by: the check on the board after flashing.
- A client that holds the API key asks the speaker to listen. Limited by: the key (SPS-B10) and `listen` being taken only in a turn that plays speech (SPK-B28, SPK-B29). Noticed by: the ring (SPK-B32).

## Assumptions

- A1: the order of point 2 plays without a gap or a cut end. Check: on the board. If wrong: the gateway's order changes.
- A2: a pause of a few hundred milliseconds keeps the speaker from hearing its own answer. Check: on the board. If wrong: the setting is raised.
- A3: the model tells well enough what is not meant for it; in a try with the real model and the agent's tools it was silent in 636 of 660 runs with speech meant for others, and gave an answer in 280 of 285 runs with speech meant for the speaker. Check: in the room, with a television. If wrong: the speaker answers it, and a setting turns the mode off.
- A4: the wake word is heard while a follow-up turn records. Check: on the board. If wrong: what follows "Hey Jarvis" there is answered as a follow-up.

## Revisit when

- ESPHome can cancel an answer on a `speaker` output.
- The check on the board shows a case that this contract does not cover.
- The try in the room shows the speaker answering speech that was not meant for it, and the owner turns the mode off.
