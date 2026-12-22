# List every place name after the question in the speech-to-text hint

Beside: `docs/adr/speech-to-text-model-chosen-by-measurement.adr.md`

## Context

Speech-to-text gets the place names as a hint (`docs/specs/voice-turn.spec.md`, TURN-B16). The first name of `SPEAKER_PLACE_NAMES`, called `A` here, is usually the stop of the household. In strong noise an unclear name can come out as `A`, and the answer then sounds believable and is wrong. The model record chose example questions as the hint and did not say where each name stands in them.

Nine hints were compared in a try made before the change was built, on synthetic speech of 6 voices with noise 20, 6 and 2 dB below the speech and two different names as `A`, in three rounds that shared some questions: 216 recordings named `A` and 900 did not (`docs/tasks/tram-answers-and-hint.task.md`):

| Hint | `A` heard right | `A` heard instead of another name | Other questions right |
|---|---|---|---|
| `When is the next tram from A? Tram 8 leaves B, C.` | 197 of 216 | 21 | 700 of 900 |
| `When is the next tram? Tram 8 leaves A, B, C.` | 208 of 216 | 2 | 680 of 900 |

## Current state

The hint is an example question about the first name, followed by a statement that lists the other names (`src/homespeaker/voice/speech_to_text.py`). The names of `SPEAKER_PLACE_NAMES` stand before those of `src/homespeaker/place_names.txt`, and a name given twice stands once (`src/homespeaker/voice/speech_to_text.py`). Whisper receives the hint as its initial prompt (`src/homespeaker/voice/whisper_program.py`). Without a hint `base.en` wrote none of the listed names, and a bare list of names wrote "tram" right far less often than example questions did (`docs/adr/speech-to-text-model-chosen-by-measurement.adr.md`).

## Forces

- C1 (constraint): every listed name and every name of `SPEAKER_PLACE_NAMES` is in the hint. Source: TURN-B16
- F1: the first name is heard right when it is said
- F2: the first name is not heard when another name was said
- F3: the other questions are heard right

## Options considered

### The first name in the example question

How it works: the hint stays `When is the next tram from A? Tram 8 leaves B, C.`
For: the other questions are heard best (F3). Against: the first name is written in place of another name 21 times (F2), and is heard right less often (F1).

### No name in the question, every name in the list

How it works: the hint is `When is the next tram? Tram 8 leaves A, B, C.`
For: the first name is heard right most often (F1) and is written in place of another 2 times (F2). Against: about 2 more misses in 100 other questions (F3).

### A public name in the example question

How it works: a public stop stands after `from`, and the list holds every name.
For: it keeps a question that names a stop, as the first option does, which heard the other questions best (F3). Against: a hinted name was heard instead of another one 18 times in one round (F2).

### The first name last in the list

How it works: the list of the second option, with the first name at its end.
For: like the second option it names no place in the question (F2). Against: over half of the recordings that named the first name were misheard (F1).

## Decision

We will give speech-to-text `When is the next tram? Tram 8 leaves A, B, C.`: the example question names no place, and the list holds every name, those of `SPEAKER_PLACE_NAMES` first (TURN-B34, TURN-B35).

## Decision rationale

C1 is met: every name stands in the list. F1 is met, with 208 of 216 against 197. F2 is met, with 2 wrong first names against 21. F3 is given up, with 680 of 900 against 700: a name that is missed leads to a question back or to the clearly closest stop (TTOOL-B1), while a believable wrong one is answered as if it were right. None of the other seven hints compared was better.

## Consequences

The example question is the same whatever places are listed, and the first name stands in the list with the others. The form is one text in one place, so it is easy to change back. In the try the first name was heard in place of another far less often and some other questions a little worse.

## Risks

- The first name is still heard in place of another name now and then. Limited by: the second hint made this mistake 2 times in the try, against 21. Noticed by: an answer about the household's stop to a question about another; the trace of the turn holds the transcript (TURN-B21).
- Real voices in a real room rank the hints unlike synthetic ones. Limited by: the form can be changed back. Noticed by: the operator's measurement of the finished change.

## Assumptions

- A1: synthetic speech of 6 voices ranks the two hints as the household's voices would. Check: the operator measures the finished change on real voices. If wrong: the gain is smaller or a loss, and the hint is changed back.
- A2: the differences in the table are larger than what the shared questions of the three rounds could make by chance. Check: repeat on questions of their own. If wrong: the gain on F1 is not real.

## Revisit when

- The operator's measurement of the finished change shows the first name of `SPEAKER_PLACE_NAMES` written in place of another name in 21 or more of 900 recordings that do not name it, as often as the hint with that name in its question did in the try.
- The speech-to-text model changes.
