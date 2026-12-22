# Run Piper as a program of its own

## Context

The gateway speaks with Piper, which is GPL-3.0-or-later (`docs/research/voice-speech-libraries-and-models.rsrch.md`, F7), and this repository is MIT. How the two meet has to be settled before any text is turned into speech.

## Current state

`piper-tts` is in the optional extra `speech` (`pyproject.toml`). The program starts its command line as a separate process and never imports it (`src/homespeaker/voice/text_to_speech.py`). The image of the gateway installs that extra (`config/gateway/Dockerfile`), so a built image holds Piper, under the GPL, beside the MIT code of this repository. The rules that follow from this are TURN-B23, TURN-B26 and TURN-B27 (`docs/specs/voice-turn.spec.md`).

## Forces

- C1 (constraint): Piper speaks on the Pi. Source: `docs/tasks/m4-voice-gateway.task.md`
- F1: the code of this repository stays under the MIT licence alone
- F2: little code between the answer and its audio
- F3: the voice is loaded once, not for each answer

## Options considered

### A program of its own, from an optional dependency

How it works: one long-lived Piper process reads a sentence per line and writes its audio to a temporary folder, and the repository holds no Piper code.
For: the program neither imports nor copies Piper (F1), and the process keeps the voice loaded (F3). Against: the process, its pipes and its failures are code to keep right (F2).

### Import `piper-tts` as a library

How it works: the gateway imports Piper's voice class, as Pipecat's own Piper service does (`docs/research/voice-speech-libraries-and-models.rsrch.md`, F8).
For: little code (F2) and one loaded voice (F3). Against: the running program would combine MIT code with GPL code, so the whole would be under the GPL's terms (F1).

## Decision

We will run Piper as a program of its own, installed from the optional `speech` extra, with no Piper code in the repository.

## Decision rationale

C1 is met. F1 and F3 are met. F2 is given up: the process handling is one module.

## Consequences

The checks and an installation without the extra hold no Piper (`pyproject.toml`). Pipecat's in-process Piper service is not used. Anyone who passes a built image on passes Piper with it and takes on the GPL's terms for it.

## Risks

- A new Piper release changes the command line, such as the line that reports a written file. Limited by: the version is locked (`uv.lock`). Noticed by: the marked test with real models.

## Assumptions

- A1: starting a separate program and talking to it through pipes and files does not make this code a derived work of Piper. Check: ask a person who knows the licence. If wrong: the repository's licence terms for the gateway have to change.
- A2: the built image is used at home and not passed on. Check: ask the owner. If wrong: the image ships with Piper's licence and source offer.

## Revisit when

- The image is published or passed on.
- Piper's licence changes.
