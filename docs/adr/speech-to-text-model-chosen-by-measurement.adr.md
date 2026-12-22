# Take the smallest speech-to-text model that writes the listed place names

Beside: `docs/adr/speech-to-text-hint-lists-place-names-after-the-question.adr.md`

## Context

The voice gateway turns speech into text on the Pi and gives speech-to-text a list of place names as hints (`docs/specs/voice-turn.spec.md`, TURN-B16). The task names two engines. Which of their models writes the Polish place names right, and how long each takes on the Pi's busy cores, is known only by measuring.

## Current state

The optional extra `speech` holds faster-whisper (`pyproject.toml`); the model is `base.en` with 2 threads. Measured on a MacBook Pro (Mac15,6, Apple M3 Pro, 12 cores, macOS 27.2) on 2026-12-22, idle and beside 12 busy processes. Each candidate transcribed "When is the next tram from <name>?" for the 3 listed names in 4 English macOS voices, with the names as hints; times are the median for a question of 2 to 3 seconds.

| Model | Size | Threads | Names right | Idle | Under load | Peak memory |
|---|---|---|---|---|---|---|
| Moonshine Tiny Streaming | 43 MB | 1 | 3 of 12 | 0.08 s | 0.14 s | 220 MB |
| Moonshine Small Streaming | 136 MB | 1 | 1 of 12 | 0.26 s | 0.42 s | 552 MB |
| Whisper `base.en` | 141 MB | 1 | 12 of 12 | 0.80 s | 1.10 s | 515 MB |
| Whisper `base.en` | 141 MB | 2 | 12 of 12 | 0.55 s | 0.99 s | 541 MB |
| Whisper `base.en` | 141 MB | 4 | 12 of 12 | 0.34 s | 0.83 s | 560 MB |

Without the hints `base.en` writes 0 of 12. The times on the Pi are below.

Moonshine's hint strength (`keyterm_boost`) can be raised. At 6, Small wrote 12 of 12 and Tiny 10 of 12; at 3 and at 10 both wrote fewer. In 30 recordings without a listed name, in 5 voices, Small at strength 6 wrote a listed name in 2, both in a Polish voice, and `base.en` in none. The strength was found on the same recordings that judge it, and an invented name gives a wrong answer, so it does not count as writing every name.

### Measured again with harder speech

Measured on the same Mac on 2026-12-22, after the first use on the board, where ordinary words such as "tram" were misheard too. 360 recordings: 10 questions, 7 of them about trams, in 6 English macOS voices, 7 speakers of a Piper voice and 5 macOS voices of Slavic languages reading English, each once clean and once quiet with an echo and noise 8 dB below the speech. Processor time is per recording, with 2 threads for `base.en` and 4 for `small.en`; it depends on the threads.

| Model and settings | Hint | Processor time | Wrong words | Questions without a mistake | Names right | "tram" right |
|---|---|---|---|---|---|---|
| `base.en`, 30 s input (before) | names | 1.17 s | 25 % | 151 | 180 of 216 | 136 of 252 |
| `base.en`, short input | names | 0.54 s | 24 % | 158 | 178 | 138 |
| `base.en`, short input | "tram" and names | 0.57 s | 21 % | 186 | 190 | 211 |
| `base.en`, short input | "tram" and names, beam size 1 | 0.63 s | 23 % | 180 | 177 | 207 |
| **`base.en`, short input, one attempt** | **example questions** | **0.52 to 0.74 s** | **17 %** | **227** | **196** | **234** |
| The same with 10 names in the hint | example questions | 0.81 s | 19 % | 216 | 182 | 235 |
| `small.en`, 30 s input | "tram" and names | 5.99 s | 16 % | 244 | 209 | 236 |
| `small.en`, short input | "tram" and names | 3.20 s | 16 % | 240 | 206 | 234 |
| Parakeet TDT 0.6b v2, int8, 1 thread | none | 0.27 s | 26 % | 96 | 0 | 181 |

- Whisper always reads 30 seconds, and that is most of its work. The short input ends 6 seconds after the recording. With 3 seconds the wrong words rose to 23 %, because the model repeated itself.
- One attempt means temperature 0 only. Whisper's further attempts changed nothing in the number of right questions, and one recording of noise took 9.3 s of processor time with them and at most 1.1 s without.
- The threads cost processor time: 0.39 s with 1, 0.60 with 2, 0.83 with 3 and 1.01 with 4, for 0.40, 0.29, 0.27 and 0.25 s of waiting on the idle Mac.
- In 360 recordings of questions about other things, the example questions put "tram" or a listed name into 10, and the names alone into 15. In 40 recordings of silence, hum, hiss and clicks they made the model write words in 14 and the names alone in none. Whisper's own estimate that nobody spoke was over 0.6 for all of those and under 0.1 for 99 in 100 recordings of speech, so text above 0.5 is dropped; after that none of the 40 gave a word.
- The Slavic voices speak English by the rules of another language and are far harder than a person with an accent: 38 % of their words are still wrong when clean, and 55 % were before.

### Threads on the Pi

Measured on the Pi 5 on 2026-12-22 with the settings chosen above, a load average of 10 to 13 and the gateway in its own slice (`docs/adr/gateway-has-a-cpu-slice-of-its-own.adr.md`): 3 recordings of a Piper voice, 12 runs for each number of threads, median.

| Threads | Wait | Processor time |
|---|---|---|
| 1 | 1.09 s | 1.23 s |
| **2** | **0.87 s** | **1.78 s** |
| 3 | 0.92 s | 2.25 s |
| 4 | 1.09 s | 3.09 s |

An earlier round of 15 runs gave 1.49 s and 3.81 s with 4 threads, and 0.86 s and 1.77 s with 2. The number of threads changed nothing in the transcripts' accuracy. An idle Pi was not measured. The gateway, Whisper and Piper use about 510 MB together.

## Forces

- C1 (constraint): the engine is Whisper `base.en` or Moonshine and runs on the Pi. The operator later asked for other models to be measured too. Source: `docs/tasks/m4-voice-gateway.task.md`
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

`small.en` writes a few names more, for 4 to 8 times the processor time, and speech-to-text is already the longest part of a turn on the Pi (F2); it also holds about 1.6 GB (F3). Parakeet is quick, but takes no hints here and wrote none of the names (F1). So the model stays `base.en`, with the short input, one attempt and example questions as the hint. It uses 2 threads, the quickest on the busy Pi (C2, F2).

## Consequences

The measurement comes before the speech-to-text step is built, and it needs the place-name list and recordings of the names. The times of each candidate, idle and under load, and the name of the Mac are written into this record, and so are the chosen model's times on the Pi.

## Risks

- Synthetic speech of the names ranks the models differently from the owner's voice. Limited by: the check on the board uses the owner's voice. Noticed by: a listed name written wrong there.

## Assumptions

- A1: recordings made without the owner's voice rank the candidates as that voice would. Check: the owner records the names and runs the marked test. If wrong: another candidate is taken and the speech-to-text step changes.
- A2: times on the run's Mac rank the candidates as times on the Pi would. Check: time them on the Pi. If wrong: another candidate is taken.
- A3: the released moonshine-voice reads the thread variable as its main branch does. Check: read the released package when measuring. If wrong: Moonshine breaks C2 and Whisper `base.en` is taken.

## Revisit when

- The check on the board shows a listed place name written wrong.
- Speech-to-text on the Pi under load takes more than 5 seconds for a question.
