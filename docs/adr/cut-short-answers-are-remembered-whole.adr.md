# Remember a cut-short answer whole once some of it was sent

## Context

A wake word can cut an answer short while it plays (TURN-B14). The speaker keeps a short conversation of its latest questions and answers (TURN-B30), so it has to be settled whether a cut-short answer goes into it, and how much of it. It is settled now because the gateway has to know, at the moment a turn ends, whether to keep it. The rules that follow from this record are TURN-B32 and TURN-B33.

## Current state

The gateway turns an answer into speech one sentence at a time (`src/homespeaker/voice/stages.py`, `speak`) and sends each sentence's audio in chunks of 1,024 bytes (`src/homespeaker/gateway/pacing.py`), so a wake word can arrive when only part of the answer has been sent (TURN-B14). Once connected, the gateway hears from the device only the start and stop requests, the audio and the states of its entities, of which it follows the event `barge_in`, and none of these says how much of an answer has been played (`src/homespeaker/gateway/device.py`, `DeviceClient`; `src/homespeaker/gateway/connection.py`, `_connect`). The device fires `barge_in` only when the wake word stops speech that it is playing (SPK-B10, `firmware/speaker.yaml`, `on_wake_word_detected`), and it switches its amplifier off first, so audio that has arrived and not yet played is not heard (`firmware/speaker.yaml`, script `interrupt`). The gateway keeps at most 8,192 bytes, about a quarter of a second, ahead of what it estimates the device has played (`src/homespeaker/gateway/pacing.py`). Before this change a wake word ended the turn without noting whether any answer audio had been sent (`src/homespeaker/gateway/service.py`, `barge_in`; `src/homespeaker/gateway/turn.py`, `end`). The instructions ask for answers of at most two short sentences and 25 words (AGT-B6), and no code enforces that limit (`src/homespeaker/agent.py`, `run_turn`).

## Forces

- C1 (constraint): an answer that a wake word cut short is remembered with its question when some of it had been played, and not when none had. Source: `docs/tasks/short-term-memory.task.md`, criterion 5
- C2 (constraint): the change to `turn.py` and `service.py` stays small, because other work changes them at the same time. Source: `docs/tasks/short-term-memory.task.md`
- F1: a user who heard part of an answer may ask about it, so the model should see what was said
- F2: the memory should not claim that the user heard words that they did not
- F3: what is kept should rest on something the gateway knows, not on a guess of how far the device got

## Options considered

### Remember the whole answer once any of its audio was sent

How it works: the gateway notes that it has sent answer audio and, when a wake word then ends the turn, adds the transcript and the whole answer to the conversation.
For: a follow-up is understood whatever part was heard (F1); it needs one fact that the gateway has (F3); the change is small (C2). Against: words that were never played are kept as if heard (F2), at most what is left of 25 words.

### Remember only the sentences whose audio was sent

How it works: the gateway follows which sentence each sent piece of audio belongs to and adds the answer cut after the last sentence that was begun.
For: closer to what was heard (F2). Against: the user may have heard only the first words of that sentence, so the cut is still a guess (F3); the sentences are split inside the speech program, so their texts would have to come back through the pipeline (C2); a follow-up about the part that was cut off is not understood (F1).

### Remember no cut-short answer

How it works: a turn that a wake word ends adds nothing.
Against: breaks C1.

## Decision

We will remember a cut-short answer whole, with its question, once some of its audio has been sent to the device, and not at all when none has. What has been sent stands for what has been played.

## Decision rationale

- C1: met. Audio is played as it arrives, so what was sent and what was played differ by at most the quarter of a second that the gateway keeps ahead, plus what is on the network.
- C2: met. The turn needs to know whether it sent answer audio and why it ends.
- F1: met. The model sees the whole answer, so a follow-up about any part of it is understood.
- F2: given up in part. The model may take the unheard end of an answer as heard. An answer is short (AGT-B6), and for trams the tool is called again (AGT-B42), so a wrong time does not follow from it.
- F3: met. Only the sending is used.

## Consequences

A follow-up after an interruption is answered as if the whole answer had been heard. A turn has to tell a wake word apart from the other things that end it, and to tell the audio of an answer apart from the audio of the apology (TURN-B12).

## Risks

- The wake word lands in the first instants of an answer, before anything was heard, and the answer is remembered. Limited by: the device reports a wake word only while it plays speech (SPK-B10), and the gateway sends little ahead (`src/homespeaker/gateway/pacing.py`). Noticed by: a follow-up that is answered as though an answer had been heard that was not.
- An answer longer than asked for leaves more unheard text in the conversation. Limited by: AGT-B6 and the word limit of every golden case (AEV-B15). Noticed by: golden cases that fail on their number of words.

## Assumptions

- A1: the device plays audio as it arrives, so that the sent part is close to the played part. Check: on the board, by saying the wake word as an answer begins. If wrong: an answer of which nothing was heard is kept, and "sent" needs a margin.

## Revisit when

- The device reports how much of an answer it has played.
- AGT-B6 allows answers longer than two short sentences or 25 words.
