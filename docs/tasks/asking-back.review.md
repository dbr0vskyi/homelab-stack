# Review: asking-back

## Findings

1. `src/homespeaker/unanswered/instructions.md:73` not blocking: the instructions now set the cause and missing ability of a needless question back (`could not help` or `lacked a tool or data`, and `trams: stop not found` for a named stop), but no behaviour in `docs/specs/case-check.spec.md` says so. CHK-B9 says only that such an answer is not answered, and CASE-B36 names that tram ability only for an answer about another stop. These values end up in the kept case, so the spec could state them, and no notes test asserts these lines.
2. `evals/case-checks.yaml:395` not blocking: no new case has a question back after a garbled spoken stop name (third scenario of CHK-B8, expected answered), or one that asks for what `earlier` already settles (second scenario of CHK-B9, expected not answered). The measurement with the real model therefore exercises neither rule. The first is where the "Asking back" and "Spoken questions" sections of the instructions meet most closely (lines 41-42 and 51-54), so it is the one most likely to be judged wrongly.

## Examined


1. `src/homespeaker/unanswered/instructions.md:39` lines 39-47 say that asking what is meant answers an open question, and that it does not for something already settled or for lack of the ability; line 32 lists it among what leaves a question unanswered. `tests/test_unanswered_notes.py:339` asserts the wording.
2. `src/homespeaker/unanswered/notes.py:205` `spoken` is true only for the way in `speaker`. The brain's late result of a voice question is noted with that way in (`src/homespeaker/brain/service.py:687`) and a background task with `Telegram` (line 558 there). The misheard and makes-sense rules are at lines 51-60 of the instructions. `tests/test_unanswered_notes.py:646` shows the mark for direct and late results.
3. `evals/case-checks.yaml:397` seven new cases for asking back and spoken answers (lines 397-462): "the station" answered, the named stop not answered, news headlines with tool results and with tool calls not known answered, and the life-in-a-city question not answered with `weather`. `tests/test_unanswered_eval.py:173` checks the set.
4. `evals/case-checks.yaml:463` four further cases: two misheard ones not answered (lines 463-474) and two unusual place questions answered (lines 475-489). `CheckCase.spoken` is at `src/homespeaker/unanswered/evaluation.py:69` and is passed to the check at line 144; the test at `tests/test_unanswered_eval.py:179` requires every case in the file to give it.
5. `tests/test_unanswered_eval.py:201` the run over the whole file uses a fake model that returns each expected verdict, so it does not show how the real model judges. I saw no result of the operator's 3 runs, and I could run nothing.
6. `src/homespeaker/unanswered/notes.py:198` the change to the call adds only a boolean to what is sent to the model; it adds no log line, journal field or wait. `tests/test_unanswered_notes.py:666` checks that the secret words are in neither the log nor the journal.
