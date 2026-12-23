---
task: trace-details
complexity: complex
status: planned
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
| R12 | AC 2, AC 10 | What a run's trace already holds stays in the new tree, each criterion of it has a test, and `make check` passes | BREC-AC4, BREC-AC5, BREC-AC7, BREC-AC9, BREC-AC10, BREC-AC11, BREC-AC17, BREC-AC18, BREC-AC19, BREC-AC20 |

## 2. Phases

### Phase 1: Source, numbers and cost

Goal: every trace of a turn or a run says where its question came from, its model calls show cached tokens and searches, and its own entry holds its cost, and a run's its searches; a trace that cannot be built still harms no question (R1 to R5, R11 for building).
Weight: light

### Phase 2: Research tasks and call names

Goal: a run's trace is a tree with each research task's calls below its `task` entry and three names for the three kinds of model request, holding all it held before, with the same recorded lists (R6, R7, R10, R12).
Weight: heavy (many-tests)

### Phase 3: How a run ended

Goal: the run's entry shows a failure with stage and kind or the mark of an answer at a limit, and no reply waits for a trace (R8, R9, R11 for sending).
Weight: light

## 3. Verification

- `uv run pytest tests/test_tracing.py tests/test_brain_records.py tests/test_gateway_tracing.py tests/test_voice_check.py tests/test_agent_evaluation.py`
- `make check`

## 4. Docs to update

- None
