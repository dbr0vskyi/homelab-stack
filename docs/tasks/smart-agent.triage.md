# Triage: smart-agent

## Task

Source: `docs/tasks/smart-agent.task.md`. Add the smart agent: a service of its own, `homespeaker brain`, built with Deep Agents on a larger Claude model, reached by other programs of the home only through `homespeaker.brain.client` over a Unix socket.

The task fixes these interface names, which the bot and the gateway are being built against:

- `Incoming(text, conversation, source, earlier=())`, with `source` `voice` or `telegram`, and `earlier` a sequence of objects with `question` and `answer`
- `async ask(incoming, *, wait_seconds=None) -> Reply`
- `Reply(text, spoken, pending, failure, model_calls)`, with `failure` `None` or a `Failure(stage, kind)`, and `model_calls` of `homespeaker.records.ModelCall`

It sends on its own through `homespeaker.outbox.send` and records the cost of work nobody waits for with `homespeaker.journal.Journal`. `src/homespeaker/brain/` holds an untested draft that does not pass `make check`; it may be verified, changed or replaced. The task reports these points from the draft, to be verified and recorded where they matter:

- Claude Sonnet 5.6 ties thinking blocks to the system prompt, the tools and all earlier messages and by default answers 400 when they changed; the draft sets `block_binding.prefix_mismatch_behavior` to `drop_block`. Summarizing with the real API has to be tested
- Deep Agents summarizes only at 85 percent of the context window (850,000 tokens), so it needs a lower limit of its own
- Its general-purpose sub-agent is added unless a harness profile turns it off, and LangSmith tracing must stay off
- Anthropic's web tools run on its side; with `allowed_callers: ["direct"]` they need no code container

## Acceptance criteria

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

## Intent

- Goal: the home has one capable agent that people can write to, that remembers a chat, reminds, researches and takes over questions too hard for the light agent, at a cost the owner can see and that is bounded
- In scope: the service `homespeaker brain` and its client; text conversations with memory; reminders; web research; late results through the outbox; restricted voice questions; limits; cost records and prices; tracing; the Compose service and scripts; `homespeaker think`; a decision record with the largest cost. The task also binds the tests: they never touch the network (the model is replaced at the HTTP level or by a fake chat model), and, the repository being public, tests and examples hold no real name, account number, place of the home or message
- Out of scope: long-term memory about people, calendars, quiet hours and chimes, buttons for confirmations, repeating reminders, other model providers; changes in `src/homespeaker/agent.py`, `trams/`, `voice/`, `gateway/` or `telegram/` (see U1 for criterion 15)
- Assumptions:
  - A1: connecting the Telegram bot and the gateway to `brain.client` is the work of others; this task is verified at the client, the service and the outbox. If wrong: people reach the smart agent only through `think` until another change
  - A2: "the owner" is the first account of `TELEGRAM_ACCOUNTS`, as `docs/specs/telegram-bot.spec.md` defines it. If wrong: criteria 4 and 5 need a new setting
  - A3: the programs that can open the socket are trusted to name the right conversation and source. If wrong: the client needs authentication
  - A4: the service gets the Claude key and the two Langfuse keys as secrets and no Telegram token. If wrong: the Compose service changes
  - A5: a web search or page fetch that Anthropic runs is a tool call for criterion 11, and every model call of a run, a sub-agent's or a summary's, counts for criteria 11 and 15. If wrong: traces and records hold more than asked
  - A6: the light agent makes no cached calls or searches, so its records need no change in `agent.py`. If wrong: its cost is counted too low

## Existing documents

- `docs/specs/telegram-bot.spec.md`: the owner, the outbox (TGB-B18), what the journal holds (TGB-B12 to TGB-B14), error and spending alerts (TGB-B9, TGB-B10), the bot's secrets (TGB-B16). Says nothing about a smart agent
- `docs/specs/text-agent.spec.md`: the light agent, its tools (AGT-B8 to AGT-B12, AGT-B20, AGT-B28) and its traces (AGT-B15 to AGT-B19, AGT-B27), for that agent only
- `docs/specs/settings.spec.md`: the settings and defaults (CFG-B2), secrets (CFG-B5); no `SPEAKER_BRAIN_MODEL`
- `docs/specs/overview.spec.md`: the fixed set of ten services (SYS-B1, SYS-AC1); names each component spec
- `docs/specs/agent-evaluation.spec.md` (AEV-B18) and `docs/specs/evaluation.spec.md` (EVAL-B32): cost from a held price, input and output tokens only
- `docs/specs/voice-turn.spec.md`, `docs/specs/voice-gateway.spec.md`: the spoken turn goes to the text agent; the gateway is not changed here
- `docs/adr/journal-as-files-in-the-shared-data-folder.adr.md`: the journal, its bounds, cost from prices in the code
- `docs/adr/gateway-keys-as-compose-secrets.adr.md`: keys as Compose secrets
- `docs/adr/telegram-bot-with-python-telegram-bot.adr.md`: the bot; no rule for the agent
- `docs/adr/python-project-at-the-repository-root.adr.md`: one dependency set; its assumption A1 asks to compare Deep Agents' pins with Pipecat's

## Uncertainties

- U1 scope: criterion 15 needs spending alerts to count cache tokens and searches, and that sum is made in `src/homespeaker/telegram/watch.py`, in a folder the task says not to change. May it be changed? Shapes whether the alert behaviour (TGB-B10) changes in this run. Route: owner
- U2 limits: criterion 8 gives no numbers for model calls, searches, research tasks and time, and no criterion says how many messages run at once over all conversations (the draft allows 3, `MAX_RUNS` in `src/homespeaker/brain/service.py` line 40, and a further one waits). Which limits hold? Shapes the limit behaviours and the largest cost of criterion 15. Route: owner
- U3 failures: does reaching a limit inside one research task or one model call (its model calls, its searches) end the whole run with "could not finish", or only that step? Shapes what "A run that reaches one" means. Route: owner
- U4 names: which conversation does `homespeaker think` use, and may it set reminders? A reminder for a conversation that is no approved chat is dropped by the bot (TGB-B18), against criterion 3. Shapes the behaviour of `think`. Route: owner
- U5 failures: must a chat also be told of unfinished `pending` work when the service was killed or lost power, not only on an orderly stop? Shapes whether pending work is stored. Route: owner
- U6 life cycle: how long is a chat's memory kept, and can it be cleared? The task names no bound and no way to delete it. Shapes whether a behaviour removes memory. Route: owner
- U7 data: what does a chat remember of a run that failed, reached a limit or was cancelled (criteria 6, 8, 9)? Shapes what a later message can refer to. Route: owner
- U8 life cycle: what happens to the reminders of an account that is removed from `TELEGRAM_ACCOUNTS`? Detail of the reminder's end. Route: plan
- U9 data: how are `earlier` exchanges used for a `telegram` message, which already has a memory? Detail of how the input is built. Route: plan
- U10 dependencies: how is summarizing tried against the real API (the task asks for it), when tests never touch the network? Detail of verification, a manual step with a key. Route: plan
- U11 terms: on which machine and under which load is the memory of criterion 12 measured? Detail of the number in the Compose file. Route: plan
- U12 limits: at what length is a chat summarized and how many messages stay as they are? Detail of the memory's size. Route: plan

## Gaps

- G1 spec gap: the smart agent's text answers: plain text, memory of a conversation across restarts, isolation of conversations, the light agent's tools, research through a sub-agent, source links. No spec owns it yet; a new smart agent spec would. Searched `docs/specs/` for "brain", "smart agent", "deep agent", "research": nothing. Findable
- G2 spec gap: reminders: set, list, cancel, send when due, late after an outage, never lost, known to the chat afterwards. No spec owns it yet. Searched `docs/specs/` for "reminder": nothing. Findable
- G3 spec gap: how programs of the home ask the agent: the client and its socket, `Incoming` and `Reply`, `pending` and late delivery, the notice on stop, cancelling, failures that never raise. No spec owns it yet. Searched `docs/specs/` for "brain", "pending": nothing about it. Findable
- G4 spec gap: voice questions of the smart agent: look-up tools only, no memory, `spoken` and `text`, one at a time. No spec owns it yet; `voice-turn.spec.md` covers the light agent's turn only. Searched `docs/specs/` for "brain", "smart": nothing. Findable
- G5 spec gap: limits of one message and of messages running at once, and the reply when one is reached. No spec owns it for this agent; AGT-B13 limits the light agent only. Searched `docs/specs/` for "limit", "rounds": only the light agent, trams and speech. Findable
- G6 spec gap: traces and log privacy of the smart agent, sub-agent included, nothing to LangSmith, no conversation name. `text-agent.spec.md` states tracing for the light agent only. Searched `docs/specs/` for "LangSmith", "brain": nothing. Findable
- G7 spec gap: the smart agent's service: profile, memory limit, no port, health check, user, secrets, data readable by its user only, started by the scripts. No spec owns it yet. Searched `docs/specs/` for "brain": nothing; GATE-B14 to GATE-B20 and TGB-B16, TGB-B17 cover other services. Findable
- G8 spec gap: the `homespeaker think` command, with what it prints and its exit code when the service is not there. No spec owns it yet. Searched `docs/specs/` for "think": nothing about a command. Findable
- G9 spec update: the setting `SPEAKER_BRAIN_MODEL` and its default. `docs/specs/settings.spec.md` (CFG-B2) lists the settings without it. Findable
- G10 spec update: the fixed set of services. `docs/specs/overview.spec.md` (SYS-B1, SYS-AC1) names ten without the agent's; its Purpose also has to name the new spec. Findable
- G11 spec update: the cost of a model call: cache tokens and web searches in the journal and in spending alerts, and the agent's late work as a journal entry. `docs/specs/telegram-bot.spec.md` owns journal and alerts (TGB-B10, TGB-B12, whose scenario knows the sources `speaker` and `Telegram`); searched `docs/specs/` for "cache", "search": nothing on cost. `docs/specs/evaluation.spec.md` (EVAL-B32) counts input and output tokens only. Findable
- G12 existing behaviour: a model with no held price counts as nothing in the spending alerts, and the bot warns of it at start (`src/homespeaker/telegram/watch.py` lines 168-173, `src/homespeaker/telegram/bot.py` lines 195-196). Owner: `docs/specs/telegram-bot.spec.md`, which does not state it. Findable
- G13 spec gap: a message the agent leaves for the bot to send. `docs/specs/telegram-bot.spec.md` states the mechanism. Covered by TGB-B18 and TGB-AC16
- G14 research needed: current prices of Claude Sonnet 5.6 (input, output, cache read, cache write, web search) for criteria 10 and 15. The price list holds `claude-haiku-5-5` only (`src/homespeaker/agent_evaluation.py` line 28). Public source. Findable
- G15 research needed: what the Claude API and Deep Agents do, as the task reports it: thinking binding and `drop_block`, summarizing threshold, general-purpose sub-agent, web tool versions and `allowed_callers`, paused turns, LangSmith switches. Searched `docs/research/` and `docs/adr/`: nothing beyond the pin assumption of the project ADR. Public sources and the installed packages. Findable
- G16 spec gap: the decision record for building the agent with Deep Agents, which also holds the largest cost of one text message and one voice question (criterion 15). Searched `docs/adr/` for "Deep Agents": only the project ADR's assumption A1. Findable
- G17 spec gap: which commands load the agent's libraries: starting the gateway, the bot or any other command imports neither LangChain nor Deep Agents (criterion 13). No spec owns it yet; the new smart agent spec would. Searched `docs/specs/` for "import", "LangChain", "Deep Agents", "loads no": only an unused import in `dev-checks.spec.md` and, in TURN-AC23, no import of a Piper module. Findable

## Owner decisions

- U1: Criterion 15 needs a change to how spending alerts add up cost, which is in `telegram/`. How should it be done?
  - Options: a) change only the cost sum in `telegram/watch.py`; b) leave `telegram/` untouched, record the new numbers and count them in alerts in a later change, with criterion 15 partly unmet
  - Default: a
  - If wrong: the edit collides with the bot work others are doing and has to be merged by hand
- U2: Which limits hold for one message, and for messages running at once?
  - Options: a) text 12 model calls, 3 research tasks of at most 6 model calls, 300 seconds; voice 5 model calls, 120 seconds; at most 4 searches and 3 page reads per model call; at most 3 messages at once, a further one waiting, as the draft has; b) half of the model calls and research tasks of a), the rest the same; c) twice the model calls and research tasks of a), the rest the same
  - Default: a
  - If wrong: questions end as "could not finish" or wait too often, or the home spends more at once than wanted
- U3: When one research task or one search allowance is used up, what happens to the message?
  - Options: a) the whole run ends and the reply says it could not finish; b) only that step stops, and the agent answers from what it has, saying so
  - Default: a
  - If wrong: questions that could have been answered in part get no answer
- U4: What may `homespeaker think` do?
  - Options: a) it has a terminal conversation of its own with memory, and no reminders; b) it writes into the owner's Telegram conversation, reminders included; c) it has its own conversation, and its reminders are sent to the owner
  - Default: a
  - If wrong: a reminder cannot be set or tried from the terminal
- U5: Must unfinished pending work be reported also after a crash or a power cut?
  - Options: a) only when the service is stopped in an orderly way; b) also after a crash, when the service next starts
  - Default: a
  - If wrong: after a crash a person waits for an answer that never comes
- U6: How long is a chat's memory kept?
  - Options: a) without end, long chats being summarized, with no command to clear it; b) deleted after 30 days without a message; c) without end, with a message that clears it
  - Default: a
  - If wrong: old chats stay on the disk and the person cannot start afresh
- U7: What should a chat remember of a run that failed or was stopped?
  - Options: a) nothing of it; b) the question, with a note that it was not finished
  - Default: b
  - If wrong: a later message refers to a question the person thought was forgotten

## Route

- Deliver: code
- Route: discovery
