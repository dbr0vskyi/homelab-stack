# Smart agent: the brain behind Telegram and the speaker

The home has a light agent (`src/homespeaker/agent.py`, Haiku) that answers quick spoken questions. This task adds the smart agent: a service of its own, `homespeaker brain`, built with Deep Agents (`create_deep_agent`, LangChain, LangGraph) on a larger Claude model with the same key. It is the one brain behind two ways in. People write to it through the Telegram bot, and it can write to them first. The voice gateway hands it questions that are too hard for the light agent.

Other programs of the home reach it only through `homespeaker.brain.client`, over a Unix socket beside the gateway's. The bot and the gateway are built at the same time by others against this interface, so its names are fixed:

- `Incoming(text, conversation, source, earlier=())`, with `source` `voice` or `telegram`, and `earlier` a sequence of objects with `question` and `answer`.
- `async ask(incoming, *, wait_seconds=None) -> Reply`.
- `Reply(text, spoken, pending, failure, model_calls)`, with `failure` `None` or a `Failure(stage, kind)`, and `model_calls` of `homespeaker.records.ModelCall`.

What it sends on its own goes through `homespeaker.outbox.send`, and the cost of work nobody waits for is recorded with `homespeaker.journal.Journal`. Both come with the Telegram bot's branch, which this task builds on.

`src/homespeaker/brain/` holds a draft of most of this. It is untested and does not pass `make check`: a starting point to verify, change or replace, not a decision. What was learned while writing it, to be verified and recorded where it matters:

- Claude Sonnet 5.6 ties its thinking blocks to the system prompt, the tools and all earlier messages, and by default answers 400 when they changed. Summarizing a chat or editing the instructions changes them, so the draft sets `block_binding.prefix_mismatch_behavior` to `drop_block`. Whether summarizing works with the real API has to be tested.
- Deep Agents summarizes only at 85 percent of the context window, which is 850,000 tokens here, so it needs a lower limit of its own.
- Its general-purpose sub-agent is added unless a harness profile turns it off, and LangSmith tracing must stay off.
- The web tools of Anthropic run on its side; with `allowed_callers: ["direct"]` they need no code container.

Out of scope: long-term memory about people, calendars, quiet hours and chimes, buttons for confirmations, repeating reminders, other model providers, and any change in `src/homespeaker/agent.py`, `trams/`, `voice/`, `gateway/` or `telegram/`, which others are changing now.

Tests never touch the network: the model is replaced at the HTTP level or by a fake chat model. The repository is public, so tests and examples hold no real name, account number, place of the home or message.

Acceptance criteria:

1. A text message gets an answer in plain text for a phone, and a later message of the same conversation can refer to it, also after the service was restarted. No conversation can see another one's messages or reminders.
2. The agent answers with the light agent's tools (time, trams) and can research on the web through a sub-agent whose searches do not enter the conversation's memory. An answer that rests on research names its sources as links.
3. "Remind me at 8 tomorrow to …" sets a reminder; it can be listed and cancelled in the same chat; at its time it is sent to that chat through the outbox, also when the service was down at that moment, and it is never lost. A reply such as "remind me again in an hour" is understood.
4. `ask` with `wait_seconds` returns `pending` when the answer takes longer; the work goes on and its result is sent through the outbox: for `telegram` to that chat, for `voice` to the owner. When the service stops first, that chat is told that the work was not finished.
5. For `voice` with no owner set in the settings there is no `pending`: the work stops when the wait is over, and `spoken` says it could not be finished in time.
6. Cancelling `ask` before `pending`, or losing its connection, stops the work.
7. A `voice` question gets only tools that look things up, no conversation of Telegram, no reminders and nothing private, keeps no memory, and gives `spoken` (asked to be at most 25 words without symbols) and the full `text`. One voice question runs at a time; another gets a spoken line that says so.
8. Every message has limits on model calls, web searches, research tasks and time, lower for voice than for text. A run that reaches one ends with a reply that says it could not finish.
9. `ask` never raises for a failed run or a service that is not there; the reply's `text` is fit to send, and `failure` holds a stage and a kind, never the text of an error.
10. The model is the setting `SPEAKER_BRAIN_MODEL`, by default `claude-sonnet-5-6`, and the evaluation's price list knows its price, so that spending alerts count it.
11. Each run is one trace in the existing Langfuse tracing, with every model call and tool call, those of the sub-agent included. Nothing is sent to LangSmith. The conversation's name, which holds an account number, is in no log line and no trace, and messages appear in logs only at the DEBUG level.
12. The service runs from `docker-compose.yml` under a profile of its own, with a memory limit based on a measurement, no port, a health check, a user that is not root, only the secrets it needs, and its data in the shared data volume, readable by its user only. The scripts start it as they start the gateway and the bot.
13. Starting the gateway, the bot or any other command does not import LangChain or Deep Agents.
14. `homespeaker think "<question>"` asks the running service from a terminal and prints the answer.
15. What a message costs can be known: its record holds, beside the input and output tokens, the input tokens read from and written to the prompt cache and the number of web searches, those of the sub-agent included, so that the spending alerts count what is really charged. The largest cost that the limits of criterion 8 allow for one text message and one voice question is worked out in the decision record from the current prices.
