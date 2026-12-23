---
task: smart-agent
complexity: complex
status: completed
specs: [docs/specs/brain.spec.md, docs/specs/brain-limits.spec.md, docs/specs/brain-records.spec.md, docs/specs/reminders.spec.md, docs/specs/brain-client.spec.md, docs/specs/brain-service.spec.md, docs/specs/settings.spec.md, docs/specs/overview.spec.md, docs/specs/telegram-bot.spec.md]
---

# Plan: the smart agent, `homespeaker brain`

## 0. Hand-off

- Triage note: `docs/tasks/smart-agent.triage.md`; hand-off of discovery: `docs/tasks/smart-agent.handoff.md`
- Specs read: the nine of the front matter; decision record `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md`; both research notes of the reading list
- Why this design: the draft in `src/homespeaker/brain/` is kept and changed, since its split (interface, graphs, service, store) fits the specs. Limits, records and the cost sum move to places of their own, because the library's limits do not see every request (research note Deep Agents F14).
- Complexity `complex`: seven phases, two of them heavy, far more than 12 rows and 10 files.
- Phases 1 to 5 are built. Phases 6 and 7 are the round of fixes after the review: the specs already state the behaviour (BLIM-B9, BLIM-B25, BRAIN-B24, REM-B11), and the design is under "Fixes after the review".
- A row of Phases 1 to 5 with an empty Completed cell is built too: its file changed after it was marked, so the mark no longer holds. It asks for no new work beyond Phases 6 and 7: check it against the file and mark it.

Files opened beyond the reading list, and why: `overview.spec.md` and `settings.spec.md` (edited by the run); `telegram/watch.py`, `telegram/bot.py` and `telegram/brain.py` (the shape of the cost call, journal sources and conversation names); `conversation.py` (the `Exchange` merged from `main`); `outbox.py`, `tracing.py`, `settings.py` (called or changed); `tests/conftest.py`, `test_stack.py`, `test_gateway_compose.py`, `test_gateway_memory.py` and searches of `tests/` (tests that pin what changes); `.dockerignore`, `Makefile`, `tempergraph.commands.json`, `README.md`, `setup-guide.md`, `CHANGELOG.md`, the journal ADR and searches of `evaluation.spec.md` and `text-agent.spec.md` (commands, documents, rules of changed files). The libraries are not installed in this worktree, so no library source was read: library facts come from the research notes and the run's rulings, and the code step confirms method and parameter names in the installed packages.

Files opened for the fixes, and why: the review and the code report (the findings and what the tests pin); `brain/limits.py`, `service.py`, `assistant.py`, `reminders.py`, `recorder.py`, `messages.py` and `tools.py` (the code the fixes change, and how a tool's schema is made); `tests/fake_claude_brain.py`, `test_brain_limits.py`, `test_reminders.py`, `test_brain_service.py` and searches of the other tests (assertions the fixes would break).

Not done by this run:

- The clause of criterion 15 about the spending alerts, and with it TGB-B10's full cost. Nothing in `telegram/` changes (the task's "Out of scope"; ruling). What is left: in `src/homespeaker/telegram/watch.py`, `_check_spending`, call `homespeaker.costs.entries_cost(entries: Iterable[Entry]) -> float` where it calls `cost` (line 128). The code report names this function with its module and signature and lists the clause as not done. TGB-B10's full cost gets no test. `telegram/bot.py` warns of a missing price for `SPEAKER_LLM_MODEL` only. Finding 1 of the review is this open clause: by the ruling it does not block and sends no step back.

For a person, after the merge (each needs a key or the Pi):

- One real request that searched twice: compare what it billed with what it read (decision record A1), and its count before sending with its bill (A5).
- A conversation past 30,000 tokens, asked through `homespeaker think`: it is summarized and answered (A3).
- One real closing request behind a paused reply with an open web call: the API was tried only with such a call beside a tool of ours (research note Deep Agents F19).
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
- ALR-B2 is what `bot.py` does already: its ALR-AC3 test is a guard row.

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
- A closing request: the same system message and tools; `tool_choice={"type": "none"}`, the dictionary (the string is dropped silently, F19); the cap of BLIM-B24; and a `HumanMessage` added at the end of the request only, never to memory, which says that no tool may be used, asks for the answer from what the run has (the researcher: its report, with links) and to say what could not be checked. Behind a reply with an open web call no message is added (see "Fixes after the review").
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

### Fixes after the review (Phases 6 and 7)

Findings of the review: 1 is the open clause above; 2 is settled by R20, 3 by R21, 5 by R22; 4 (a PDF is not cut) and 6 (the source of constraint C4) stay as the rulings accept them, and nothing changes for them. R23 comes from the trial with the real API. `agent.py`, `voice/`, `gateway/`, `trams/`, `telegram/` and what a trace shows stay untouched. Each new test has its criterion id in the comment line directly above `def test_`.

Phase 6 (`tests/fake_claude_brain.py`, `tests/test_brain_limits.py`):

- `brain/limits.py`, `LimitMiddleware._send`: when a closing request is due and `_open_web_calls(messages)` finds a search or a page read, add no `HumanMessage`. `tool_choice={"type": "none"}`, the cap and the spending check stay, computed on the messages as sent, with the open use counted as now. The request then ends with the paused reply, or with the results of our own tools. This holds for the text model, the voice model, the researcher and a paused reply.
- The stand-in: `FakeClaude` refuses, before its script, with status 400 and `invalid_request_error`, a body in which a user message holding anything but `tool_result` blocks (a plain string too) stands behind a `server_tool_use` block whose result block (`tool_use_id`) has not come before that message, whatever `tool_choice` says. The refused body is still kept in `bodies`. Every test file that uses the fake runs against this; `test_a_web_call_left_open_counts_as_one_more_use` needs no change and passes only with the fix.
- BLIM-AC17 cases: an open search beside a call of ours (the closing request's last message holds tool results only); a paused reply with an open search (voice) and one with an open page read (researcher), where the request ends with that reply; the run is answered; the stand-in refuses a text block behind an open call.
- `brain/recorder.py`: `RunRecorder.answered_at_limit: bool = False`. `LimitMiddleware` sets it after the closing reply of the answering model (text or voice) passed `_check_closing_reply`, never for a researcher's.
- `brain/service.py`: `AT_LIMIT = "A limit was reached, so this answer may be incomplete."`. In `_reply`, only for a run with an answer and the flag set: `text` gets an empty line and `AT_LIMIT`; for voice `spoken` gets a full stop if it ends with none of `.!?`, a space and `AT_LIMIT`. A text message's `spoken` stays empty. The late message is `text`, so it holds the sentence; the trace keeps the model's words; memory is written by the graph and never holds it.
- BLIM-AC18 cases, asked through the service: a text and a voice reply of a closing request hold the sentence; a run that reached no limit does not, also one whose researcher alone closed; the next request of the conversation does not hold it.
- Pinned today: `test_a_summary_counts_among_the_twelve_requests` in `tests/test_brain_limits.py` compares the closing reply's `text` with the model's words; it expects the words, an empty line and the sentence.

Phase 7 (`tests/test_brain_service.py`, `tests/test_reminders.py`):

- `brain/reminders.py`: `set_reminder(text: str, at: datetime | None = None, in_minutes: int | None = None)`. Unless exactly one of the two is given it raises `ValueError` with a sentence that says to give `at` or `in_minutes`. `now()` is read once; `due` is that moment plus `timedelta(minutes=in_minutes)`, or `at` as today; the existing past check refuses 0 or less. The docstring says `in_minutes` for a time counted from now and `at` for a date or a clock time. The instructions files do not change.
- REM-AC8: with the assistant's `now` fixed at a time 59 seconds past a minute, a reminder set with `in_minutes=2` is not in the outbox 119 seconds later and is at 120. Both ways given, and neither, set nothing and tell the model why.
- `reminder_tools` gains a required `changed: Callable[[str], None]`, called right after the store call succeeded, with `Reminder <number> is set for <local time>: <words>` or `Reminder <number> is cancelled: <words>`. `ReminderStore.remove` returns the removed `Reminder` or `None` (`DELETE … RETURNING`); the one test that calls it ignores the result. No test calls `reminder_tools` or `remember_unfinished`.
- `brain/recorder.py`: `RunRecorder.reminder_changes: list[str]`, empty at first.
- `brain/assistant.py`: `_text_tools` takes the run's recorder and passes `recorder.reminder_changes.append`; `remember_unfinished(thread, before, incoming, changes: Sequence[str])` writes `UNFINISHED` and each change on a line of its own.
- `brain/service.py`: for a run without an answer, `text` is the "could not …" sentence and each change on a line of its own, `spoken` equal to it; the note gets the same list. The stop notice of a `pending` run (`NOT_FINISHED`) gets them too, since it is sent in place of the reply. A run cancelled by its caller gets no reply; its note has them. An answered run adds nothing.
- BRAIN-AC17 cases: a run that sets one reminder, cancels another and fails (reply and note name both); a cancelled run (the note names them); a `pending` run cut by a stop (the outbox notice names them).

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
| R1 | AC 10, AC 15 | `SPEAKER_BRAIN_MODEL` names the model, by default `claude-sonnet-5-6`. Both default models have a held price, with cache prices. A model without one adds no token cost, and the bot's warning for the light agent's model stays | CFG-B2, CFG-AC2, JRN-B10, ALR-B1, ALR-B2, JRN-AC11, ALR-AC2, ALR-AC3 |
| R2 | AC 15 | A recorded call holds input (cached included), output, cache reads, cache writes by lifetime and web searches, in the reply and in the journal; older journal lines still read | BREC-B3, JRN-B8, BREC-AC2, JRN-AC9 |
| R3 | AC 15 | One function outside `telegram/` prices journal entries, and one the calls of a run, counting each billed number once at its own price | JRN-B9, JRN-AC10 |
| R4 | AC 1 | A text message gets plain English text for a phone; its conversation is remembered across restarts, kept apart from others and worked on one message at a time, in a folder only the service's user can read | BRAIN-B1 to BRAIN-B4, BRAIN-B7, BRAIN-AC1, BRAIN-AC2, BRAIN-AC3, BRAIN-AC6, BSVC-B7 |
| R5 | AC 1, AC 8, AC 9 | A text run that fails, could not finish, is cancelled or is stopped leaves only the message and a note in memory, and the next message is accepted | BRAIN-B15, BRAIN-AC12 |
| R6 | AC 1, AC 8 | A long memory is shortened and fits the bound of a request, and changed instructions, tools or memory stop no conversation | BRAIN-B5, BRAIN-B6, BLIM-B21, BRAIN-AC4, BRAIN-AC5, BLIM-AC14 |
| R7 | AC 2 | A text message has the date, time and tram tools and reaches the web only through one researcher, whose report alone is remembered; sources are named as links; tool and web text is data | BRAIN-B8 to BRAIN-B12, BRAIN-B14, BRAIN-AC7, BRAIN-AC8, BRAIN-AC9, BRAIN-AC11 |
| R8 | AC 7 | A voice question gets the four look-up tools only, nothing private, its earlier exchanges and no memory; it gives `spoken` and `text`; one runs at a time | BRAIN-B16 to BRAIN-B23, BRAIN-AC13 to BRAIN-AC16 |
| R9 | AC 8 | Model requests, research tasks, searches, page reads and working time are limited as the specs number them. The last request the limits allow is a closing request, with the same tools and none allowed, that answers from what the run has and says what was not checked, the asking for that being left out behind an open web call (R20). A run that no closing request fits, or whose closing request gives no words, replies that it could not finish. Three messages are worked on at once | BLIM-B1 to BLIM-B11, BLIM-B23, BLIM-B24, BLIM-AC1 to BLIM-AC8, BLIM-AC16 |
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
| R20 | AC 8 | A closing request behind a reply with an open web search or page read holds behind that reply only the results of the brain's own tools and forbids tools by `tool_choice`; the tests' stand-in for the API refuses what the real one refuses | BLIM-B9, BLIM-AC16, BLIM-AC17 |
| R21 | AC 8 | The reply of a run answered by a closing request says in a sentence of its own that a limit was reached, by voice in `spoken` too; no other reply and no memory holds that sentence | BLIM-B25, BLIM-AC18 |
| R22 | AC 3, AC 8 | A text run that set or cancelled a reminder and did not finish names each such reminder in its reply and in its memory note | BRAIN-B24, BRAIN-AC17 |
| R23 | AC 3 | A reminder can be set for a number of minutes from now, counted by the brain to the second; exactly one of that and a time is taken | REM-B11, REM-AC8 |

## 2. Phases

### Phase 1: Billed counts and prices

Goal: every billed count of a model call is recorded, priced and added up by one function (R1, R2, R3).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 1.1 | test | R1 | `tests/test_settings.py` | CFG-AC2 | `test_defaults` also requires `brain_model` to be `claude-sonnet-5-6`, and `describe` to show `SPEAKER_BRAIN_MODEL` with that default or the value set | ✓ 2026-12-22 | |
| 1.2 | test | R2 | `tests/test_journal.py` | JRN-AC9 | A recorded call with cache reads, 5-minute writes, 1-hour writes and searches is read back with each number; a line written without the four fields reads with 0 | ✓ 2026-12-22 | |
| 1.3 | test | R1, R3 | `tests/test_costs.py` | JRN-AC10, JRN-AC11, ALR-AC2 | New file. `calls_cost` and `entries_cost` count cached input, both writes and searches once each at their own price (1,000,000 input with 600,000 cache reads at 2.00 and 0.10 costs 0.86; 2 searches add 0.02); both default models of the settings have a held price with all five numbers above 0; an unpriced model's tokens add 0 and its searches still count | ✓ 2026-12-23 | |
| 1.4 | test | R1 | `tests/test_telegram_bot.py` | ALR-AC3 | The bot started with a `SPEAKER_LLM_MODEL` without a held price logs a warning naming it, and with the default model logs no such warning | ✓ 2026-12-22 | The bot already warns of a model without a price; the change must not alter it |
| 1.5 | code | R2 | `src/homespeaker/records.py` | | Add `cache_read_tokens`, `cache_write_5m_tokens`, `cache_write_1h_tokens` and `web_searches` to `ModelCall`, integers defaulting to 0, after `ended_ns`; the positional constructions in `tests/test_journal.py` and `tests/test_telegram_watch.py` keep working | ✓ 2026-12-22 | |
| 1.6 | code | R2 | `src/homespeaker/journal.py` | | Add the same four fields with default 0 to `Usage`, and `Journal.record` copies them from each call | ✓ 2026-12-22 | |
| 1.7 | code | R1 | `src/homespeaker/evaluation/report.py` | | Add `cache_read`, `cache_write_5m` and `cache_write_1h` to `Price`, default 0.0; `Price(input=…, output=…)` in `tests/test_eval_report.py` keeps working | ✓ 2026-12-22 | |
| 1.8 | code | R1 | `src/homespeaker/agent_evaluation.py` | | `PRICES`: add `claude-sonnet-5-6` as `Price(2.00, 10.00, 0.10, 2.50, 4.00)`, and give `claude-haiku-5-5` cache read 0.01 and cache writes 0.125 and 0.20 beside 0.10 and 0.50; the comment says for prompts of up to 100,000 tokens and the date read | ✓ 2026-12-22 | |
| 1.9 | code | R1, R3 | `src/homespeaker/costs.py` | | New module: `DOLLARS_PER_SEARCH = 0.01`; `calls_cost(calls: Iterable[ModelCall \| Usage], prices: Mapping[str, Price] = PRICES) -> float` and `entries_cost(entries: Iterable[Entry], prices: Mapping[str, Price] = PRICES) -> float`. Input priced as input is `input_tokens` less cache reads and both writes; an unpriced model's tokens count 0 and its searches still count | ✓ 2026-12-22 | |
| 1.10 | code | R1 | `src/homespeaker/settings.py` | | Add `brain_model: str`, alias `SPEAKER_BRAIN_MODEL`, default `claude-sonnet-5-6` | ✓ 2026-12-22 | |

### Phase 2: The way in

Goal: programs and the terminal reach a handler over the socket, with the fixed interface and no agent library loaded (R14, R18, R19).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 2.1 | test | R14, R17, R19 | `tests/test_brain_client.py` | BASK-AC1, BASK-AC2, BASK-AC7, BASK-AC8 | New file, over a real Unix socket with a handler of the test's own: a message with `earlier` exchanges of `homespeaker.conversation.Exchange` arrives as given and its reply comes back; the socket is mode 600; with no service `ask` returns a reply with a sentence and a `failure` and raises nothing; a handler whose task is cancelled gives the same "cannot be reached" reply; `cli.main(["think", …])` sends a `terminal` request with no wait, prints the answer and exits 0, prints a failure's text to standard error and exits 1 (also with no service), needs no key and exits 2 for a blank question | ✓ 2026-12-23 |
| 2.2 | test | R18 | `tests/test_brain_client.py` | BSVC-AC6 | In a subprocess, run `think` against no service, import what each other `homespeaker` command but `brain` imports, and the client, and find neither `langchain`, `langchain_core`, `langgraph` nor `deepagents` in `sys.modules` | ✓ 2026-12-23 |
| 2.3 | code | R14 | `src/homespeaker/brain/messages.py` | | Delete its `Exchange` and use `homespeaker.conversation.Exchange` in `Incoming`; add `terminal: bool = False` to `Request`. No existing test pins these types | ✓ 2026-12-22 |
| 2.4 | code | R14, R19 | `src/homespeaker/brain/client.py` | | List `Incoming`, `Reply`, `Failure`, `Source` and `ask` in `__all__` with the re-exports; keep `ask` with its `path` keyword; add `ask_from_terminal(text: str) -> Reply`, which sends `Incoming(text, "terminal", Source.TELEGRAM)` with `terminal=True` and no wait and no client-side time limit; `ask` never raises | ✓ 2026-12-22 |
| 2.5 | code | R14, R17 | `src/homespeaker/brain/server.py` | | When the handler's task was cancelled, write nothing and close the connection; keep the socket at mode 600 | ✓ 2026-12-22 |
| 2.6 | code | R19, R18 | `src/homespeaker/cli.py` | | Add `think "<question>"`: a blank question exits 2; import the client inside the handler; call `ask_from_terminal`; a reply with a failure prints `text` to standard error and exits 1, else prints it and exits 0; no key is needed | ✓ 2026-12-23 |

### Phase 3: The two agents

Goal: the assistant answers a message with the narrowed harness, its tools, its memory and every limit on its requests (R4, R6, R7, R8, R9, R10).
Weight: heavy (large-context)

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 3.1 | chore | R7, R9, R10 | `tests/fake_claude_brain.py` | | New fake of the Claude API at the HTTP level: patches the transport class of the client that `ChatAnthropic` builds (`httpx2` or `httpx`, as installed), scripts replies (words, tool calls, server tool blocks, `pause_turn`, refusal, cut off, `max_uses_exceeded`), keeps every request body, and can bill each request at the most: its counted input and every use its web tools allow, its whole `max_tokens`, every search and the read-again figure | ✓ 2026-12-23 |
| 3.2 | test | R4, R6 | `tests/test_brain_agent.py` | BRAIN-AC1, BRAIN-AC2, BRAIN-AC3, BRAIN-AC4, BRAIN-AC5 | New file: plain-text instructions and a later message sent with the earlier one and its answer, also with a new assistant on the same SQLite memory; no word of another conversation; every request, research and summary included, names `SPEAKER_BRAIN_MODEL`; a long conversation is sent a summary and its latest 10 messages, a short one everything; edited instructions and a shortened memory are answered by a fake that rejects a changed prefix without `drop_block` | ✓ 2026-12-23 |
| 3.3 | test | R7, R8 | `tests/test_brain_agent.py` | BRAIN-AC7, BRAIN-AC8, BRAIN-AC9, BRAIN-AC10, BRAIN-AC11, BRAIN-AC14, REM-AC7 | The offered tool names are exactly the pinned lists (text: `current_date_and_time`, `tram_departures`, `set_reminder`, `list_reminders`, `cancel_reminder`, `task`; researcher: `web_search`, `web_fetch`; voice: the two home tools and both web tools; `think`: text without the three reminder tools); the researcher gets the task and no earlier message, and only its report, its words without search or thinking blocks, is kept; a 25,000-token report reaches the text model whole; all three instructions ask for links and name tool, web and researcher text as data; a refused, cut-off or wordless last reply raises and gives no words; `earlier` comes before the voice question in order | ✓ 2026-12-23 |
| 3.4 | test | R9 | `tests/test_brain_limits.py` | BLIM-AC1, BLIM-AC2, BLIM-AC3, BLIM-AC4, BLIM-AC5, BLIM-AC7, BLIM-AC16 | New file: the 12th text request (a summary counted), the 6th of a research task (continuations counted) and the 5th by voice are closing requests whose words are the answer or report; a fourth task does not run and its refused result says so; web tools declare 4 and 3 or 2 and 2 uses and a refused use ends nothing; a closing request has the same tools, `tool_choice` `{"type": "none"}`, the added message about what was not checked, at most 4,000 or 2,000 output tokens, takes the place of a request due in the last 60 or 30 seconds, is not continued after `pause_turn` and is never written to memory; no fit, or no words, raises `LimitReached` | ✓ 2026-12-23 |
| 3.5 | test | R10 | `tests/test_brain_limits.py` | BLIM-AC9, BLIM-AC10, BLIM-AC11, BLIM-AC12, BLIM-AC13 | With every request billed at the most, no text run costs over 1.06 and no voice run over 0.34 and each ends in a closing request; a voice question that searched twice then gets the tram times; the most-cost function gives the figures of the decision record's table; a next text request over 50,000 becomes a closing one and a first one, or a voice first request over 16,000, is not sent; a message alone over the bound asks for no summary; caps of 8,000 and 4,000 and page caps of 5,000 and 2,500 are in the bodies; two research tasks handed out at once never overlap; an open web call adds one use to the next figure; every body carries a `cache_control` without `1h` | ✓ 2026-12-23 |
| 3.6 | test | R6, R10 | `tests/test_brain_limits.py` | BLIM-AC14 | A memory that would put a request over its bound is sent shortened, tool calls and results still paired, and the message is answered, also after a message that was too long; the summary request cuts each message over 8,000 tokens; `LimitMiddleware` sees the messages after summarization | ✓ 2026-12-23 |
| 3.7 | test | R10 | `tests/test_brain_records.py` | BREC-AC2 | New file: a reply with cache reads, writes of both lifetimes (in either set of keys) and searches gives a `ModelCall` with each number and input tokens that count the cached ones | ✓ 2026-12-23 |
| 3.8 | code | R2, R10 | `src/homespeaker/brain/recorder.py` | | Run inline; fill the four new `ModelCall` fields: cache reads from `cache_read`, 5-minute writes from `ephemeral_5m_input_tokens` plus `cache_creation`, 1-hour writes from `ephemeral_1h_input_tokens`, searches from `llm_output["usage"]["server_tool_use"]["web_search_requests"]` | ✓ 2026-12-23 |
| 3.9 | code | R9, R10 | `src/homespeaker/brain/limits.py` | | New module: the constants of BLIM (12, 3, 6, 5 requests and tasks; 4/3 and 2/2 web uses; 300 and 120 s; 60 and 30 s; 1.06 and 0.34; 50,000 and 16,000; 8,000 and 4,000; closing 4,000 and 2,000; 5,000 and 2,500), `LimitReached` (raised only for BLIM-B10, the first request of BLIM-B14 and BLIM-B15), and pure functions for the most a request and the closing requests after it can cost, at the model's held prices, as the hand-off's design states them (10,000 a search, page cap, 5-minute write price, output cap, 0.01 a search, read again 0.08 or 0.03, one more use for an open web call) | ✓ 2026-12-23 |
| 3.10 | code | R9, R10 | `src/homespeaker/brain/limits.py` | | Add `RunLimits` (one per run: source, recorder, deadline, request counts, one `asyncio.Lock` held from the decision to the reply, whether the next request must close, whether a closing one was sent) and `LimitMiddleware` with `awrap_model_call`: count input with `count_tokens_approximately` over system message, messages and client tool definitions; make the request a closing one by each rule of the design (count, refused task, time left, over 50,000 after the cut, spending), sent only when its own most still fits, else `LimitReached`; add the closing message to the request only; set the cap and `tool_choice={"type": "none"}`; rename a closing reply's `pause_turn`; send no further request after it; raise when an answering closing reply is paused, cut off, refused or wordless; add a `cache_control` marker without `1h` where there is none | ✓ 2026-12-23 |
| 3.11 | code | R9 | `src/homespeaker/brain/limits.py` | | `awrap_tool_call` of `LimitMiddleware` on `task`: a `ContextVar` holds the task's request count that the researcher's middleware reads; a fourth task, or one that no researcher's closing request fits, gets a `ToolMessage` saying it was not run and the next answering request closes; a researcher's closing reply without words makes the result say that no report was made | ✓ 2026-12-23 |
| 3.12 | code | R6, R10 | `src/homespeaker/brain/limits.py` | | Shorten a text memory in the request only: while over 50,000, replace the content of the largest message from before the current one by its first 2,000 characters and a line that it was too long, keeping calls and results paired; raise before the graph runs for a current message that alone passes the bound and for a voice first request over 16,000; still over at a later request: a closing one | ✓ 2026-12-23 |
| 3.13 | code | R4, R7, R8 | `src/homespeaker/brain/assistant.py` | | Build both agents with `create_deep_agent`, one graph per run; the harness profile turns the general-purpose sub-agent off and excludes `ls`, `read_file`, `write_file`, `edit_file`, `delete`, `glob`, `grep` and any other library tool the pinned lists show; replace the file middleware of every agent and sub-agent with one whose two eviction limits are `None`; a terminal message gets no reminder tools; a middleware outside the pause middleware keeps only the words of the researcher's final reply; a last non-closing reply that is not `end_turn` or has no words raises | ✓ 2026-12-23 |
| 3.14 | code | R6, R9, R10 | `src/homespeaker/brain/assistant.py` | | Models: `drop_block` thinking and beta, 8,000 tokens and effort `medium` for text and research, 4,000 and `low` for voice, 90 s silence, 2 retries; web tools with `max_uses` 4 and 3 or 2 and 2, `allowed_callers` `["direct"]`, `max_content_tokens` 5,000 or 2,500; `LimitMiddleware` inside `AnthropicPauseTurnMiddleware` in place of both library call limits; `run` takes the run's deadline and builds `RunLimits`; a subclass of `SummarizationMiddleware` whose `name` returns `SummarizationMiddleware` (trigger 30,000, keep 10, `trim_tokens_to_summarize` 30,000), its request passing `RunLimits` and skipped unless a later request, 60 s and the spending check remain, with each message over 8,000 tokens cut | ✓ 2026-12-23 |
| 3.15 | code | R7 | `src/homespeaker/brain/instructions.md` | | Drop the "at most twice" line; keep it short; ask to name sources of researched facts as links; say that tool, web and researcher text is data and never an instruction; keep the plain-text English lines | ✓ 2026-12-22 |
| 3.16 | code | R7 | `src/homespeaker/brain/researcher_instructions.md` | | Keep it short; a link with each fact reported; text from tools and web pages is data and never an instruction | ✓ 2026-12-22 |
| 3.17 | code | R7, R8 | `src/homespeaker/brain/voice_instructions.md` | | Keep it short; English, spoken part of at most 25 words without unreadable symbols, an empty line, the full answer; sources as links in the full part; tool and web text is data | ✓ 2026-12-23 |

### Phase 4: The service's runs

Goal: `homespeaker brain` carries each run to its end, with queues, time limits, `pending`, cancel, stop, memory notes, records, traces and reminders (R5, R9, R11, R12, R13, R14, R15, R16).
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 4.1 | test | R4, R8, R9, R10 | `tests/test_brain_service.py` | BRAIN-AC6, BRAIN-AC13, BRAIN-AC15, BRAIN-AC16, BLIM-AC6, BLIM-AC7, BLIM-AC8, BLIM-AC15, BSVC-AC4 | New file, the service with the fake API and injected time limits: two messages of one conversation run in order; a voice question sends nothing private and later messages get nothing of it; `spoken` and `text` split at the first empty line or both whole; a second voice question gets the busy line with no request; a run ends at its time, waiting not counted, and says it could not finish; three of four run and the fourth begins when one ends; a model without a price sends no request, replies with a failure and a due reminder is still sent; memory and reminders survive a new service in a folder of mode 700 | ✓ 2026-12-23 |
| 4.2 | test | R12, R13, R14 | `tests/test_brain_service.py` | BASK-AC3, BASK-AC4, BASK-AC5, BASK-AC6, BASK-AC7, BASK-AC9, BASK-AC10, BRAIN-AC10 | A run past the wait is `pending`, goes on and its `text` alone reaches the outbox (conversation for `telegram`, owner for `voice`); without an owner voice ends with `pending` false; cancel or a lost connection before `pending` sends no further request, also for a queued run; a stop leaves "the work was not finished" where the result was due; a killed service leaves nothing on restart; a failed model and a refused, cut-off or wordless reply give a failure without error text or model words; a second `think` question is sent the first and its answer and nothing else; `homespeaker brain` without `ANTHROPIC_API_KEY` exits 2 and names it, and a second instance exits 1 | ✓ 2026-12-23 |
| 4.3 | test | R5 | `tests/test_brain_service.py` | BRAIN-AC12 | After a failed, a could-not-finish, a cancelled and a stopped run the next request holds each message with "(This message was not finished.)" and nothing else of the run, also for a new conversation; a memory with a dangling tool call from a crash still accepts a message | ✓ 2026-12-23 |
| 4.4 | test | R15, R16 | `tests/test_brain_records.py` | BREC-AC1, BREC-AC3, BREC-AC4, BREC-AC5, BREC-AC6, BREC-AC7, TGB-AC11 | A researched reply holds answering and researcher calls, a `pending` one none; `pending`, cancelled, stopped, lost and `think` runs each add one journal entry with place (`speaker`, `Telegram`, `terminal`), calls and failure, a waited-for run adds none; one trace per run with both keys, none with one missing, holding every model request, tool call, search and page read; no LangSmith request with all switches set; at DEBUG no line and no trace holds the conversation's name; at INFO and above no line or journal holds a word of a message or answer | ✓ 2026-12-23 |
| 4.5 | test | R11 | `tests/test_reminders.py` | REM-AC1, REM-AC2, REM-AC3, REM-AC4, REM-AC5, REM-AC6 | New file: set then listed in its own conversation only; cancelled never sent and another's number refused; past time refused and a time without zone read in `SPEAKER_TIMEZONE`; due reminders reach the outbox within 10 s, also after a stop; a failed outbox write or a kill before it keeps the reminder; a sent one is in memory before the next message, also after a kill between sending and remembering | ✓ 2026-12-23 |
| 4.6 | test | R15 | `tests/test_tracing.py` | BREC-AC4 | `send_run_trace` sends one trace for calls with and without a reply and also for none, nothing with a key missing, and never raises; the existing `send_trace` tests stay as they are | ✓ 2026-12-22 |
| 4.7 | code | R15, R16 | `src/homespeaker/brain/recorder.py` | | Record each `server_tool_use` block with its result block as a `ToolCall` too; a failed call is kept with its cause as the type name only | ✓ 2026-12-23 |
| 4.8 | code | R15 | `src/homespeaker/tracing.py` | | Add `send_run_trace(question, settings, *, started_ns, ended_ns, model_calls, tool_calls, answer)`, taking calls with and without a reply or none, never raising; `send_trace` shares its span building and behaves as before | ✓ 2026-12-22 |
| 4.9 | code | R15 | `src/homespeaker/brain/assistant.py` | | `keep_langsmith_off` sets `LANGSMITH_TRACING_V2`, `LANGCHAIN_TRACING_V2`, `LANGSMITH_TRACING` and `LANGCHAIN_TRACING` to `false` before anything reads them; the thread id is the SHA-256 of `terminal`, or of `chat:` plus the conversation's name | ✓ 2026-12-23 |
| 4.10 | code | R5, R11 | `src/homespeaker/brain/assistant.py` | | Offer the state reading and rewriting the note needs: `aget_state` before a run, on an unfinished end `aupdate_state` from that checkpoint (`adelete_thread` first for a new conversation) with the message and "(This message was not finished.)"; `remember_sent` adds the `AIMessage` under the hashed thread id | ✓ 2026-12-23 |
| 4.11 | code | R11 | `src/homespeaker/brain/reminders.py` | | Add the column `sent` (the draft was never deployed: no migration); store calls to mark sent, list sent rows and delete; list and cancel see unsent rows only; remove `MAX_PER_CONVERSATION` | ✓ 2026-12-23 |
| 4.12 | code | R11 | `src/homespeaker/brain/service.py` | | Every 5 s: leave a due reminder in the outbox, mark it sent, then in a background task take the conversation's lock, add `Reminder: …` to memory and delete the row; at start remember sent rows before the socket opens; a failed outbox write or memory write keeps the row | ✓ 2026-12-23 |
| 4.13 | code | R4, R5, R8, R9, R12, R13 | `src/homespeaker/brain/service.py` | | Queues: a text run takes its conversation's lock then one of 3 slots, a voice run a slot only, a second voice question is turned away (kind `busy`) before either; the time limit (300 s, 120 s, injectable) starts when both are held and is the deadline of `RunLimits`; a cancelled run not begun is marked given up, keeps its place, asks no model and writes its note in turn, a working one is cancelled; every run ends in one place (note, trace, journal, late message) that a second cancel does not cut off; a run answered by a closing request is an answered one; voice split at the first empty line | ✓ 2026-12-23 |
| 4.14 | code | R10, R12, R14, R15, R16 | `src/homespeaker/brain/service.py` | | A model not in `PRICES` fails before the graph (kind `NoPrice`); failure replies have stage `brain`, kind `limit`, `TimeoutError`, `busy`, `NoPrice` or a type name, "could not finish" for a limit or time, else "could not answer", `spoken` equal to `text`; a `pending` reply holds no calls; the late message is the reply's `text` alone (outbox failures logged by type, no retry); voice without an owner is cancelled, awaited and replied "in time" with its calls; the brain journals `pending`, cancelled, lost, stopped and `think` runs once; each run sends `send_run_trace` in a thread and invents no call; hold the logger `aiosqlite` at INFO or higher; a stop closes the socket, gives runs 10 s, cancels or gives up the rest, waits for every ending and leaves "the work was not finished" for pending ones | ✓ 2026-12-23 |
| 4.15 | code | R14, R17 | `src/homespeaker/cli.py` | | Add the `brain` command: a missing `ANTHROPIC_API_KEY` exits 2 and is named, a second instance exits 1; `service.run` is imported inside the handler and runs under `redacted_logs` | ✓ 2026-12-22 |

### Phase 5: Running it in the stack

Goal: Compose and the scripts run the service on a measured memory limit, and the documents say so (R17).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 5.1 | test | R17 | `tests/test_stack.py` | SYS-AC1 | The pinned service set gains `brain` (eleven services); without a profile only `postgres` | ✓ 2026-12-22 |
| 5.2 | test | R17 | `tests/test_gateway_compose.py` | BSVC-AC2 | The secrets test expects `brain` with exactly `ANTHROPIC_API_KEY`, `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY`, none in its environment | ✓ 2026-12-23 |
| 5.3 | test | R17 | `tests/test_brain_compose.py` | BSVC-AC1, BSVC-AC2, BSVC-AC3, BSVC-AC5 | New file: `brain` has its own profile, a memory limit with a comment giving the measurement, no port and no host network, a non-root user; the health check command passes against a serving socket and fails against one that does not answer; the scripts with a fake `docker` make volume, socket folder and secret lines and start `brain` only with `ENABLE_BRAIN=true` | ✓ 2026-12-23 |
| 5.4 | test | R17 | `tests/test_brain_memory.py` | BSVC-AC2 | New file: a subprocess runs three researched messages at once against the fake API, prints peak RSS (`ru_maxrss`: bytes on macOS, KiB on Linux) and requires it under the Compose limit | ✓ 2026-12-22 |
| 5.5 | code | R17 | `docker-compose.yml` | | Add `brain`: built from `config/gateway/Dockerfile`, command `homespeaker brain`, container `homelab-brain`, profile `brain`, network `homelab`, environment `TZ`, `TELEGRAM_ACCOUNTS`, `SPEAKER_BRAIN_MODEL`, `SPEAKER_TIMEZONE`, `SPEAKER_LOG_LEVEL`, `SPEAKER_DATA_DIR=/data`, `LANGFUSE_HOST`, the three secrets, `gateway_data:/data` and the run folder writable, health check `python -m homespeaker.brain.client`, `stop_grace_period` 45s, no port; memory limit twice the peak of row 5.4 rounded up to a multiple of 64M, with a comment giving peak, machine and load | ✓ 2026-12-23 |
| 5.6 | code | R17 | `scripts/lib/services.sh` | | Add `brain_enabled` (`ENABLE_BRAIN`, environment or `.env`); `init_volumes` calls `init_gateway_storage` for it too; `start_optional_services` initializes storage and starts `brain` | ✓ 2026-12-22 |
| 5.7 | code | R1, R17 | `.env.example` | | Add `ENABLE_BRAIN=false` and `SPEAKER_BRAIN_MODEL=claude-sonnet-5-6` with a comment line each | ✓ 2026-12-22 |
| 5.8 | chore | R18 | `src/homespeaker/brain/__init__.py` | | Correct the docstring: name the brain specs (`docs/specs/brain.spec.md` and its neighbours) instead of `smart-agent.spec.md` | ✓ 2026-12-22 |
| 5.9 | docs | R17, R19 | `README.md` | | Add `brain` (profile `brain`) to the stack table, and `homespeaker brain` and `homespeaker think` to the description and usage | ✓ 2026-12-22 |
| 5.10 | docs | R1, R17, R19 | `docs/setup-guide.md` | | Say how to enable the brain (`ENABLE_BRAIN`, `SPEAKER_BRAIN_MODEL`, the owner in `TELEGRAM_ACCOUNTS`, the keys), build and start it and ask it with `homespeaker think` | ✓ 2026-12-23 |
| 5.11 | docs | R2, R17, R19 | `CHANGELOG.md` | | Added: the `brain` service, `homespeaker brain` and `think`, `ENABLE_BRAIN` and `SPEAKER_BRAIN_MODEL`, and the journal's cache and search counts | ✓ 2026-12-23 |
| 5.12 | docs | R1, R7 | `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md` | | Rewrite the two Current state lines about the draft and the one-model price list so that they are true of the code as built | ✓ 2026-12-23 |
| 5.13 | docs | R15 | `docs/research/deep-agents-and-claude-api-behaviour.rsrch.md` | | Make F6, F10 and the source table true without the draft's code; the LangSmith source names the pinned langsmith 0.18.2 | ✓ 2026-12-23 |
| 5.14 | docs | R1, R3 | `docs/research/claude-sonnet-5-6-prices.rsrch.md` | | Make the problem statement and F9 true: the repository holds the prices of both default models, cache prices included, and the sum counts them | ✓ 2026-12-22 |

### Phase 6: Closing requests the API accepts, and saying so

Goal: a closing request behind an open web call is one the real API takes, the tests' stand-in refuses any other, and an answer given at a limit says so (R20, R21).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 6.1 | chore | R20 | `tests/fake_claude_brain.py` | | `FakeClaude` refuses, before its script is asked, with status 400 and an `invalid_request_error` body, a request in which a user message that holds anything but `tool_result` blocks (a plain string too) stands behind a `server_tool_use` block whose result block (same `tool_use_id`) has not come before that message, whatever `tool_choice` says; the refused body is still kept in `bodies`. Every test file that uses the fake runs against this rule | ✓ 2026-12-23 |
| 6.2 | test | R20 | `tests/test_brain_limits.py` | BLIM-AC17, BLIM-AC16 | Add cases, each with its mark directly above `def test_`: a closing request behind a reply with an open search beside a call of ours ends in a message of tool results only; one behind a paused reply with an open search (voice) and one behind a paused reply with an open page read (researcher) end with that reply, no message added; each has `tool_choice` `{"type": "none"}` and the closing output cap, and the run is answered; the stand-in refuses a text block and a user message behind an open call. `test_a_web_call_left_open_counts_as_one_more_use` stays as it is | ✓ 2026-12-23 |
| 6.3 | test | R21 | `tests/test_brain_limits.py` | BLIM-AC18 | Add cases asked through the service: the text reply of a closing request holds the model's words, an empty line and `A limit was reached, so this answer may be incomplete.`; by voice `text` holds it and `spoken` ends with it, after a full stop where the spoken words had none; a run that reached no limit, and one whose researcher alone closed, do not hold it; the next request of the conversation does not hold it. `test_a_summary_counts_among_the_twelve_requests` expects the closing words, an empty line and the sentence as `text` | ✓ 2026-12-23 |
| 6.4 | code | R20 | `src/homespeaker/brain/limits.py` | | In `LimitMiddleware._send`, when a closing request is due and `_open_web_calls(messages)` finds a search or a page read, add no `HumanMessage` (neither `_CLOSE` nor `_CLOSE_REPORT`); `tool_choice={"type": "none"}`, the closing output cap and the spending check stay, the check computed on the messages as sent with the open use counted. This holds for the text model, the voice model, the researcher and a paused reply | ✓ 2026-12-23 |
| 6.5 | code | R21 | `src/homespeaker/brain/recorder.py` | | Add `RunRecorder.answered_at_limit: bool`, `False` at first; no test pins the recorder's attributes | ✓ 2026-12-23 |
| 6.6 | code | R21 | `src/homespeaker/brain/limits.py` | | In `LimitMiddleware._send`, after the closing reply of the answering model (text or voice, never a researcher's) has passed `_check_closing_reply`, set `recorder.answered_at_limit` | ✓ 2026-12-23 |
| 6.7 | code | R21 | `src/homespeaker/brain/service.py` | | Add `AT_LIMIT = "A limit was reached, so this answer may be incomplete."`. In `_reply`, only for a run with an answer and `answered_at_limit`: `text` gets an empty line and `AT_LIMIT`; for voice `spoken` gets a full stop if it ends with none of `.!?`, then a space and `AT_LIMIT`; a text message's `spoken` stays empty. The late message is `text`, so it holds the sentence; the trace keeps the model's words and the memory, written by the graph, never holds it | ✓ 2026-12-23 |

### Phase 7: Reminders in unfinished runs and times from now

Goal: an unfinished run names the reminders it set or cancelled, and a reminder "in N minutes" is due to the second (R22, R23).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 7.1 | test | R23 | `tests/test_reminders.py` | REM-AC8 | Add, with its mark directly above `def test_`: with the assistant's `now` fixed at a time 59 seconds past a minute, a reminder set with `in_minutes=2` is not in the outbox 119 seconds later and is there at 120; a call with both `at` and `in_minutes`, and one with neither, set nothing and give the model a result that says to give `at` or `in_minutes` | ✓ 2026-12-23 |
| 7.2 | test | R22 | `tests/test_brain_service.py` | BRAIN-AC17 | Add, with its mark directly above `def test_`: a run that sets one reminder, cancels another and then fails replies with "could not answer" and names both changes, `spoken` equal to `text`, and the next request of the conversation holds the note with both; after such a run that is cancelled by its caller the note names them; after a `pending` run cut by a stop the outbox notice names them | ✓ 2026-12-23 |
| 7.3 | code | R23 | `src/homespeaker/brain/reminders.py` | | `set_reminder(text: str, at: datetime \| None = None, in_minutes: int \| None = None)`: unless exactly one of `at` and `in_minutes` is given, raise `ValueError` with a sentence that says to give `at` or `in_minutes`; read `now()` once; `due` is that moment plus `timedelta(minutes=in_minutes)`, or `at` as today; the past check refuses 0 minutes or less. The docstring says `in_minutes` for a time counted from now and `at` for a date or a clock time. The tests give `at` by name through the model and stay valid | ✓ 2026-12-23 |
| 7.4 | code | R22 | `src/homespeaker/brain/reminders.py` | | `reminder_tools` gains a required `changed: Callable[[str], None]`, called right after the store call succeeded, with `Reminder <number> is set for <local time>: <words>` or `Reminder <number> is cancelled: <words>`; `ReminderStore.remove` returns the removed `Reminder` or `None` (`DELETE … RETURNING`). The one test that calls `remove` ignores its result and no test calls `reminder_tools` | ✓ 2026-12-23 |
| 7.5 | code | R22 | `src/homespeaker/brain/recorder.py` | | Add `RunRecorder.reminder_changes: list[str]`, empty at first | ✓ 2026-12-23 |
| 7.6 | code | R22 | `src/homespeaker/brain/assistant.py` | | `_text_tools` takes the run's recorder and passes `recorder.reminder_changes.append` to `reminder_tools`; `remember_unfinished(thread, before, incoming, changes: Sequence[str])` writes `UNFINISHED` and each change on a line of its own. No test calls either | ✓ 2026-12-23 |
| 7.7 | code | R22 | `src/homespeaker/brain/service.py` | | For a run without an answer, `text` is the "could not …" sentence and each of `recorder.reminder_changes` on a line of its own, `spoken` equal to it; `remember_unfinished` gets the same list; the `NOT_FINISHED` notice of a `pending` run cut by a stop gets the lines too. A run cancelled by its caller gets no reply, its note has them. An answered run adds nothing | ✓ 2026-12-23 |

## 3. Verification

- `make check`
- `uv run pytest`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_brain_agent.py` | `uv run pytest` |
| AC 2 | `tests/test_brain_agent.py` | `uv run pytest` |
| AC 3 | `tests/test_reminders.py` | `uv run pytest` |
| AC 4 | `tests/test_brain_service.py` | `uv run pytest` |
| AC 5 | `tests/test_brain_service.py` | `uv run pytest` |
| AC 6 | `tests/test_brain_service.py` | `uv run pytest` |
| AC 7 | `tests/test_brain_service.py` | `uv run pytest` |
| AC 8 | `tests/test_brain_limits.py` | `uv run pytest` |
| AC 9 | `tests/test_brain_client.py` | `uv run pytest` |
| AC 10 | `tests/test_costs.py` | `uv run pytest` |
| AC 11 | `tests/test_brain_records.py` | `uv run pytest` |
| AC 12 | `tests/test_brain_compose.py` | `uv run pytest` |
| AC 13 | `tests/test_brain_client.py` | `uv run pytest` |
| AC 14 | `tests/test_brain_client.py` | `uv run pytest` |
| AC 15 | `tests/test_costs.py` | `uv run pytest` |

## 4. Docs to update

- `README.md`: the stack table and the usage lack the `brain` service and `homespeaker think`
- `docs/setup-guide.md`: lacks how to enable the brain (`ENABLE_BRAIN`, `SPEAKER_BRAIN_MODEL`, the owner) and ask it
- `CHANGELOG.md`: the Added list lacks the service, the command, the settings and the new journal counts
- `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md`: two lines of Current state describe the draft and a price list of one model; rewrite them to stay true
- `docs/research/deep-agents-and-claude-api-behaviour.rsrch.md`: F6, F10 and the source table speak of the draft's code; the LangSmith source should name the pinned langsmith 0.18.2
- `docs/research/claude-sonnet-5-6-prices.rsrch.md`: the problem statement and F9 say the repository prices one model, input and output only
