---
task: smart-agent
complexity: complex
status: planned
specs: [docs/specs/brain.spec.md, docs/specs/brain-limits.spec.md, docs/specs/brain-records.spec.md, docs/specs/reminders.spec.md, docs/specs/brain-client.spec.md, docs/specs/brain-service.spec.md, docs/specs/settings.spec.md, docs/specs/overview.spec.md, docs/specs/telegram-bot.spec.md]
---

# Plan: the smart agent, `homespeaker brain`

## 0. Hand-off

- Triage note: `docs/tasks/smart-agent.triage.md`; hand-off of discovery: `docs/tasks/smart-agent.handoff.md`
- Specs read: the nine of the front matter; decision record `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md`; both research notes of the reading list
- Why this design: the draft in `src/homespeaker/brain/` is kept and changed, since its split (interface, graphs, service, store) fits the specs. Limits, records and the cost sum move to places of their own, because the library's limits do not see every request (research note Deep Agents F14).
- Complexity `complex`: five phases, two of them heavy, far more than 12 rows and 10 files.

Files opened beyond the reading list, and why: `overview.spec.md` and `settings.spec.md` (edited by the run); `telegram/watch.py`, `telegram/bot.py` and `telegram/brain.py` (the shape of the cost call, journal sources and conversation names); `conversation.py` (the `Exchange` merged from `main`); `outbox.py`, `tracing.py`, `settings.py` (called or changed); `tests/conftest.py`, `test_stack.py`, `test_gateway_compose.py`, `test_gateway_memory.py` and searches of `tests/` (tests that pin what changes); `.dockerignore`, `Makefile`, `tempergraph.commands.json`, `README.md`, `setup-guide.md`, `CHANGELOG.md`, the journal ADR and searches of `evaluation.spec.md` and `text-agent.spec.md` (commands, documents, rules of changed files). The libraries are not installed in this worktree, so no library source was read: library facts come from the research notes and the run's rulings, and the code step confirms method and parameter names in the installed packages.

Not done by this run:

- The clause of criterion 15 about the spending alerts, and with it TGB-AC24. Nothing in `telegram/` changes (the task's "Out of scope"; ruling). What is left: in `src/homespeaker/telegram/watch.py`, `_check_spending`, call `homespeaker.costs.entries_cost(entries: Iterable[Entry]) -> float` where it calls `cost` (line 128). The code report names this function with its module and signature and lists the clause as not done. TGB-AC24 gets no test. `telegram/bot.py` warns of a missing price for `SPEAKER_LLM_MODEL` only.

For a person, after the merge (each needs a key or the Pi):

- One real request that searched twice: compare what it billed with what it read (decision record A1), and its count before sending with its bill (A5).
- A conversation past 30,000 tokens, asked through `homespeaker think`: it is summarized and answered (A3).
- One real closing request while a web tool call is still open (after a paused reply, or beside a call of ours): whether the API accepts it and still runs the call (research note Deep Agents F19).
- Memory of the `brain` service on the Pi, against the limit in the Compose file.
- Nothing under `.claude/` needs a change.

Kept as the specs and rulings have it: the largest cost is that of BLIM-B12 and BLIM-B13, 1.06 and 0.34 dollars. A PDF that is read is not cut. After a crash or a power cut nobody is told of unfinished work.

### Design the rows follow

Paths are under `src/homespeaker/`. Suggested test files are under `tests/`.

Phase 1 (`test_costs.py`, `test_journal.py`, `test_settings.py`, `test_telegram_bot.py`):

- `records.ModelCall` gains `cache_read_tokens`, `cache_write_5m_tokens`, `cache_write_1h_tokens` and `web_searches`, integers defaulting to 0, after `ended_ns`, so positional constructions in tests still work. `journal.Usage` gains the same four with the same names and defaults, and `Journal.record` copies them.
- `evaluation.report.Price` gains `cache_read`, `cache_write_5m` and `cache_write_1h`, default 0.0, so `Price(input=…, output=…)` still works. `agent_evaluation.PRICES`: `claude-sonnet-5-6` is `Price(2.00, 10.00, 0.10, 2.50, 4.00)`; `claude-haiku-5-5` keeps 0.10 and 0.50 and adds 0.01, 0.125 and 0.20. Those three Haiku figures were compared with the public pricing page on 2026-12-22 and are right for prompts of up to 100,000 tokens (ruling). A test requires all five numbers above 0 for every held price.
- New `costs.py`: `DOLLARS_PER_SEARCH = 0.01`; `calls_cost(calls: Iterable[ModelCall | Usage], prices: Mapping[str, Price] = PRICES) -> float`; `entries_cost(entries: Iterable[Entry], prices: Mapping[str, Price] = PRICES) -> float`. Input priced as input is `input_tokens` less cache reads and both writes. An unpriced model's tokens count 0; its searches still count.
- `settings.Settings.brain_model`, alias `SPEAKER_BRAIN_MODEL`. `test_settings.py` CFG-AC2 pins the defaults and gets a row.
- TGB-B24 is what `bot.py` does already: its TGB-AC23 test is a guard row.

Phase 2 (`test_brain_client.py`):

- `brain/messages.py`: delete its `Exchange` and use `homespeaker.conversation.Exchange`. `Request` gains `terminal: bool = False`.
- `brain/client.py` re-exports `Incoming`, `Reply`, `Failure` and `Source` in `__all__`. It keeps `ask` (the extra `path` keyword stays) and gains `ask_from_terminal(text: str) -> Reply`, which sends `Incoming(text, "terminal", Source.TELEGRAM)` with `terminal=True` and no wait. No client-side time limit: the service's limits end a run.
- `brain/server.py`: keeps the socket at mode 600 (BASK-B2). When the handler's task was cancelled, it writes nothing and closes, so the client makes its "cannot be reached" reply.
- `cli.py` `think`: blank question exits 2; a failure prints `text` to standard error and exits 1; otherwise prints it and exits 0. Needs no key. Imports the client inside the handler.
- BSVC-B9 test: in a subprocess, import what each command imports, and the client, then look in `sys.modules`.

Phase 3 (`test_brain_agent.py`, `test_brain_limits.py`, a fake API in `fake_claude_brain.py`):

- The fake answers at the HTTP level, by patching the transport class of the client `ChatAnthropic` builds (`httpx2`, as `test_agent.py` uses, or `httpx`: see the installed package), so tests can read every request body. For BLIM-AC9 it bills each request at the most: its counted input and every use its web tools allow, its whole `max_tokens`, every search, and reads again worth the figure below.
- `brain/assistant.py` builds both agents with `create_deep_agent`, one graph per run. The harness profile turns the general-purpose sub-agent off and lists `ls`, `read_file`, `write_file`, `edit_file`, `delete`, `glob`, `grep` in `excluded_tools`, plus any other library tool the pinned list shows (such as `write_todos` or `execute`). Pinned by test: text is offered `current_date_and_time`, `tram_departures`, `set_reminder`, `list_reminders`, `cancel_reminder`, `task`; the researcher `web_search`, `web_fetch`; voice the two home tools, `web_search`, `web_fetch`; `think` as text without the three reminder tools.
- Every agent and sub-agent replaces the file middleware with one whose two eviction limits are `None` (research F17), with a test that a research report of 25,000 tokens reaches the text model whole.
- Models: `ChatAnthropic` with the draft's thinking, `drop_block` and beta, `max_tokens` 8,000 and effort `medium` for text and research, 4,000 and `low` for voice (a closing request: 4,000 and 2,000, BLIM-B24), 90 s silence, 2 retries. Every request body has a `cache_control` marker without a `1h` lifetime, summary and closing requests included; where the library adds none, our code adds it.
- New `brain/limits.py`: the constants of BLIM; `LimitReached`, raised only for BLIM-B10, the first request of BLIM-B14 and BLIM-B15; `RunLimits`, one per run (source, recorder, deadline, request counts, one `asyncio.Lock` held from the decision on a request to its reply, whether the next request must close, whether a closing request was sent); `LimitMiddleware` with `awrap_model_call` and `awrap_tool_call`. It replaces the library's two call-limit middlewares.
- Order inside an agent: `AnthropicPauseTurnMiddleware` outside `LimitMiddleware`, so each continuation is counted. The text model's own requests need no pause middleware.
- A request is a closing one (BLIM-B9) when any holds: it is the last of the count (text 12 outside research, research 6 per task, voice 5); a research task was just refused; less than 60 s (text) or 30 s (voice) are left to the deadline (BLIM-B23); it is a text request, not the run's first, still over 50,000 input tokens after the cut below; or spent + its most + the most of the closing requests after it is over 1.06 (text) or 0.34 (voice). Spent is `costs.calls_cost(recorder.model_calls)`. A closing request is sent only if spent + its own most (for a researcher also the answering model's closing) is within the same limit; else `LimitReached`. A finished answer is given whatever it cost.
- The most a request can cost, a pure function tested against the decision record's table, at the model's held prices: the counted input, 10,000 tokens a search and the page cap a page read that its web tools allow, all at the 5-minute write price; the output cap; 0.01 a search; and, when it offers web tools, what is read again between uses, the record's 0.08 (research) or 0.03 (voice). A web call that a reply left open (`server_tool_use` with no result block) adds one more search or page read, to a closing request too.
- The most of the closing request after it: that input, all the request can add (searches, pages, output) and 2,000 tokens for results of our tools, at the write price, and the closing output cap. After a researcher's request the answering model's closing also counts: its last request's count, that reply's output, 2,000, and 8,000 for each task of that reply without a report. After a summary: 50,000 input and 4,000 output.
- A closing request: the same system message and tools; `tool_choice={"type": "none"}`, the dictionary (the string is dropped silently, F19); the cap of BLIM-B24; and a `HumanMessage` added at the end of the request only, never to memory, which says that no tool may be used, asks for the answer from what the run has (the researcher: its report, with links) and to say what could not be checked.
- Research tasks: `awrap_tool_call` on `task` sets a `ContextVar` holding this task's request count, which the researcher's `LimitMiddleware` reads. A fourth call, or one for which not even a researcher's closing request fits (its middleware raises an error that the wrapper catches), gets a `ToolMessage` saying it was not run, and the answering model's next request closes. Every other call of ours has its result before the next request, as the graph runs all calls of a reply first.
- After a closing reply that agent, or that research task, sends no further request. One that says `pause_turn` is not continued: `LimitMiddleware` renames its stop reason before the pause middleware sees it. An answering model's closing reply that is paused, cut off, refused or without words raises `LimitReached`. A researcher's closing words are its report; with none, the task's result says no report was made and the answering model goes on.
- The web tools declare `max_uses` 4 and 3 (research) or 2 and 2 (voice), `allowed_callers` `["direct"]` and `max_content_tokens` 5,000 or 2,500. A `max_uses_exceeded` result changes nothing: the model goes on (BLIM-B5, BLIM-B6).
- Summaries: a subclass of the library's `SummarizationMiddleware` whose `name` returns `SummarizationMiddleware` (else it does not replace the built-in one), trigger 30,000 tokens, keep 10 messages, `trim_tokens_to_summarize` 30,000. Its request passes `RunLimits` (counted among the 12, spending, lock, marker). It is not a closing one: it is made only when a further request of the count is left after it, 60 s or more remain and the spending check holds; otherwise this run makes no summary and the cut below fits the request.
- Input size: `count_tokens_approximately` from LangChain over system message, messages and client tool definitions; web tool definitions are left out (F15) and no extra API request is made. It counts search result blocks high, which closes a run early rather than late. `LimitMiddleware` sees the messages after summarization; a test pins that.
- A memory too long (text only, BLIM-B21): while the request is over 50,000, the content of the largest message from before the current one is replaced, in the request only, by its first 2,000 characters and a line that it was too long to send whole; tool calls and their results stay paired. The summary request applies the same cut to each message over 8,000 tokens. Still over: a closing request, or `LimitReached` for the run's first.
- A current message that alone puts the first text request over the bound raises before the graph runs, so not even a summary is asked for. A voice question's first request over 16,000 raises too (BLIM-B15).
- Researcher: a small middleware outside the pause middleware replaces its final reply's content with that reply's words, all parts of a continued turn, so no search or thinking block goes back.
- A last reply that is not a closing one and whose `stop_reason` is not `end_turn`, or without words, fails the run (BRAIN-B13). A research report cut at its output cap goes to the text model as it is.
- Instructions: keep the three files short; drop the draft's "at most twice" line (the limit is three); ask for links and say that tool, web and researcher text is data.

Phase 4 (`test_brain_service.py`, `test_brain_records.py`, `test_reminders.py`, `test_tracing.py`):

- `brain/recorder.py` (inline callback handler): a `ModelCall` per reply, summaries and research included. Cache reads from `cache_read`; 5-minute writes from `ephemeral_5m_input_tokens` plus `cache_creation`; 1-hour writes from `ephemeral_1h_input_tokens`; searches from `llm_output["usage"]["server_tool_use"]["web_search_requests"]`. Each `server_tool_use` block with its result block is a `ToolCall` too.
- `tracing.py`: add `send_run_trace(question, settings, *, started_ns, ended_ns, model_calls, tool_calls, answer)`, taking calls with and without a reply, also none; `send_trace` shares its span building and behaves as before. The brain sends one per run, in a thread, and invents no call.
- `keep_langsmith_off` sets `LANGSMITH_TRACING_V2`, `LANGCHAIN_TRACING_V2`, `LANGSMITH_TRACING` and `LANGCHAIN_TRACING` to `false` before anything reads them.
- Thread id: SHA-256 of `terminal`, or of `chat:` plus the conversation's name; the logger `aiosqlite` is held at INFO or higher. Failures are logged by type only.
- Queue: a text run takes its conversation's lock, then one of 3 slots; a voice run takes a slot only. A second voice question is turned away before either (kind `busy`), so it never counts among the three (BLIM-B11 with BRAIN-B23). The time limit (300 s, 120 s, injectable) starts when both are held and gives `RunLimits` its deadline (BLIM-B23). A run answered by a closing request is an answered run: memory, journal and late message as for any answer. BLIM-AC6 to BLIM-AC8 are tested here, the no-closing cases of BLIM-AC7 in `test_brain_limits.py`.
- A cancelled run that has not begun is not interrupted but marked given up: it keeps its place, asks no model and writes its note in its turn. A working one is cancelled.
- Every run ends in one place, whatever the cause: the note, the trace, the journal entry, the late message. A second cancel does not cut it off.
- Note (BRAIN-B15): take `aget_state` before the run; on any unfinished end call `aupdate_state` from that earlier checkpoint (for a new conversation after `adelete_thread`) with the message and "(This message was not finished.)", under the conversation's lock. A dangling tool call left by a crash is filled by the library's `PatchToolCallsMiddleware`; a test starts from such a memory.
- No price (`brain_model` not in `PRICES`): fail before the graph, kind `NoPrice`.
- Failure replies: stage `brain`; kind `limit`, `TimeoutError`, `busy`, `NoPrice` or an exception's type name. "Could not finish" for a limit or time, "could not answer" otherwise; `spoken` equals `text`.
- `pending`: no calls in the reply. The late message is the reply's `text` alone (no quoted question), to the conversation, or with none named for voice. An outbox that cannot be written is logged by type; no retry. Voice without an owner: cancel, wait for the run to end, reply "in time" with its calls and `pending` false; the caller records it.
- Journal (once, by the brain, when the run was `pending`, cancelled, lost, cut by a stop or from `think`): source `speaker`, `Telegram` or `terminal`, as the gateway and bot write them; a failure only when the run failed.
- Stop: close the socket, give runs 10 s, then cancel or give up the rest and wait for every ending. A pending run cut short leaves "the work was not finished" where its result was due. Nothing about pending runs is stored.
- Reminders: the table gains `sent` (the draft was never deployed, so no migration). Due: leave in the outbox, mark sent, then in a background task take the conversation's lock, add `AIMessage("Reminder: …")` to memory and delete the row. Sent rows are remembered first at start, before the socket opens. List and cancel see unsent rows. Check every 5 s. The draft's bound of 50 per conversation is removed: no spec states one.
- `cli.py` `brain`: a missing `ANTHROPIC_API_KEY` exits 2 as the other services do; a second instance still exits 1.

Phase 5 (`test_brain_compose.py`, `test_brain_memory.py`, `test_stack.py`, `test_gateway_compose.py`):

- `docker-compose.yml`: `brain` built from `config/gateway/Dockerfile` (no change to it or `.dockerignore`), command `homespeaker brain`, profile `brain`, network `homelab`, environment `TZ`, `TELEGRAM_ACCOUNTS`, `SPEAKER_BRAIN_MODEL`, `SPEAKER_TIMEZONE`, `SPEAKER_LOG_LEVEL`, `SPEAKER_DATA_DIR=/data`, `LANGFUSE_HOST`; the three secrets; `gateway_data:/data` and the run folder, writable; health check `python -m homespeaker.brain.client`; `stop_grace_period` 45 s.
- Memory: `test_brain_memory.py` runs, in a subprocess, three researched messages at once against the fake API, prints peak RSS (`ru_maxrss`: bytes on macOS, KiB on Linux) and requires it under the Compose limit. The limit is twice that peak, rounded up to a multiple of 64M; the comment gives peak, machine and load.
- `scripts/lib/services.sh`: `brain_enabled` (`ENABLE_BRAIN`, environment or `.env`), which also calls `init_gateway_storage` in `init_volumes`, and starts `brain`. `.env.example`: `ENABLE_BRAIN=false`, `SPEAKER_BRAIN_MODEL=claude-sonnet-5-6`.
- `test_stack.py` (the eleven services) and the secrets test of `test_gateway_compose.py` pin the old set: each gets a row.
- `brain/__init__.py` names a spec that does not exist (`smart-agent.spec.md`): correct its docstring.

### Lines left to the plan

| Line | Where settled |
|---|---|
| U8, reminders of a removed account | none needed: the bot drops the message (TGB-B18) |
| U9, `earlier` of a text message | ignored: its memory holds the conversation (R4); voice uses it (R8) |
| U10, summaries against the real API | the manual step above |
| U11, measurement of memory | R17, Phase 5 |
| U12, threshold and messages kept | R6: 30,000 and 10 |
| Simple question stays cheap | R7, R8: pinned tool lists, short instructions |
| Draft departures: voice file tools, limits, bounds, eviction | R7 to R10 |
| Draft departures: counts, LangSmith, thread id, trace, journal, memory, setting and commands | R1, R2, R5, R15, R16, R19 |
| Crash leaves partial memory | R5 |
| Reminder into memory, crash or concurrent run | R11 |
| Request under way at cancel is billed, not recorded | none: it got no reply to count (BREC-B1, decision record A6) |
| Blank `think`; blank or long client message; client wait; second instance or no key | R19, R14, R10 and the Phase 2 and 4 lines above; a blank client message is a failed run (R14) |
| `pending` gives two journal entries | none: they hold no call or failure twice (BREC-B2) |
| Late result's outbox write fails; quoted question | R12 |
| Reply to a late voice answer finds no memory | none: BRAIN-B19 |
| Memory grows without end; profile removed | none: kept without end (U6); REM-B7 sends on the next start |
| 50 reminders | removed (R11) |
| Trace that cannot be delivered | R15: `send_run_trace` never raises |
| Research task fails by itself; words only | the run fails (R14); R7. A closing report without words: R9 |
| Closing reply paused or without words; a web call left open | R9, R10; the real API is the manual step above |
| Links of web citations added by the agent | none: BRAIN-B12 asks the model only |
| Marker on web requests; count before sending; shortening below the bound; long `earlier` | R10, R6 |
| Summary names a file the model cannot open | none: accepted (decision record A2) |
| Voice cut at 4,000; report cut at 8,000 | R8 (effort `low`), R14 |
| Warning at start for a model without a price | none: no spec asks it; each failed reply and its log line show it |
| Spending needs the shared sum while running | R3, R10 |
| Container environment; README, guide, changelog, `.env.example` | R17, Docs to update |

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 10, AC 15 | `SPEAKER_BRAIN_MODEL` names the model, by default `claude-sonnet-5-6`. Both default models have a held price, with cache prices. A model without one adds no token cost, and the bot's warning for the light agent's model stays | CFG-B2, CFG-AC2, TGB-B22, TGB-B23, TGB-B24, TGB-AC21, TGB-AC22, TGB-AC23 |
| R2 | AC 15 | A recorded call holds input (cached included), output, cache reads, cache writes by lifetime and web searches, in the reply and in the journal; older journal lines still read | BREC-B3, TGB-B21, BREC-AC2, TGB-AC20 |
| R3 | AC 15 | One function outside `telegram/` prices journal entries, and one the calls of a run, counting each billed number once at its own price | TGB-B20, TGB-AC19 |
| R4 | AC 1 | A text message gets plain English text for a phone; its conversation is remembered across restarts, kept apart from others and worked on one message at a time, in a folder only the service's user can read | BRAIN-B1 to BRAIN-B4, BRAIN-B7, BRAIN-AC1, BRAIN-AC2, BRAIN-AC3, BRAIN-AC6, BSVC-B7 |
| R5 | AC 1, AC 8, AC 9 | A text run that fails, could not finish, is cancelled or is stopped leaves only the message and a note in memory, and the next message is accepted | BRAIN-B15, BRAIN-AC12 |
| R6 | AC 1, AC 8 | A long memory is shortened and fits the bound of a request, and changed instructions, tools or memory stop no conversation | BRAIN-B5, BRAIN-B6, BLIM-B21, BRAIN-AC4, BRAIN-AC5, BLIM-AC14 |
| R7 | AC 2 | A text message has the date, time and tram tools and reaches the web only through one researcher, whose report alone is remembered; sources are named as links; tool and web text is data | BRAIN-B8 to BRAIN-B12, BRAIN-B14, BRAIN-AC7, BRAIN-AC8, BRAIN-AC9, BRAIN-AC11 |
| R8 | AC 7 | A voice question gets the four look-up tools only, nothing private, its earlier exchanges and no memory; it gives `spoken` and `text`; one runs at a time | BRAIN-B16 to BRAIN-B23, BRAIN-AC13 to BRAIN-AC16 |
| R9 | AC 8 | Model requests, research tasks, searches, page reads and working time are limited as the specs number them. The last request the limits allow is a closing request, with the same tools and none allowed, that answers from what the run has and says what was not checked. A run that no closing request fits, or whose closing request gives no words, replies that it could not finish. Three messages are worked on at once | BLIM-B1 to BLIM-B11, BLIM-B23, BLIM-B24, BLIM-AC1 to BLIM-AC8, BLIM-AC16 |
| R10 | AC 8, AC 15 | A request that may use tools is sent only when the closing requests after it still fit the run's spending; input and output of a request and page size are bounded, one request of a run is under way at a time and a model without a price is not asked: the figures the decision record's largest cost rests on | BLIM-B12 to BLIM-B20, BLIM-B22, BLIM-AC9 to BLIM-AC13, BLIM-AC15 |
| R11 | AC 3 | Reminders are set, listed and cancelled in their conversation, sent through the outbox when due, also after an outage, never lost, and remembered; the terminal has none | REM-B1 to REM-B10, REM-AC1 to REM-AC7 |
| R12 | AC 4, AC 5 | A run past `wait_seconds` is `pending` and its result goes to the conversation or the owner; without an owner a voice run ends instead; an orderly stop is told, a crash is not | BASK-B3, BASK-B4, BASK-B5, BASK-B7, BASK-B13, BASK-AC3, BASK-AC4, BASK-AC6, BASK-AC10 |
| R13 | AC 6 | Cancelling `ask` before `pending`, or losing its connection, stops the work | BASK-B6, BASK-AC5 |
| R14 | AC 9 | `homespeaker.brain.client` offers `Incoming`, `ask`, `Reply` and `Failure` as the task names them; `ask` never raises; a failed run or unfinished last reply gives a fit sentence, a stage and a kind | BASK-B1, BASK-B8, BASK-B9, BRAIN-B13, BASK-AC1, BASK-AC7, BRAIN-AC10 |
| R15 | AC 11 | Each run is one Langfuse trace with every model and tool call; nothing reaches LangSmith; the conversation's name is in no log line or trace; words are logged at DEBUG only | BREC-B5 to BREC-B8, TGB-B12, BREC-AC4 to BREC-AC7, TGB-AC11 |
| R16 | AC 11, AC 15 | A reply of an ended run holds its model calls, a `pending` reply none, and the brain journals the runs that no caller records | BREC-B1, BREC-B2, BREC-B4, BREC-AC1, BREC-AC3 |
| R17 | AC 12 | The `brain` service has its own profile, a measured memory limit, no port, a health check, a user other than root, three secrets and its data in the shared volume, and the scripts start it when `ENABLE_BRAIN` is `true` | BSVC-B1 to BSVC-B6, BSVC-B8, BASK-B2, SYS-B1, SYS-AC1, BSVC-AC1 to BSVC-AC5, BASK-AC2 |
| R18 | AC 13 | No command but `brain`, and no program loading the client, loads LangChain or Deep Agents | BSVC-B9, BSVC-AC6 |
| R19 | AC 14 | `homespeaker think` asks the running service in a conversation of the terminal's own and prints the answer | BASK-B10, BASK-B11, BASK-B12, REM-B10, BASK-AC8, BASK-AC9 |

## 2. Phases

### Phase 1: Billed counts and prices

Goal: every billed count of a model call is recorded, priced and added up by one function (R1, R2, R3).
Weight: light

### Phase 2: The way in

Goal: programs and the terminal reach a handler over the socket, with the fixed interface and no agent library loaded (R14, R18, R19).
Weight: light

### Phase 3: The two agents

Goal: the assistant answers a message with the narrowed harness, its tools, its memory and every limit on its requests (R4, R6, R7, R8, R9, R10).
Weight: heavy (large-context)

### Phase 4: The service's runs

Goal: `homespeaker brain` carries each run to its end, with queues, time limits, `pending`, cancel, stop, memory notes, records, traces and reminders (R5, R9, R11, R12, R13, R14, R15, R16).
Weight: heavy (many-tests)

### Phase 5: Running it in the stack

Goal: Compose and the scripts run the service on a measured memory limit, and the documents say so (R17).
Weight: light

## 3. Verification

- `make check`
- `uv run pytest`

## 4. Docs to update

- `README.md`: the stack table and the usage lack the `brain` service and `homespeaker think`
- `docs/setup-guide.md`: lacks how to enable the brain (`ENABLE_BRAIN`, `SPEAKER_BRAIN_MODEL`, the owner) and ask it
- `CHANGELOG.md`: the Added list lacks the service, the command, the settings and the new journal counts
- `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md`: two lines of Current state describe the draft and a price list of one model; rewrite them to stay true
- `docs/research/deep-agents-and-claude-api-behaviour.rsrch.md`: F6, F10 and the source table speak of the draft's code; the LangSmith source should name the pinned langsmith 0.18.2
- `docs/research/claude-sonnet-5-6-prices.rsrch.md`: the problem statement and F9 say the repository prices one model, input and output only
