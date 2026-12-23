---
task: trace-details
complexity: complex
status: completed
specs: [docs/specs/agent-traces.spec.md, docs/specs/brain-records.spec.md, docs/specs/text-agent.spec.md, docs/specs/brain-limits.spec.md, docs/specs/question-journal.spec.md]
---

# Plan: traces show what a run or turn did

## 0. Hand-off

- Triage note: `docs/tasks/trace-details.triage.md`; discovery hand-off: `docs/tasks/trace-details.handoff.md`
- Specs read: `agent-traces`, `brain-records`, `text-agent`, `brain-limits`, `question-journal` (all in `docs/specs/`)
- Why this design: the records carry what the trace lacks (the task a call belongs to, the kind of a call), the recorder fills it from LangChain's callbacks, and `tracing.py` alone turns it into entries, inside its guarded build. `limits.py`, `assistant.py`, `agent.py` and `agent_evaluation.py` stay as they are.
- Extra files opened: `docs/specs/brain-client.spec.md` (BASK-B9, for U3); `src/homespeaker/journal.py` (new record fields do not reach the journal: it copies fields by name); `tests/test_gateway_tracing.py`, `tests/test_voice_check.py`, `tests/test_brain_agent.py` (tests that pin what changes); `pyproject.toml`, `Makefile`, `tempergraph.commands.json` (commands and lint rules).
- Complexity: `complex`, because Phase 2 is heavy and the change needs more than 10 files and 12 rows.
- No library source is in the workspace: what is said below about LangChain's callback arguments is not verified, and each such point names the test that proves it and what to do if it fails.

### Design: records (`src/homespeaker/records.py`)

- New `AskedFrom(StrEnum)`: `VOICE = "voice"`, `TELEGRAM = "telegram"`, `TERMINAL = "terminal"`, `EVALUATION = "evaluation"`.
- New `CallKind(StrEnum)`, whose value is the entry's name (U5): `ORDINARY = "model-call"`, `SUMMARY = "summary-call"`, `CLOSING = "closing-call"`.
- `ModelCall` and `FailedModelCall` gain `kind: CallKind = CallKind.ORDINARY` and `task_id: str = ""`. `ToolCall` gains `call_id: str = ""` and `task_id: str = ""`. `task_id` is the `call_id` of the `task` call the entry lies below, `""` for none. All new fields come last and have defaults, so the light agent and tests that build records by position need no change.

### Design: recorder (`src/homespeaker/brain/recorder.py`)

- Nesting: LangChain gives each start callback a `parent_run_id`. Override `on_chain_start` and keep `run_id -> parent_run_id` for chain, tool and model starts. Keep the run ids of tool starts named `task`. The task of a call is found by walking the parents up to one of those ids; its `task_id` is that id as `str`, else `""`. A tool call's `call_id` is `str(run_id)`. Use `.get`, so that an unknown parent ends the walk and nothing raises.
- What has started and not ended keeps its `task_id` (and a model request its `kind`), so that a request without a reply and a tool without a result carry them too.
- A web search or page read takes the `task_id` of the model request that asked for it, also when its result comes with a later reply.
- `refused_call` is called by `limits.py` with no run id. It finds its task from the running config: `parent_run_id` of `ensure_config().get("callbacks")` (`langchain_core.runnables.config`), read with `getattr(..., None)`, then the same walk.
- If a test with two tasks at once shows that a researcher's parents do not reach its `task` run, match instead on `metadata["langgraph_checkpoint_ns"]`: a researcher's call has the namespace of its `task` tool run followed by `|`.
- Kind, in `on_chat_model_start`: `SUMMARY` when `metadata` has `lc_source == "summarization"`; else `CLOSING` when `kwargs["invocation_params"]["tool_choice"] == {"type": "none"}` (read with `.get`); else `ORDINARY`. A researcher's closing request is closing too (U2). If a test shows that the callback does not get `tool_choice`, the criterion cannot be met in the recorder alone: then `limits.py` sets a flag on the recorder right before `handler(...)` when `closing` (requests go one at a time, BLIM-B20), and `on_chat_model_start` reads and clears it. That is the only permitted change there.
- `model_calls` gains and loses no entry: requests without a reply stay in `failed_calls`.

### Design: trace (`src/homespeaker/tracing.py`)

- `send_trace` gains `source: AskedFrom = AskedFrom.TERMINAL`; with `evaluation=True` the source is `EVALUATION`. So `cli.py`, `voice/check.py` (U1: terminal) and `agent_evaluation.py` do not change. `gateway/turn.py` passes `source=AskedFrom.VOICE`, `telegram/brain.py` passes `source=AskedFrom.TELEGRAM`.
- `send_run_trace` gains a required `source: AskedFrom`, and `failure: str = ""` and `answered_at_limit: bool = False`.
- The run's own entry has, when it has no answer, the error status with `failure` as its text (empty: no text). A turn's entry keeps the cause of its failed call (AGT-B45). Call entries keep their causes.
- Keys (U4). The own entry has the attribute `metadata`, a JSON object as text: `source`, `cost_usd` (the unrounded result of `calls_cost`), for a run also `web_searches` (the sum, 0 included), and `answered_at_limit: true` only for an answer at a limit. A turn has no `web_searches`. A model call entry with searches has `metadata` `{"web_searches": n}`; without them it has no `metadata`.
- A call with a reply also has `llm.token_count.prompt_details.cache_read` and `llm.token_count.prompt_details.cache_write` (5 minutes plus 1 hour), each left out when 0.
- Cost: `calls_cost` of the `ModelCall`s only; a `FailedModelCall` adds nothing and no call costs 0. Import `calls_cost` inside the function that builds the spans, with a comment: `costs` imports `agent_evaluation`, which imports `tracing`. There it is also inside the guard of `_send`, as is everything else the trace newly works out.
- The entry name of a model call is `call.kind.value`. Entries with a `task_id` take the span of the tool call with that `call_id` as parent, so the tool entries without a `task_id` are started first; every other entry keeps the run's (or turn's) entry as parent.

### Design: service (`src/homespeaker/brain/service.py`, only `_trace` and what it uses)

- Source: `AskedFrom.TERMINAL` if `run.terminal` (it wins over `telegram`), else `AskedFrom(run.incoming.source.value)`.
- Failure (U3), only when `answer is None`: `f"{STAGE}: {kind}"`, where `kind` is the `cause` passed in, except that `"CancelledError"` becomes `"TimeoutError"` when `run.given_up and not run.lost and not run.stopped` (a voice question given up as too late, as its reply says). Cancelled and stopped runs show `CancelledError`. `all_model_calls(cause)` keeps getting `cause`.
- `answered_at_limit=answer is not None and run.recorder.answered_at_limit`.
- Waiting: `_trace` and the journal write now share the default thread pool, so traces waiting on a dead Phoenix could hold up a journalled reply. `_trace` runs `send_run_trace` with `run_in_executor` on a module-level `ThreadPoolExecutor(max_workers=MAX_RUNS, thread_name_prefix="trace")`. `close()` still waits for it. A test that proves this without luck: give the loop a default executor of one worker, hold the exporter, and get the replies of two `think` runs while it is still held.

### Left to the plan and reach, settled with no row of their own

- A search by a model with no held price counts in `calls_cost` but not in ALR-B1: no such call exists (BLIM-B22, the text agent searches nothing); TRACE-B4 follows `calls_cost`.
- Tool arguments stay one text under `input`; a test of BREC-B24 checks that the arguments are contained in it.
- A busy message starts no run, a crash loses traces under way, a stop waits for traces being sent, old traces keep their form, F20 to F22 hold for the Phoenix in `docker-compose.yml`: all unchanged.
- `brain/client.py`, `brain/messages.py` and `agent.py` do not change (A2).

### Tests that pin today's form

- `tests/test_tracing.py`: the turn entry's exact attributes (lines 139-143 and 247) gain `metadata`; the run test (lines 346-396) passes `source` and `failure` and expects the failure text; `test_a_run_trace_needs_the_key_and_never_raises` passes `source`.
- `tests/test_gateway_tracing.py` (lines 129-137): `send_and_tell` must accept and pass on `source`.
- The `model-call` names in `tests/test_brain_records.py` are of ordinary requests and stay.
- Where `source` is provable per caller (TRACE-AC1): gateway in `tests/test_gateway_tracing.py`, `voice-check` in `tests/test_voice_check.py`, `eval` in `tests/test_agent_evaluation.py`, `ask` and the bot's `voice_agent` in `tests/test_tracing.py`, the brain's three in `tests/test_brain_records.py`.
- Tests of behaviours that the trace already has (R12) pass at the base commit: give their rows a `Guard` text.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1, AC 7 | A model call's entry shows tokens read from and written to the cache as parts of its input, leaving out zeros | TRACE-B2, TRACE-AC2 |
| R2 | AC 1, AC 7 | A model call's entry shows its number of web searches when it ran any | TRACE-B3, TRACE-AC3 |
| R3 | AC 3, AC 7 | The own entry of a turn or run says voice, Telegram, terminal or evaluation, and the trace names no conversation, chat or account | TRACE-B1, TRACE-AC1, BREC-B8 |
| R4 | AC 4, AC 7 | The own entry of a turn or run holds its cost as `calls_cost` of its calls | TRACE-B4, TRACE-AC4 |
| R5 | AC 4 | The run's entry holds its number of web searches, 0 included | BREC-B19, BREC-AC13 |
| R6 | AC 2 | A research task's model requests and tool calls lie below its `task` entry, everything else directly below the run | BREC-B17, BREC-B18, BREC-AC12 |
| R7 | AC 6 | Summary requests, closing requests and all others have three different entry names | BREC-B21, BREC-AC15 |
| R8 | AC 5 | A run without an answer is an error on its own entry with stage and kind and no word of the question or of an error's message | BREC-B9, BREC-AC8 |
| R9 | AC 5 | A run answered at a limit is marked and is no error | BREC-B20, BREC-AC14 |
| R10 | AC 8 | Replies and the journal hold the same model calls as before | BREC-B1, BREC-B2, BREC-B4, BREC-AC1, BREC-AC3 |
| R11 | AC 9 | A trace that cannot be built or sent changes no answer or record, fails no run, and no reply waits for it | TRACE-B5, TRACE-AC5, BREC-B22, BREC-B23, BREC-AC16 |
| R12 | AC 2, AC 10 | What a run's trace already holds stays in the new tree, each criterion of it has a test, and `make check` passes | BREC-AC4, BREC-AC5, BREC-AC7, BREC-AC21, BREC-AC22, BREC-AC11, BREC-AC17, BREC-AC18, BREC-AC19, BREC-AC20 |

## 2. Phases

### Phase 1: Source, numbers and cost

Goal: every trace of a turn or a run says where its question came from, its model calls show cached tokens and searches, and its own entry holds its cost, and a run's its searches; a trace that cannot be built still harms no question (R1 to R5, R11 for building).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 1.1 | test | R1 | `tests/test_tracing.py` | TRACE-AC2, AC 1, AC 7 | A turn and a run with a call of 1,500 input tokens, 1,000 read, 200 written for 5 minutes and 300 for 1 hour: its entry has `llm.token_count.prompt` 1500, `llm.token_count.prompt_details.cache_read` 1000 and `llm.token_count.prompt_details.cache_write` 500; a call that only read has no `cache_write` name, one that only wrote has no `cache_read` name | ✓ 2026-12-23 | |
| 1.2 | test | R2 | `tests/test_tracing.py` | TRACE-AC3, AC 1, AC 7 | A model call with 2 web searches has `metadata` that parses to `{"web_searches": 2}`; a call without searches has no `metadata` attribute | ✓ 2026-12-23 | |
| 1.3 | test | R4 | `tests/test_tracing.py` | TRACE-AC4, AC 4, AC 7 | The own entry of a turn and of a run has `metadata` `cost_usd` equal to `calls_cost` of its `ModelCall`s, with searches and cache writes of both lifetimes; a `FailedModelCall` and the tokens of a model with no held price add nothing; a turn or run with no priced call and no search holds 0; a turn's `metadata` has no `web_searches` | ✓ 2026-12-23 | |
| 1.4 | test | R5 | `tests/test_tracing.py` | BREC-AC13, AC 4 | The run's entry has `metadata` `web_searches` 2 for calls that ran 2 searches together, and 0 for a run without a search | ✓ 2026-12-23 | |
| 1.5 | test | R3 | `tests/test_tracing.py` | TRACE-AC1, AC 3, AC 7 | The own entry's `metadata` `source` is `terminal` for `homespeaker ask`, `evaluation` for `evaluation=True` and `telegram` for a question answered by the bot's `voice_agent`, whose conversation name is in no span. Update what pins today's form: the two exact attribute comparisons of the turn entry gain `metadata`, and both tests that call `send_run_trace` pass `source` | ✓ 2026-12-23 | |
| 1.6 | test | R3 | `tests/test_gateway_tracing.py` | TRACE-AC1, AC 3, AC 7 | The turn entry of a spoken question has `metadata` `source` `voice`; `send_and_tell` accepts `source` and passes it to `send_trace` | ✓ 2026-12-23 | |
| 1.7 | test | R3 | `tests/test_voice_check.py` | TRACE-AC1, AC 3 | The turn entry of a `voice-check` run has `metadata` `source` `terminal` | ✓ 2026-12-23 | |
| 1.8 | test | R3 | `tests/test_agent_evaluation.py` | TRACE-AC1, AC 3 | Every turn entry of `homespeaker eval` has `metadata` `source` `evaluation` | ✓ 2026-12-23 | |
| 1.9 | test | R3 | `tests/test_brain_records.py` | TRACE-AC1, AC 3 | The run's entry has `metadata` `source` `telegram` for a Telegram message, `voice` for a voice question and `terminal` for a question of `think`, although that one arrives as `telegram`; the conversation name is in no attribute | ✓ 2026-12-23 | |
| 1.10 | test | R11 | `tests/test_tracing.py` | TRACE-AC5, AC 9 | With `homespeaker.costs.calls_cost` and `tracing.redact` each made to raise (two cases), `homespeaker ask` with the Phoenix key set prints the answer and exits 0 | ✓ 2026-12-23 | A trace that cannot be built leaves `ask` with its printed answer and exit code 0 |
| 1.11 | test | R11 | `tests/test_brain_records.py` | TRACE-AC5, AC 9 | With the Phoenix key set and the build of the trace made to raise, a run of `think` gives the reply and the journal entry that it gives without a key | ✓ 2026-12-23 | A trace that cannot be built changes no reply and no journal entry of a run |
| 1.12 | code | R3 | `src/homespeaker/records.py` | | Add `AskedFrom(StrEnum)` with `VOICE = "voice"`, `TELEGRAM = "telegram"`, `TERMINAL = "terminal"`, `EVALUATION = "evaluation"`. A new type: no test pins it | ✓ 2026-12-23 | |
| 1.13 | code | R1 | `src/homespeaker/tracing.py` | | On a call with a reply add `llm.token_count.prompt_details.cache_read` and `llm.token_count.prompt_details.cache_write` (5 minutes plus 1 hour), each left out when 0 | ✓ 2026-12-23 | |
| 1.14 | code | R2 | `src/homespeaker/tracing.py` | | Give a model call entry with searches the attribute `metadata`, the JSON text of `{"web_searches": n}`; one without searches gets none | ✓ 2026-12-23 | |
| 1.15 | code | R3 | `src/homespeaker/tracing.py` | | `send_trace` gains `source: AskedFrom = AskedFrom.TERMINAL`, and with `evaluation=True` the source is `EVALUATION`; `send_run_trace` gains a required keyword `source: AskedFrom`; `_build_spans` puts `source` into the JSON object of the own entry's `metadata`. The tests that call these are updated in rows 1.5 and 1.6 | ✓ 2026-12-23 | |
| 1.16 | code | R4, R5, R11 | `src/homespeaker/tracing.py` | | Add to the own entry's `metadata` `cost_usd`, the unrounded `calls_cost` of the `ModelCall`s only, and for a run also `web_searches`, their sum, 0 included; a turn has no `web_searches`. Import `calls_cost` inside `_build_spans`, with a comment that `costs` imports `agent_evaluation`, which imports `tracing`; all of it stays inside the guard of `_send` | ✓ 2026-12-23 | |
| 1.17 | code | R3 | `src/homespeaker/gateway/turn.py` | | `settle` passes `source=AskedFrom.VOICE` to `send_trace` | ✓ 2026-12-23 | |
| 1.18 | code | R3 | `src/homespeaker/telegram/brain.py` | | `voice_agent` passes `source=AskedFrom.TELEGRAM` to `send_trace` | ✓ 2026-12-23 | |
| 1.19 | code | R3 | `src/homespeaker/brain/service.py` | | `_trace` passes `source` to `send_run_trace`: `AskedFrom.TERMINAL` if `run.terminal`, else `AskedFrom(run.incoming.source.value)` | ✓ 2026-12-23 | |

### Phase 2: Research tasks and call names

Goal: a run's trace is a tree with each research task's calls below its `task` entry and three names for the three kinds of model request, holding all it held before, with the same recorded lists (R6, R7, R10, R12).
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 2.1 | test | R6 | `tests/test_brain_records.py` | BREC-AC12, AC 2 | A message with two research tasks handed out at once, each with its own search and page read: each researcher's requests, searches and page reads have the span of its own `task` entry as parent, and every other request and tool call has the run's entry; a second case cancels a run while a researcher's request is under way and finds that entry below its `task` | ✓ 2026-12-23 | |
| 2.2 | test | R7 | `tests/test_brain_records.py` | BREC-AC15, AC 6 | A long conversation that is summarized, then a run that reaches a closing request: summary entries are named `summary-call`, closing ones `closing-call`, the others `model-call`; a research task's sixth request is `closing-call`, and so is a closing request that got no reply | ✓ 2026-12-23 | |
| 2.3 | test | R10 | `tests/test_brain_records.py` | BREC-AC1, BREC-AC3, AC 8 | A researched run with a refused tool call and a request without a reply, with the Phoenix key set: `model_calls` of the reply and the journal entry hold exactly the requests that got a reply, with their numbers, as many as the fake API answered | ✓ 2026-12-23 | The reply's and the journal's model calls gain and lose no entry |
| 2.4 | test | R12 | `tests/test_brain_records.py` | BREC-AC21, AC 10 | The run's entry is an `AGENT` that lasts from the message's arrival to the run's end, holds the question and, only for an answered run, the answer, with a key in either masked, and is in the project `homespeaker` | ✓ 2026-12-23 | What the run's own entry already holds |
| 2.5 | test | R12 | `tests/test_brain_records.py` | BREC-AC22, AC 10 | Each request with a reply is an `LLM` entry with model name, provider and its tokens; each tool call is a `TOOL` entry with its name, its result and an `input.value` that contains the arguments the model gave, the `task` entry's including the task text and its result the report | ✓ 2026-12-23 | What a run's call entries already hold |
| 2.6 | test | R12 | `tests/test_brain_records.py` | BREC-AC11, AC 10 | The result of a search holds title and address, that of a page read its address, that of an API error its code with the error status, and none holds words of a page | ✓ 2026-12-23 | Search and page results hold no words of a page |
| 2.7 | test | R12 | `tests/test_brain_records.py` | BREC-AC17, AC 10 | A failed model request and one under way at a cancel are error entries with the model's name and a type name as cause, with no text of the error's message | ✓ 2026-12-23 | A request without a reply is an error entry without a message |
| 2.8 | test | R12 | `tests/test_brain_records.py` | BREC-AC18, AC 10 | A tool that raised, a refused call and a call without a result (run cut short by a stop) are error entries | ✓ 2026-12-23 | Failed, refused and unfinished tool calls are errors |
| 2.9 | test | R12 | `tests/test_brain_records.py` | BREC-AC19, AC 10 | A tool that takes a set time on a test clock has an entry that begins and ends with it, each model call entry has its record's times, and a tool call without a result ends when the run's entry does | ✓ 2026-12-23 | Entry times of a run |
| 2.10 | test | R12 | `tests/test_brain_records.py` | BREC-AC20, AC 10 | A search answered in the same reply, a page read answered only by the next request's reply and a search never answered: each entry begins when the asking request was sent and ends when the reply with the result arrived, or when the run ended | ✓ 2026-12-23 | Times of search and page read entries |
| 2.11 | code | R6, R7 | `src/homespeaker/records.py` | | Add `CallKind(StrEnum)` with `ORDINARY = "model-call"`, `SUMMARY = "summary-call"`, `CLOSING = "closing-call"`; `ModelCall` and `FailedModelCall` gain last `kind: CallKind = CallKind.ORDINARY` and `task_id: str = ""`; `ToolCall` gains last `call_id: str = ""` and `task_id: str = ""`. No test breaks: the positional constructions (`tests/test_costs.py`, `tests/test_tracing.py`, `tests/test_journal.py`, `tests/test_telegram_watch.py`) pass no more than the present fields | ✓ 2026-12-23 | |
| 2.12 | code | R6, R10 | `src/homespeaker/brain/recorder.py` | | Override `on_chain_start` and keep `run_id -> parent_run_id` for chain, tool and model starts, and the run ids of tool starts named `task`. Find a call's task by walking parents with `.get` to one of those ids (its `str`, else `""`); set `call_id=str(run_id)` on tool calls and `task_id` on every call, also on what has started and not ended; a web search or page read takes the `task_id` of the request that asked for it. `refused_call` keeps its signature and takes its task from `parent_run_id` of `ensure_config().get("callbacks")`, read with `getattr(..., None)`. If row 2.1 shows that a researcher's parents do not reach its `task` run, match instead on `metadata["langgraph_checkpoint_ns"]`, which is that of the `task` tool run followed by `\|`. `model_calls` gains and loses no entry | ✓ 2026-12-23 | |
| 2.13 | code | R7 | `src/homespeaker/brain/recorder.py` | | In `on_chat_model_start` set the kind and keep it until the request ends: `SUMMARY` when `metadata` has `lc_source == "summarization"`, else `CLOSING` when `kwargs["invocation_params"]["tool_choice"] == {"type": "none"}` (read with `.get`), else `ORDINARY`. If row 2.2 shows that the callback gets no `tool_choice`, `limits.py` sets a flag on the recorder right before `handler(...)` when closing, and the recorder reads and clears it: that change in `limits.py` belongs to this row and is its only permitted one | ✓ 2026-12-23 | |
| 2.14 | code | R6, R7, R12 | `src/homespeaker/tracing.py` | | Name a model call entry `call.kind.value`; start the tool entries without a `task_id` first, then give each entry with a `task_id` the span of the tool call with that `call_id` as parent; every other entry keeps the run's or turn's entry. Names, attributes, statuses and times are otherwise unchanged | ✓ 2026-12-23 | |

### Phase 3: How a run ended

Goal: the run's entry shows a failure with stage and kind or the mark of an answer at a limit, and no reply waits for a trace (R8, R9, R11 for sending).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 3.1 | test | R8, R9 | `tests/test_tracing.py` | BREC-AC8, BREC-AC14, AC 5 | The run test passes `failure="brain: CancelledError"` and expects that as the status text of a run without an answer, with no text when `failure` is empty; `answered_at_limit=True` puts `answered_at_limit: true` into the run entry's `metadata` with no error status, and the default puts no such key | ✓ 2026-12-23 | |
| 3.2 | test | R8 | `tests/test_brain_records.py` | BREC-AC8, AC 5 | The run entries of an answered, a failed, a cancelled, a stopped, a limit-ended and a given-up voice run: an error only without an answer, with the text `brain: <kind>` (`limit`, `CancelledError` for cancelled and stopped, `TimeoutError` for the voice question given up as too late), with no word of the question or of an error's message; a failed researcher request in an answered run marks its own entry only | ✓ 2026-12-23 | |
| 3.3 | test | R9 | `tests/test_brain_records.py` | BREC-AC14, AC 5 | A run answered by a closing request has `metadata` `answered_at_limit` true and no error status; a run answered before any limit, also after a researcher's closing request, and one whose closing request gave no words have no such key | ✓ 2026-12-23 | |
| 3.4 | test | R11 | `tests/test_brain_records.py` | BREC-AC16, AC 9 | With a Phoenix that cannot be reached, refuses the key or never answers, reply and journal entry are those of a run without a key; with the exporter held, `SEND_TIMEOUT_SECONDS` patched long and the loop's default executor set to one worker, two `think` runs both give their replies before the exporter is released | ✓ 2026-12-23 | |
| 3.5 | code | R8, R9 | `src/homespeaker/tracing.py` | | `send_run_trace` gains `failure: str = ""` and `answered_at_limit: bool = False`. The run's entry without an answer has the error status with `redact(failure)` as its text, none when empty; a turn's entry keeps the cause of its failed call (AGT-B45), and call entries keep their causes. `answered_at_limit: true` goes into the own entry's `metadata` only when true | ✓ 2026-12-23 | |
| 3.6 | code | R8, R9 | `src/homespeaker/brain/service.py` | | `_trace` passes `failure` only when `answer is None`, as `f"{STAGE}: {kind}"`, where `kind` is its `cause`, except that `"CancelledError"` becomes `"TimeoutError"` when `run.given_up and not run.lost and not run.stopped`; `all_model_calls(cause)` keeps getting `cause`. It passes `answered_at_limit=answer is not None and run.recorder.answered_at_limit` | ✓ 2026-12-23 | |
| 3.7 | code | R11 | `src/homespeaker/brain/service.py` | | `_trace` runs `send_run_trace` (with `functools.partial`) through `run_in_executor` on a module-level `ThreadPoolExecutor(max_workers=MAX_RUNS, thread_name_prefix="trace")`, so that waiting traces take no thread of the default pool that the journal write uses; `close()` still waits for it. The signature of `_trace` does not change | ✓ 2026-12-23 | |

## 3. Verification

- `uv run pytest tests/test_tracing.py tests/test_brain_records.py tests/test_gateway_tracing.py tests/test_voice_check.py tests/test_agent_evaluation.py`
- `uv run pytest tests/test_brain_limits.py tests/test_gateway_compose.py tests/test_readme.py tests/test_setup.py tests/test_stack.py tests/test_thermal_exporter.py`
- `uv run pytest tests/test_costs.py tests/test_journal.py tests/test_telegram_bot.py tests/test_unanswered_gateway.py tests/test_unanswered_notes.py tests/test_unanswered_telegram.py`
- `make check`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_tracing.py` | `uv run pytest tests/test_tracing.py tests/test_brain_records.py tests/test_gateway_tracing.py tests/test_voice_check.py tests/test_agent_evaluation.py` |
| AC 2 | `tests/test_brain_records.py` | `uv run pytest tests/test_tracing.py tests/test_brain_records.py tests/test_gateway_tracing.py tests/test_voice_check.py tests/test_agent_evaluation.py` |
| AC 3 | `tests/test_tracing.py` | `uv run pytest tests/test_tracing.py tests/test_brain_records.py tests/test_gateway_tracing.py tests/test_voice_check.py tests/test_agent_evaluation.py` |
| AC 4 | `tests/test_tracing.py` | `uv run pytest tests/test_tracing.py tests/test_brain_records.py tests/test_gateway_tracing.py tests/test_voice_check.py tests/test_agent_evaluation.py` |
| AC 5 | `tests/test_brain_records.py` | `uv run pytest tests/test_tracing.py tests/test_brain_records.py tests/test_gateway_tracing.py tests/test_voice_check.py tests/test_agent_evaluation.py` |
| AC 6 | `tests/test_brain_records.py` | `uv run pytest tests/test_tracing.py tests/test_brain_records.py tests/test_gateway_tracing.py tests/test_voice_check.py tests/test_agent_evaluation.py` |
| AC 7 | `tests/test_tracing.py` | `uv run pytest tests/test_tracing.py tests/test_brain_records.py tests/test_gateway_tracing.py tests/test_voice_check.py tests/test_agent_evaluation.py` |
| AC 8 | `tests/test_brain_records.py` | `uv run pytest tests/test_tracing.py tests/test_brain_records.py tests/test_gateway_tracing.py tests/test_voice_check.py tests/test_agent_evaluation.py` |
| AC 9 | `tests/test_brain_records.py` | `uv run pytest tests/test_tracing.py tests/test_brain_records.py tests/test_gateway_tracing.py tests/test_voice_check.py tests/test_agent_evaluation.py` |
| AC 10 | `tests/test_brain_records.py` | `make check` |

## 4. Docs to update

- None
