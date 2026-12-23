# Brain tasks

## Purpose

A chat with the brain hands long work to the background and goes on talking: the message is answered while the work runs, what became of the work is sent to the chat later, and the chat can see and cancel its tasks meanwhile. A chat message is a text message that is not asked with `homespeaker think`, and a chat is the conversation of chat messages. A background task is one piece of work that the model answering a chat message hands over as a task text, for a request of the chat, with a name of a few words that says what it is about. A task waits until the brain begins its run, and it is running from then until that run ends.

## Depends on

- `brain.spec.md`: conversations and their memory, the researcher, and the tools and instructions of a text message
- `brain-limits.spec.md`: a task that is not started, one that no closing request fits and the sentence of an answer at a limit
- `outbox.spec.md`: the outbox

## Does not own

- What a task may use and spend, how many run and wait, and how many a message may start: `brain-limits.spec.md`
- Telling a chat that a stop, a crash or a power cut ended its task: `brain-client.spec.md`
- What is recorded and traced of a task: `brain-records.spec.md`
- Which tools a voice question gets: `brain.spec.md`
- How a message of the outbox reaches a chat: `outbox.spec.md`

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

### BTASK-B7 A task gets nothing of the chat but its task text

WHEN a background task begins THE brain SHALL send its model, besides instructions and tools, only the task text and what the run of that task has produced.

- GIVEN a chat with several messages WHEN a task that it started begins THEN the requests of the task hold the task text and no message of the chat

### BTASK-B8 A task only looks things up

WHEN the brain works on a background task THE brain SHALL offer its model the date and time tool, the tram departures tool, the weather tool and the researcher (BRAIN-B9), and no other tool.

- GIVEN any background task WHEN its model is asked THEN it is offered no reminder tool and no tool to start, list or cancel a task

### BTASK-B9 A task is told how to write what a chat reads

WHEN the brain asks a model to work on a background task THE brain SHALL give it what the instructions of a text message say about the form of an answer, sources, text that is data and the weather (BRAIN-B2, BRAIN-B12, BRAIN-B14, BRAIN-B25).

- GIVEN any background task WHEN its model is asked THEN its instructions ask for English plain text without Markdown
- GIVEN a task about the weather WHEN its model is asked THEN its instructions say to use the weather tool and not the web

### BTASK-B10 A chat's messages do not wait for its tasks

WHEN a chat message arrives while a background task of its chat runs or waits THE brain SHALL begin it without waiting for that task.

- GIVEN a chat with a task at work WHEN a further message arrives THEN it is answered while the task is still at work
- GIVEN two further messages that arrive one after the other WHEN they are answered THEN the first is answered first (BRAIN-B7)

### BTASK-B11 A chat sees its own tasks

WHEN the model asks for the background tasks THE brain SHALL give it the running and waiting ones of that chat and no other, each with its name, whether it runs or waits and, for a running one, how long it has been running.

- GIVEN two chats with a task each WHEN one asks THEN it gets its own only
- GIVEN two running tasks and a waiting one of a chat WHEN it asks THEN it gets all three, the third as waiting
- GIVEN a task that has ended WHEN the chat asks THEN that task is not among them

### BTASK-B12 A cancelled task stops

WHEN the model cancels a running or waiting background task of its chat THE brain SHALL send no further model request for that task.

- GIVEN a task whose model request is under way WHEN it is cancelled THEN that request is stopped, no further one is sent and the model is told that the task is cancelled
- GIVEN a waiting task WHEN it is cancelled THEN no model is ever asked about it

### BTASK-B13 A cancelled task sends nothing

WHEN a background task has been cancelled THE brain SHALL leave nothing about it in the outbox.

- GIVEN a running task that is cancelled WHEN the time at which it would have ended has passed THEN its chat gets nothing of it
- GIVEN a cancelled task WHEN the service is stopped and started again THEN its chat gets no notice of it

### BTASK-B14 Only a chat's own task is cancelled

WHEN the model asks to cancel a task that is not a running or waiting one of its chat THE brain SHALL refuse it, saying to the model that there is no such task.

- GIVEN a task of one chat WHEN the model of another chat cancels it THEN it goes on
- GIVEN a task whose result is already in the outbox WHEN it is cancelled THEN the model is told that there is no such task, and the result stays

### BTASK-B15 The end of a task is sent to its chat

WHEN the run of a background task ends with an answer or a failure THE brain SHALL leave one message in the outbox for its chat (TGB-B18), which holds the answer or says that the task could not be done.

- GIVEN a task that gives an answer WHEN its run ends THEN its chat gets the answer
- GIVEN a task that fails or that no closing request fits (BLIM-B10) WHEN its run ends THEN its chat is told that it could not be done, with no part of an answer
- GIVEN a task whose answer is that of a closing request WHEN its run ends THEN the message holds the sentence of BLIM-B25

### BTASK-B16 What is sent about a task names its request

WHEN the brain leaves in the outbox a message about a background task THE brain SHALL name in it the request that the task was started for.

- GIVEN two tasks of one chat WHEN their results arrive THEN each names its own request
- GIVEN a task that could not be done WHEN its chat is told THEN the message names the request

### BTASK-B17 What is sent about a task is remembered

WHEN the brain has left in the outbox a message about a background task THE brain SHALL add it to its chat's memory, as a message that the brain sent.

- GIVEN a result that has been sent WHEN the chat asks about it, also after the service was restarted, THEN the model is sent the result with that message
- GIVEN a message under way when a result is sent, whose run then fails WHEN the next message of the chat arrives THEN the model is sent the result

### BTASK-B18 A task's work stays out of the chat's memory

WHEN a background task runs THE brain SHALL add none of its model requests, research reports or tool results to its chat's memory.

- GIVEN a task with a research task WHEN the next message of its chat arrives after the result THEN the model is sent the result and no report or search result of the task

### BTASK-B19 A task that was cut short is not begun again

WHEN the service starts after a stop, a crash or a power cut ended a background task THE brain SHALL not begin that task again.

- GIVEN a task that ran when the power was cut WHEN the service starts THEN no model is asked about it
- GIVEN a task that waited at an orderly stop WHEN the service starts again THEN it is not among the tasks of its chat

## Acceptance criteria

- BTASK-AC1 (BTASK-B3, BTASK-B15): A chat message whose model starts a task is replied to while the task is still at work, and the task's answer is then left in the outbox for that chat
- BTASK-AC2 (BTASK-B1, BTASK-B2): The model of a chat message is offered the tools that start, list and cancel tasks, and the model of a `think` question none of them
- BTASK-AC3 (BTASK-B4, BTASK-B5, BTASK-B6): The instructions of a chat message's model say to hand over only long work, to name in the answer what was started, not started or cancelled, and to ask which task is meant where a cancel fits several
- BTASK-AC4 (BTASK-B7, BTASK-B8, BTASK-B9): The requests of a task hold its task text and no message of the chat, offer only the tools that look things up and the researcher, and carry the instructions on the form of an answer, sources, data and the weather
- BTASK-AC5 (BTASK-B10): While a task is held at work, two further messages of its chat are answered, in the order sent
- BTASK-AC6 (BTASK-B11): A chat with running and waiting tasks is given each of them with its name, whether it runs and how long a running one has run, and none of another chat
- BTASK-AC7 (BTASK-B12, BTASK-B13): A cancelled task, running or waiting, sends no further model request and leaves nothing in the outbox
- BTASK-AC8 (BTASK-B14): A cancel of another chat's task, or of one that has ended, changes nothing and tells the model that there is no such task
- BTASK-AC9 (BTASK-B15, BTASK-B16): A failed task, one that no closing request fits and one answered by a closing request each leave one message that names its request, and only the last holds an answer
- BTASK-AC10 (BTASK-B17, BTASK-B18): A message after a task's result sends the model that result and nothing else of the task's work, also after a restart and after a message that failed while the result arrived
- BTASK-AC11 (BTASK-B19): A service started again after an orderly stop or a kill asks no model about a task that was running or waiting
