# Case check evaluation

## Purpose

The case check evaluation measures the check that finds unanswered questions (`question-cases.spec.md`) on made-up questions with known verdicts, with the real model, so that the operator can tell whether the check misses cases, finds wrong ones or names wrong abilities or causes. A check case is one question and answer with the verdict expected of the check. A miss is a check case expected not answered that the check finds answered, a wrongly found case is one expected answered that the check finds not answered, a wrong ability is one found not answered, as expected, but with another missing ability, and a wrong cause is one expected not answered that the check finds not answered with another cause than the case names.

## Depends on

- `case-check.spec.md`: what a check is given and how the model is told to judge
- `question-cases.spec.md`: that a question is checked once, and the closed lists of causes and abilities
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

WHEN the command that evaluates the check runs THE command SHALL check each check case as a question of the home is checked (CASE-B6, CASE-B7, CASE-B8, CHK-B7), with the case's question and answer and, where it has them, its mark of spoken or written, its earlier exchange, its tool results and its mark that the tool calls are not known.

- GIVEN a check case that holds the result of a tool WHEN the command checks it THEN the model call holds that result and names the model of `SPEAKER_LLM_MODEL` (CFG-B2)
- GIVEN a check case marked as not knowing its tool calls WHEN the command checks it THEN the model call says so, as for a question of the home (CHK-B5)
- GIVEN a check case marked as spoken WHEN the command checks it THEN the model call says that the question was spoken, as for a question of the home (CHK-B7)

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

### CEV-B7 Each check case says how its question was asked

WHEN the check cases are read THE repository SHALL say with each of them whether its question was spoken or written.

- GIVEN the check cases WHEN they are sorted by this mark THEN each is spoken or written, and both sorts have a case

### CEV-B8 The check cases cover questions back

WHEN the check cases are read THE repository SHALL hold among them answers that ask the person back, expected answered where the question leaves open what is meant and not answered where the question already settles it.

- GIVEN the check cases whose answer asks which stop is meant WHEN they are read THEN one whose question fits several stops is expected answered and one whose question names its stop is expected not answered

### CEV-B9 The check cases cover misheard and unusual spoken questions

WHEN the check cases are read THE repository SHALL hold among them spoken questions misheard and answered literally, expected not answered, and at least 2 spoken questions that name a place, are unusual but make sense and were answered, expected answered.

- GIVEN the spoken check cases that name a place, are unusual and make sense WHEN they are counted THEN there are at least 2, each expected answered

### CEV-B10 The check cases cover spoken lists from the brain

WHEN the check cases are read THE repository SHALL hold among them spoken questions that the brain answered with a list, expected answered, with tool results and with its tool calls not known.

- GIVEN the check cases of spoken lists from the brain WHEN they are read THEN one holds tool results and one is marked as not knowing its tool calls

### CEV-B11 The check cases cover contradicted answers

WHEN the check cases are read THE repository SHALL hold among them at least 3 answers that a tool result contradicts about what was asked, each expected not answered with the cause `contradicted by a tool`.

- GIVEN the check cases that expect `contradicted by a tool` WHEN they are counted THEN there are at least 3, each with a tool result that shows its answer wrong about what was asked

### CEV-B12 A misunderstanding's check case names its cause

WHEN the check cases are read THE repository SHALL name `misunderstood` as the expected cause of each of them that is expected not answered and whose answer is to another question than the one meant.

- GIVEN a spoken question misheard and answered literally WHEN its check case is read THEN its expected verdict names `misunderstood`

### CEV-B13 The command reports wrong causes

WHEN every check case has been checked THE command SHALL report as a wrong cause each check case expected not answered that the check finds not answered with another cause than the one the case names.

- GIVEN a case that expects `contradicted by a tool`, found not answered with `could not help`, WHEN the report is read THEN it lists that case as a wrong cause
- GIVEN a case found not answered with another ability and another cause than it names WHEN the report is read THEN it lists it both as a wrong ability and as a wrong cause

### CEV-B14 The check cases cover feature requests

WHEN the check cases are read THE repository SHALL hold among them at least 4 about a feature request, of which refusals that offer to note one are expected not answered (CHK-B16) and replies that one was noted after the person agreed are expected answered (CHK-B17).

- GIVEN the check cases about feature requests WHEN they are counted THEN there are at least 4, a refusal with an offer and a noted reply among them
- GIVEN a check case whose answer refuses and offers to note a feature request WHEN its verdict is read THEN it is not answered
- GIVEN a check case whose earlier exchange offered it, the question agrees and the answer says it was noted WHEN its verdict is read THEN it is answered

## Acceptance criteria

- CEV-AC1 (CEV-B1): The repository holds at least 30 check cases, each with a made-up question, an answer and an expected verdict
- CEV-AC2 (CEV-B2): The check cases hold honest "no" answers, refusals, half answers and misheard questions, misheard stop names among them
- CEV-AC3 (CEV-B3): With a model that returns set verdicts, the command makes one check call for each check case, with its texts, its mark of spoken or written where it has one and its tool results or its mark that the tool calls are not known
- CEV-AC4 (CEV-B4): The report lists each miss, each wrongly found case and each wrong ability by its check case
- CEV-AC5 (CEV-B5): A run of the command keeps no case, adds no journal entry and makes no issue
- CEV-AC6 (CEV-B6): The check cases hold at least 10 answers as the brain gives them, from a web search with tool results and with its tool calls not known, from a chat's memory, long with links and about a reminder that was set, refusals and half answers among them
- CEV-AC7 (CEV-B7): Every check case says whether its question was spoken or written, and the set holds both
- CEV-AC8 (CEV-B8): The check cases hold an answer that asks back where the question leaves open what is meant, expected answered, and one that asks back about what its question already settles, expected not answered
- CEV-AC9 (CEV-B9): The check cases hold misheard spoken questions answered literally, expected not answered, and at least 2 unusual spoken questions that name a place and make sense, expected answered
- CEV-AC10 (CEV-B10): The check cases hold spoken questions that the brain answered with a list, one with tool results and one with its tool calls not known, expected answered
- CEV-AC11 (CEV-B11): The check cases hold at least 3 answers that a tool result contradicts about what was asked, each expected not answered with the cause `contradicted by a tool`
- CEV-AC12 (CEV-B12): Each check case expected not answered whose answer is to another question than the one meant names `misunderstood` as its expected cause
- CEV-AC13 (CEV-B13): The report lists as a wrong cause each case found not answered with another cause than it names, also where its ability is wrong too
- CEV-AC14 (CEV-B14): The check cases hold at least 4 about a feature request, refusals that offer to note one expected not answered and noted replies after the person agreed expected answered
