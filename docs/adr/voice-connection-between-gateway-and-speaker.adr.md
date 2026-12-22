# Extend ESPHome's voice events with one entity and one action

Beside: `docs/adr/esphome-in-its-own-uv-project.adr.md`

## Context

The voice gateway and the speaker's firmware are built in parallel and share only their connection. Both need the same answer to two questions that ESPHome leaves open: how a wake word stops an answer that plays, and how `homespeaker say` speaks without a wake word.

## Current state

ESPHome's voice assistant cannot stop an answer on a `speaker` output, and drops audio sent outside a turn (`docs/research/esphome-voice-connection.rsrch.md`, F4 and F6). Neither side is written yet (`docs/tasks/m4-voice-gateway.task.md`, `docs/tasks/m5-speaker-firmware.task.md`).

## Forces

- C1 (constraint): the gateway opens no port. Source: `docs/tasks/m4-voice-gateway.task.md`
- C2 (constraint): before the wake word no audio leaves the device. Source: `docs/tasks/m5-speaker-firmware.task.md`, criterion 2
- F1: a new ESPHome release should not break the connection
- F2: either side should be easy to change without the other
- F3: a wake word should silence the answer at once

## Options considered

### An event entity and an action in the firmware's configuration

How it works: the firmware's YAML adds an `event` entity `barge_in` and an API action `speak`. The gateway uses them through the public functions of `aioesphomeapi`.
For: only documented features (F1); the names are the whole contract (F2); the device silences itself before it signals (F3).

### A media player output that fetches the answer

How it works: the gateway serves the answer over HTTP and the device's player fetches and stops it.
Against: breaks C1.

### A patched voice assistant component

How it works: the firmware carries a changed copy of ESPHome's component that cancels an answer on a `speaker` output.
For: one place decides (F3). Against: every ESPHome release needs the patch again (F1).

## Decision

We will add an event entity and an action in the firmware's configuration. The contract, for ESPHome 2026.12.2 and `aioesphomeapi` 46.34.0:

1. **Audio**: 16 kHz, 16 bit, mono, both ways, on the API connection. The gateway answers a start request with port 0 and never sends more answer audio than the device can hold.
2. **A turn**, events from the gateway: `RUN_START`; `STT_VAD_END` when the speech has ended; `TTS_START` with a fixed text that is not the answer; `TTS_STREAM_START`; `TTS_END` with a fixed, non-empty `url` that nothing fetches; the audio; `TTS_STREAM_END`; `RUN_END`. A turn without an answer is `STT_VAD_END`, then `RUN_END`.
3. **Wake word during an answer**: the device silences its speaker and fires the `event` entity with object id `barge_in`, event type `wake_word`. The gateway stops sending and sends `TTS_STREAM_END` and `RUN_END`. When its assistant is idle, or after 2 seconds, the device starts the new turn. A stop request, or a start request during a turn, also ends the old turn at the gateway.
4. **Speech without a wake word**: the gateway calls the API action `speak`, which has no arguments. An idle device starts a turn with the phrase `say` and keeps its microphone muted until the recording has ended, so only zeros leave it. The gateway ignores that audio, sends `STT_VAD_END` at once and speaks. A device that is busy does nothing. A turn with the phrase `say` that nobody asked for is ended without an answer.
5. **One client**: the gateway service holds the voice assistant. `homespeaker say` gives its text to a gateway that runs on the same machine through a Unix socket, and connects to the device itself only when none runs.
6. **Names of the shared settings**: `SPEAKER_HOST` is the device's address and `SPEAKER_API_KEY` its encryption key at the gateway. The same key is `api_encryption_key` in the firmware's secrets file.

## Decision rationale

C1 holds, since everything uses the connection the gateway opens. C2 holds in the sense that no sound the microphones hear leaves the device without a wake word: the turn of point 4 carries zeros. F1 and F2 are met by staying inside documented features. F3 is met by the device, which does not wait for the gateway to be silent.

## Consequences

The gateway's fake device in the tests has to follow points 1 to 5. A device without the entity or the action still answers questions, but cannot be interrupted and cannot `say`.

## Risks

- The device behaves differently from its source. Limited by: both sides depend on few events. Noticed by: the check on the board after flashing.

## Assumptions

- A1: the order of point 2 plays without a gap or a cut end. Check: on the board. If wrong: the order changes on the gateway's side only.

## Revisit when

- ESPHome can cancel an answer on a `speaker` output.
- The check on the board shows a case that this contract does not cover.
