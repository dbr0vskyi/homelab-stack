# Hand-off: judge-follow-up

## Problem

The `grounded` rubric fails right answers that came from a web page, because a report holds only a page's title and address. The judge check cannot yet hold a second round of rated answers, which is private and can continue a conversation, and small gaps of the first task are open.

## Gaps closed

- G1: `docs/specs/model-judge.spec.md` (JUDGE-B16, JUDGE-B35, JUDGE-B36, JUDGE-B37)
- G2: `docs/specs/judge-check.spec.md` (JCHK-B21, JCHK-B42)
- G3: `docs/specs/judge-check.spec.md` (JCHK-B3)
- G4: `docs/specs/judge-check.spec.md` (JCHK-B35, JCHK-B36, JCHK-B14, JCHK-B20), `docs/specs/model-judge.spec.md` (JUDGE-B21)
- G5: `docs/specs/judge-check.spec.md` (JCHK-B12, JCHK-B13, JCHK-B37, JCHK-B38)
- G6: `docs/specs/judge-check.spec.md` (JCHK-B15, JCHK-B10)
- G7: `docs/specs/model-judge.spec.md` (JUDGE-B31, JUDGE-B38, JUDGE-B39, JUDGE-B40)
- G8: `docs/specs/model-judge.spec.md` (JUDGE-B41)
- G9: `docs/specs/judge-check.spec.md` (JCHK-B39, JCHK-B40)
- G10: `docs/specs/settings.spec.md` (CFG-B17, CFG-AC16)
- G11: `docs/specs/judge-check.spec.md` (JCHK-B41)

## Uncertainties closed

- U1: Assumed: no answer was given, so default a: an error code shows no page, and a fact that only that call could have given is `fail` (JUDGE-B37). If wrong: answers written from a page the assistant did see in part are called not grounded
- U2: Assumed: the answers are the same when the part holds the same ids, from both files, each with the same question, answer, spoken mark, earlier exchanges and time asked; order, ratings and `looked_up` do not count (JCHK-B37). No document answers it. Ratings are left out because a stored result is already shown after a rating changed (JCHK-B13; tested, `tests/test_judge_check.py` lines 517-550) and criterion 6 does not name them. If wrong: after a change of ratings the stored shares still count the old ratings, and putting them into the comparison costs one more judged run of the part
- U3: Assumed: no answer was given, so default a: a `reason` left out or with no value is accepted and a blank text is refused (JCHK-B15). If wrong: a ratings file with `reason: ""` is refused and must be edited

## Changed documents

- `docs/specs/model-judge.spec.md`: edited
- `docs/specs/judge-check.spec.md`: edited
- `docs/specs/settings.spec.md`: edited

## Decisions

- U1: default taken a
- U3: default taken a
- Only the rubric `judge-grounded` changes; `judge-helpful` and `judge-tone` stay byte for byte (stated by the task)
- The data sent about a tool call stays as it is; the rubric alone tells the judge what a result of titles and addresses means (triage A1)
- The private file has the fields and parts of the public one, and the counts of JCHK-B1 are about the public file alone (triage A2)
- No model call with the project's key in this run, and no figure of agreement or cost (stated by the task)
- Every example in a rubric and every made-up case differs from every rated answer (stated by the task)
- No real question, place of the home, rating or figure from ratings in any file, commit or test (stated by the task)

## Inferred behaviours

- JUDGE-B37: the owner decision U1 on its default, and JUDGE-B16 (a fact that no result holds fails); no criterion asks for it
- JUDGE-B21: the task's limit on rubric examples, now naming the private file too (JCHK-B35)
- JCHK-B14: the task's goal that private answers do not become public
- JCHK-B37: the reading taken for U2; criterion 6 does not say what makes answers the same
- JCHK-B39: the refusal before any call, naming the file and the problem, is read in `src/homespeaker/evaluation/judge_check.py` (lines 197-220) and `src/homespeaker/evaluation/judge_command.py` (lines 100-117); criterion 10 asks only that the hint about ratings is left out
- JCHK-B40: code 1 after a failed call, and code 0 beside disagreements, are read in `src/homespeaker/evaluation/judge_command.py` (lines 157-162) and tested in `tests/test_judge_check.py` (lines 404-445, 460-475, 555-565); criterion 12 asks only for a made-up case judged wrong

## Open questions

- None

## Left to the plan

- U4: what the judge gets when a run's spoken part is blank and its answer is not (today it always gets `answer`)
- U5: a private answers file that exists and lists no answer (the loader of the public file refuses an empty list)
- U6: how the earlier exchanges and `asked_at` are written in a rated answer and in a made-up case (`EarlierExchange` in `src/homespeaker/evaluation/cases.py` is an existing form), and what the stored file records of the answers. A new field there has to be optional, so that the older form still reads
- A private file removed after ratings were written for its answers: those ratings are then for unknown ids and the command refuses (JCHK-B18)
- Two `judge-check --kept-aside` runs at once: each writes the file from what it read before its calls, so one result can be lost, against JCHK-B38
- File mode: `replace_file` writes the stored result too, which no criterion covers; through a link it is the named file's mode that is kept; a mode that cannot be set
- `evals/README.md` turns false at line 219 (made-up answers only), line 227 (stored result shown for the same model and rubric) and line 237 (answers only in the public file, a reason in every rating). The private file and its optional fields belong there too. The judge's section may hold one yaml block only (`tests/test_judge_check.py` line 748)
- The setup guide has no part on judging; the test of CFG-AC16 wants a table row with the work and the default
- New cases: now 20 are `grounded` (10 `fail`, 8 `pass`, 2 `unknown`); one of each kind in JCHK-B42 makes 24 with 12 `fail`, which keeps JCHK-B22. The test of JCHK-B23 requires no tool call for ids `grounded-claimed-action-` and a call without a result for ids `grounded-unknown-`, so the web page cases need other prefixes
- The rubric `judge-grounded` says of `spoken` only what `true` means, and `false` now arrives for reports of the chat. The other two rubrics say the same and must not change
- `judge-check` also ends with 1 when a result cannot be stored and with 2 for input it cannot use; the code does both, no behaviour states it, no criterion asks for a change
- CI has no private file, so a test that reads real private answers can run only where the file is; the tests of this task use invented ones, marked as such
- Validation messages leave the input out (`include_input=False`); that must stay so for the private answers file

## Reach

- `src/homespeaker/brain/evaluation.py` (lines 171-229): sets a run's `spoken` for voice questions only, and gives a tool call's `result` as `call.output`, so a failed search reads as a known result that holds its error code
- `src/homespeaker/brain/recorder.py` (lines 334-346): a web result is "title url" lines for a search, the address for a page read, the code for an error
- `src/homespeaker/brain/messages.py` (lines 23-40): how a voice answer splits into spoken part and text
- `src/homespeaker/evaluation/report.py` (lines 124-143): `answer`, `spoken`, `earlier` and `asked_at` of a run; the task changes nothing here
- `src/homespeaker/evaluation/cases.py` (lines 267-271): the form of an earlier exchange in a golden case; the task changes nothing here
- `src/homespeaker/conversation.py` (lines 18-23): `Exchange`, which `ToJudge.earlier` holds
- `src/homespeaker/cli.py` (lines 486-510, 818-828): calls both judge commands and declares their options
- `tests/test_settings.py` (lines 185-208): the test of CFG-AC16 reads `.env.example` and the setup guide

## Reading list

- `docs/specs/model-judge.spec.md` (JUDGE-B16, B21, B31, B35 to B41; AC13, AC23, AC27 to AC33): the rubric, the words judged and the file mode
- `docs/specs/judge-check.spec.md` (JCHK-B3, B10, B12 to B15, B20, B21, B35 to B42; AC2, AC6, AC8 to AC10, AC19 to AC28): the files, the stored result, the messages, the cases and the page
- `docs/specs/settings.spec.md` (CFG-B17, CFG-AC16): what `.env.example` and the guide say of the judge's model
- `docs/tasks/judge-follow-up.triage.md` (lines 7-20): the standing decisions and limits
- `src/homespeaker/evaluation/judge_grounded.md` (lines 9-43): the rubric to change
- `src/homespeaker/evaluation/judge_check.py` (lines 38-41, 59-182, 197-285, 396-430): paths, file shapes, loaders, messages, items and the stored result
- `src/homespeaker/evaluation/judge_command.py` (lines 88-172, 193-204): the order of loading, the exit codes, the write of the store and the listing of disagreements
- `src/homespeaker/evaluation/judge_report.py` (lines 25-45, 62-77): which words and which spoken mark go to the judge, and the write that loses the file mode
- `src/homespeaker/evaluation/judge.py` (lines 58-70, 161-189): `ToJudge` and what is sent; no new data is asked for
- `evals/judge-cases.yaml` (lines 10-212): the `grounded` cases that the new ones join
- `evals/README.md` (lines 199-250): the judge's page
- `.env.example` (lines 52-60): the model settings
- `docs/setup-guide.md` (lines 40-60, 231-247): where models are named
- `tests/test_judge.py` (lines 306-325, 354-369): the phrases of the grounded rubric, and the test of examples, which reads the public answers only
- `tests/test_judge_check.py` (lines 89-137, 140-188, 235-241, 376-402, 491-622, 735-782): the tests of behaviours that changed, one of which refuses a missing reason
- `tests/test_judge_report.py` (lines 63-76, 209-267): the builder of reports and the tests of the spoken mark
