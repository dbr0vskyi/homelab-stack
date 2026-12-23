# Hand-off: asking-back

## Problem

The check of an answer has no rule for an assistant that asks the person back, and is not told that a spoken question may be misheard, so it can keep a sensible question back as a case and count a literal answer to odd words as answered. The specs now state both rules, what the check is told, and what the check cases hold.

## Gaps closed

- G1: `docs/specs/case-check.spec.md` (CASE-B8, CHK-B8, CHK-B9)
- G2: `docs/specs/case-check.spec.md` (CHK-B7); the way in of a late result is CASE-B20 of `docs/specs/question-cases.spec.md`, unchanged
- G3: `docs/specs/case-check.spec.md` (CHK-B10, CHK-B11)
- G4: `docs/specs/case-check.spec.md` (CHK-B12, CHK-B13)
- G5: `docs/specs/case-check-evaluation.spec.md` (CEV-B3, CEV-B7)
- G6: `docs/specs/case-check-evaluation.spec.md` (CEV-B8, CEV-B9, CEV-B10)
- G7: `docs/specs/question-journal.spec.md` (JRN-B1, JRN-AC1) already states it; unchanged
- G8: `docs/specs/question-cases.spec.md` (CASE-B24, CASE-AC21) already states it; unchanged
- G9: `docs/specs/question-cases.spec.md` (CASE-B14, CASE-AC13) already states it; unchanged
- G10: `docs/specs/question-cases.spec.md` (CASE-B31, CASE-AC27) already states it; unchanged

## Changed documents

- `docs/specs/case-check.spec.md`: CHK-B7 to CHK-B13 and CHK-AC7 to CHK-AC13 new; CASE-B8 and its second scenario changed; one `Depends on` row widened
- `docs/specs/case-check-evaluation.spec.md`: CEV-B3 and CEV-AC3 changed; CEV-B7 to CEV-B10 and CEV-AC7 to CEV-AC10 new

## Decisions

- The triage note lists no owner decision
- CASE-B8 is reworded only so that its list of what leaves a question unanswered includes a question back of CHK-B9; the other new rules are behaviours of their own (A2)
- Spoken is the way in `speaker`, written the way in `Telegram`, so a background task is written (A1, CASE-B29) and no program passes anything new
- Whether something is left open is judged from the question as heard and the exchange before it (A3): the third scenario of CHK-B8
- Where one question back meets two rules, not answered wins: CHK-B8 yields to CHK-B9 (criterion 1, "still a case") and to CHK-B10 (criterion 2, a question back that takes the odd words literally)
- The spec states the sorts of check case, not how many this task adds. Criteria 3 and 4 count them: at least 6, and at least 4 others (A4)
- Criterion 5 has no behaviour of its own: the operator reads the report of CEV-B4 (A5)

## Inferred behaviours

- CHK-B12: read in `src/homespeaker/unanswered/instructions.md` (lines 29-30), which is sent whole as the system prompt (`src/homespeaker/unanswered/check.py`, line 81); no test asserts these words
- CHK-B13: read in `src/homespeaker/unanswered/instructions.md` (lines 32-33), same path; what a result is cut to and holds is BREC-B35 and BREC-B16

## Open questions

- None

## Left to the plan

- The name of the spoken-or-written mark in what the model gets and in a check case, its values, and what a case without it means (U1)
- Which cause and missing ability a question back of CHK-B9 gets; a verdict that says not answered needs both (`src/homespeaker/unanswered/check.py`, lines 39-44) (U2)
- The words of the misheard weather case and so its ability, `weather` or `other` (U3). CHK-B10 needs words that sound odd: a case whose words make sense as heard falls under CHK-B11 and would be answered
- Whether the text on misheard words goes with a spoken question only or always stands in the instructions, tied to the mark (U4)
- An answer to the likely request behind odd words must not be taken for an answer to another question (CASE-B8); no criterion says so in words
- A short reply to the assistant's own question back, such as `the second one`, can sound odd without the exchange before it
- The text agent may add one short question to an answer when the person talks something over (AGT-B59, `src/homespeaker/instructions.md`, line 2): an answer that gives what was asked and then asks is not a question back in the sense of CHK-B8 and CHK-B9
- Asking which place is meant for a question that has a default, such as the weather without a place (WTOOL-B2): the criteria do not say whether that was left open
- A background task's check has its request line cut at 200 characters and no chat (CASE-B29, CHK-B4), so a task's question back is judged on less than the task had
- In the home a handed-over answer comes with the brain's whole reply as the result of `ask_smart_agent` (CHK-B2); the headline cases with and without tool results should look so
- A misheard weather question that is now kept names `weather`, which ISS-B2 turns into an issue although the home has the weather; no criterion asks for a change
- The new cases take existing `kind` values unless the plan adds one, which changes `tests/test_unanswered_eval.py` (lines 38-45); answers of the brain take the `smart-` id prefix
- A mark that is sent with every check changes the exact JSON asserted in `tests/test_unanswered_eval.py` (lines 112-124 and 139-152)
- `evals/README.md` documents the new field of a check case
- Criterion 5 is measured by the operator, 3 times with the real model; no test proves it

## Reach

- `src/homespeaker/unanswered/notes.py` (lines 193-207, 282-311): holds `question.way_in` and calls the check without it; late results bring their way in here
- `src/homespeaker/unanswered/evaluation.py` (lines 30-68, 128-143): the format of a check case, which refuses an unknown field, and its call of the check
- `src/homespeaker/unanswered/cases.py` (lines 10-14): the two ways in
- `src/homespeaker/brain/service.py` (lines 556-566, 679-696): sets the way in of a task's result and of a message's late result
- `src/homespeaker/gateway/turn.py` (lines 327-339): builds the question with the way in `speaker`
- `src/homespeaker/telegram/bot.py` (lines 137-149): builds the question with the way in `Telegram`; to be left as it is
- `src/homespeaker/trams/tool.py` (lines 29-39): the result that says to ask which stop is meant reaches the check as a tool result
- `src/homespeaker/brain/voice_instructions.md` (line 8): the brain's model is told to take the most sensible meaning of a spoken question
- `src/homespeaker/cli.py` (lines 165-180): runs `case-eval`

## Reading list

- `docs/specs/case-check.spec.md` (CASE-B7, CASE-B8, CASE-B36, CHK-B6 to CHK-B13): what the check is given and told
- `docs/specs/case-check-evaluation.spec.md` (CEV-B3, CEV-B6 to CEV-B10, CEV-AC3): the check cases and the command
- `docs/specs/question-cases.spec.md` (CASE-B11, CASE-B12, CASE-B20, CASE-B24, CASE-B29): causes, abilities, ways in and the log
- `src/homespeaker/unanswered/instructions.md` (lines 1-76): the text that the new rules change
- `src/homespeaker/unanswered/check.py` (lines 39-84): the verdict, `call` and the JSON the model gets
- `src/homespeaker/unanswered/notes.py` (lines 31-47, 193-222, 282-311): `Question`, the call of the check and late results
- `src/homespeaker/unanswered/evaluation.py` (lines 30-68, 128-157): `CheckCase` and `evaluate`
- `src/homespeaker/unanswered/cases.py` (lines 10-51): `WayIn`, `Cause` and `Ability`
- `evals/case-checks.yaml` (lines 4-345): the 48 cases, each of which gets the mark, and where the new ones go
- `evals/README.md` (lines 72-115): the documented fields of a check case
- `tests/test_unanswered_eval.py` (lines 27-59, 91-185): the kinds, the case helper and the exact JSON
- `tests/test_unanswered_notes.py` (lines 300-354, 651-669): what tests assert of the call and of the instructions; the second splits them at each ability's list item
