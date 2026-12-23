# Hand-off: smart-agent

## Problem

The task adds `homespeaker brain`, a smart agent built with Deep Agents on a larger Claude model, asked only through its client, with memory, reminders, research, restricted voice questions, limits and cost records. A draft in `src/homespeaker/brain/` does not pass `make check` and departs from the documents as listed under Left to the plan. No file in `telegram/`, `gateway/`, `voice/` or `trams/`, and not `agent.py`, may change.

## Gaps closed

- G1: `docs/specs/brain.spec.md` (BRAIN-B1 to BRAIN-B15), criteria 1, 2 and 10
- G2: `docs/specs/reminders.spec.md` (REM-B1 to REM-B10), criterion 3
- G3: `docs/specs/brain-client.spec.md` (BASK-B1 to BASK-B9 and BASK-B13), criteria 4, 5, 6 and 9
- G4: `docs/specs/brain.spec.md` (BRAIN-B16 to BRAIN-B23), criterion 7
- G5: `docs/specs/brain-limits.spec.md` (BLIM-B1 to BLIM-B24), criterion 8
- G6: `docs/specs/brain-records.spec.md` (BREC-B5 to BREC-B8) and `docs/specs/telegram-bot.spec.md` (TGB-B12), criterion 11
- G7: `docs/specs/brain-service.spec.md` (BSVC-B1 to BSVC-B8), criterion 12
- G8: `docs/specs/brain-client.spec.md` (BASK-B10 to BASK-B12), criterion 14
- G9: `docs/specs/settings.spec.md` (CFG-B2)
- G10: `docs/specs/overview.spec.md` (SYS-B1, SYS-AC1 and the Purpose)
- G11: `docs/specs/telegram-bot.spec.md` (TGB-B10, TGB-B12, JRN-B9, JRN-B8) and `docs/specs/brain-records.spec.md` (BREC-B1 to BREC-B4), criterion 15
- G12: `docs/specs/telegram-bot.spec.md` (ALR-B1, ALR-B2)
- G13: no document; TGB-B18 and TGB-AC16 cover it
- G14: `docs/research/claude-sonnet-5-6-prices.rsrch.md`; the held price is JRN-B10, criterion 10
- G15: `docs/research/deep-agents-and-claude-api-behaviour.rsrch.md`
- G16: `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md`, with the largest cost of criterion 15
- G17: `docs/specs/brain-service.spec.md` (BSVC-B9), criterion 13

## Uncertainties closed

- U1: Answered: the task's "Out of scope" excludes any change in `telegram/` (`docs/tasks/smart-agent.task.md`, line 20), so option b holds. The agent that operates this run settled it from that section; the owner did not answer it. The new counts are recorded and one shared, tested sum outside `telegram/` prices journal entries completely (JRN-B9). The clause of criterion 15 about the spending alerts stays (TGB-B10, TGB-B10's full cost) and is not done until `telegram/watch.py` calls that sum.
- U2: Assumed: default a, the limits of BLIM-B1 to BLIM-B8 and BLIM-B11, with searches and page reads counted per research task and per voice question, as a direction of the agents that operate this run settled. If wrong: questions end as "could not finish" or wait too often, or the home spends more at once than wanted.
- U3: Settled after discovery by a direction of the agents that operate this run, not by the owner: neither option as written. The last request the limits allow closes the run and answers from what it has (BLIM-B9); "could not finish" is left for a run that cannot make even that request (BLIM-B10). If wrong: an answer in part is taken for a whole one.
- U4: Assumed: default a, a terminal conversation with memory and no reminders (BASK-B12, REM-B10). If wrong: a reminder cannot be set or tried from the terminal.
- U5: Assumed: default a, only an orderly stop is reported (BASK-B7, BASK-B13). If wrong: after a crash a person waits for an answer that never comes.
- U6: Assumed: default a, memory is kept without end and long conversations are summarized; no behaviour deletes it (BRAIN-B3, BRAIN-B5). If wrong: old chats stay on the disk and a person cannot start afresh.
- U7: Assumed: default b, the message and a note that it was not finished (BRAIN-B15). If wrong: a later message refers to a question the person thought was forgotten.

## Changed documents

- `docs/research/claude-sonnet-5-6-prices.rsrch.md`: new
- `docs/research/deep-agents-and-claude-api-behaviour.rsrch.md`: new
- `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md`: new
- `docs/specs/brain.spec.md`: new
- `docs/specs/brain-limits.spec.md`: new
- `docs/specs/brain-records.spec.md`: new
- `docs/specs/reminders.spec.md`: new
- `docs/specs/brain-client.spec.md`: new
- `docs/specs/brain-service.spec.md`: new
- `docs/specs/settings.spec.md`: CFG-B2
- `docs/specs/overview.spec.md`: Purpose, SYS-B1, SYS-AC1
- `docs/specs/telegram-bot.spec.md`: Purpose, TGB-B10, TGB-B12, TGB-AC11, new JRN-B9 to ALR-B2 and JRN-AC10 to TGB-B10's full cost

## Decisions

- U1: answered b, not by the owner: settled by the agent that operates this run from the task's "Out of scope"; `telegram/` untouched, as above.
- U2: default taken a: a text message 12 model requests outside research, 3 research tasks of at most 6, 300 seconds; a voice question 5 requests, 120 seconds; 4 searches and 3 page reads; 3 messages at once. The searches and page reads are counted per research task and per voice question.
- A direction of the agents that operate this run added, beside the limits above, a spending limit per message, a bound on the input of a request and no request to a model without a price. The numbers are chosen here: 1.06 and 0.34 dollars, a closing request included (changed after discovery), 50,000 and 16,000 input tokens, 8,000 and 4,000 output tokens, 5,000 and 2,500 tokens a page, one request of a message at a time (decision record).
- The person who coordinates this work accepted the bounds of 0.98 dollars as text and 0.30 by voice, with the exception that a PDF that is read is not cut, so page reading stays.
- U3: not the default: a closing request answers from what the run has (BLIM-B9), as above. Voice gets 2 searches and 2 page reads (BLIM-B5, BLIM-B6).
- U4: default taken a.
- U5: default taken a. After a crash or a power cut nobody is told of unfinished work.
- U6: default taken a.
- U7: default taken b.
- A model call of criterion 8 is any request to the model, continuations and summaries included.
- Both agents are built with `create_deep_agent`, narrowed (decision record): file tools hidden, no general-purpose sub-agent, no moving of large content into files, own middleware for every limit, `drop_block`, 5-minute cache.
- A recorded call's input tokens include cache reads and writes, as LangChain reports them (JRN-B8). A `pending` reply holds no calls; the agent journals what no caller records (BREC-B2, BREC-B4).
- A simple question must be cheap (agreed with the coordinator): no agent is offered the file tools, and instructions and tool descriptions stay short (decision record).

## Inferred behaviours

- BRAIN-B2 (English only): the draft's `src/homespeaker/brain/instructions.md` (line 15) and AGT-B6
- BRAIN-B5, BRAIN-B6: the task's notes from the draft, and research note Deep Agents F1 to F3
- BRAIN-B7: read in the draft, `src/homespeaker/brain/service.py` (lines 62-63, 101)
- BRAIN-B10: read in the draft, `src/homespeaker/brain/assistant.py` (lines 186-197)
- BRAIN-B13: read in the draft, `src/homespeaker/brain/assistant.py` (lines 240-249), and AGT-B35
- BRAIN-B14: AGT-B7
- BRAIN-B18: the interface's `earlier`; read in `src/homespeaker/brain/assistant.py` (lines 171-172)
- BRAIN-B21, BRAIN-B22: read in the draft, `src/homespeaker/brain/service.py` (lines 119-120)
- BLIM-B12 to BLIM-B15, BLIM-B22: a direction of the agents that operate this run, not the task's criteria
- BLIM-B16 to BLIM-B20: what makes the most of a message a known amount (decision record; research note Deep Agents F15, F16)
- BLIM-B21: follows from BLIM-B14 and BRAIN-B15, without which a long conversation could not be answered
- REM-B2, REM-B3: read in the draft, `src/homespeaker/brain/reminders.py` (lines 101-103)
- REM-B6: the isolation of criterion 1
- REM-B7 (10 seconds): the draft checks every 5 seconds, `src/homespeaker/brain/service.py` (lines 186-192)
- BASK-B2: read in the draft, `src/homespeaker/brain/server.py` (line 48)
- BASK-B3 (the text of a `pending` reply): read in the draft, `src/homespeaker/brain/service.py` (line 92)
- BASK-B11: AGT-B3 and `homespeaker say` in `src/homespeaker/cli.py`
- BASK-B13: agreed with the person who coordinates this work; read in the draft, which stores no pending run (`src/homespeaker/brain/service.py`, lines 125-145)
- BREC-B2: read in the draft, `src/homespeaker/brain/service.py` (line 92)
- BREC-B4 (the place, `terminal`): `src/homespeaker/journal.py` (lines 44-51) holds where a question was asked
- BSVC-B8 (the name `ENABLE_BRAIN`): the pattern of `scripts/lib/services.sh` (lines 41-48)
- ALR-B1: read in `src/homespeaker/telegram/watch.py` (lines 167-174)
- ALR-B2: read in `src/homespeaker/telegram/bot.py` (lines 195-196)

## Open questions

- The provider reads a request's earlier content again from its cache between tool uses (research note prices F10), which puts the largest cost at 1.06 dollars as text and 0.34 by voice, a few cents over the accepted 0.98 and 0.30. Options: a) keep the limits; b) lower the spending limits of BLIM-B12 and BLIM-B13 to 0.52 and 0.02 dollars, which would end most voice questions that search. Until answered: a

## Left to the plan

Not done within the task's scope:

- Criterion 15's alert clause (TGB-B10's full cost): `telegram/watch.py`, `cost` (lines 167-174), adds input and output tokens only, and the bot's own work changes it later, after both branches are merged. The code report names the shared cost function of JRN-B9 with its module and signature, so that the change there is one call, and lists the clause as not done. `telegram/bot.py` (lines 195-196) also warns for `SPEAKER_LLM_MODEL` only.

Before the cost figures are relied on:

- One real request that searched twice, with a key: compare what it billed with what it read (decision record A1)

Names the task fixes, which no spec states as classes or functions: `homespeaker.brain.client`, `Incoming`, `ask`, `Reply`, `Failure` (`docs/tasks/smart-agent.task.md`, lines 7-11).

Detail rows of the triage note:

- Reminders of an account removed from `TELEGRAM_ACCOUNTS`: the bot drops their messages (TGB-B18) (U8)
- How `earlier` is used for a `telegram` message, which has its own memory (U9)
- Trying summaries against the real API is a manual step with a key (U10, decision record A3)
- On which machine and load the memory of BSVC-B2 is measured (U11)
- At what length a conversation is shortened and how many messages stay (U12; the draft: 30,000 tokens, 10 messages)

A simple question stays cheap:

- A test pins the tool names each agent is offered: text (date and time, trams, the reminder tools, the researcher), researcher (web search, page reading), voice (BRAIN-B17); instructions and tool descriptions stay short

Where the draft departs from the documents:

- Its voice agent is offered the library's file tools (BRAIN-B17)
- A research task's call limit ends only the task, and a fourth task is only refused; a passed search limit is not noticed; continuations and summaries are not counted (BLIM-B3, BLIM-B9)
- It has no spending limit, no bound on what a request sends, lets research tasks' requests run at once, asks for 16,000 output tokens and 8,000 tokens a page for text and voice alike, and asks a model without a price (BLIM-B12 to BLIM-B22)
- It leaves the file middleware's moving of large content on: both of its limits have to be `None`, for every agent and sub-agent (research note F17)
- No cache counts, searches or tool calls of Anthropic's web tools are recorded; `ModelCall` and the journal's `Usage` need the fields, and lines without them must still be read, since invalid lines are skipped (JRN-B8, BREC-B6)
- `LANGSMITH_TRACING_V2` is not set, so an inherited `true` wins (BREC-B7)
- The thread id is the conversation's name, which the SQLite driver logs at DEBUG (BREC-B8, research note F11)
- A cancelled run has no trace and no journal entry, a run without a model call no trace, a voice question without owner replies with no `model_calls`, late work is journalled as `agent` (BREC-B1, BREC-B4, BREC-B5)
- A failed or stopped run leaves its partial messages in memory, and no note (BRAIN-B15)
- No `brain_model` setting, no `brain` and `think` commands in `cli.py`

Cases no criterion asks for:

- A crash or power cut leaves partial memory, no note and no journal entry; the next message must still be accepted by the API
- A reminder goes into memory after it leaves the store, in a background task: neither a crash nor a run of that conversation at the same time may leave the conversation unaware (REM-B9)
- The request under way when a run is cancelled or times out is billed but not recorded
- A blank `think` question (`ask` exits 2); a blank or very long message from a client
- How long the client waits for a reply without `wait_seconds`; `homespeaker brain` started twice or without its key
- A `pending` reply gives the bot or gateway an entry and the late work a second one, which TGB-B9 counts and TGB-AC15 does not expect
- A late result whose outbox write fails is lost; the draft quotes the question in front of it
- A reply in the owner's chat to a late voice answer finds no memory of it (BRAIN-B19)
- Memory and checkpoints grow without end (research note F12)
- The draft allows 50 reminders per conversation
- A trace that cannot be delivered must not fail the run, as AGT-B19 has it for the light agent
- A research task that fails by itself; a researcher's last reply that holds search blocks must give back its words only (BRAIN-B11)
- Whether the agent adds the links of web citations itself (BRAIN-B12 only asks the model)
- Removing the `brain` profile leaves reminders unsent until it runs again
- Every request that offers a web tool carries a cache marker, or its tool uses bill the whole request again (research note prices F10)
- A summary names a file the model cannot open (research note F18; decision record A2)
- How a request's input is counted before it is sent: the count endpoint refuses the web tools (research note Deep Agents F15), also for the blocks of a continuation
- The length at which a memory is shortened has to sit well below the bound of BLIM-B14, research reports included
- A message longer than that bound (only a local client can send one), and long `earlier` exchanges that put a voice question over BLIM-B15
- A voice answer cut at 4,000 output tokens fails the run (BRAIN-B13), so the thinking effort for voice matters; a research report can be cut at 8,000
- A warning at start when `SPEAKER_BRAIN_MODEL` has no held price (BLIM-B22), as ALR-B2 has it for the light agent
- What a run has spent needs the shared sum of JRN-B9 while the run works, before the next request
- The container needs `TELEGRAM_ACCOUNTS`, `SPEAKER_BRAIN_MODEL`, `SPEAKER_TIMEZONE`, `SPEAKER_LOG_LEVEL`, `SPEAKER_DATA_DIR` and `LANGFUSE_HOST`; `README.md`, `docs/setup-guide.md`, `CHANGELOG.md` and `.env.example` need the service and setting

## Reach

- `src/homespeaker/agent.py` (lines 64-75): `default_tools`, the time and tram tools the brain offers
- `src/homespeaker/tools.py` (lines 26-103): the registry that checks and runs them
- `src/homespeaker/outbox.py` (lines 25-60): late results and reminders go through it
- `src/homespeaker/journal.py` (lines 34-97): the entries and the counts of a call
- `src/homespeaker/records.py` (lines 13-20): `ModelCall`, used by the light agent and the bot too
- `src/homespeaker/tracing.py` (lines 51-92): sends a run's trace
- `src/homespeaker/telegram/watch.py` (lines 122-136, 167-174): the spending sum
- `src/homespeaker/telegram/bot.py` (lines 77-101, 132-145, 193-197): journals replies, sends the outbox, warns of a missing price
- `src/homespeaker/telegram/brain.py` (lines 22-49): the bot's stand-in for the interface, not to be changed
- `src/homespeaker/agent_evaluation.py` (line 28): the held prices, imported by the bot
- `src/homespeaker/evaluation/report.py` (lines 27-33): the type of a held price
- `src/homespeaker/gateway/control.py` (lines 15-36, 54-80): the socket folder and permissions to follow
- `docker-compose.yml` (lines 241-346): the services and secrets beside which `brain` goes
- `config/gateway/Dockerfile` (lines 17-28): installs the dependencies and runs as a user of its own
- `scripts/lib/services.sh` (lines 24-72, 119-127): volume, socket folder, secret names and start
- `tests/test_stack.py` (lines 15-42): expects the ten services
- `tests/test_gateway_compose.py` (lines 78-89, 137-157): which services hold secrets and are in the speaker's slice

## Reading list

- `docs/tasks/smart-agent.task.md` (lines 5-22): the fixed interface names, what the draft taught and what is out of scope
- `docs/specs/brain.spec.md` (BRAIN-B1 to BRAIN-B23): answers, memory, research and voice
- `docs/specs/brain-limits.spec.md` (BLIM-B1 to BLIM-B24): the limits, the spending limit and the bounds of a request
- `docs/specs/brain-records.spec.md` (BREC-B1 to BREC-B8): records, traces and logs
- `docs/specs/reminders.spec.md` (REM-B1 to REM-B10): reminders
- `docs/specs/brain-client.spec.md` (BASK-B1 to BASK-B13): client, pending, stop and `think`
- `docs/specs/brain-service.spec.md` (BSVC-B1 to BSVC-B9): the service and its scripts
- `docs/specs/telegram-bot.spec.md` (TGB-B10, TGB-B12, JRN-B9 to ALR-B2): journal and cost
- `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md` (Decision, Assumptions): how the harness is narrowed and what the figures rest on
- `docs/research/deep-agents-and-claude-api-behaviour.rsrch.md` (F1 to F18): what the libraries and the API do
- `docs/research/claude-sonnet-5-6-prices.rsrch.md` (F1 to F10): prices and how LangChain reports counts
- `src/homespeaker/evaluation/report.py` (lines 27-33): the type of a held price, which needs cache and search prices
- `src/homespeaker/brain/assistant.py` (lines 55-255): the graphs, tools and model settings
- `src/homespeaker/brain/service.py` (lines 51-240): runs, pending, late results, reminders and stop
- `src/homespeaker/brain/recorder.py` (lines 23-99): what a run records
- `src/homespeaker/brain/client.py` (lines 30-70): socket path, `ask` and the health check
- `src/homespeaker/brain/server.py` (lines 22-60): the socket and a lost caller
- `src/homespeaker/brain/reminders.py` (lines 23-125): the store and the tools
- `src/homespeaker/brain/messages.py` (lines 19-98): the interface types
- `src/homespeaker/journal.py` (lines 34-97): entry fields to extend
- `src/homespeaker/records.py` (lines 13-20): the fields of a model call
- `src/homespeaker/agent_evaluation.py` (line 28): the price list
- `src/homespeaker/cli.py` (lines 300-342): where `brain` and `think` are added
- `docker-compose.yml` (lines 295-346): the bot's service as the pattern, and the secrets
- `config/gateway/Dockerfile` (lines 17-28): the image
- `scripts/lib/services.sh` (lines 41-72, 119-127): the switch and what it creates
- `tests/test_stack.py` (lines 15-42): the set of services to extend
- `tests/test_gateway_compose.py` (lines 137-175): the tests of secrets and service settings
