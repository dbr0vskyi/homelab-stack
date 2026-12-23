# Case check evaluation

## Purpose

The case check evaluation measures the check that finds unanswered questions (`question-cases.spec.md`) on made-up questions with known verdicts, with the real model, so that the operator can tell whether the check misses cases, finds wrong ones or names wrong abilities. A check case is one question and answer with the verdict expected of the check. A miss is a check case expected not answered that the check finds answered, a wrongly found case is one expected answered that the check finds not answered, and a wrong ability is one found not answered, as expected, but with another missing ability.

## Depends on

- `case-check.spec.md`: what a check is given and how the model is told to judge
- `question-cases.spec.md`: that a question is checked once, and the closed list of abilities
- `settings.spec.md`: `SPEAKER_LLM_MODEL`
- Outside: the Claude API, which answers the checks

## Does not own

- When a question of the home is checked and what a verdict leads to: `question-cases.spec.md`
- What a check is given and what the model is told: `case-check.spec.md`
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

WHEN the command that evaluates the check runs THE command SHALL check each check case as a question of the home is checked (CASE-B6, CASE-B7, CASE-B8), with the case's question and answer and, where it has them, its earlier exchange, its tool results and its mark that the tool calls are not known.

- GIVEN a check case that holds the result of a tool WHEN the command checks it THEN the model call holds that result and names the model of `SPEAKER_LLM_MODEL` (CFG-B2)
- GIVEN a check case marked as not knowing its tool calls WHEN the command checks it THEN the model call says so, as for a question of the home (CHK-B5)

### CEV-B4 The command reports what the check got wrong

WHEN every check case has been checked THE command SHALL report the misses, the wrongly found cases and the wrong abilities, naming each by its check case.

- GIVEN a case expected not answered that the check finds answered WHEN the report is read THEN it lists that case as a miss
- GIVEN a case expected answered that the check finds not answered WHEN the report is read THEN it lists it as wrongly found
- GIVEN a case found not answered with another ability than expected WHEN the report is read THEN it lists it as a wrong ability

### CEV-B5 An evaluation leaves nothing behind

WHEN the command that evaluates the check runs THE command SHALL leave no case, journal entry or issue behind.

- GIVEN a data folder without cases WHEN the command has run THEN it holds no case and no journal entry, and no issue is made

### CEV-B6 The check cases cover the brain's answers

WHEN the check cases are read THE repository SHALL hold among them at least 10 answers as the brain gives them, from a web search, from the chat's memory, long with links or about a reminder that was set, refusals and half answers among these.

- GIVEN the check cases WHEN they are sorted by these four kinds of answer THEN there are at least 10, each kind has one, and among them are a refusal and a half answer
- GIVEN the cases of answers from a web search WHEN they are read THEN some hold tool results and some are marked as not knowing their tool calls

## Acceptance criteria

- CEV-AC1 (CEV-B1): The repository holds at least 30 check cases, each with a made-up question, an answer and an expected verdict
- CEV-AC2 (CEV-B2): The check cases hold honest "no" answers, refusals, half answers and misheard questions, misheard stop names among them
- CEV-AC3 (CEV-B3): With a model that returns set verdicts, the command makes one check call for each check case, with its texts and its tool results or its mark that the tool calls are not known
- CEV-AC4 (CEV-B4): The report lists each miss, each wrongly found case and each wrong ability by its check case
- CEV-AC5 (CEV-B5): A run of the command keeps no case, adds no journal entry and makes no issue
- CEV-AC6 (CEV-B6): The check cases hold at least 10 answers as the brain gives them, from a web search with tool results and with its tool calls not known, from a chat's memory, long with links and about a reminder that was set, refusals and half answers among them
