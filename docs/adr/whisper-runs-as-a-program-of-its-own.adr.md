# Run Whisper as a program of its own

## Context

A transcription that hangs, or takes far too long on the Pi's busy cores, holds up every later question, because one copy of the model serves all turns (`docs/specs/voice-gateway.spec.md`, GATE-B9). It needs a time limit after which the next question works again.

## Current state

faster-whisper ran on a worker thread of the gateway. Piper already runs as a program of its own with a time limit per sentence (`src/homespeaker/voice/text_to_speech.py`).

## Forces

- F1: after a stuck transcription the next question is answered
- F2: one copy of the model in memory (GATE-B9)
- F3: little code
- F4: no audio is written to a file (TURN-B18), and no transcript to a log line above DEBUG (TURN-B20)

## Options considered

### Stop waiting for the thread and load a second model

How it works: after the limit the gateway gives the thread up and makes a new one with a new model.
For: little code (F3). Against: a thread cannot be ended, so the stuck one keeps its cores and its copy of the model (F1, F2).

### A program of its own, over pipes

How it works: one long-lived process loads the model, reads recordings from its standard input and writes transcripts to its standard output. After the limit it is killed and a new one loads the model.
For: ending the process gives back its cores and its memory (F1, F2), and audio and text stay in pipes (F4). Against: a second program and a small protocol (F3).

## Decision

We will run Whisper as a program of its own, `src/homespeaker/voice/whisper_program.py`, with a limit of 12 seconds for a recording.

## Decision rationale

F1 and F2 need something that can be ended. F3 is given up, and the shape is the one that Piper's process already has. The limit is 12 seconds because the gateway apologises 20 seconds after a question (TURN-B12): a later transcript leaves too little time for the answer.

## Consequences

- The new process loads the model as soon as the old one is ended, so the next question seldom waits for it.
- A question that is interrupted is still transcribed to its end, so that its text is not taken for the next one's.
- The settings go to the process on its standard input, so that the names of `SPEAKER_PLACE_NAMES` are in no list of processes.

## Risks

- On a very busy Pi the limit ends transcriptions that would have finished. Limited by: the gateway's share of the processor (`docs/adr/gateway-has-a-cpu-slice-of-its-own.adr.md`). Noticed by: the warning that a turn failed at speech-to-text.

## Assumptions

- A1: loading the model takes the Pi a few seconds. Checked on 2026-12-22: 1.1 s, the median of 26 starts with the files in the disk cache. If wrong without the cache: the question after a stuck one waits longer.

## Revisit when

- The time that a turn has for its answer changes.
