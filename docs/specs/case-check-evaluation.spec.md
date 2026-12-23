# Case check evaluation

## Purpose

The case check evaluation measures the check that finds unanswered questions (`question-cases.spec.md`) on made-up questions with known verdicts, with the real model, so that the operator can tell whether the check misses cases, finds wrong ones or names wrong abilities. A check case is one question and answer with the verdict expected of the check. A miss is a check case expected not answered that the check finds answered, a wrongly found case is one expected answered that the check finds not answered, and a wrong ability is one found not answered, as expected, but with another missing ability.

## Depends on

- `question-cases.spec.md`: what a check is given, how it judges and the closed list of abilities
- `settings.spec.md`: `SPEAKER_LLM_MODEL`
- Outside: the Claude API, which answers the checks

## Does not own

- How a question of the home is checked: `question-cases.spec.md`
- The golden cases that measure the text agent: `agent-evaluation.spec.md`
- What the journal holds: `question-journal.spec.md`

## Behaviours

### CEV-B1 The repository holds made-up check cases

WHEN the check cases are read THE repository SHALL hold in `evals/` at least 30 of them, each a made-up question and answer with the verdict expected of the check.

- GIVEN the check cases WHEN they are counted THEN there are 30 or more, each with a question, an answer and an expected verdict of answered, or of not answered with the missing ability

### CEV-B2 The check cases cover the hard answers

WHEN the check cases are read THE repository SHALL hold among them honest "no" answers, refusals, half answers and misheard questions, misheard stop names among these.

- GIVEN the check cases WHEN they are sorted by these kinds THEN each kind has a case, and at least one misheard question is about a stop name

### CEV-B3 The command checks each case as the home does

WHEN the command that evaluates the check runs THE command SHALL check each check case as a question of the home is checked (CASE-B6, CASE-B7, CASE-B8), with the case's question, answer and, where it has them, its earlier exchange and tool results.

- GIVEN a check case that holds the result of a tool WHEN the command checks it THEN the model call holds that result and names the model of `SPEAKER_LLM_MODEL` (CFG-B2)

### CEV-B4 The command reports what the check got wrong

WHEN every check case has been checked THE command SHALL report the misses, the wrongly found cases and the wrong abilities, naming each by its check case.

- GIVEN a case expected not answered that the check finds answered WHEN the report is read THEN it lists that case as a miss
- GIVEN a case expected answered that the check finds not answered WHEN the report is read THEN it lists it as wrongly found
- GIVEN a case found not answered with another ability than expected WHEN the report is read THEN it lists it as a wrong ability

### CEV-B5 An evaluation leaves nothing behind

WHEN the command that evaluates the check runs THE command SHALL leave no case, journal entry or issue behind.

- GIVEN a data folder without cases WHEN the command has run THEN it holds no case and no journal entry, and no issue is made

## Acceptance criteria

- CEV-AC1 (CEV-B1): The repository holds at least 30 check cases, each with a made-up question, an answer and an expected verdict
- CEV-AC2 (CEV-B2): The check cases hold honest "no" answers, refusals, half answers and misheard questions, misheard stop names among them
- CEV-AC3 (CEV-B3): With a model that returns set verdicts, the command makes one check call for each check case, with its texts and tool results
- CEV-AC4 (CEV-B4): The report lists each miss, each wrongly found case and each wrong ability by its check case
- CEV-AC5 (CEV-B5): A run of the command keeps no case, adds no journal entry and makes no issue
