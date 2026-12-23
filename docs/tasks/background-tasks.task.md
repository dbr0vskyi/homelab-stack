# Background tasks: the smart agent works on several things at once

A chat with the smart agent (`src/homespeaker/brain/`) takes one message at a time: while a long research task runs, the next message in that chat waits, and nobody can see or stop what is running. This task moves long work out of the chat's own turn. The agent starts it as a background task, answers at once, and stays free to talk. The result comes later as a message of its own.

Starting points, to be verified and not decisions:

- A conversation's memory is one LangGraph thread, and two runs that write to the same thread at the same time would damage it. A background task therefore probably needs a thread of its own, while messages of one chat are still answered in order.
- The agent decides itself what is long enough for the background, through a tool, and does short work directly. Deep Agents has its own support for asynchronous sub-agents: check whether it works inside one process without a separate server before building something else.
- Results already have a way out: `homespeaker.outbox.send`, with the cost recorded through `homespeaker.journal.Journal`, as late answers do today.
- Someone will refer to a result later ("what was the second one?"), so the chat's memory has to learn of it.

The interface in `homespeaker.brain.client` stays as it is, so the bot and the gateway need no change. Out of scope: any change in `src/homespeaker/agent.py`, `trams/`, `voice/`, `gateway/` or `telegram/`, the tracing itself, repeating tasks, and tasks that change something outside the home server.

Other changes to the same files are under way beside this one. `src/homespeaker/tracing.py` is not changed at all. Changes in `src/homespeaker/brain/recorder.py`, and in `_trace` and `_finish` of `src/homespeaker/brain/service.py`, stay as small as the criteria allow. Of criterion 12, this task gives each background task a trace of its own through the function that exists; whatever would need more from the trace itself is listed in the report as left to the tracing work.

In a test, an overlap or an order that is asserted is forced, never left to timing. A criterion's mark stands in the comment line directly above `def test_`.

Tests never touch the network. The repository is public, so tests and examples hold no real name, account number, place of the home or message.

Acceptance criteria:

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
