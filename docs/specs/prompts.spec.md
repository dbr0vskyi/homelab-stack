# Prompts

## Purpose

A prompt is a text of the repository that one of the home's agents, its check of unanswered questions, its reading of conversations or its judge of answers gives a model as instructions: a Markdown file inside the `homespeaker` package with YAML front matter that says what it is. This capability gives a prompt a name, a version made from its text and the facts about it, so that a trace or a report can say which words a model was given and the owner can compare two wordings. The text that a library adds to a request and the descriptions of tools are not prompts and have no version.

## Depends on

- `settings.spec.md`: the settings that choose a model, and that no secret's value is written out
- `agent-traces.spec.md`: the names of the lines that the program adds to a request beside the prompts
- `voice-turn.spec.md`: what a turn that cannot answer says
- `brain.spec.md`: that a voice question is offered no researcher
- Outside: YAML, whose front matter holds a prompt's facts
- Outside: SHA-256

## Does not own

- What the text agent's prompt asks of the model: `text-agent-instructions.spec.md`
- What the brain's prompts ask of its models: `brain.spec.md`
- What the prompts ask about background tasks: `brain-tasks.spec.md`
- What the check's prompt asks of the model: `question-cases.spec.md`
- What the reading's prompt asks of the model: `conversation-reading.spec.md`
- What the judge's prompts ask of the model: `model-judge.spec.md`
- What a trace says of the prompts that a request carried: `agent-traces.spec.md`
- The report of `homespeaker eval` and the fingerprint that it holds: `agent-evaluation.spec.md`

## Behaviours

### PRM-B1 A prompt's file says what it is

WHEN the file of a prompt of the repository is read THE repository SHALL hold at its start a YAML front matter block, from a first line `---` to the next line `---`, with the fields `name`, `purpose`, `used_by` and `model_setting`, the last naming the setting that chooses the model that is asked with the prompt.

- GIVEN the researcher's prompt WHEN its front matter is read THEN it holds the four fields, and `model_setting` is `SPEAKER_RESEARCHER_MODEL`

### PRM-B2 The home's prompts have fixed names

WHEN a prompt of the home is listed or traced THE program SHALL name it by its use: `voice-agent` for the text agent's; for the brain's `chat-agent` (a text message), `chat-tasks` (what a chat adds on tasks and feature requests), `background-task`, `researcher` and `voice-research` (a voice question); `answer-check` for the check of unanswered questions; `conversation-reading` for the reading of a conversation; and `judge-helpful`, `judge-grounded` and `judge-tone` for the judge.

- GIVEN a spoken question that the text agent answers WHEN its prompt is named THEN the name is `voice-agent`
- GIVEN a voice question that the brain works on WHEN its prompt is named THEN the name is `voice-research`
- GIVEN the three prompts of the judge WHEN `homespeaker prompts` lists them THEN their names are `judge-helpful`, `judge-grounded` and `judge-tone`

### PRM-B3 A prompt is given by its name

WHEN a prompt is asked for by its name THE prompts SHALL give its text, its version, its fingerprint and the fields of its front matter, whichever folder of the `homespeaker` package holds its file.

- GIVEN the name `answer-check` WHEN the prompt is asked for THEN the text, version, fingerprint and four fields of the check's file are given
- GIVEN a prompt added in a folder of the package that holds none of the prompts that PRM-B2 names WHEN it is asked for by its name THEN it is given as they are

### PRM-B4 A prompt's text is what follows its front matter

WHEN the text of a prompt is taken from its file THE prompts SHALL take everything that follows the line closing its front matter block, character for character, and the whole file where its first line is not `---`.

- GIVEN a file with a front matter block WHEN the text is taken THEN it holds none of the block and neither of its `---` lines
- GIVEN a file that begins with prose WHEN the text is taken THEN it is the whole file

### PRM-B5 A model is sent a prompt's text

WHEN a request to a model carries a prompt THE program SHALL send the whole of the prompt's text, character for character, in the request's system text, without the front matter.

- GIVEN a check of an answered question WHEN it asks the model THEN the system text is the text of `answer-check`, with no field of its front matter
- GIVEN a message of a chat that can start background tasks WHEN the answering model is asked THEN the system text holds the text of `chat-agent` followed by that of `chat-tasks`

### PRM-B6 A version is made from the text

WHEN a prompt is given THE prompts SHALL give as its version the first 12 lower case hexadecimal digits of the SHA-256 of its text in UTF-8.

- GIVEN a prompt WHEN one character of its text is changed THEN its version changes
- GIVEN a prompt WHEN only a field of its front matter is changed THEN its version stays
- GIVEN the same text on two computers WHEN each gives the version THEN both are alike

### PRM-B7 A fingerprint begins with the version

WHEN a prompt is given THE prompts SHALL give as its fingerprint all 64 lower case hexadecimal digits of the SHA-256 of its text in UTF-8, of which the first 12 are its version.

- GIVEN the voice agent's prompt WHEN it is asked for by its name THEN its fingerprint has 64 digits, of which the first 12 are its version

### PRM-B8 An edit takes effect without a restart

WHEN the text in a prompt's file changes while a program runs THE program SHALL send the new text in every request that carries the prompt in a turn, run, check or reading that begins afterwards.

- GIVEN a running gateway WHEN the voice agent's prompt file is edited and a question is then spoken THEN the model is sent the edited text
- GIVEN a running brain WHEN the researcher's prompt is edited THEN the next run that asks the researcher sends the edited text

### PRM-B9 A prompt that cannot be read fails what can carry it

WHEN a turn, run, check, reading or evaluation whose requests can carry a prompt begins while that prompt's file cannot be read THE program SHALL fail it before it asks a model, also where none of its requests would have carried the prompt.

- GIVEN the voice agent's prompt missing WHEN a question is spoken THEN the turn fails and the speaker says that it cannot answer (TURN-B12)
- GIVEN the researcher's prompt missing WHEN the brain works on a text message or a background task that asks only for the time THEN it fails, and no model is asked
- GIVEN the researcher's prompt missing WHEN the brain works on a voice question, whose model is offered no researcher (BRAIN-B17), THEN it is answered

### PRM-B10 An unclosed front matter block reads as no file

WHEN a prompt's file begins a front matter block with a line `---` that no later line closes THE program SHALL treat the prompt as one whose file cannot be read.

- GIVEN the voice agent's prompt with such a block WHEN a question is spoken THEN the turn fails and no model is asked

### PRM-B11 Missing facts fail no answer

WHEN the front matter of a prompt lacks a field, or is a closed block that cannot be read as YAML, THE program SHALL answer with the prompt's text as it does with all four fields.

- GIVEN the voice agent's prompt with a closed block that is not YAML WHEN a question is asked THEN it is answered from the text after the block, and its trace names `voice-agent` and that text's version
- GIVEN such a prompt WHEN it is asked for by its name THEN its text is given and none of the four fields
- GIVEN the voice agent's prompt with no `purpose` WHEN a question is asked THEN it is answered

### PRM-B12 The checks refuse wrong front matter

WHEN `make check` runs on a repository in which the file of a prompt lacks one of the four fields, or holds a field besides them, THE check SHALL fail.

- GIVEN a prompt's file without `used_by` WHEN `make check` runs THEN it fails
- GIVEN a prompt's file with a field `score` WHEN `make check` runs THEN it fails

### PRM-B13 The checks refuse a name that is taken

WHEN `make check` runs on a repository in which a prompt has the name of another prompt, or of a line that the program adds (TRACE-B15), THE check SHALL fail.

- GIVEN two prompts' files with `name: researcher` WHEN `make check` runs THEN it fails
- GIVEN a prompt named `follow-up` WHEN `make check` runs THEN it fails

### PRM-B14 A name holds no comma

WHEN `make check` runs on a repository in which a prompt's name holds a comma THE check SHALL fail.

- GIVEN a prompt named `voice,check` WHEN `make check` runs THEN it fails

### PRM-B15 The prompts command lists the prompts

WHEN `homespeaker prompts` runs THE command SHALL print for each prompt its name, its version, its `purpose`, its `used_by` and the model that the setting named by its `model_setting` holds.

- GIVEN `SPEAKER_BRAIN_MODEL` naming another model than its default WHEN `homespeaker prompts` runs THEN `chat-agent`, `chat-tasks`, `background-task` and `voice-research` show that model, and it exits with code 0
- GIVEN a prompt whose text was edited WHEN the command runs THEN it shows the new version

### PRM-B16 The command needs no key

WHEN `homespeaker prompts` runs with no provider key set THE command SHALL list the prompts as it does with the keys set.

- GIVEN no `ANTHROPIC_API_KEY` and no `PHOENIX_API_KEY` WHEN it runs THEN it lists every prompt and exits 0
- GIVEN `ANTHROPIC_API_KEY` set WHEN it runs THEN what it prints holds no part of the key (CFG-B5)

### PRM-B17 The guide explains versioned prompts

WHEN the guide to prompts is read THE repository SHALL explain in it why prompts are treated like code, why a version is made from the text, and what a prompt registry is and why the home has none, with a link to each standard that the home follows for prompts.

- GIVEN `docs/prompts-guide.md` WHEN it is read THEN it says why the version is not a number that a person raises, and links the OpenInference conventions

### PRM-B18 The guide explains comparing and changing

WHEN the guide to prompts is read THE repository SHALL give in it what a trace shows of a prompt, the steps to compare two versions of a prompt in Phoenix and the steps to change a prompt.

- GIVEN `docs/prompts-guide.md` WHEN its part on comparing is read THEN it shows how to select the traces of one version in Phoenix by `metadata`
- GIVEN the same guide WHEN its steps to change a prompt are read THEN they say how to have the running services use the new text

## Acceptance criteria

- PRM-AC1 (PRM-B1): The file of each of the home's prompts begins with a closed front matter block holding `name`, `purpose`, `used_by` and `model_setting`
- PRM-AC2 (PRM-B1): `model_setting` is `SPEAKER_LLM_MODEL` for `voice-agent`, `answer-check` and `conversation-reading`, `SPEAKER_BRAIN_MODEL` for `chat-agent`, `chat-tasks`, `background-task` and `voice-research`, `SPEAKER_RESEARCHER_MODEL` for `researcher` and `SPEAKER_JUDGE_MODEL` for `judge-helpful`, `judge-grounded` and `judge-tone`
- PRM-AC3 (PRM-B2): Asked for by each of `voice-agent`, `chat-agent`, `chat-tasks`, `background-task`, `researcher`, `voice-research`, `answer-check`, `conversation-reading`, `judge-helpful`, `judge-grounded` and `judge-tone`, the prompt of that use is given
- PRM-AC4 (PRM-B3): A prompt asked for by name comes with its text, version, fingerprint and the four fields of its front matter
- PRM-AC5 (PRM-B3): A prompt added in a folder of the package that holds none of the home's prompts is given by its name and listed by `homespeaker prompts`
- PRM-AC6 (PRM-B4): The text of a prompt is everything after the line that closes its front matter, and the whole file where its first line is not `---`
- PRM-AC7 (PRM-B5): For each of the home's prompts, the system text of a request that carries it holds the prompt's whole text unchanged, and not the front matter
- PRM-AC8 (PRM-B6): The version is the first 12 hexadecimal digits of the SHA-256 of the text, changes with one character of the text and not with a change to the front matter alone
- PRM-AC9 (PRM-B7): The fingerprint is all 64 hexadecimal digits of the SHA-256 of the text and begins with the version
- PRM-AC10 (PRM-B8): After an edit to a prompt's text, a turn, run, check or reading that begins afterwards sends the new text wherever it sends that prompt, with no restart
- PRM-AC11 (PRM-B9): With the voice agent's prompt missing, a spoken question ends in the apology
- PRM-AC12 (PRM-B9): With the voice agent's prompt missing, `homespeaker ask` ends with a code other than 0 and prints no answer
- PRM-AC13 (PRM-B9): With the check's prompt missing, no case is kept of a checked question and a warning is logged
- PRM-AC25 (PRM-B9): With the reading's prompt missing, no model is asked about a finished conversation, no finding is kept and a warning is logged
- PRM-AC23 (PRM-B9): With the researcher's prompt missing, a text message and a background task that ask only for the time fail, and no model is asked
- PRM-AC24 (PRM-B9): With the researcher's prompt missing, a voice question that the brain works on is answered
- PRM-AC14 (PRM-B10): With a front matter block that nothing closes in the voice agent's prompt, a spoken question fails and no model is asked
- PRM-AC15 (PRM-B11): With a closed front matter block that is not YAML, or with a field missing, a question is answered and traced, and the model is sent the text after the block
- PRM-AC16 (PRM-B12): `make check` fails for a prompt's file that lacks one of the four fields or holds a further one
- PRM-AC17 (PRM-B13): `make check` fails for two prompts of one name and for a prompt named as an added line
- PRM-AC18 (PRM-B14): `make check` fails for a prompt whose name holds a comma
- PRM-AC19 (PRM-B15): `homespeaker prompts` prints each of the home's prompts with its name, version, purpose, `used_by` and the model that its setting holds now, and exits 0
- PRM-AC20 (PRM-B16): With no key set `homespeaker prompts` lists the prompts and exits 0, and with keys set it prints no part of a key
- PRM-AC21 (PRM-B17): The guide to prompts says why prompts are treated like code, why the version is made from the text, what a prompt registry is and why there is none, and links the standards followed
- PRM-AC22 (PRM-B18): The guide to prompts says what a trace shows of a prompt, how to compare two versions in Phoenix and how to change a prompt step by step
