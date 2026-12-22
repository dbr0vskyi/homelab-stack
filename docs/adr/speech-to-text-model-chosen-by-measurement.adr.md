# Take the smallest speech-to-text model that writes the listed place names

## Context

The voice gateway turns speech into text on the Pi and gives speech-to-text a list of place names as hints (`docs/specs/voice-turn.spec.md`, TURN-B16). The task names two engines. Which of their models writes the Polish place names right, and how long each takes on the Pi's busy cores, is known only by measuring.

## Current state

The project declares no speech library (`pyproject.toml`). Each of the two engines takes hints, Moonshine with its streaming models only (`docs/research/voice-speech-libraries-and-models.rsrch.md`, F3 and F4). Neither of Pipecat's services passes both hints and a thread count (`docs/research/voice-speech-libraries-and-models.rsrch.md`, F2). faster-whisper takes any thread count, and Moonshine can be held to one thread (`docs/research/voice-speech-libraries-and-models.rsrch.md`, F3 and F5). No time has been measured (`docs/research/voice-speech-libraries-and-models.rsrch.md`, Open questions).

## Forces

- C1 (constraint): the engine is Whisper `base.en` or Moonshine and runs on the Pi. Source: `docs/tasks/m4-voice-gateway.task.md`
- C2 (constraint): the number of threads is set explicitly. Source: the operator, ruling for this task
- F1: the listed place names are written right
- F2: the time a question takes while the Pi's four cores are busy with other work
- F3: the memory the model holds beside the other programs on the Pi
- F4: code that is written and then not kept

## Options considered

### Fix Whisper `base.en` now

How it works: faster-whisper loads `base.en` with a set thread count and gets the place names as hint phrases.
For: hints and any thread count (F1, C2). Against: 145 MB of weights (F3), and nothing shows that it is quick enough on busy cores (F2).

### Fix a Moonshine streaming model now

How it works: moonshine-voice loads a streaming model with the place names as key terms, held to one thread.
For: its maker says it works while the user is still speaking (F2), and it takes hints (F1). Against: one thread is the only count that can be set (C2), and nothing shows that it writes the names right (F1).

### Measure the candidates and take the smallest that writes the names

How it works: Moonshine Tiny Streaming, Moonshine Small Streaming and Whisper `base.en` each transcribe recordings of the listed names with a set thread count, on the Mac that the task is run on, idle and under CPU load.
For: F1, F2 and F3 are weighed with numbers. Against: the measuring code is not kept (F4).

## Decision

We will measure the three candidates and take the smallest one that writes every listed name, compared without regard to letter case or Polish diacritics (TRAM-B2). If none writes them all, we take the one that writes the most.

## Decision rationale

C1: every candidate is one of the two engines. C2: each runs with a set thread count. F1 is met by the rule itself. F2 and F3 are met by timing each candidate and by taking the smallest that passes. F4 is given up, because a choice without numbers would more likely be rebuilt.

## Consequences

The measurement comes before the speech-to-text step is built, and it needs the place-name list and recordings of the names. The times of each candidate, idle and under load, and the name of the Mac are written into this record. Times on the Pi are still to be measured there.

## Risks

- Synthetic speech of the names ranks the models differently from the owner's voice. Limited by: the check on the board uses the owner's voice. Noticed by: a listed name written wrong there.

## Assumptions

- A1: recordings made without the owner's voice rank the candidates as that voice would. Check: the owner records the names and runs the marked test. If wrong: another candidate is taken and the speech-to-text step changes.
- A2: times on the run's Mac rank the candidates as times on the Pi would. Check: time them on the Pi. If wrong: another candidate is taken.
- A3: the released moonshine-voice reads the thread variable as its main branch does. Check: read the released package when measuring. If wrong: Moonshine breaks C2 and Whisper `base.en` is taken.

## Revisit when

- The check on the board shows a listed place name written wrong.
- Speech-to-text on the Pi under load takes more than 5 seconds for a question.
