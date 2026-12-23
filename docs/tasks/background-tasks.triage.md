# Triage: background-tasks

## Task

Source: `docs/tasks/background-tasks.task.md`. The smart agent (`src/homespeaker/brain/`) moves long work of a text chat into background tasks: it answers at once, goes on talking, sends the result later, and can list and cancel what runs.

Constraints the task states beside its criteria:

- The interface in `homespeaker.brain.client` stays as it is.
- No change in `src/homespeaker/agent.py`, `trams/`, `voice/`, `gateway/` or `telegram/`; `src/homespeaker/tracing.py` is not changed at all.
- Changes in `src/homespeaker/brain/recorder.py`, and in `_trace` and `_finish` of `src/homespeaker/brain/service.py`, stay as small as the criteria allow.
- Of criterion 12, this task gives each background task a trace of its own through the function that exists; whatever would need more from the trace is listed in the report as left to the tracing work.
- In a test, an asserted overlap or order is forced, never left to timing. A criterion's mark stands in the comment line directly above `def test_`.
- Tests never touch the network. Tests and examples hold no real name, account number, place of the home or message.

Starting points the task gives, to be verified and not decisions:

- A conversation's memory is one LangGraph thread that two runs must not write at once, so a background task probably needs a thread of its own, while messages of one chat are still answered in order.
- The agent decides itself, through a tool, what is long enough for the background, and does short work directly. Check whether Deep Agents' asynchronous sub-agents work inside one process without a separate server before building something else.
- Results go out through `homespeaker.outbox.send`, with cost recorded through `homespeaker.journal.Journal`, as late answers do today.
- A later message refers to a result, so the chat's memory has to learn of it.

## Acceptance criteria

1. A long request in a text chat is answered at once with a sentence that says what was started, and its result is sent to the same chat through the outbox when it is ready.
2. While a background task runs, further messages in the same chat are answered without waiting for it, and in the order they came.
3. At least two background tasks of one chat can run at the same time, next to the messages of all chats. A task beyond the limit is not lost: it waits, or the reply says that it was not started.
4. "What are you working on?" lists the chat's own running and waiting tasks, each with a short name and how long it has been running.
5. "Cancel the …" stops that task and confirms it. No result of a cancelled task is sent afterwards, and the cost it had already caused is recorded. When it is unclear which task is meant, the agent asks.
6. No chat can see, list or cancel a task of another chat or of a spoken question.
7. A result names the request it answers, and a later message in that chat can refer to it, also after the service was restarted.
8. When the service stops while a task is running or waiting, the chat is told that the task was not finished.
9. A background task has limits of its own on model calls, web searches, time and cost, and the total that one message can cause by starting tasks is limited too. The spec states both amounts. A background task cannot start another one.
10. Two spoken questions can run at the same time, each with the limits it has today; a third gets the spoken line that says the agent is busy. Spoken questions still get only tools that look things up, and cannot list, start or cancel background tasks.
11. The number of runs allowed at once bounds the memory of the service, because a container memory limit may not be enforced on the host. The highest number is based on a measurement, and the limit in `docker-compose.yml` covers it.
12. The cost of every task counts in the journal exactly once, and each task is a trace of its own that can be told apart from the message that started it.

## Intent

- Goal: a person in a chat with the smart agent can hand it long work and go on talking to it, knows what it is working on, can stop it, and gets each result and can ask about it, without the Pi or the monthly spend getting out of bounds
- In scope: starting, running, listing, cancelling and delivering background tasks of a text chat; their memory, limits, cost records and traces; two spoken questions at once; the memory limit of the `brain` service
- Out of scope: connecting the Telegram bot or the gateway to the smart agent; any change in `agent.py`, `trams/`, `voice/`, `gateway/`, `telegram/` or `tracing.py`; repeating or scheduled tasks; tasks that change something outside the home server; a change of the client interface; progress reports while a task runs
- Assumptions:
  - A1: a "text chat" is a conversation of messages with source `telegram` sent through `homespeaker.brain.client`; the bot does not send to the smart agent today (`src/homespeaker/telegram/brain.py`), and the task's criteria are proved at the client and the outbox. If wrong: the bot has to be wired to the brain, which the task excludes, and the request has to change
  - A2: a "long request" is one the model chooses to hand to the background tool, not one that passed a time threshold; "at once" means the reply arrives while the task is still running. Short work, research included, may still be done in the message's own run. If wrong: the service needs a rule of its own that moves a slow run to the background
  - A3: a background task is given only its task text, not the chat's memory, as a research task is (BRAIN-B10). If wrong: each task reads the history, which costs more and changes what its spec says it is sent
  - A4: a background task gets only tools that look things up (date and time, tram departures, weather, the web); it sets and cancels no reminder. If wrong: the behaviour of a task's tools and of an unfinished task's reminder changes (BRAIN-B24) is missing
  - A5: cancelling applies to a task that is running or waiting; a result already left in the outbox is sent. If wrong: the outbox needs a way to take a message back
  - A6: background tasks take none of the three places of BLIM-B11, which the messages keep. If wrong: a task can make a chat's messages wait, against criterion 2
  - A7: the measurement of criterion 11 is made as the existing one is, on the development computer against a fake API (`tests/test_brain_memory.py`), and not on the Pi. If wrong: the number and the memory limit rest on figures that do not hold on the Pi

## Existing documents

- `docs/specs/brain.spec.md`: memory, one text message of a conversation at a time (BRAIN-B7), tools of text and voice, the researcher, unfinished runs, one voice question at a time (BRAIN-B23); says nothing of background tasks
- `docs/specs/brain-limits.spec.md`: limits of one message, three messages at a time (BLIM-B11), one request of a run at a time (BLIM-B20)
- `docs/specs/brain-client.spec.md`: `pending`, late results through the outbox, the notice at an orderly stop (BASK-B7), silence after a crash (BASK-B13)
- `docs/specs/brain-records.spec.md`: model calls in replies, journal entries, one trace per run
- `docs/specs/brain-service.spec.md`: the service and its memory limit (BSVC-B2)
- `docs/specs/reminders.spec.md`: the nearest pattern of a conversation's own items: listed, cancelled, sent later and remembered; none for the terminal (REM-B10)
- `docs/specs/outbox.spec.md`: how a message left for a conversation reaches its chat
- `docs/specs/question-journal.spec.md`: what a journal entry holds and how cost is added up
- `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md`: the harness, its narrowed tools and the limits middleware; no criterion contradicts it
- `docs/research/deep-agents-and-claude-api-behaviour.rsrch.md`: defaults of Deep Agents; nothing on asynchronous sub-agents

## Uncertainties

- U1 limits: criterion 9 asks for amounts and gives none: what may one background task use and spend, and what may one message cause in all? Shapes the limit behaviours and the monthly spend. Route: owner
- U2 limits: how many background tasks run at once, is that number per chat or over all chats, and is it a setting or fixed? Shapes the behaviour at the limit and the memory measurement. Route: owner
- U3 failures: does a task beyond the limit wait or is it refused, and how many may wait? Criterion 3 allows both. Shapes which behaviour is written. Route: owner
- U4 life cycle: does "the service stops" in criterion 8 cover a crash or a power cut? BASK-B13 tells nobody of a run cut short by one. Shapes whether waiting and running tasks are stored. Route: owner
- U5 actors: may `homespeaker think`, which has no chat to send a result to, start background tasks? Shapes the tools of a terminal question. Route: owner
- U6 limits: do spoken questions still count among the three messages of BLIM-B11, so that criterion 10's two can be kept waiting by text messages? Shapes the behaviour of runs at once and the highest number of criterion 11. Route: owner
- U7 names: by what can a task's trace be "told apart" from its message's, when `send_run_trace` is given only a question, records and an answer and `tracing.py` stays as it is? Shapes the trace behaviour of criterion 12. Route: code
- U8 names: who gives a task its short name, and in what form does a result name the request it answers? Detail of the wording. Route: plan
- U9 failures: how is "when it is unclear which task is meant, the agent asks" proved: by the instructions the model gets, by a cancel tool that takes one task only, or both? Detail of the proof. Route: plan
- U10 limits: does a task's time limit count the time it waits to start? BLIM-B7 does not count it for a message. Detail of the time limit. Route: plan
- U11 data: how much of a long result stays in the chat's memory, given the input bound of BLIM-B14 and the shortening of BRAIN-B5? Detail of what is stored. Route: plan
- U12 failures: what is a chat told of a task that fails or reaches a limit? The sentences of BASK-B9, BLIM-B10 and BLIM-B25 exist. Detail of the wording. Route: plan

## Gaps

- G1 spec gap: background work of a conversation: the model starts it, the message is answered while it runs, it has a memory of its own, its result is sent later, and it cannot start another. Owner: no spec yet; a capability of its own for the brain's background tasks. Searched `docs/specs/` for "background", "at the same time": nothing on it. Findable
- G2 spec gap: listing and cancelling a conversation's background tasks, seen by no other conversation and by no spoken question. Owner: the capability of G1. Searched `docs/specs/` for "cancel", "under way": only the cancelling of a message (BASK-B6) and of reminders (REM-B5, REM-B6). Findable
- G3 spec update: messages of one conversation are worked on one after the other. `docs/specs/brain.spec.md` states it. Covered by BRAIN-B7 and BRAIN-AC6
- G4 spec update: what a conversation's memory holds, to include a task's result, also after a restart. `docs/specs/brain.spec.md` states it only for messages and answers (BRAIN-B3, BRAIN-B11, BRAIN-B15). Findable
- G5 spec update: two voice questions at a time and a busy line for the third, with no background tool. `docs/specs/brain.spec.md` states one at a time (BRAIN-B23) and the voice tools (BRAIN-B17). Findable
- G6 spec update: limits of a background task and of what one message causes, and which runs count at once. `docs/specs/brain-limits.spec.md` states limits of messages only (BLIM-B1 to BLIM-B25), and BLIM-B20 speaks of one request of a run. Findable
- G7 spec update: telling a conversation at a stop that work was not finished, for tasks running or waiting. `docs/specs/brain-client.spec.md` states it for pending runs only (BASK-B7). Findable
- G8 spec update: a task's cost journalled exactly once and left out of the starting message's reply, and a trace for each task. `docs/specs/brain-records.spec.md` states it for runs of messages (BREC-B1, BREC-B4, BREC-B5). Findable
- G9 spec update: the memory limit of the service rests on a measurement of the most runs at once. `docs/specs/brain-service.spec.md` states the limit (BSVC-B2) and names BLIM-B11 as what bounds the memory. Findable
- G10 existing behaviour: a stop gives the runs under way 10 seconds to end before it cuts them short (`src/homespeaker/brain/service.py`, `close`). Owner: `docs/specs/brain-client.spec.md`. Searched `docs/specs/brain*.spec.md` for "stop": BASK-B7 gives no time. Findable
- G11 existing behaviour: a late result that cannot be written to the outbox is dropped with a warning and not tried again (`src/homespeaker/brain/service.py`, `_send_late`). Owner: `docs/specs/brain-client.spec.md`. BASK-B4 states the sending only; OUT-B3 states only that the outbox raises. Findable
- G12 research needed: whether Deep Agents' asynchronous sub-agents work inside one process without a separate server, at the locked version. Searched `docs/research/` for "AsyncSubAgent", "async_subagent": nothing. Findable

## Owner decisions

- U1: What may one background task use and spend, and how many tasks may one message start?
  - Options: a) a task has the limits of one text message today, which are 12 model requests besides 3 research tasks of 4 searches each, 300 seconds and 1.06 US dollars, and a message starts at most 2; b) the same task limits, and a message starts at most 3; c) a task spends at most 0.50 US dollars with its other limits those of a text message, and a message starts at most 2; d) a task has 900 seconds with its other limits those of a text message, and a message starts at most 2
  - Default: a
  - If wrong: one message can spend up to about 3.18 US dollars with its tasks, a large part of the key's monthly limit, or long tasks end before they are done
- U2: How many background tasks may run at once?
  - Options: a) 2 over all chats, fixed in the code; b) 2 for each chat and 3 over all chats, fixed in the code; c) a setting, with a highest value that the measurement gives
  - Default: a
  - If wrong: one chat's tasks make another chat's wait, or a setting has to be added later
- U3: What happens to a task that is started while the most tasks already run?
  - Options: a) it waits, with at most 3 waiting, and one beyond that is not started and the reply says so; b) it is not started and the reply says so; c) it waits, with no bound on how many wait
  - Default: a
  - If wrong: people ask again for work that could have waited, or queued work spends money long after it was asked
- U4: Must a chat also be told of a task that a crash or a power cut ended?
  - Options: a) no, only an orderly stop is told, as for messages today; b) yes, when the service next starts
  - Default: a
  - If wrong: after a power cut a promised result never comes and no word says so
- U5: May a question of `homespeaker think` start background tasks?
  - Options: a) no, it does the work itself, as it has no reminders; b) yes, and the results go to the owner's chat
  - Default: a
  - If wrong: long work cannot be tried or handed over from the terminal
- U6: Do spoken questions keep sharing the three places with text messages?
  - Options: a) yes, so two spoken questions run together only when places are free and otherwise wait, as today; b) no, spoken questions have two places of their own beside the three of text messages
  - Default: a
  - If wrong: a spoken question waits behind text messages, or two places of their own turn out to need more memory on the Pi

## Route

- Deliver: code
- Route: discovery
