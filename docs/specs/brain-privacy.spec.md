# Brain privacy

## Purpose

What of its runs the brain never writes or sends: the name of a conversation, which can hold the number of an account, the values of the secret settings in a reply, the words of a feature request in a reply's tool calls, in a trace of its call and in a log line, the words of a judged or recorded answer where the home reports on itself, and anything for LangSmith.

## Depends on

- `brain-records.spec.md`: a reply's tool calls, where a long text is cut, a call that was not run and the run's own entry
- `brain-feature-requests.spec.md`: the tool that notes a feature request
- `brain-evaluation.spec.md`: a researcher that is asked alone
- `brain-formatting-signs.spec.md`: the signs taken out of an answer
- `settings.spec.md`: how a secret's value is masked
- `answer-judging.spec.md`: a real answer and its judging
- `feedback-recording.spec.md`: what is recorded of an answer
- Outside: the log lines that libraries write

## Does not own

- That the journal holds no words of a message or an answer: `question-journal.spec.md`
- That no log line above DEBUG holds the words of a message or an answer that the bot handles: `telegram-bot.spec.md`
- That keeping and listing a feature request write no word of it elsewhere: `feature-requests.spec.md`
- That a voice question is given nothing private and that the home's position stays out of a run (BRAIN-B16, BRAIN-B26): `brain.spec.md`
- What a reply, a trace and the journal hold of a run: `brain-records.spec.md`

## Behaviours

### BREC-B7 Nothing is sent to LangSmith

WHEN the brain runs THE brain SHALL send nothing to LangSmith, whatever its environment holds.

- GIVEN `LANGSMITH_TRACING_V2=true` and a LangSmith key in the environment WHEN a message is answered THEN no request goes to LangSmith

### BREC-B8 The conversation's name is written nowhere

WHEN the brain writes a log line or a trace THE brain SHALL leave the conversation's name out of it, at every log level and in the lines of its libraries too.

- GIVEN `SPEAKER_LOG_LEVEL=DEBUG` WHEN a message is remembered and a reminder is kept THEN no line holds the name
- GIVEN a run that fails WHEN it is logged and traced THEN neither holds the name

### BREC-B36 A reply masks keys

WHEN the brain gives in a reply a tool call, or a text of a conversation's memory, THE brain SHALL put `**********` in place of the value of every secret setting in it (CFG-B5).

- GIVEN a set key and a page's address that holds it WHEN the reply is read THEN `**********` stands where the key was
- GIVEN an earlier answer in a chat's memory that holds a set key WHEN the reply to the next message is read THEN its previous exchange holds `**********` in that place
- GIVEN a set key that stands across the place where a text is cut (BREC-B35) WHEN the reply is read THEN it holds no part of the key

### BPRV-B3 An answer masks keys

WHEN the brain gives the answer to a message or of a background task, or the report of a researcher that is asked alone (BEV-B6), THE brain SHALL put `**********` in place of the value of every secret setting in it (CFG-B5).

- GIVEN a set key that the model wrote in the answer to a text message or a voice question WHEN the answer is read THEN `**********` stands where the key was
- GIVEN a set key that an answer holds whole only once its formatting signs are taken out (BSIGN-B1) WHEN the answer is read THEN it holds no part of the key

### BPRV-B1 A feature request's words are in no reply and no trace

WHEN the brain gives, in a reply or a trace of a run (`brain-records.spec.md`), a call of the tool that notes a feature request (BFRQ-B1), a refused one included, THE brain SHALL give none of the call's arguments.

- GIVEN a message whose run noted a feature request WHEN the reply's `tool_calls` and the run's trace are read THEN the call holds its name and its result and no title, text or ability
- GIVEN a model that asks for the tool where it is not offered WHEN the call is recorded as not run (BREC-B34) THEN the reply and the trace hold none of its arguments
- GIVEN a message that asked outright for a wish to be noted WHEN its trace is read THEN the run's entry holds the message's words and the answer as for any message (BREC-B29)

### BPRV-B2 A feature request's words reach no log line

WHEN the model calls the tool that notes a feature request THE brain SHALL put no word of the call's title or text into a log line of any level, the lines of its libraries included.

- GIVEN `SPEAKER_LOG_LEVEL=DEBUG` WHEN the request that follows such a call is sent to the Claude API THEN no log line holds a word of the call's title or text
- GIVEN a run that fails after such a call WHEN it is logged THEN no line holds a word of them

### BPRV-B4 The words of judged answers stay out of logs and messages

WHEN the home judges a real answer or records what is said about it (`answer-judging.spec.md`, `feedback-recording.spec.md`) THE program SHALL put no word of its question, the answer or the judge's explanation into a log line above DEBUG, an issue or the daily message.

- GIVEN `SPEAKER_LOG_LEVEL=INFO` and an answer judged `fail` WHEN the log, the issues and the daily message are read THEN none holds a word of the question, the answer or the explanation
- GIVEN a Phoenix that refuses a record with a message that quotes it WHEN the warning is written THEN it holds no word of the answer

## Acceptance criteria

- BREC-AC6 (BREC-B7): With every LangSmith switch set in the environment, no request goes to LangSmith
- BREC-AC7 (BREC-B8): After a message, a reminder and a failure at the DEBUG level, no log line and no trace holds the conversation's name
- BREC-AC29 (BREC-B36): With a key set, no reply holds it, or a part of it, in a tool call or a previous exchange, and `**********` stands where it was
- BPRV-AC3 (BPRV-B3): With a key set, the answer to a text message, a voice question and a background task and the report of a researcher asked alone hold `**********` where the model wrote the key, also where taking out formatting signs completes it
- BPRV-AC1 (BPRV-B1): The reply's `tool_calls` and the trace of a run that called the tool, a refused call included, hold the call's name and its result and none of its arguments
- BPRV-AC2 (BPRV-B2): With `SPEAKER_LOG_LEVEL` at `DEBUG`, a run that noted a feature request puts no word of its title or text into a log line, those of the libraries included
- BPRV-AC4 (BPRV-B4): No word of a question, an answer or a judge's explanation of a judged or recorded answer is in a log line above DEBUG, an issue or the daily message
