# Brain tasks

## Purpose

A chat with the brain hands long work to the background and goes on talking: the message is answered while the work runs, what became of the work is sent to the chat later, and the chat can see and cancel its tasks meanwhile. A chat message is a text message that is not asked with `homespeaker think`, and a chat is the conversation of chat messages. A background task is one piece of work that the model answering a chat message hands over. A task has a name of at most 60 characters that says what it is about, the request of the chat in the model's words, its task text and a short id that the service gives. A task waits until the brain begins its run, and it is running from then until that run ends.

## Depends on

- `brain.spec.md`: conversations and their memory, the researcher, and the tools and instructions of a text message
- `brain-limits.spec.md`: a task that is not started, one that no closing request fits and the sentence of an answer at a limit
- `brain-client.spec.md`: the word that a task was not finished, at a start
- `brain-records.spec.md`: the journal entry of a task
- `brain-web-addresses.spec.md`: text of the web, and which addresses the research of a task may open
- `outbox.spec.md`: the outbox
- `marked-answers.spec.md`: the details of an answer

## Does not own

- What a task may use and spend, how many run and wait, and how many a message may start: `brain-limits.spec.md`
- Telling a chat that a stop, a crash or a power cut ended its task: `brain-client.spec.md`
- What is recorded and traced of a task: `brain-records.spec.md`
- Which tools a voice question gets: `brain.spec.md`
- How a message of the outbox reaches a chat: `outbox.spec.md`
- What a number in a task's answer comes with, and in which tone the task writes: `brain-answers.spec.md`

## Behaviours

### BTASK-B1 A chat can hand work to the background

WHEN the brain asks a model to answer a chat message THE brain SHALL offer it tools that start a background task, list the chat's tasks and cancel one of them.

- GIVEN any chat message WHEN the model is asked THEN the three tools are offered
- GIVEN a voice question under a chat's conversation name WHEN the model is asked THEN it is offered none of them (BRAIN-B17)

### BTASK-B2 The terminal has no background tasks

WHEN the brain works on a question of `homespeaker think` THE brain SHALL offer the model no tool of background tasks.

- GIVEN a question of `homespeaker think` that asks for research on several subjects WHEN the model is asked THEN it is offered no tool to start, list or cancel a task

### BTASK-B3 Starting a task holds up no reply

WHEN the model answering a chat message starts a background task THE brain SHALL reply to the message without waiting for the task to begin or end.

- GIVEN a task whose first model request has no reply yet WHEN the model of the starting message gives its answer THEN the message is replied to with it
- GIVEN a task that waits for its place WHEN the model of the starting message gives its answer THEN the message is replied to while the task waits

### BTASK-B4 The model chooses what goes to the background

WHEN the brain asks a model to answer a chat message THE brain SHALL instruct it to hand to a background task only work that it judges long.

- GIVEN any chat message WHEN the model is asked THEN its instructions say to do short work in its own answer

### BTASK-B5 The answer says what was done about tasks

WHEN the brain asks a model to answer a chat message THE brain SHALL instruct it to name in its answer each task that it started, could not start or cancelled for that message.

- GIVEN a model that has started a task WHEN it is asked for its answer THEN its instructions ask for a sentence that says what was started
- GIVEN a task that was not started (BLIM-B28) WHEN the model is told so THEN its instructions ask it to say that in the answer

### BTASK-B6 An unclear cancel is asked about

WHEN the brain asks a model to answer a chat message THE brain SHALL instruct it, where a request to cancel fits more than one of the chat's tasks, to ask which one is meant before it cancels any.

- GIVEN two tasks about one subject WHEN the chat asks to cancel the task about it THEN the instructions of the model say to ask which of the two

### BTASK-B7 A task's model is sent nothing of the chat but its task text

WHEN a background task begins THE brain SHALL send its model, besides instructions and tools, only the task text and what the run of that task has produced.

- GIVEN a chat with several messages WHEN a task that it started begins THEN the requests of the task hold the task text and no message of the chat

### BTASK-B8 A task only looks things up

WHEN the brain works on a background task THE brain SHALL offer its model the date and time tool, the tram departures tool, the weather tool and the researcher (BRAIN-B9), and no other tool.

- GIVEN any background task WHEN its model is asked THEN it is offered no reminder tool and no tool to start, list or cancel a task

### BTASK-B9 A task is told how to write what a chat reads

WHEN the brain asks a model to work on a background task THE brain SHALL instruct it on the form of its answer as it instructs the model of a text message (BRAIN-B2).

- GIVEN any background task WHEN its model is asked THEN its instructions ask for English plain text without Markdown

### BTASK-B10 A chat's messages do not wait for its tasks

WHEN a chat message arrives while a background task of its chat runs or waits THE brain SHALL begin it without waiting for that task.

- GIVEN a chat with a task at work WHEN a further message arrives THEN it is answered while the task is still at work
- GIVEN two further messages that arrive one after the other WHEN they are answered THEN the first is answered first (BRAIN-B7)

### BTASK-B11 A chat sees its own tasks

WHEN the model asks for the background tasks THE brain SHALL give it the running and waiting ones of that chat and no other, each with a short id that no other task has, its name cut at 60 characters, whether it runs or waits and, for a running one, how long it has been running.

- GIVEN two chats with a task each WHEN one asks THEN it gets its own only
- GIVEN two running tasks and a waiting one of a chat WHEN it asks THEN it gets all three, the third as waiting
- GIVEN a task that has ended WHEN the chat asks THEN that task is not among them

### BTASK-B12 A cancelled task stops

WHEN the model cancels a running or waiting background task of its chat by that task's id, one id in a call, THE brain SHALL send no further model request for that task.

- GIVEN a task whose model request is under way WHEN it is cancelled THEN that request is stopped, no further one is sent and the model is told that the task is cancelled
- GIVEN a waiting task WHEN it is cancelled THEN no model is ever asked about it
- GIVEN two tasks of one chat with the same name WHEN one of them is cancelled by its id THEN the other goes on

### BTASK-B13 A cancelled task sends nothing

WHEN a background task has been cancelled THE brain SHALL leave nothing about it in the outbox.

- GIVEN a running task that is cancelled WHEN the time at which it would have ended has passed THEN its chat gets nothing of it
- GIVEN a cancelled task WHEN the service is stopped and started again THEN its chat gets no notice of it

### BTASK-B14 Only a chat's own task is cancelled

WHEN the model asks to cancel a task that is not a running or waiting one of its chat THE brain SHALL refuse it, saying to the model that there is no such task.

- GIVEN a task of one chat WHEN the model of another chat cancels it THEN it goes on
- GIVEN a task whose result is already in the outbox WHEN it is cancelled THEN the model is told that there is no such task, and the result stays
- GIVEN a task whose run has ended with an answer that is not yet in the outbox WHEN it is cancelled THEN the model is told that there is no such task, and the answer is sent

### BTASK-B15 The end of a task is sent to its chat

WHEN the run of a background task ends with an answer, with a failure or at a limit that leaves it no answer THE brain SHALL leave one message in the outbox for its chat (TGB-B18), which holds the answer or says that the task could not be done.

- GIVEN a task that gives an answer WHEN its run ends THEN its chat gets the answer
- GIVEN a task that fails, also because the kept tasks could not be read or written as its run began, or that no closing request fits, WHEN its run ends THEN its chat is told that it could not be done, with no part of an answer and no text of an error
- GIVEN a task whose answer is that of a closing request WHEN its run ends THEN the message holds the sentence of BLIM-B25

### BTASK-B16 What is sent about a task names its request

WHEN the brain leaves in the outbox a message about a background task THE brain SHALL begin it with a line that holds the request the task was started for, cut at 200 characters.

- GIVEN two tasks of one chat WHEN their results arrive THEN each names its own request
- GIVEN a task that could not be done WHEN its chat is told THEN the message names the request

### BTASK-B17 What is sent about a task is remembered

WHEN the brain has left in the outbox a message about a background task THE brain SHALL add it to its chat's memory, as a message that the brain sent, except where BTASK-B22 says otherwise.

- GIVEN a result that has been sent WHEN the chat asks about it, also after the service was restarted, THEN the model is sent the result with that message
- GIVEN a message under way when a result is sent, whose run then fails WHEN the next message of the chat arrives THEN the model is sent the result
- GIVEN a chat's memory that takes no write as a result is left WHEN the next message of the chat arrives after the service was restarted THEN the model is sent the result

### BTASK-B18 A task's work stays out of the chat's memory

WHEN a background task runs THE brain SHALL add none of its model requests, research reports or tool results to its chat's memory.

- GIVEN a task with a research task WHEN the next message of its chat arrives after the result THEN the model is sent the result and no report or search result of the task

### BTASK-B19 A task that was cut short is not begun again

WHEN the service starts after a stop, a crash or a power cut ended a background task THE brain SHALL not begin that task again.

- GIVEN a task that ran when the power was cut WHEN the service starts THEN no model is asked about it
- GIVEN a task that waited at an orderly stop WHEN the service starts again THEN it is not among the tasks of its chat

### BTASK-B20 An unfinished message names the tasks it changed

WHEN a chat message's run started or cancelled a background task and then failed, could not finish or was cut short THE brain SHALL name each such task in the reply, where one is given, and in the note that memory keeps of the message (BRAIN-B15).

- GIVEN a run that has started a task WHEN it then fails THEN the reply says that the task was started, and the task goes on
- GIVEN a message whose model has started a task WHEN its program cancels it before `pending` THEN the note that memory keeps of it names the task

### BTASK-B21 The kept end of a task survives a restart

WHEN the service starts and the kept tasks hold the end of a task whose message has not been both left in the outbox and remembered THE brain SHALL send and remember what is still to be done of it (BTASK-B15, BTASK-B17), and no word that the task was not finished (BASK-B14).

- GIVEN a crash before the message of an answered task was in the outbox WHEN the service starts THEN its chat gets the answer
- GIVEN a crash after the message was left and before that was recorded WHEN the service starts THEN the same message may be left once more
- GIVEN a stop while the outbox took nothing WHEN the service starts and the outbox takes files THEN its chat gets the answer

### BTASK-B22 A long message is remembered cut

WHEN a message about a background task is longer than 8,000 characters THE brain SHALL add to the chat's memory only its first 8,000 characters, with a note that it was cut.

- GIVEN a result longer than 8,000 characters WHEN it is sent THEN the message in the outbox is whole

### BTASK-B23 Unreadable kept tasks are set aside

WHEN the service starts and its kept background tasks are damaged or of a version it does not read THE brain SHALL set their file aside under another name and go on with none, with one warning in the log that holds none of their words.

- GIVEN a file of garbage where the tasks are kept WHEN the service starts THEN it starts with no task and the file stands under another name
- GIVEN a sound file that another program holds locked WHEN the service starts THEN the file is not set aside

### BTASK-B24 A task whose run is over holds no place

WHEN the run of a background task has ended THE brain SHALL take the task as neither running nor waiting, also where the kept tasks could not be read or written as that run began, ran or ended.

- GIVEN two running tasks and a waiting one WHEN a running one ends and the kept tasks do not take its end THEN the waiting one is begun
- GIVEN two running tasks and three waiting ones, a running one having ended with its end not taken, WHEN the kept tasks take writes again and a further task is asked for THEN it is not refused (BLIM-B28)
- GIVEN a task whose run has ended with its end not kept WHEN its chat asks for its tasks or cancels it THEN it is not listed (BTASK-B11) and the model is told that there is no such task (BTASK-B14)

### BTASK-B25 A message about a task is not dropped

WHEN a message about a background task cannot be left in the outbox THE brain SHALL try again while the service runs until it is left there.

- GIVEN an outbox that takes no file WHEN a task ends with an answer and the outbox takes files later THEN its chat gets the answer once, with no restart, and each warning meanwhile holds none of its words
- GIVEN an outbox that takes no file WHEN a task fails and the outbox takes files later THEN its chat is told once that it could not be done

### BTASK-B26 A failing store or journal holds no message back

WHEN the kept tasks or the journal cannot be read or written as a background task ends THE brain SHALL leave the task's message (BTASK-B15) in the outbox while the service runs, without waiting for them.

- GIVEN a journal that takes nothing WHEN a task ends with an answer THEN its chat gets the answer while its entry is still to be written
- GIVEN kept tasks that take no write and an outbox that does WHEN a task ends with an answer THEN its chat gets the answer while the service runs
- GIVEN a message that was left while the kept tasks took no write WHEN they take writes again THEN no second message of the task is left

### BTASK-B27 A stop tries once more

WHEN a stop asked of the service arrives while the end, the message or the journal entry (BREC-B4) of a background task is still to be written THE brain SHALL try once more to write it before the service ends.

- GIVEN a message that the outbox did not take WHEN the outbox takes files again and the service is then stopped THEN the message is in the outbox once the service has ended
- GIVEN an outbox that still takes nothing WHEN the service is stopped THEN it ends all the same, and after the next start the message is sent where its end was kept (BTASK-B21)

### BTASK-B28 A task started after text of the web is held to it

WHEN a chat message's model starts a background task after it was sent text of the web (BADDR-B2) THE brain SHALL treat every research task of that background task, from the first, as one that BADDR-B2 applies to.

- GIVEN a chat whose memory holds a research report WHEN a task that it starts hands over its first research task, which names no host of the person's, THEN that one's page reading refuses the addresses of user messages
- GIVEN a chat that holds no text of the web WHEN a task that it starts researches THEN its first research task may open its addresses and one handed over after that report refuses them
- GIVEN a chat message whose model starts a task after its own research has reported WHEN the task researches THEN its first research task refuses them

### BTASK-B29 A task has the hosts its chat had when it started

WHEN a research task of a background task names a host THE brain SHALL take it as a host of the person's (BADDR-B3) only where the person's messages in the task's chat held an address of it when the task was started.

- GIVEN a person who wrote an address of `example.org` before the task was started WHEN its research task, after text of the web, names `example.org` THEN that host's pages stay open
- GIVEN a person who writes that address only after the task was started WHEN its research task names `example.org` after text of the web THEN its page reading refuses the addresses of user messages
- GIVEN a task text that names `example.org`, of which no message of the person holds an address, WHEN its research task names it after text of the web THEN the same

### BTASK-B30 A task asks no question

WHEN the brain asks a model to work on a background task THE brain SHALL instruct it to ask no question, saying that nobody can answer one while it works.

- GIVEN a task whose text leaves a matter of the person's open WHEN its model is asked THEN its instructions forbid a question

### BTASK-B31 A task chooses an unclear detail

WHEN the brain asks a model to work on a background task THE brain SHALL instruct it, where a detail is unclear, to choose an option itself, go on with it and say what it chose.

- GIVEN a task about a purchase that names no budget WHEN its model is asked THEN its instructions say to choose one and to say which

### BTASK-B32 A task's answer is left with its details

WHEN the brain leaves in the outbox a message that holds a background task's answer, while `SPEAKER_CASE_DAYS` is above 0, THE brain SHALL leave with it the details of that answer (MARK-B6 to MARK-B13, MARK-B45, MARK-B46).

- GIVEN a task with a request longer than 200 characters WHEN its answer is left THEN the details hold the whole request as the question and the whole message as the answer
- GIVEN a task that could not be done WHEN its chat is told THEN the message holds no details
- GIVEN `SPEAKER_CASE_DAYS=0` WHEN a task ends with an answer THEN its message holds no details

### BTASK-B33 An answer left after a restart knows no tool call

WHEN the brain leaves in the outbox the answer of a background task whose run ended before the service last started THE brain SHALL give its details with `tool_calls` null and no prompts.

- GIVEN a task that ran a tool and a service killed after its run ended, before its answer was left, WHEN the service starts THEN the message's details hold null `tool_calls` and no prompt

## Acceptance criteria

- BTASK-AC1 (BTASK-B3, BTASK-B15): A chat message whose model starts a task is replied to while the task is still at work, and the task's answer is then left in the outbox for that chat
- BTASK-AC2 (BTASK-B1, BTASK-B2): The model of a chat message is offered the tools that start, list and cancel tasks, and the model of a `think` question none of them
- BTASK-AC3 (BTASK-B4, BTASK-B5, BTASK-B6): The instructions of a chat message's model say to hand over only long work, to name in the answer what was started, not started or cancelled, and to ask which task is meant where a cancel fits several
- BTASK-AC4 (BTASK-B7, BTASK-B8, BTASK-B9): The requests of a task hold its task text and no message of the chat, offer only the tools that look things up and the researcher, and carry the instructions on the form of an answer and those on sources, data and the weather (BRAIN-B12, BRAIN-B14, BRAIN-B25)
- BTASK-AC5 (BTASK-B10): While a task is held at work, two further messages of its chat are answered, in the order sent
- BTASK-AC6 (BTASK-B11): A chat with running and waiting tasks is given each of them with its id, its name, whether it runs and how long a running one has run, and none of another chat
- BTASK-AC7 (BTASK-B12, BTASK-B13): A cancelled task, running or waiting, sends no further model request and leaves nothing in the outbox
- BTASK-AC8 (BTASK-B14): A cancel of another chat's task, of one that has ended, or of one whose run has ended with its answer not yet in the outbox, changes nothing and tells the model that there is no such task, and the answer not yet sent is sent
- BTASK-AC9 (BTASK-B15, BTASK-B16): A failed task, one that no closing request fits and one answered by a closing request each leave one message whose first line names its request, only the last holds an answer and none holds the text of an error
- BTASK-AC10 (BTASK-B17, BTASK-B18): A message after a task's result sends the model that result and nothing else of the task's work, also after a restart, after a message that failed while the result arrived and, once restarted, where the memory took no write as the result was left
- BTASK-AC11 (BTASK-B19): A service started again after an orderly stop or a kill asks no model about a task that was running or waiting
- BTASK-AC12 (BTASK-B20): A chat message that started or cancelled a task and then failed, could not finish or was cut short names each such task in the reply, where one is given, and in the note that memory keeps of it, and a started task goes on
- BTASK-AC13 (BTASK-B21): A service started after a crash or a stop, where the kept tasks hold the end of a task, sends and remembers what had not been, with no word that the task was not finished
- BTASK-AC14 (BTASK-B22): A message about a task longer than 8,000 characters is whole in the outbox, and the chat's memory holds its first 8,000 characters with a note that it was cut
- BTASK-AC15 (BTASK-B23): A service started with kept tasks that are damaged or of another version goes on with none, sets their file aside under another name and logs one warning that holds none of their words, and a sound file that is locked is not set aside
- BTASK-AC16 (BTASK-B24): With the kept tasks failing as a task's run begins, while it runs and as it ends, the task holds no place once its run is over: a waiting task is begun, a further one is not refused, and neither the list nor a cancel of its chat knows it
- BTASK-AC17 (BTASK-B15, BTASK-B25, BTASK-B26): With the kept tasks, the journal or the outbox failing as a task ends, its chat gets one message while the service runs, once the outbox takes files: the answer where the run had one, else that the task could not be done, and no log line above DEBUG holds its words
- BTASK-AC18 (BTASK-B27): A stop while something of an ended task is still to be written tries once more, writes what the disk takes then, and ends the service also where it takes nothing
- BTASK-AC19 (BTASK-B28): A task started from a chat that holds text of the web refuses the addresses of user messages in every research task that names no host of the person's, from the first, and one started from a chat without it does so only in those handed over after its first report
- BTASK-AC20 (BTASK-B29): A research task of a background task keeps a host's pages open only where the person's messages in the task's chat held an address of it when the task was started
- BTASK-AC21 (BTASK-B30, BTASK-B31): The instructions of a background task's model say to ask no question, as nobody can answer it, and to choose an unclear detail and say what was chosen
- BTASK-AC22 (BTASK-B32): A task's answer waits in the outbox with its details, and a message that says a task could not be done, and every answer with `SPEAKER_CASE_DAYS=0`, wait without them
- BTASK-AC23 (BTASK-B33): The details of a task's answer that is left after a restart of the service hold null `tool_calls` and no prompt
