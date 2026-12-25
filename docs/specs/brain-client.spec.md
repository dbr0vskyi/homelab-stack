# Brain client

## Purpose

How other programs of the home, and the owner at a terminal, ask the brain and get its reply: through the client of the `homespeaker` package, which reaches the running service over a Unix socket, and through `homespeaker think`. A program that gives `wait_seconds` is held for at most that and 15 seconds more. One that gives none waits as long as the connection is open, because a text message waits for the earlier ones of its conversation, whose number has no bound, so that no fixed time covers every good answer: a person at a terminal can stop the command, and a program that must not wait for ever gives `wait_seconds`.

## Depends on

- `telegram-bot.spec.md`: the owner
- `outbox.spec.md`: the outbox
- `brain.spec.md`: the memory of a conversation and the naming of changed reminders
- `brain-tasks.spec.md`: background tasks
- `brain-records.spec.md`: the model and tool calls that a reply holds and who journals a run
- `agent-traces.spec.md`: the trace context and the session name that a message may carry
- `marked-answers.spec.md`: the details of an answer
- Outside: Unix sockets of the host

## Does not own

- What the brain does with a message: `brain.spec.md`
- How much a message may use, and how many messages of all conversations are worked on at once: `brain-limits.spec.md`
- What a background task sends its chat when its run ends, whether that is tried again, and whether the task is begun again: `brain-tasks.spec.md`
- Who journals a question that the client gave up (BASK-B23): `brain-records.spec.md`
- What a reply holds of model and tool calls: `brain-records.spec.md`
- Which exchange of a chat a reply holds: `brain.spec.md`
- Running the service, and what its client loads: `brain-service.spec.md`
- What the brain does with a trace context or a session name that it cannot use: `brain-records.spec.md`

## Behaviours

### BASK-B1 A message is asked over the socket

WHEN a program sends a message with the client THE client SHALL pass its `text`, `conversation`, `source` and `earlier` exchanges, and any trace context and session name (`agent-traces.spec.md`) that the program gives, over a Unix socket to the brain and return its reply.

- GIVEN a running service WHEN a program sends a `voice` message with two earlier exchanges, each a `question` and an `answer` THEN the brain gets them as given
- GIVEN a running service WHEN a program gives a trace context and a session name with a message THEN the brain gets both as given
- GIVEN an answered message WHEN the reply is read THEN it holds `text`, `spoken`, `model_calls`, `pending` false and no `failure`

### BASK-B19 A value the brain does not know is ignored

WHEN a request holds a value under a name that the brain does not know THE brain SHALL answer it as it answers the same request without that value.

- GIVEN a client that knows more of a message than the running brain does WHEN it sends one THEN the brain answers as to the same message without the added value

### BASK-B20 A request may leave out its other values

WHEN a request holds its message's `text`, `conversation` and `source` and lacks any of its other values THE brain SHALL answer the message.

- GIVEN a client that knows no trace context or session name WHEN it sends a message without them THEN it is answered and traced as a trace of its own, in no session
- GIVEN a request with no `wait_seconds` WHEN the run takes a minute THEN its caller gets the answer and no `pending`

### BASK-B2 Only the service's user may open the socket

WHEN the brain listens on its socket THE brain SHALL let only its own user open it.

- GIVEN a running service WHEN the socket's permissions are read THEN no other user than the service's may open it

### BASK-B3 A slow answer is announced as pending

WHEN a program gives `wait_seconds` and the run has not ended after that many seconds THE brain SHALL reply `pending`, with a `text` saying that the answer will follow, except where BASK-B5 says otherwise.

- GIVEN `wait_seconds` of 5 and a run that takes 20 seconds WHEN 5 seconds have passed THEN the reply has `pending` true and the run goes on
- GIVEN a run that ends within the wait WHEN it ends THEN the reply holds the answer and `pending` is false

### BASK-B4 A late result is sent through the outbox

WHEN a run whose caller was told `pending` ends THE brain SHALL leave the `text` of its reply in the outbox, for the conversation of a `telegram` message and for the owner for a `voice` one (TGB-B18).

- GIVEN a `telegram` message answered after `pending` WHEN its run ends THEN its conversation gets the answer
- GIVEN a `voice` question WHEN its run ends THEN the owner gets the answer
- GIVEN a run that fails after `pending` WHEN it ends THEN the sentence that says so is sent

### BASK-B25 A late answer is left with its details

WHEN the brain leaves in the outbox the answer of a run whose caller was told `pending`, while `SPEAKER_CASE_DAYS` is above 0, THE brain SHALL leave with it the details of that answer (MARK-B6 to MARK-B13, MARK-B45, MARK-B46).

- GIVEN a `voice` question answered after `pending` WHEN its run ends THEN the message for the owner holds the details, with `way_in` `speaker`
- GIVEN a run that fails or that a stop cuts short after `pending` WHEN its word is left THEN it holds no details
- GIVEN `SPEAKER_CASE_DAYS=0` WHEN a pending run ends THEN its answer is left without details

### BASK-B26 A reply says which trace holds its run

WHEN the brain replies to a message with an answer THE brain SHALL give in the reply, as `trace_id`, the id of the trace that holds the run, and null where the run is not traced.

- GIVEN `PHOENIX_API_KEY` set WHEN a `telegram` message is answered THEN `trace_id` is that of the trace that Phoenix gets for its run
- GIVEN a `voice` message that carries a trace context WHEN it is answered THEN `trace_id` is that of the context's trace
- GIVEN no `PHOENIX_API_KEY` WHEN a message is answered THEN `trace_id` is null

### BASK-B5 Without an owner a voice question is never pending

WHEN the wait of a `voice` question is over and no owner is set (`telegram-bot.spec.md`) THE brain SHALL end the run and reply, with `pending` false, that it could not be finished in time.

- GIVEN no `TELEGRAM_ACCOUNTS` and a run longer than its wait WHEN the wait is over THEN `spoken` says so and no further model request is sent

### BASK-B6 A question given up stops the work

WHEN a program cancels its message, or loses its connection, before it was told `pending` THE brain SHALL stop the run.

- GIVEN a program that cancels after one second WHEN the run is at work THEN it stops and no further model request is sent
- GIVEN a program that ends while it waits WHEN the connection is lost THEN the run stops

### BASK-B23 The client gives up after the wait and 15 seconds

WHEN a program that sent a message with `wait_seconds` has no reply 15 seconds after that wait, counted from its call, THE client SHALL close the connection and return the reply of a brain that cannot be reached (BASK-B8), with a failure of stage `connection` and kind `TimeoutError`.

- GIVEN a service that accepts the connection and never answers WHEN a message with `wait_seconds` of 10 has been out for 25 seconds THEN the program gets that reply, with no text of an error, and the connection is closed
- GIVEN a service that does not take the request, or sends only a part of the reply's line, WHEN the same time has passed THEN the program gets the same
- GIVEN `wait_seconds` of 10 and a reply that arrives 20 seconds after the call WHEN it arrives THEN the program gets it as it was sent

### BASK-B24 Without a wait the client sets no limit

WHEN a program sends a message with no `wait_seconds` THE client SHALL wait for the reply for as long as the connection is open.

- GIVEN a text message that waits for an earlier one of its conversation WHEN minutes have passed THEN its client still waits
- GIVEN a service that accepts the connection and never answers WHEN minutes have passed since `homespeaker think` asked THEN the command still waits

### BASK-B7 An orderly stop is told to whoever waits for a result

WHEN a stop asked of the service, as by `docker compose stop`, cuts short a run whose caller was told `pending`, or a background task that is running or waiting (`brain-tasks.spec.md`), THE brain SHALL leave in the outbox, where its result was due, that the work was not finished.

- GIVEN a pending `telegram` message WHEN the service is stopped before its run ends THEN its conversation is told that the work was not finished
- GIVEN a pending `voice` question WHEN the service is stopped before its run ends THEN the owner is told
- GIVEN a chat with a running background task and a waiting one WHEN the service is stopped before either ends THEN the chat is told of each, once, that it was not finished

### BASK-B13 A crash or a power cut of a message's run is told to nobody

WHEN a crash or a power cut ends the service while the run of a message is under way THE brain SHALL send no word of that run, also when it next starts.

- GIVEN a pending `telegram` message WHEN the service is killed and started again THEN its conversation gets neither an answer nor a notice

### BASK-B14 A task that did not end is told at the next start

WHEN the service starts and a background task is still kept as running or waiting THE brain SHALL leave in the outbox, for that task's conversation, that the task was not finished.

- GIVEN a service killed while a task runs WHEN it is started THEN the task's chat is told once that it was not finished
- GIVEN a task told of at an orderly stop, its end kept, WHEN the service starts again THEN nothing more is sent of it
- GIVEN a task whose run had ended while the kept tasks took no write, and a service stopped before they took one, WHEN it starts again THEN its chat is told that the task was not finished, also after its answer

### BASK-B15 A stop gives the runs time to end

WHEN a stop asked of the service arrives THE brain SHALL give every run that has not ended, one waiting for its turn and one of a background task included, 10 seconds to end before it cuts that run short.

- GIVEN a run that ends 5 seconds after a stop is asked WHEN it ends THEN its result is given or sent as without the stop
- GIVEN a run that needs 60 seconds more WHEN 10 seconds have passed since the stop was asked THEN it is cut short

### BASK-B17 A spoken question cut short by a stop is answered as unreachable

WHEN a stop of the service cuts short the run of a `voice` question whose caller still waits THE brain SHALL reply with the text of a brain that cannot be reached (BASK-B8) and a failure of stage `connection` and kind `CancelledError`, with no text of an error.

- GIVEN a `voice` question still at work 10 seconds after a stop is asked WHEN the run is cut short THEN its caller gets that reply, with `pending` false and the model calls of the run (BREC-B1)
- GIVEN a `voice` question that ends 5 seconds after a stop is asked WHEN it ends THEN its caller gets its answer (BASK-B15)
- GIVEN a `voice` question whose caller was told `pending` WHEN the stop cuts it short THEN the owner is told through the outbox (BASK-B7) and the caller gets no further reply

### BASK-B18 A text message cut short by a stop is answered as unfinished

WHEN a stop of the service cuts short the run of a text message whose caller still waits THE brain SHALL reply that it could not finish, naming each reminder and background task that the run changed, with a failure of stage `brain` and kind `CancelledError` and no text of an error.

- GIVEN a run that set a reminder WHEN a stop cuts it short THEN `text` says that it could not finish and which reminder is set (BRAIN-B24), and the reply holds the model calls of the run (BREC-B1)
- GIVEN a question of `homespeaker think` WHEN a stop cuts its run short THEN the command prints the reply's text to standard error and exits 1 (BASK-B11)
- GIVEN a message that still waited for its turn WHEN it is cut short THEN its reply holds no model call

### BASK-B16 A result of a message that cannot be kept is dropped

WHEN the brain cannot write the late result of a message, or the notice that a stop cut its run short (BASK-B7), into the outbox THE brain SHALL drop it, with a warning in the log that holds none of its words.

- GIVEN a data folder that takes no file WHEN a pending run ends THEN a warning is logged and its result is not tried again, also once the folder takes files

### BASK-B8 An absent service is a reply, not an error

WHEN the brain cannot be reached THE client SHALL return a reply with a `text` that says so and a `failure`, raising no error.

- GIVEN no running service WHEN a program sends a message THEN it gets a reply with a sentence to show and a `failure` with a stage and a kind

### BASK-B9 A failed run is a reply with no error text

WHEN the run of a message fails THE brain SHALL reply with a `text` saying that it could not answer and a `failure` that holds a stage and a kind and no text of an error.

- GIVEN a Claude API that cannot be reached WHEN a message is sent THEN `text` holds a sentence without the cause, and `failure` a stage and a kind

### BASK-B21 A reply fits the client's line

WHEN the tool calls of a run would make its reply longer than the client reads as one line THE brain SHALL send a reply that the client reads, with its `text` whole.

- GIVEN a run with so many tool calls that a reply holding all of them would be too long for that line WHEN it ends THEN the program gets the answer and no failure
- GIVEN a run whose reply with all its tool calls fits that line WHEN it ends THEN the reply holds all of them

### BASK-B22 The program and the service may differ in version

WHEN a reply lacks a part that the client knows, or holds a part that it does not know, THE client SHALL return the rest of the reply with no failure.

- GIVEN a service of a version that sends no `tool_calls` and no previous exchange WHEN a program that knows both reads its reply THEN it gets the `text`, no tool call, no previous exchange and no failure
- GIVEN a program of a version that knows neither WHEN a reply that holds both reaches it THEN it gets the `text` and no failure

### BASK-B10 The terminal gets the answer

WHEN `homespeaker think` gets a reply with no `failure` THE command SHALL print the reply's text and exit with code 0.

- GIVEN a running service WHEN `homespeaker think "What day is it?"` runs THEN it prints the answer and exits 0
- GIVEN a run that takes minutes WHEN `think` asks THEN it waits for the answer and gets no `pending`

### BASK-B11 A failed question ends the command with an error

WHEN `homespeaker think` gets a reply with a `failure` THE command SHALL print the reply's text to standard error and exit with code 1.

- GIVEN no running service WHEN `homespeaker think "What day is it?"` runs THEN it prints that the brain cannot be reached and exits 1

### BASK-B12 The terminal has a conversation of its own

WHEN `homespeaker think` asks a question THE brain SHALL answer it in a conversation of the terminal's own, with that conversation's memory (BRAIN-B3).

- GIVEN two `think` questions one after the other WHEN the second is answered THEN the model is sent the first and its answer
- GIVEN a conversation of Telegram WHEN `think` asks THEN nothing of it is sent

## Acceptance criteria

- BASK-AC1 (BASK-B1): A message sent to a running service reaches the brain as given, its trace context and session name included, and comes back with the answer, `pending` false and no `failure`
- BASK-AC16 (BASK-B19): A request with a value that the brain does not know, in the request or in its message, is answered as the same request without it
- BASK-AC17 (BASK-B20): A request that holds a message's `text`, `conversation` and `source` and nothing else is answered
- BASK-AC2 (BASK-B2): Only the service's own user can open its socket
- BASK-AC3 (BASK-B3, BASK-B4): A run longer than `wait_seconds` replies `pending`, goes on and puts its answer in the outbox for a `telegram` conversation, and for the owner for a `voice` question
- BASK-AC4 (BASK-B5): Without an owner a `voice` question past its wait ends its run and says it could not be finished in time, with `pending` false
- BASK-AC5 (BASK-B6): A message cancelled, or whose connection is lost, before `pending` sends no further model request
- BASK-AC6 (BASK-B7): Stopping the service with a pending run, a running background task and a waiting one leaves a notice in the outbox for each, for its conversation or for the owner
- BASK-AC7 (BASK-B8, BASK-B9): With no service, and with a model that fails, the program gets a reply with a sentence to send and a failure without the error's text, and nothing is raised
- BASK-AC8 (BASK-B10, BASK-B11): `homespeaker think` prints the answer and exits 0, and with a failed run or no service prints the sentence to standard error and exits 1
- BASK-AC9 (BASK-B12): A second `think` question is sent the first and its answer, and nothing of another conversation
- BASK-AC10 (BASK-B13): A service killed with a pending run and started again leaves nothing about that run in the outbox
- BASK-AC11 (BASK-B14): A service killed with a running and a waiting background task and started again leaves one notice for each in the outbox, one stopped in order leaves none at its next start, and one stopped before the kept tasks could take the end of a task tells at its next start that it was not finished
- BASK-AC12 (BASK-B15): A stop cuts short no run that ends within 10 seconds of it, and cuts short a run that has not ended by then
- BASK-AC13 (BASK-B16): With an outbox that cannot be written, a pending run's result is logged as not sent, without its words, and is in no later outbox
- BASK-AC14 (BASK-B17): A stop that cuts short a `voice` question whose caller still waits gives it the text for a brain that cannot be reached, a failure of stage `connection` and kind `CancelledError`, the run's model calls and no text of an error
- BASK-AC15 (BASK-B18): A stop that cuts short a text message or a `think` question whose caller still waits gives it the sentence that it could not finish, with each reminder and task the run changed, a failure of stage `brain` and kind `CancelledError`, the run's model calls and no text of an error
- BASK-AC18 (BASK-B21): A run whose tool calls would not fit in one line of the client gives the program its answer with no failure
- BASK-AC19 (BASK-B22): A reply with no tool calls and no previous exchange, and one with parts that the client does not know, are each read with their `text` and no failure
- BASK-AC20 (BASK-B23): With `wait_seconds` and a service that accepts the connection and never answers, does not take the request or sends only a part of a line, the client returns within `wait_seconds` and 15 seconds the text of a brain that cannot be reached, with a failure of stage `connection` and kind `TimeoutError` and no text of an error, and closes the connection
- BASK-AC21 (BASK-B23): A reply that arrives after `wait_seconds` and within 15 seconds more is returned as it is
- BASK-AC22 (BASK-B24): Without `wait_seconds`, and for `homespeaker think`, the client waits for the reply as long as the connection is open
- BASK-AC23 (BASK-B25): A late answer waits in the outbox with its details, and the notice of a failed or cut run, and every late answer with `SPEAKER_CASE_DAYS=0`, wait without them
- BASK-AC24 (BASK-B26): The reply with an answer holds the trace id of its run, that of the turn for a handed-over spoken question, and null where nothing is traced
