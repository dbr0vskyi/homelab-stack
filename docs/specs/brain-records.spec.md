# Brain records

## Purpose

What the brain records of its runs: the model calls with what they are billed for, in its replies and in the journal, the trace of each run and what reaches the log. A conversation's name can hold the number of an account.

## Depends on

- `question-journal.spec.md`: the journal, and the counts that it holds of a model call
- `telegram-bot.spec.md`: what a log line may hold
- `brain-client.spec.md`: replies, `pending` and the cancelling of a message
- `brain-tasks.spec.md`: background tasks and their task text
- `trace-store.spec.md`: the Phoenix that keeps the traces
- Outside: Phoenix

## Does not own

- How the cost of recorded calls is added up: `question-journal.spec.md`
- Which model each request of the brain asks for: `brain.spec.md`
- What of it is told to the owner: `owner-alerts.spec.md`
- That the journal holds no words of a message or an answer: `question-journal.spec.md`
- That no log line above DEBUG holds them: `telegram-bot.spec.md`
- The limits of a run: `brain-limits.spec.md`
- How the text agent's turns are traced: `text-agent.spec.md`

## Behaviours

### BREC-B1 A reply holds the run's model calls

WHEN the brain replies to a message whose run has ended THE brain SHALL give in `model_calls` every model request of the run that got a reply, those of research tasks and summaries included and none of a background task (`brain-tasks.spec.md`).

- GIVEN a message researched in two tasks WHEN it is replied to THEN `model_calls` holds the calls of the answering model and of the researcher
- GIVEN a run that failed after one request got a reply WHEN it is replied to THEN `model_calls` holds that one
- GIVEN a background task that had a reply to a model request before the message that started it was replied to WHEN that reply is read THEN its `model_calls` holds no call of the task

### BREC-B2 A pending reply holds no model call

WHEN the brain replies `pending` (BASK-B3) THE brain SHALL put no model call in the reply.

- GIVEN a run with two requests answered when its caller is told `pending` WHEN the reply is read THEN its `model_calls` is empty

### BREC-B3 Each billed count is recorded

WHEN the brain records a model call THE brain SHALL give for it every number of JRN-B8 from what the API reported for the call, its web searches included.

- GIVEN an API reply with 500 input tokens outside the cache, 1,000 read from it and 2 searches WHEN its call is recorded THEN the record holds 1,500 input tokens, 1,000 cache reads and 2 searches
- GIVEN cache writes reported per lifetime WHEN the call is recorded THEN the record holds each lifetime's number

### BREC-B12 A call is recorded under the model it asked for

WHEN the brain records a model request of a run, one that failed or got no reply included, THE brain SHALL record it under the model that the request asked for.

- GIVEN a researched message with two models set WHEN its reply, journal entry and trace are read THEN each call of the researcher names the researcher's model and each other call the answering model's
- GIVEN a run that answers although a request of its researcher failed WHEN its trace is read THEN that request's entry names the researcher's model
- GIVEN an API reply that names another model than its request did WHEN the call is recorded THEN the record names the model of the request

### BREC-B4 Work that no caller records is journalled

WHEN a run ends that was answered `pending`, cancelled, left by a lost connection, cut short by a stop of the service or asked by `homespeaker think`, or that was a background task's, THE brain SHALL add one journal entry with where it was asked, its model calls and any failure.

- GIVEN a voice question answered after `pending` WHEN its run ends THEN one entry names `speaker` and holds all its calls
- GIVEN a background task, answered, failed or cancelled, WHEN its run ends THEN one entry, as asked on Telegram, holds all its calls that got a reply, and no other entry holds them
- GIVEN a text message whose caller waited for the reply WHEN it is answered THEN the brain adds no entry

### BREC-B5 Each run is one trace

WHEN a run ends while `PHOENIX_API_KEY` is set THE brain SHALL send one trace of it to the Phoenix at `PHOENIX_URL`.

- GIVEN a run that failed, reached a limit or was cancelled WHEN it ends THEN one trace of it is sent
- GIVEN no `PHOENIX_API_KEY` WHEN a run ends THEN nothing is sent

### BREC-B6 The trace holds every call

WHEN the brain sends the trace of a run THE brain SHALL put in it one entry for each model request and each tool call of the run, research tasks and summaries included, web searches and page reads as tool calls.

- GIVEN a message researched with two searches WHEN its trace is read THEN it holds the researcher's model requests and both searches

### BREC-B7 Nothing is sent to LangSmith

WHEN the brain runs THE brain SHALL send nothing to LangSmith, whatever its environment holds.

- GIVEN `LANGSMITH_TRACING_V2=true` and a LangSmith key in the environment WHEN a message is answered THEN no request goes to LangSmith

### BREC-B8 The conversation's name is written nowhere

WHEN the brain writes a log line or a trace THE brain SHALL leave the conversation's name out of it, at every log level and in the lines of its libraries too.

- GIVEN `SPEAKER_LOG_LEVEL=DEBUG` WHEN a message is remembered and a reminder is kept THEN no line holds the name
- GIVEN a run that fails WHEN it is logged and traced THEN neither holds the name

### BREC-B9 A run without an answer shows as failed

WHEN the brain sends the trace of a run that has no answer THE brain SHALL mark the run's entry as an error, with the cause of its last failed model request if one failed.

- GIVEN a run that was cancelled or reached a limit before it had an answer WHEN its trace is read THEN the run's entry is an error
- GIVEN a run that answered although a model request of a research task failed WHEN its trace is read THEN that request's entry is an error and the run's entry is not

### BREC-B10 A background task lost in a crash is journalled at the next start

WHEN the service starts after a crash or a power cut ended it before the run of a background task had its journal entry THE brain SHALL add that entry (BREC-B4), as asked on Telegram, with the model calls of the task that got a reply.

- GIVEN a service killed while a task runs, after two of its model requests got a reply, WHEN it is started THEN one entry holds those two calls
- GIVEN that service WHEN it is stopped and started once more THEN no further entry is added for the task
- GIVEN a task whose run had ended when the power was cut, before its entry was added, WHEN the service starts THEN one entry holds its calls that got a reply, while a task that only waited had no run and gets no entry

### BREC-B11 A background task's trace says what it is

WHEN the brain sends the trace of a background task's run THE brain SHALL give as its input `Background task: ` followed by the task text.

- GIVEN a message whose model starts a task WHEN both runs have ended THEN one trace has the message as its input and the other begins its input with `Background task: `

## Acceptance criteria

- BREC-AC1 (BREC-B1, BREC-B2): The reply to a researched message holds the calls of the answering model and of the researcher and none of a background task it started, and a `pending` reply holds none
- BREC-AC2 (BREC-B3): A call with cache reads, cache writes of both lifetimes and searches is recorded with each of those numbers as the API reported it, and with input tokens that count the cached ones
- BREC-AC3 (BREC-B4): A run answered after `pending`, a cancelled one, a stopped one, one of `think` and a background task's, answered, failed or cancelled, each add one journal entry with their calls and place, and a run whose caller waited adds none
- BREC-AC4 (BREC-B5): Each run, failed and cancelled ones included, sends one trace with `PHOENIX_API_KEY` set, and none without it
- BREC-AC5 (BREC-B6): The trace of a researched message holds every model request and tool call, the researcher's and its searches included
- BREC-AC6 (BREC-B7): With every LangSmith switch set in the environment, no request goes to LangSmith
- BREC-AC7 (BREC-B8): After a message, a reminder and a failure at the DEBUG level, no log line and no trace holds the conversation's name
- BREC-AC8 (BREC-B9): In the traces of an answered, a failed and a cancelled run, the run's entry has the error status in the last two only, and a failed model request in an answered run has it on its own entry only
- BREC-AC9 (BREC-B10): A service killed with a running background task, or after a task's run ended and before its entry was added, and started again adds one journal entry with the task's answered model calls; a further start adds none, and a task that only waited has none
- BREC-AC10 (BREC-B5, BREC-B11): A message that starts a background task and the task send one trace each, and the input of the task's trace begins with `Background task: `
- BREC-AC11 (BREC-B12): In a researched message with two models and a failed request of the researcher, the reply, the journal entry and the trace name the researcher's model for every request of the researcher that they hold and the answering model's for every other one
