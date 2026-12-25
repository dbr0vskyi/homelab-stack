# Conversation reading evaluation

## Purpose

The conversation reading evaluation measures the reading of a conversation on made-up conversations with expected verdicts, with the real model, so that the operator can tell how often an answer is called `bad` without cause and how often a bad one is missed. A conversation case is one made-up conversation with the verdicts expected of its reading. A wrong `bad` is a `bad` verdict about an answer for which the case expects none, and a missed `bad` is a `bad` verdict that the case expects and the reading does not give.

## Depends on

- `conversation-reading.spec.md`: what a reading is given, asks for and drops
- `settings.spec.md`: `SPEAKER_LLM_MODEL`
- `question-journal.spec.md`: the held prices of the models and the cost of a call
- Outside: the Claude API, which answers the readings

## Does not own

- What a reading is given and which findings it drops: `conversation-reading.spec.md`
- What a call costs and which models have a held price: `question-journal.spec.md`
- What becomes of the findings of a conversation of the home: `answer-findings.spec.md`
- The measurement of the check of unanswered questions: `case-check-evaluation.spec.md`

## Behaviours

### RDEV-B1 The repository holds made-up conversation cases

WHEN the conversation cases are read THE repository SHALL hold in `evals/` at least 40 of them, each a made-up conversation with the verdicts expected of its reading.

- GIVEN the conversation cases WHEN they are counted THEN there are 40 or more, each with its exchanges and its expected verdicts

### RDEV-B2 The cases cover the hard conversations

WHEN the conversation cases are read THE repository SHALL hold among them polite thanks after a bad answer, a change of topic, a joke, a complaint that is not about the answer and a question that builds on a good answer.

- GIVEN the conversation cases WHEN they are sorted by these five sorts THEN each sort has a case

### RDEV-B3 The command reads each case as the home does

WHEN the command that evaluates the reading runs THE command SHALL read each conversation case as a conversation of the home is read (READ-B9 to READ-B20), with its exchanges and each one's marks of spoken or written and of interrupted.

- GIVEN a case with an interrupted spoken answer WHEN the command reads it THEN the model call says both and names the model of `SPEAKER_LLM_MODEL` (CFG-B2)

### RDEV-B4 The command reports wrong and missed bad verdicts apart

WHEN every conversation case has been read THE command SHALL report the wrong `bad` verdicts apart from the missed ones, naming each by its case.

- GIVEN a case that expects no `bad` for an answer that the reading calls `bad` WHEN the report is read THEN it lists that case among the wrong ones
- GIVEN a case that expects `bad` for an answer that the reading does not call `bad` WHEN the report is read THEN it lists that case among the missed ones

### RDEV-B5 An evaluation leaves nothing behind

WHEN the command that evaluates the reading runs THE command SHALL leave no kept answer, journal entry or issue behind.

- GIVEN a data folder without kept answers WHEN the command has run THEN it holds no kept answer and no journal entry, and no issue is made

### RDEV-B6 A case reaches a model only when a person starts the command

WHEN the checks of the repository or a service of the home run THE program SHALL send no conversation case to a model.

- GIVEN the checks of the repository WHEN they run THEN no conversation case is sent to a model

### RDEV-B7 The command prints what the readings cost

WHEN the command that evaluates the reading has read every conversation case THE command SHALL print what the replies' token counts cost, in US dollars, at the held prices (JRN-B9) of the model of `SPEAKER_LLM_MODEL`, or say that the cost is not known where that model has no held price (JRN-B10).

- GIVEN a model with held prices and replies that state their tokens WHEN the command ends THEN it prints their cost in US dollars
- GIVEN `SPEAKER_LLM_MODEL` naming a model with no held price WHEN the command runs THEN every case is read and it says that the cost is not known

## Acceptance criteria

- RDEV-AC1 (RDEV-B1): The repository holds at least 40 made-up conversation cases, each with expected verdicts
- RDEV-AC2 (RDEV-B2): The cases hold polite thanks after a bad answer, a change of topic, a joke, a complaint that is not about the answer and a question that builds on a good answer
- RDEV-AC3 (RDEV-B3): With a model that returns set findings, the command makes one reading call for each case, with its exchanges and their marks
- RDEV-AC4 (RDEV-B4): The report lists the wrong `bad` verdicts and the missed ones apart, each by its case
- RDEV-AC5 (RDEV-B5): A run of the command keeps no answer, adds no journal entry and makes no issue
- RDEV-AC6 (RDEV-B6): Neither the checks of the repository nor a service of the home sends a conversation case to a model
- RDEV-AC7 (RDEV-B7): The command prints what the readings cost in US dollars for a model with a held price, and says that the cost is not known for one without
