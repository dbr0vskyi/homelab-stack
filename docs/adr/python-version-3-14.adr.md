# Target Python 3.14

Beside: `docs/adr/esphome-in-its-own-uv-project.adr.md`

## Context

The project needs one Python version for development, CI and the Pi.

## Current state

Nothing exists yet. Python 3.15 is the newest release (uv lists 3.15.3 on 2026-12-19).

## Forces

- C1 (constraint): the native packages of the voice stack must ship wheels for Linux aarch64 (the Pi 5). Source: architecture document, "Speech"
- F1: newer Python is faster and has better error messages and typing
- F2: an older version has wider wheel coverage

## Options considered

### Python 3.15

How it works: target the newest release.
Against: breaks C1: onnxruntime 1.32.0, which Pipecat's Silero voice detector and Piper need, ships wheels for 3.11 to 3.14 only (PyPI, 2026-12-19).

### Python 3.14

How it works: `requires-python = ">=3.14,<3.15"`, pinned in `.python-version`.
For: every native package checked has aarch64 wheels: onnxruntime, ctranslate2 (faster-whisper), piper-tts (abi3) (C1); recent language features (F1).

### Python 3.12

How it works: the version Pipecat's README recommends.
For: widest coverage (F2). Against: gives up two years of improvements (F1) for wheels 3.14 already has.

## Decision

We will target Python 3.14.

## Decision rationale

C1 is met by 3.14 and not by 3.15. F1 is met better than by 3.12. F2 is given up only for packages not checked yet, and uv would fail the lock at once if one were missing.

## Consequences

`uv` installs 3.14 itself on the Mac, in CI and on the Pi, so no system Python matters.

## Risks

- A later dependency has no 3.14 aarch64 wheel. Limited by: `uv lock` fails before anything ships. Noticed by: CI.

## Assumptions

- A1: Pipecat's 3.13+ caveat about PyTorch no longer applies, since its local VAD uses onnxruntime. Check: install `pipecat-ai[silero]` in milestone 4. If wrong: drop to 3.13 or 3.12.

## Revisit when

onnxruntime ships wheels for Python 3.15.
