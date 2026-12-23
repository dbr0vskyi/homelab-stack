# Brain records

## Purpose

What the brain records of its runs: the model calls with what they are billed for, in its replies and in the journal, the tool calls in its replies, the trace of each run and what reaches the log. A conversation's name can hold the number of an account.

## Depends on

- `question-journal.spec.md`: the journal, and the counts that it holds of a model call
- `telegram-bot.spec.md`: what a log line may hold
- `brain-client.spec.md`: replies, `pending` and the cancelling of a message
- `brain-tasks.spec.md`: background tasks and their task text
- `trace-store.spec.md`: the Phoenix that keeps the traces
- `text-agent.spec.md`: the entries of a turn's trace and their project
- `brain-limits.spec.md`: a research task, a closing request and an answer at a limit
- `settings.spec.md`: how a secret's value is masked
- `agent-traces.spec.md`: the trace context, the session name and how a run joins a trace
- Outside: Phoenix

## Does not own

- How the cost of recorded calls is added up: `question-journal.spec.md`
- Which model each request of the brain asks for: `brain.spec.md`
- Which exchange of a chat a reply holds: `brain.spec.md`
- What of it is told to the owner: `owner-alerts.spec.md`
- That the journal holds no words of a message or an answer: `question-journal.spec.md`
- That no log line above DEBUG holds them: `telegram-bot.spec.md`
- The limits of a run: `brain-limits.spec.md`
- How the text agent's turns are traced: `text-agent.spec.md`
- What a trace says of where its question came from, of a call's cached tokens and searches, and of cost: `agent-traces.spec.md`
- Where the run of a message with a trace context lies in that trace, and the session that a run is in: `agent-traces.spec.md`

## Behaviours

### BREC-B1 A reply holds the run's model calls

WHEN the brain replies to a message whose run has ended THE brain SHALL give in `model_calls` every model request of the run that got a reply, those of research tasks and summaries included and none of a background task (`brain-tasks.spec.md`).

- GIVEN a message researched in two tasks WHEN it is replied to THEN `model_calls` holds the calls of the answering model and of the researcher
- GIVEN a run that failed after one request got a reply WHEN it is replied to THEN `model_calls` holds that one
- GIVEN a background task that had a reply to a model request before the message that started it was replied to WHEN that reply is read THEN its `model_calls` holds no call of the task

### BREC-B2 A pending reply holds no call

WHEN the brain replies `pending` (BASK-B3) THE brain SHALL put no model call and no tool call in the reply.

- GIVEN a run with two requests answered and a tool run when its caller is told `pending` WHEN the reply is read THEN its `model_calls` and `tool_calls` are empty and it does not say that `tool_calls` holds every call

### BREC-B38 A reply holds the run's tool calls

WHEN the brain replies to a message whose run has ended THE brain SHALL give in `tool_calls` each tool call of the run with its name, arguments and result, those of research tasks included and none of a background task's run (`brain-tasks.spec.md`), as far as the reply has room for them (BASK-B19).

- GIVEN a message researched with two searches WHEN it is replied to THEN `tool_calls` holds the research task's call and both searches
- GIVEN a run that set a reminder and then failed WHEN it is replied to THEN `tool_calls` holds that call
- GIVEN a message that started a background task, which ran a search before the reply, WHEN the reply is read THEN it holds the call that started the task and not the task's search

### BREC-B34 A call without a tool's result says why

WHEN the brain gives in a reply a tool call that was refused without running a tool, or that had no result when the run ended, THE brain SHALL give as its result that it was not run or that there is none.

- GIVEN a model that asks for a tool that the agent does not have WHEN the message is replied to THEN that call's result says that it was not run
- GIVEN a run that failed while a tool was at work WHEN it is replied to THEN that call's result says that there was none

### BREC-B35 A reply cuts long texts

WHEN the brain gives in a reply an argument or a result of a tool call, or a text of a conversation's memory, THE brain SHALL cut it at a fixed number of characters.

- GIVEN a tool result longer than that number WHEN the reply is read THEN it holds the result's first characters, up to that number
- GIVEN an argument shorter than that number WHEN the reply is read THEN it holds the argument whole

### BREC-B36 A reply masks keys

WHEN the brain gives in a reply a tool call, or a text of a conversation's memory, THE brain SHALL put `**********` in place of the value of every secret setting in it (CFG-B5).

- GIVEN a set key and a page's address that holds it WHEN the reply is read THEN `**********` stands where the key was
- GIVEN an earlier answer in a chat's memory that holds a set key WHEN the reply to the next message is read THEN its previous exchange holds `**********` in that place
- GIVEN a set key that stands across the place where a text is cut (BREC-B35) WHEN the reply is read THEN it holds no part of the key

### BREC-B37 A reply says whether it holds every tool call

WHEN the brain replies to a message whose run has ended THE brain SHALL say in the reply whether `tool_calls` holds every tool call of the run, also when the list is empty.

- GIVEN a message answered without a tool WHEN the reply is read THEN `tool_calls` is empty and the reply says that it holds every call
- GIVEN a reply that leaves out some of its run's tool calls (BASK-B21) WHEN it is read THEN it does not say that it holds every call

### BREC-B3 Each billed count is recorded

WHEN the brain records a model call THE brain SHALL give for it every number of JRN-B8 from what the API reported for the call, its web searches included.

- GIVEN an API reply with 500 input tokens outside the cache, 1,000 read from it and 2 searches WHEN its call is recorded THEN the record holds 1,500 input tokens, 1,000 cache reads and 2 searches
- GIVEN cache writes reported per lifetime WHEN the call is recorded THEN the record holds each lifetime's number

### BREC-B30 A call is recorded under the model it asked for

WHEN the brain records a model request of a run, one that failed or got no reply included, THE brain SHALL record it under the model that the request asked for.

- GIVEN a researched message with two models set WHEN its reply, journal entry and trace are read THEN each call of the researcher names the researcher's model and each other call the answering model's
- GIVEN a run that answers although a request of its researcher failed WHEN its trace is read THEN that request's entry names the researcher's model
- GIVEN an API reply that names another model than its request did WHEN the call is recorded THEN the record names the model of the request

### BREC-B4 Work that no caller records is journalled

WHEN a run ends that was answered `pending`, cancelled, left by a lost connection or asked by `homespeaker think`, or that was a background task's, THE brain SHALL add one journal entry with where it was asked, its model calls and any failure, save as BREC-B39 says.

- GIVEN a voice question answered after `pending` WHEN its run ends THEN one entry names `speaker` and holds all its calls
- GIVEN a background task, answered, failed or cancelled, also one whose run failed before any model was asked, WHEN its run ends THEN one entry, as asked on Telegram, holds all its calls that got a reply, and no other entry holds them
- GIVEN a spoken question or a chat message whose caller waits for the reply WHEN the caller gets it, also the reply of a run that a stop cut short (BASK-B17, BASK-B18), THEN the brain adds no entry

### BREC-B39 A run that its client gave up is left to the caller

WHEN a run that the brain did not answer `pending` ends and its client gave up (BASK-B23) THE brain SHALL add no journal entry for it.

- GIVEN a question written to the bot whose client gave up, and a brain that notices the closed connection only later, also after a stall that outlasted its own wait, WHEN the run ends THEN the bot's entry (JRN-B3) is the only one and holds no model call of the run
- GIVEN a question whose caller cancelled it or went away before the client gave up WHEN the run ends THEN the brain adds its entry as BREC-B4 says
- GIVEN a brain that tells the client `pending` in the instant in which the client gives up WHEN the run ends THEN the brain adds its entry beside the one that the caller adds

### BREC-B5 Each run is traced once

WHEN a run ends while `PHOENIX_API_KEY` is set THE brain SHALL send the run's entries once to the Phoenix at `PHOENIX_URL`, as a trace of their own unless the run is of a message that came with a trace context (TRACE-B6).

- GIVEN a run that failed, reached a limit or was cancelled WHEN it ends THEN it is sent once
- GIVEN a message of Telegram, a question of `homespeaker think` or a background task WHEN its run ends THEN its entries are a trace of their own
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

WHEN the brain sends the trace of a run that has no answer THE brain SHALL mark the run's entry as an error with a text that names the stage and the kind of the failure (BASK-B9), with no word of the question and none of an error's message.

- GIVEN a run that reached a limit before it had an answer WHEN its trace is read THEN the run's entry is an error that names the stage `brain` and the kind `limit`
- GIVEN a run that was cancelled, or cut short by a stop of the service, WHEN its trace is read THEN the run's entry is an error that names a stage and a kind
- GIVEN a run that answered although the API had refused one of its requests as too long, so that the chat was shortened and asked about again, WHEN its trace is read THEN that request's entry is an error and the run's entry is not

### BREC-B10 A task's missing journal entry is added at the next start

WHEN the service starts after it ended before the run of a background task had its journal entry THE brain SHALL add that entry (BREC-B4), as asked on Telegram, with the model calls of the task that got a reply and were kept with it.

- GIVEN a service killed while a task runs, after two of its model requests got a reply, WHEN it is started THEN one entry holds those two calls
- GIVEN that service WHEN it is stopped and started once more THEN no further entry is added for the task
- GIVEN a task whose run had ended when the service ended, before its entry was added, WHEN the service starts THEN one entry holds its calls that got a reply, while a task that only waited had no run and gets no entry

### BREC-B31 A task's journal entry that cannot be written is tried again

WHEN the journal entry of a background task cannot be written, unless its month's journal is full (JRN-B6), THE brain SHALL try again while the service runs until it is written.

- GIVEN a journal that takes nothing as a task ends WHEN it takes entries again THEN it holds one entry of the task, with no restart
- GIVEN a month's journal that is full (JRN-B6) WHEN a task ends THEN its entry is not tried again, also once the next month has begun
- GIVEN a service stopped while the journal still takes nothing, the task's start or end kept, WHEN it starts again and the journal takes entries THEN one entry of the task is added (BREC-B10)

### BREC-B32 A task's entry holds every call that the brain knows

WHEN the brain adds the journal entry of a background task while the service that ran the task still runs THE brain SHALL give it every model call of the task that got a reply, also one that the kept tasks did not take.

- GIVEN kept tasks that take no write while a task's model request gets its reply WHEN the task's entry is added THEN it holds that call
- GIVEN that service ended before the entry was added WHEN it starts again THEN the entry holds the calls that the kept tasks hold (BREC-B10)

### BREC-B11 A background task's trace says what it is

WHEN the brain sends the trace of a background task's run THE brain SHALL give as its input `Background task: ` followed by the task text.

- GIVEN a message whose model starts a task WHEN both runs have ended THEN one trace has the message as its input and the other begins its input with `Background task: `

### BREC-B28 The run's entry covers the whole run

WHEN the brain sends the trace of a run THE brain SHALL give the run's entry the time from the message's arrival, or from a background task's start by a message, to the end of the run.

- GIVEN a message that waited 10 seconds for its turn WHEN its trace is read THEN the run's entry begins when the message arrived
- GIVEN a run that sent no model request WHEN its trace is read THEN the run's entry still lasts from the message's arrival to the run's end

### BREC-B29 The run's entry holds the question and the answer

WHEN the brain sends the trace of a run THE brain SHALL put on the run's entry the question and, for a run that has one, the answer, with every key in them masked (CFG-B5).

- GIVEN an answered message WHEN its trace is read THEN the run's entry holds the message's words and the answer
- GIVEN a run that failed WHEN its trace is read THEN the run's entry holds the question and no answer
- GIVEN an answer given at a limit WHEN its trace is read THEN the run's entry holds the model's words without the sentence of BLIM-B25

### BREC-B12 A run's trace is in the project homespeaker

WHEN the brain sends the trace of a run THE brain SHALL send it to the Phoenix project `homespeaker`, the project of a turn that is not an evaluation's (AGT-B48).

- GIVEN a message from a chat WHEN its run is traced THEN the trace belongs to `homespeaker`
- GIVEN a question of `homespeaker think` WHEN its run is traced THEN the trace belongs to that project too

### BREC-B13 A run's model call entry is made as a turn's

WHEN the brain sends the trace of a run THE brain SHALL make the entry of each model request that got a reply as AGT-B16 makes that of a turn's model call.

- GIVEN a run with two requests answered WHEN its trace is read THEN each of their entries holds the model's name, the provider and the tokens of its own request

### BREC-B24 A run's tool call entry is made as a turn's

WHEN the brain sends the trace of a run THE brain SHALL make the entry of each tool call as AGT-B17 makes that of a turn's tool call.

- GIVEN a run in which a tool was run WHEN its trace is read THEN that call's entry holds the tool's name, the arguments the model gave and the result
- GIVEN a research task that gave its report WHEN the trace is read THEN the `task` entry holds the task given to the researcher and, as its result, the report

### BREC-B25 A run's entries have their times

WHEN the brain sends the trace of a run THE brain SHALL give each entry below the run's entry, other than that of a web search or a page read, its times as AGT-B46 gives a turn's entries theirs.

- GIVEN a tool that took two seconds in a run WHEN its trace is read THEN its entry begins and ends two seconds apart
- GIVEN a run that was cancelled while a tool was at work WHEN its trace is read THEN that tool's entry ends when the run ended

### BREC-B26 A search or a page read is timed by its requests

WHEN the brain sends the trace of a run THE brain SHALL give the entry of a web search or a page read the time from the sending of the model request whose reply asked for it to the arrival of the reply that holds its result, or to the run's end when no reply brought one.

- GIVEN a search that the API ran within one model request WHEN the trace is read THEN its entry begins when that request was sent and ends when its reply arrived
- GIVEN a page read whose result came only with the reply to the next request WHEN the trace is read THEN its entry begins when the first request was sent and ends when the second's reply arrived
- GIVEN a run that ended before a search's result came WHEN its trace is read THEN the search's entry ends when the run ended

### BREC-B27 Each entry of a run's trace has a kind

WHEN the brain sends the trace of a run THE brain SHALL mark each entry of it with its kind as AGT-B51 marks those of a turn, the run's entry with the kind of a turn's entry.

- GIVEN an answered run with a tool call WHEN its trace is read in Phoenix THEN the run's entry shows as an agent, its model requests as model calls and the tool call as a tool

### BREC-B14 A model request without a reply is an error

WHEN a model request of a run has got no reply THE brain SHALL put in the run's trace an entry for it, marked as an error, with the model's name and, as its cause, a kind of failure such as an error's type name, never an error's message.

- GIVEN a Claude API that answers a request with an error WHEN the trace is read THEN that request's entry names the type of the error and holds none of its message
- GIVEN a run that was cancelled while a request was under way WHEN its trace is read THEN that request's entry is in it as an error

### BREC-B15 A tool call that failed is marked as an error

WHEN a tool call of a run failed, was refused without running a tool or had no result when the run ended, THE brain SHALL mark its entry in the run's trace as an error, as AGT-B52 marks that of a turn's failed call.

- GIVEN a tool that raised an error in a run that went on to answer WHEN the trace is read THEN that call's entry is an error and the run's entry is not
- GIVEN a tool that the agent does not have WHEN the model asks for it THEN the entry is an error whose result says that it was not run
- GIVEN a run that a stop of the service cut short while a tool was at work WHEN its trace is read THEN that tool's entry is an error whose result says that there was none

### BREC-B16 A search or a page read shows addresses, not pages

WHEN the brain gives, in a trace or a reply, the result of a web search or a page read that the API answered THE brain SHALL give only titles and addresses, or the error's code where the answer is an error, with no words of any page.

- GIVEN a search that found two pages WHEN its result is read in the trace or the reply THEN it holds the two titles with their addresses and no words of the pages
- GIVEN a page that was read WHEN its result is read in the trace or the reply THEN it holds the page's address and not its words
- GIVEN a search that the API answered with an error WHEN the trace is read THEN its entry is an error and its result holds the error's code

### BREC-B17 A research task's calls lie below it

WHEN the brain sends the trace of a run THE brain SHALL put the entry of each model request and each tool call of a research task below the entry of the `task` call that started the task.

- GIVEN a message researched with two searches WHEN its trace is read THEN the researcher's model requests and both searches are below the `task` entry
- GIVEN two research tasks handed out at once WHEN the trace is read THEN what each researcher did is below the `task` entry that started it and not below the other's
- GIVEN a run that was cancelled while a researcher's request was under way WHEN its trace is read THEN that request's entry is below its `task` entry

### BREC-B18 Everything else lies directly below the run

WHEN the brain sends the trace of a run THE brain SHALL put the entry of each model request and tool call that is not a research task's directly below the run's entry.

- GIVEN a researched message WHEN its trace is read THEN the answering model's requests, its summaries and the `task` entry are directly below the run's entry
- GIVEN a voice question that searched the web WHEN its trace is read THEN the search is directly below the run's entry

### BREC-B19 The run's entry gives its number of web searches

WHEN the brain sends the trace of a run THE brain SHALL give on the run's entry the number of web searches that its model calls ran, 0 when none ran.

- GIVEN a message researched with 2 searches WHEN its trace is read THEN the run's entry shows 2
- GIVEN a voice question answered without a search WHEN its trace is read THEN the run's entry shows 0

### BREC-B20 An answer at a limit is marked

WHEN the brain sends the trace of a run whose answer is that of a closing request (BLIM-B25) THE brain SHALL mark the run's entry as answered at a limit.

- GIVEN a text message whose twelfth request answers WHEN its trace is read THEN the run's entry carries the mark and is no error
- GIVEN a run whose researcher reported by a closing request and whose answering model then answered before any limit WHEN its trace is read THEN the run's entry carries no mark
- GIVEN a run whose closing request gave no words WHEN its trace is read THEN the run's entry is an error (BREC-B9) and carries no mark

### BREC-B21 Summary and closing requests have names of their own

WHEN the brain sends the trace of a run THE brain SHALL give the entries of requests for a summary, of closing requests and of all other model requests three different names.

- GIVEN a long conversation that is summarized before the message is answered WHEN the trace is read THEN the summary's entry has another name than the entry of an ordinary request
- GIVEN a research task whose sixth request is a closing request WHEN the trace is read THEN that entry has the name of a closing request and the earlier ones that of the others
- GIVEN a closing request that got no reply WHEN the trace is read THEN its entry has the name of a closing request

### BREC-B22 An undelivered trace changes nothing of the run

WHEN the trace of a run cannot be delivered to Phoenix THE brain SHALL answer and record the question as it does with no `PHOENIX_API_KEY` set.

- GIVEN nothing answering at `PHOENIX_URL` WHEN a run ends THEN its caller gets the reply, and the journal the entry, that they get with no key
- GIVEN a Phoenix that refuses the key WHEN a run ends THEN its caller gets the reply, and the journal the entry, that they get with no key

### BREC-B23 No reply waits for its trace

WHEN a run ends THE brain SHALL give its reply without waiting for the run's trace to be built or sent.

- GIVEN a Phoenix that never answers WHEN a run ends THEN its caller has the reply before the sending has ended
- GIVEN a run whose caller was told `pending` (BASK-B3) WHEN it ends THEN its result is left in the outbox without waiting for the trace

### BREC-B33 An unusable trace context or session name is left out

WHEN what a message gives as its trace context or session name is not text of the form that `agent-traces.spec.md` sets for it THE brain SHALL take the message as one that came without that value.

- GIVEN a trace context whose trace id is all zeros, or a number where text is due, WHEN the message is sent THEN it is answered and its run is traced as a trace of its own
- GIVEN a session name with a capital letter or a space WHEN the run is traced THEN the run's entry holds no `session.id`
- GIVEN a usable trace context and an unusable session name WHEN the run is traced THEN it joins the named trace and holds no `session.id`

## Acceptance criteria

- BREC-AC1 (BREC-B1, BREC-B2): The reply to a researched message holds the calls of the answering model and of the researcher and none of a background task it started, and a `pending` reply holds no model call and no tool call
- BREC-AC31 (BREC-B38): The reply of a researched message holds the name, arguments and result of the research task's call and of its searches and page reads, that of a failed run the tool calls it made, and none holds a call of a background task's run
- BREC-AC27 (BREC-B34): In a reply, a tool call that was refused says that it was not run, and one that the run's end cut off says that there was no result
- BREC-AC28 (BREC-B35): In a reply, an argument, a result or a text of a conversation's memory that is longer than the fixed number holds that many of its first characters, and a shorter one is whole
- BREC-AC29 (BREC-B36): With a key set, no reply holds it, or a part of it, in a tool call or a previous exchange, and `**********` stands where it was
- BREC-AC30 (BREC-B37): The reply of an ended run, a failed one included, says that it holds every tool call, also when the list is empty, and one that leaves a call out does not
- BREC-AC2 (BREC-B3): A call with cache reads, cache writes of both lifetimes and searches is recorded with each of those numbers as the API reported it, and with input tokens that count the cached ones
- BREC-AC3 (BREC-B4): A run answered after `pending`, one cancelled by its caller, one of `think` and a background task's, answered, failed or cancelled, each add one journal entry with their calls and place, also when a stop cuts the run short, and a spoken question or chat message whose caller waited adds none, also when a stop cuts it short
- BREC-AC4 (BREC-B5): With `PHOENIX_API_KEY` set each run, failed and cancelled ones included, is sent once, as a trace of its own unless its message came with a trace context, and without the key nothing is sent
- BREC-AC26 (BREC-B33): A message with a malformed trace context, a value of another kind than text included, is answered and traced as one without it, and one with a session name of another form is traced with no `session.id`
- BREC-AC32 (BREC-B39): A question, spoken or written to the bot, on which the client gave up has one journal entry in the end, the caller's, both where the service never runs it and where it notices the closed connection later, save that the brain adds one beside it where it tells the client `pending` in the instant in which the client gives up
- BREC-AC5 (BREC-B6): The trace of a researched message holds every model request and tool call, the researcher's and its searches included
- BREC-AC6 (BREC-B7): With every LangSmith switch set in the environment, no request goes to LangSmith
- BREC-AC7 (BREC-B8): After a message, a reminder and a failure at the DEBUG level, no log line and no trace holds the conversation's name
- BREC-AC8 (BREC-B9): In the traces of an answered, a failed, a cancelled and a stopped run, the run's entry has the error status in the last three only, naming the stage and the kind of the failure and no word of the question, and a failed model request in an answered run has it on its own entry only
- BREC-AC9 (BREC-B10): A service killed with a running background task, or ended after a task's run and before its entry was added, by a kill or by a stop with a journal that takes nothing, and started again adds one journal entry with the task's kept answered model calls; a further start adds none, and a task that only waited has none
- BREC-AC24 (BREC-B31): With a journal that takes nothing as a background task ends, it holds exactly one entry of the task once it can be written, while the service still runs, and a full month (JRN-B6) gets none of it, also later
- BREC-AC25 (BREC-B32): With kept tasks that take no model call of a task, the task's entry, added while the service still runs, holds every call of the task that got a reply
- BREC-AC10 (BREC-B5, BREC-B11): A message that starts a background task and the task send one trace each, and the input of the task's trace begins with `Background task: `
- BREC-AC21 (BREC-B28, BREC-B29, BREC-B12, BREC-B27): The run's entry of a trace is an agent that lasts from the message's arrival to the run's end and holds the question and, for an answered run, the answer, with keys masked, and the trace is in the project `homespeaker`
- BREC-AC22 (BREC-B13, BREC-B24, BREC-B27): In the trace of a run, each model request that got a reply is a model call with the model's name, the provider and its tokens, and each tool call is a tool with its name, the arguments the model gave and its result
- BREC-AC11 (BREC-B16): The result of a web search in the trace and in a reply holds titles and addresses, that of a page read its address, that of one the API answered with an error the error's code, and none holds words of a page
- BREC-AC12 (BREC-B17, BREC-B18): In the trace of a message with two research tasks worked at once, each task's model requests, searches and page reads are below the `task` entry that started it, and every other model request and tool call is directly below the run's entry
- BREC-AC13 (BREC-B19): The run's entry of a researched message with 2 searches holds 2, and that of a run without a search holds 0
- BREC-AC14 (BREC-B20): The run's entry of an answer by a closing request carries the limit mark and no error status, and that of an answer before any limit, also after a researcher's closing request, carries no mark
- BREC-AC15 (BREC-B21): In the trace of a run with a summary, ordinary requests and a closing request, the entries of the three kinds have three different names, and a researcher's closing request has the name of a closing request
- BREC-AC16 (BREC-B22, BREC-B23): With a Phoenix that cannot be reached, refuses the key or never answers, a run's reply and journal entry are those of a run without a key, and the reply arrives before the sending has ended
- BREC-AC17 (BREC-B14): In the trace of a run, a failed model request and a request under way at a cancel are error entries with the model's name and a kind of failure, and no text of an error's message
- BREC-AC18 (BREC-B15): In the trace of a run, a failed tool call, a refused one and one without a result are error entries
- BREC-AC19 (BREC-B25): In the trace of a run, each entry below the run's entry, other than a search's or a page read's, begins and ends when what it shows did, and that of a tool call without a result ends when the run does
- BREC-AC20 (BREC-B26): The entry of a web search or a page read lasts from the sending of the request that asked for it to the arrival of the reply with its result, also a later request's reply, and to the run's end when none brings one
- BREC-AC23 (BREC-B30): In a researched message with two models and a failed request of the researcher, the reply, the journal entry and the trace name the researcher's model for every request of the researcher that they hold and the answering model's for every other one
