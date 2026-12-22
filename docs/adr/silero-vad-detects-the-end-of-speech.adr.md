# Detect speech with the Silero model that Pipecat ships

## Context

The gateway has to tell speech from silence, to end a question and to give up when no speech comes (`docs/specs/voice-turn.spec.md`, TURN-B2 and TURN-B4). The task asks for a choice of model and why.

## Current state

The project depends on Pipecat with its Silero detector (`pyproject.toml`). Pipecat loads a Silero model from its own package and runs it on one thread (`docs/research/voice-speech-libraries-and-models.rsrch.md`, F6). Measured on a MacBook Pro (Mac15,6, Apple M3 Pro, 12 cores, macOS 27.2) on 2026-12-22, idle and beside 12 busy processes: a chunk of 32 ms takes 0.1 ms, idle and under load (medians; 0.1 ms and 0.5 ms at the 99th percentile). The end pause is 1.0 second. The times on the Pi are still to be measured. The device stops listening when the client tells it that the speech has ended, so the gateway decides when that is (`docs/research/esphome-voice-connection.rsrch.md`, F2).

## Forces

- C1 (constraint): 16 kHz audio with Python 3.14 on arm64. Source: `docs/tasks/m4-voice-gateway.task.md`
- F1: room noise is not taken for speech
- F2: no dependency beyond Pipecat
- F3: little CPU on busy cores

## Options considered

### Silero as Pipecat ships it

How it works: Pipecat's analyser judges each piece of audio, and the gateway sets how long a silence ends the speech.
For: a trained detector (F1), no further dependency (F2), one thread (F3).

### A loudness threshold of our own

How it works: audio louder than a set level counts as speech.
For: no model at all (F3). Against: a fan or a radio counts as speech (F1), and the code is ours to tune.

## Decision

We will use Silero through Pipecat.

## Decision rationale

C1: the analyser accepts 16 kHz. F1 is met by a model trained for the task, which a loudness level is not. F2 and F3 are met.

## Consequences

No separate download is needed for the detector. Pipecat's default stop of 0.2 seconds counts any longer pause as the end of speech, so the gateway sets its own end pause. The detector is timed on the Mac that the task is run on, and the time is written into this record. Its time on the Pi is still to be measured there.

## Risks

- A television or another person speaking counts as speech. Limited by: a question ends after 15 seconds at the latest. Noticed by: answers to questions nobody asked.

## Assumptions

- A1: the detector's default confidence suits the board's microphones. Check: on the board. If wrong: the detector's levels are tuned.

## Revisit when

- The check on the board shows questions cut off, or noise taken for speech.
