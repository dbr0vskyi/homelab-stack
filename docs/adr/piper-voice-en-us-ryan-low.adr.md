# Speak with the Piper voice en_US-ryan-low

## Context

Piper needs a voice model. The device takes 16 kHz audio, and Piper's voices differ in sample rate, size and the licence of the recordings they were made from.

## Current state

The optional extra `speech` holds Piper (`pyproject.toml`), whose voice gives 16 kHz sound. Measured on a MacBook Pro (Mac15,6, Apple M3 Pro, 12 cores, macOS 27.2) on 2026-12-22, idle and beside 12 busy processes, with one Piper process that keeps the voice loaded and an answer of two sentences that lasts 7 seconds: the first sentence is ready after 0.09 s idle and 0.31 s under load, both after 0.17 s and 0.61 s (medians of 10). The process starts in 0.6 s and holds 241 MB. The times on the Pi are still to be measured. Three low-quality voices and one medium voice, with their rates and licences, are compared in the research note (`docs/research/voice-speech-libraries-and-models.rsrch.md`, F9).

## Forces

- C1 (constraint): English speech that the device can take at 16 kHz, 16 bit, mono. Source: `docs/tasks/m4-voice-gateway.task.md`
- C2 (constraint): the licence of the voice's recordings allows use in a home. Source: `docs/research/voice-speech-libraries-and-models.rsrch.md`, F9
- F1: no resampling step
- F2: little time and memory on busy cores
- F3: a licence that would also allow other uses of the voice
- F4: how the voice sounds, which nobody has judged yet

## Options considered

### `en_US-ryan-low`

How it works: Piper loads the voice and writes 16 kHz audio that goes to the device as it is.
For: no resampling (F1), a low-quality model (F2), and non-commercial use allowed (C2). Against: the licence excludes commercial use (F3).

### `en_US-ljspeech-medium`

How it works: Piper writes 22.05 kHz audio that the gateway resamples to 16 kHz.
For: recordings in the public domain (F3, C2). Against: a resampling step (F1) and a medium-quality model (F2).

`en_US-lessac-low` is set aside: its recordings are licensed for research only (C2). `en_US-kathleen-low` was trained on top of `ryan-low`, so it carries the same terms and gains nothing over it.

## Decision

We will use `en_US-ryan-low`.

## Decision rationale

C1 and C2 are met. F1 and F2 are met. F3 is given up, since the speaker is for one home. F4 stays open until the voice is heard on the board.

## Consequences

The voice is fetched with the other models and is not committed to the repository, so the repository redistributes no recording. The voice is timed on the Mac that the task is run on, idle and under CPU load, and the times are written into this record. Times on the Pi are still to be measured there. Piper's command line has no setting for the number of threads (`docs/research/voice-speech-libraries-and-models.rsrch.md`, F7).

## Risks

- The voice is hard to understand through the board's small speaker. Limited by: the voice is one name, changed in one place. Noticed by: the check on the board.

## Assumptions

- A1: the speaker is not used for a commercial purpose. Check: ask the owner. If wrong: `en_US-ljspeech-medium` is taken, with a resampling step.

## Revisit when

- The owner finds the voice hard to understand on the board.
- The speaker is used for a commercial purpose.
