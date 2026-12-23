---
task: joined-traces
complexity: complex
status: completed
specs: [docs/specs/agent-traces.spec.md, docs/specs/voice-hand-over.spec.md, docs/specs/brain-records.spec.md, docs/specs/brain-client.spec.md, docs/specs/follow-up-turn.spec.md, docs/specs/voice-turn.spec.md, docs/specs/text-agent.spec.md, docs/specs/dev-checks.spec.md]
---

# Plan: one trace for a handed-over question, one session for a spoken conversation

## 0. Hand-off

- Triage note: `docs/tasks/joined-traces.triage.md`. Hand-off: `docs/tasks/joined-traces.handoff.md`.
- Specs read: `agent-traces`, `voice-hand-over`, `brain-client`, `brain-records`, `follow-up-turn` and `dev-checks` (`DEV-B1`), and the note `docs/research/phoenix-traces-in-parts-and-sessions.rsrch.md`.
- Opened beyond the reading list: `brain/server.py`, `brain/client.py`, `agent.py`, `records.py`, `conversation.py` and `brain/assistant.py` (where a request is read, how a turn is marked handed over, what else reads `Incoming`); `tests/test_brain_client.py`, `tests/test_brain_records.py`, `tests/test_gateway_tracing.py`, `tests/test_gateway_follow_up.py` and `tests/test_gateway_follow_up_hand_over.py` (helpers and pinned signatures); `docs/setup-guide.md` (whether its Traces section becomes false); `Makefile`, `pyproject.toml` and `tempergraph.commands.json` (commands); `cli.py` (`_think`), `voice/check.py`, `tests/test_voice_check.py`, `tests/test_agent_evaluation.py` and `tests/fake_claude_brain.py` (`service_on_socket`) (the commands whose traces `TRACE-AC10` names).
- Why this design: the gateway chooses the trace id and the id of the hand-over entry before it asks, passes them as a W3C `traceparent`, and uses them when it builds its trace later, so neither program waits for the other. Phoenix puts the parts together in either order (research F1 to F4).
- Complexity: 2 phases, but more than 12 rows, more than 6 test rows, 13 files and more than 200,000 bytes of named files (`tests/test_brain_records.py`, `tests/test_tracing.py`, `brain/service.py`, `gateway/turn.py` and the rest).

### Design, phase 1 (R1, R4, R6, R7, R8, R9, R12)

- `src/homespeaker/tracing.py`, new public names:
  - `@dataclass(frozen=True) class TraceContext` with `trace_id: int`, `span_id: int` and a method `traceparent() -> str` returning `00-<32 hex>-<16 hex>-01`, lower case. The flags are always `01`.
  - `new_trace_context() -> TraceContext`, ids from OpenTelemetry's `RandomIdGenerator`.
  - `read_trace_context(text: str | None) -> TraceContext | None`: `re.fullmatch` of `00-([0-9a-f]{32})-([0-9a-f]{16})-[0-9a-f]{2}`; `None` for anything else and for an id of zeros only. Not the library's `TraceContextTextMapPropagator`, which also takes other versions and surrounding blanks (`BREC-B33` leaves those out). The received flags are dropped.
  - `new_session_name() -> str`: `secrets.token_hex(16)`.
  - `read_session_name(text: str | None) -> str | None`: the text when it fully matches `[0-9a-f]{32}`, else `None`.
- `send_trace` gains `session: str | None = None` and `context: TraceContext | None = None` (the ids of this turn's trace, already given to the brain). `send_run_trace` gains `session: str | None = None` and `below: TraceContext | None = None`. All are keyword arguments with defaults, so `cli.py`, `voice/check.py` and `agent_evaluation.py` do not change and their traces hold no session.
- `_build_spans`:
  - With a session, the own entry gets the attribute `session.id`.
  - With `below`, the own entry's parent context is `trace.set_span_in_context(NonRecordingSpan(SpanContext(below.trace_id, below.span_id, is_remote=True, trace_flags=TraceFlags(TraceFlags.SAMPLED))), Context())`; without it, `Context()` as today. The sampled flag is set here, so the default sampler never drops a run.
  - With `context`, the provider gets `id_generator=`, a small subclass of `RandomIdGenerator` whose `generate_trace_id` returns `context.trace_id` and whose `generate_span_id` returns a once-set next id when there is one. The next id is set to `context.span_id` just before the span of the first tool call that is not failed, has no `task_id` and is named `ask_smart_agent.__name__` (from `homespeaker.hand_over_tool`) is started, and of no other.
  - Entry names, times, project and every other attribute stay as they are.
- `src/homespeaker/brain/messages.py`: `Incoming` gains, after `earlier`, `trace_context` and `session_name`, both `field(default=None, repr=False)` of the type `Annotated[str | None, BeforeValidator(...)]` whose validator returns the value when it is a `str` and `None` otherwise, so a value of any JSON kind leaves the line readable (U6). The form is not checked here.
- `src/homespeaker/brain/service.py`, `_trace`: pass `below=tracing.read_trace_context(run.incoming.trace_context)` and `session=tracing.read_session_name(run.incoming.session_name)`. Nothing else reads the two fields: they reach no model, journal, memory or log. A background task's `Incoming` is built without them, as are those of the bot and of `think`.

### Design, phase 2 (R2, R3, R4, R5, R6, R10, R11, R12)

- `src/homespeaker/gateway/turn.py`:
  - A small class `SpokenSessions` with `name_for(earlier: tuple[Exchange, ...]) -> str`: when `earlier` is empty it draws `tracing.new_session_name()` and keeps it; it returns the kept name. `TurnParts` gains `sessions: SpokenSessions = field(default_factory=SpokenSessions)` as its last field, so `gateway/service.py` does not change and a restarted gateway starts anew.
  - `Turn.__init__` sets `self.session = parts.sessions.name_for(self.earlier)` right after it reads `self.earlier`, once, and `self.trace_context: tracing.TraceContext | None = None`. A follow-up turn that the wake word takes over keeps both.
  - `settle` passes `session=self.session` and `context=self.trace_context` to `tracing.send_trace`.
- `src/homespeaker/gateway/hand_over.py`, `_ask_brain`: only when `turn.parts.settings.phoenix_api_key` is set, set `turn.trace_context = tracing.new_trace_context()` and build `Incoming` with `trace_context=turn.trace_context.traceparent()` and `session_name=turn.session`; without the key both stay `None`.
- `tests/test_gateway_tracing.py`: the wrapper `send_and_tell` pins the keywords of `send_trace`; it takes and forwards `session` and `context` too.

### Tests, for the rows

- Phase 1: `tests/test_tracing.py` (`TRACE-AC6` with `below`, flags `00` in the message included; `TRACE-AC7`; `TRACE-AC10` for `ask` and `eval`; `TRACE-AC11`; the chosen ids go to one hand-over entry when a failed call precedes it), `tests/test_brain_records.py` (`BREC-AC4`, `BREC-AC26`, `TRACE-AC9`, `TRACE-AC10` for a message of Telegram and a background task), `tests/test_brain_client.py` (`BASK-AC1` with both values; `BASK-AC16`, `BASK-AC17`).
- `TRACE-AC10` names `think`, `voice-check` and `eval` too. Each is run as the command itself, so that a session given by the command or by what it calls fails its test: `think` in `tests/test_brain_records.py` against the service on its socket, `voice-check` in `tests/test_voice_check.py`, `eval` in `tests/test_agent_evaluation.py` (rows 1.17 to 1.19). They are test rows with no code row, as none of the three gives a session.
- Phase 2: `tests/test_gateway_hand_over.py` (`HAND-AC20`, `HAND-AC21`, `HAND-AC17`; `TRACE-AC6` with a real `BrainService` for an answered, pending, failed and cancelled run; `TRACE-AC12`), the new file `tests/test_gateway_sessions.py` (`TRACE-AC8`, `TRACE-AC11` for two gateways, `FUP-AC14` for a follow-up turn answered with the word of silence after a handed-over one), `tests/test_gateway_tracing.py`.
- A test that asserts which part is sent first forces that order by holding the other part's export, never by timing. In a joined trace both own entries are named `turn`: the turn's has no parent, the run's has the hand-over entry.
- Guard rows (they pass at the base commit): `BASK-AC16`, `BASK-AC17`, `HAND-AC17`, `FUP-AC14` (R10) and the unchanged answer, time and hand-over with a Phoenix that never answers (R11).

### Points settled for the plan

- U5: without its key the gateway gives neither value (`HAND-B25` and `HAND-B26` speak only of a gateway that has it), and the run is its own trace as today. An orderly stop waits for `settle`, so only a killed gateway leaves a run below an entry that never arrives; it then shows as a root (research F3). No code.
- U6: R8, by the field type above.
- U7, to be named in the pull request: in a follow-up turn whose brain connection breaks or is cut by a stop, the brain may already have sent the run's trace when the gateway judges the turn from the second answer. It could matter only if that answer were the word of silence, which the second asking is not told of (`FUP-B9`, which also says that the hand-over has shown the question meant). The brain sends that run's trace today too. No code: what counts as meant belongs to `follow-up-turn.spec.md`.
- U8: entry times stay as they are.
- Two sessions among one turn's earlier exchanges cannot happen: an exchange is added only by a turn that is not over, or by `_end_turn` before the next turn is made (`gateway/service.py`, `_end_turn`; `turn.py`, `sent`), and a turn given nothing has just emptied the memory. So one kept name is enough for `TRACE-B8`.
- The `BASK-B20` scenario also states a tracing outcome that `agent-traces` and `brain-records` own. The plan adds nothing for it: the `BASK-AC17` test asserts that the message is answered, and the `BREC-AC4` test how it is traced.
- The other `Left to the plan` lines: the sampled flag is in phase 1; both entries keep the name `turn`, as no spec names either; several hand-over calls are covered by the first call that did not fail (R2); the turn's session is read once at its start (R3); a run that never starts has nothing to join, and a part whose other part is lost stays alone (research F3, F5), with no code; `ask`, `voice-check` and `eval` are R6; a line over 4 MiB or not JSON stays unread, as today.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1, AC 2 | The brain sends the run of a message with a trace context as part of the named trace, below the named entry, also when pending, failed or cancelled and in either order of sending | TRACE-B6, BREC-B5, TRACE-AC6, BREC-AC4 |
| R2 | AC 1, AC 2 | With its key, the gateway gives the brain a trace context that names the turn's trace and the entry of the call that handed the question over, and sends that trace and entry under those ids | HAND-B25, HAND-AC20, TRACE-B6 |
| R3 | AC 5 | The turns of one spoken conversation hold one `session.id` on their own entry, and a turn given nothing remembered holds a new one | TRACE-B8, TRACE-B9, TRACE-AC8 |
| R4 | AC 5 | The gateway gives the brain the conversation's session name, and the brain puts it on the run's own entry | HAND-B26, TRACE-B10, HAND-AC21, TRACE-AC9 |
| R5 | AC 6 | A session name is 32 random lower case hexadecimal digits and is in no log line above DEBUG | TRACE-B12, TRACE-B13, TRACE-AC11, TRACE-AC12 |
| R6 | AC 3 | A question not handed over, a message of Telegram, a question of the terminal and a background task are traces of their own, and all but spoken turns and their runs hold no session | BREC-B5, TRACE-B11, TRACE-AC10, BREC-AC10 |
| R7 | AC 7 | In a joined trace each model call is costed on one own entry, and the gateway's part holds no word of the brain's reply | TRACE-B7, TRACE-AC7, HAND-B21, HAND-AC17 |
| R8 | AC 9 | A trace context or session name that is not text of its form is left out, and the message is answered | BREC-B33, BREC-AC26 |
| R9 | AC 10 | A message carries both values when given, an unknown value is ignored and a missing one is allowed, so either program works with the other's older version | BASK-B1, BASK-B19, BASK-B20, BASK-AC1, BASK-AC16, BASK-AC17 |
| R10 | AC 4 | A follow-up turn not meant for the speaker leaves nothing in Phoenix | FUP-B14, FUP-AC14 |
| R11 | AC 8 | With no key, or a Phoenix that is down, slow or refuses the key, answers, their time and the hand-over are unchanged | TRACE-B5, BREC-B22, BREC-B23, TURN-B38, AGT-B18, AGT-B19 |
| R12 | AC 11 | `make check` passes | DEV-B1, DEV-AC1 |

## 2. Phases

### Phase 1: The trace builder and the brain's share

Goal: the trace builder can give a turn's trace chosen ids and a session, and the brain joins a run to the trace and session that its message names, leaving out what it cannot use.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 1.1 | test | R1, R2 | `tests/test_tracing.py` | TRACE-AC6, AC 1 | Add a test, commented `# TRACE-AC6, AC 1`: a turn with a call of `ask_smart_agent` sent by `send_trace(context=new_trace_context())` has that trace id and gives the context's entry id to that call's entry; a run sent by `send_run_trace(below=read_trace_context(...))` with the context's `traceparent()`, also with its flags rewritten to `00`, is in that trace with its own entry below that entry. `traceparent()` is `00-<32 hex>-<16 hex>-01` | ✓ 2026-12-23 | |
| 1.2 | test | R2 | `tests/test_tracing.py` | TRACE-AC6, AC 1 | Add a test, commented `# TRACE-AC6, AC 1`: in a turn where a failed `ask_smart_agent` call precedes two that did not fail, the context's entry id is on the first call that did not fail and on no other entry, and every entry id of the trace differs | ✓ 2026-12-23 | |
| 1.3 | test | R7 | `tests/test_tracing.py` | TRACE-AC7, AC 7 | Add a test, commented `# TRACE-AC7, AC 7`: in a trace joined by `context` and `below`, the own entry of the turn holds the `calls_cost` of its one call and the own entry of the run that of its two; both are named `turn`, the turn's with no parent and the run's below the hand-over's entry | ✓ 2026-12-23 | |
| 1.4 | test | R5 | `tests/test_tracing.py` | TRACE-AC11, AC 6 | Add a test, commented `# TRACE-AC11, AC 6`: `new_session_name()` gives 32 lower case hexadecimal digits, two calls differ, and `read_session_name` gives such a name back and `None` for `None`, a capital letter, a space or another length | ✓ 2026-12-23 | |
| 1.5 | test | R6 | `tests/test_tracing.py` | TRACE-AC10, AC 3 | Add a test, commented `# TRACE-AC10, AC 3`: the traces of `cli.main(["ask", ...])` and of `send_trace(..., evaluation=True)` hold `session.id` on no entry and their own entry has no parent | ✓ 2026-12-23 | A question of the terminal and of an evaluation stays a trace of its own, in no session |
| 1.6 | test | R1, R6 | `tests/test_brain_records.py` | BREC-AC4, TRACE-AC6, AC 2 | Add a test, commented `# BREC-AC4, TRACE-AC6, AC 2, AC 3`: with the key, an answered, a failed and a cancelled run of messages whose `Incoming` has `trace_context` are each sent once, in the named trace with the run's own entry below the named entry, the failed and cancelled ones marked as errors; a message without it is a trace of its own | ✓ 2026-12-23 | |
| 1.7 | test | R8 | `tests/test_brain_records.py` | BREC-AC26, AC 9 | Add a test, commented `# BREC-AC26, AC 9`: a trace context with a trace id or entry id of zeros, another version, surrounding blanks or capitals, and a number, a list or an object in its place (sent as a raw request line where the type forbids it), is answered and traced as a trace of its own; a session name with a capital or a space, or not text, gives no `session.id`; a usable context with an unusable name joins the trace with no `session.id` | ✓ 2026-12-23 | |
| 1.8 | test | R4 | `tests/test_brain_records.py` | TRACE-AC9, AC 5 | Add a test, commented `# TRACE-AC9, AC 5`: the run's own entry of a voice message with a `session_name` holds it as `session.id`, also when no part of the turn is ever sent; the name is in no other entry attribute, in the journal or in what the model is sent | ✓ 2026-12-23 | |
| 1.9 | test | R6 | `tests/test_brain_records.py` | TRACE-AC10, AC 3 | Add a test, commented `# TRACE-AC10, AC 3`: a message with `trace_context` and `session_name` starts a background task, and the task's trace is one of its own with no parent and no `session.id`; a Telegram message with neither holds no `session.id` | ✓ 2026-12-23 | |
| 1.10 | test | R9 | `tests/test_brain_client.py` | BASK-AC1, AC 10 | Add a test, commented `# BASK-AC1, AC 10`: an `Incoming` with `trace_context` and `session_name` reaches the handler with both values as given, and neither is in its `repr` | ✓ 2026-12-23 | |
| 1.11 | test | R9 | `tests/test_brain_client.py` | BASK-AC16, AC 10 | Add a test, commented `# BASK-AC16, AC 10`: raw request lines written to the socket with an unknown value, one in the request and one in its message, are answered as the same line without it | ✓ 2026-12-23 | A request with a value the brain does not know is answered |
| 1.12 | test | R9 | `tests/test_brain_client.py` | BASK-AC17, AC 10 | Add a test, commented `# BASK-AC17, AC 10`: a raw request line whose message holds only `text`, `conversation` and `source`, with no other value in the request, is answered | ✓ 2026-12-23 | A request of an older program is answered |
| 1.17 | test | R6 | `tests/test_brain_records.py` | TRACE-AC10, AC 3 | Add a test, commented `# TRACE-AC10, AC 3`, with the fixtures `home`, `claude` (answering `Done.`) and `traced`: under `service_on_socket()`, `await asyncio.to_thread(cli.main, ["think", "a thought"])` (the command runs an event loop of its own) returns `cli.EXIT_OK`; after waiting with `until` for the run's trace, its own entry has no parent and `sessions_held(traced)` is empty. Import `cli` from `homespeaker` | ✓ 2026-12-23 | A question of `think` stays a trace of its own, in no session |
| 1.18 | test | R6 | `tests/test_voice_check.py` | TRACE-AC10, AC 3 | Add a test, commented `# TRACE-AC10, AC 3`: after `keep_traces`, `voice_check` of a recording returns `cli.EXIT_OK`; there is one `turn` entry, it has no parent, and no exported span holds `session.id` | ✓ 2026-12-23 | The trace of `voice-check` stays one of its own, in no session |
| 1.19 | test | R6 | `tests/test_agent_evaluation.py` | TRACE-AC10, AC 3 | In `test_every_run_sends_one_trace_to_the_evaluations_project`, add the comment line `# TRACE-AC10, AC 3` and assert that no `turn` entry has a parent and no exported span holds `session.id` | ✓ 2026-12-23 | The traces of `eval` stay traces of their own, in no session |
| 1.13 | code | R1, R2, R5, R8, R12 | `src/homespeaker/tracing.py` | | Add the frozen dataclass `TraceContext(trace_id: int, span_id: int)` with `traceparent() -> str` returning `00-<32 hex>-<16 hex>-01` in lower case; `new_trace_context() -> TraceContext` with ids of OpenTelemetry's `RandomIdGenerator`; `read_trace_context(text: str \| None) -> TraceContext \| None` by `re.fullmatch` of `00-([0-9a-f]{32})-([0-9a-f]{16})-[0-9a-f]{2}`, `None` for anything else and for an id of zeros, the flags dropped; `new_session_name() -> str` as `secrets.token_hex(16)`; `read_session_name(text: str \| None) -> str \| None` giving the text only when it fully matches `[0-9a-f]{32}` | ✓ 2026-12-23 | |
| 1.14 | code | R1, R2, R4, R6, R7, R12 | `src/homespeaker/tracing.py` | | Add keyword arguments with default `None`: `session` and `context` to `send_trace`, `session` and `below` to `send_run_trace`, passed to `_build_spans`. With `session` the own entry gets `session.id`. With `below` the own entry's parent context is `trace.set_span_in_context(NonRecordingSpan(SpanContext(below.trace_id, below.span_id, is_remote=True, trace_flags=TraceFlags(TraceFlags.SAMPLED))), Context())`, else `Context()`. With `context` the provider gets `id_generator=`, a subclass of `RandomIdGenerator` whose `generate_trace_id` returns `context.trace_id` and whose `generate_span_id` returns a once-set next id if any; set it to `context.span_id` just before starting the span of the first tool call that is not failed, has no `task_id` and is named `ask_smart_agent.__name__` (from `homespeaker.hand_over_tool`). Names, times, project and other attributes stay. Existing callers and the tests that pin these signatures need no change for defaulted keywords (the wrapper of `send_trace` in `tests/test_gateway_tracing.py` is row 2.10) | ✓ 2026-12-23 | |
| 1.15 | code | R4, R8, R9, R12 | `src/homespeaker/brain/messages.py` | | After `earlier`, add to `Incoming` the fields `trace_context` and `session_name`, each `field(default=None, repr=False)` of type `Annotated[str \| None, BeforeValidator(...)]`, whose validator returns the value when it is a `str` and `None` otherwise. Tests build `Incoming` by position only up to `earlier`, so none breaks | ✓ 2026-12-23 | |
| 1.16 | code | R1, R4, R6, R8, R12 | `src/homespeaker/brain/service.py` | | In `_trace`, pass to `send_run_trace` `below=tracing.read_trace_context(run.incoming.trace_context)` and `session=tracing.read_session_name(run.incoming.session_name)`. Nothing else reads the two fields, and a background task's `Incoming` is built without them | ✓ 2026-12-23 | |

### Phase 2: The gateway's share

Goal: the gateway tells the brain where the turn's trace is, and each spoken conversation is one session over both programs.
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 2.1 | test | R2, R11 | `tests/test_gateway_hand_over.py` | HAND-AC20, AC 1 | Add a test, commented `# HAND-AC20, AC 1`: with `exported`, the `trace_context` the brain gets names the trace id of the turn's sent trace and the entry id of its `ask_smart_agent` entry, and two handed-over questions name two traces. Without `PHOENIX_API_KEY` the brain gets `None` for both values | ✓ 2026-12-23 | |
| 2.2 | test | R4 | `tests/test_gateway_hand_over.py` | HAND-AC21, AC 5 | Add a test, commented `# HAND-AC21, AC 5`: the `session_name` the brain gets is the `session.id` on the turn's own entry; two handed-over questions of one conversation come with the same name, and one after the quiet time with another | ✓ 2026-12-23 | |
| 2.3 | test | R1, R2 | `tests/test_gateway_hand_over.py` | TRACE-AC6, AC 1, AC 2 | Add a test, commented `# TRACE-AC6, AC 1, AC 2`, with a real `BrainService` (as `service_on_socket`) and the key, parametrized over an answered, a pending, a failed and a cancelled run and over which part is sent first: the exporter holds the other part's export (the run's own entry has a parent, the turn's none) so the order is forced, not timed. The run's own entry is in the turn's trace below the `ask_smart_agent` entry, marked as an error when failed or cancelled | ✓ 2026-12-23 | |
| 2.4 | test | R5 | `tests/test_gateway_hand_over.py` | TRACE-AC12, AC 6 | Add a test, commented `# TRACE-AC12, AC 6`: at `SPEAKER_LOG_LEVEL=INFO`, after an answered question and a handed-over one worked on by a real `BrainService`, no log record at INFO or above, of either program or a library, holds the session name read from the turn's entry | ✓ 2026-12-23 | |
| 2.5 | test | R7 | `tests/test_gateway_hand_over.py` | HAND-AC17, AC 7 | In `test_the_trace_holds_the_work_of_the_text_agent_only`, add `AC 7` to the comment and assert that the turn's entry holds as `cost_usd` the `calls_cost` of the text agent's calls only | ✓ 2026-12-23 | What the gateway gives the trace holds no word of the brain's reply and costs the text agent's calls only |
| 2.6 | test | R11 | `tests/test_gateway_hand_over.py` | AC 8 | In `test_a_handed_over_turn_is_traced_once_and_waits_for_no_trace`, add `AC 8` to the comment and assert that each request still has the question as `text` and a `wait_seconds` above 0 and at most 12 while Phoenix does not answer | ✓ 2026-12-23 | With a Phoenix that never answers, the answer, its time and the hand-over are unchanged |
| 2.7 | test | R3, R12 | `tests/test_gateway_sessions.py` | TRACE-AC8, AC 5, AC 11 | New file, one test or more commented `# TRACE-AC8, AC 5, AC 11`, with the fake gateway, model and Phoenix: a turn, a meant follow-up turn, a follow-up that the wake word takes over and a failing second turn hold one `session.id` on their own entry; a turn after the quiet time, one after a first turn that failed and one of a restarted gateway hold another | ✓ 2026-12-23 | |
| 2.8 | test | R5 | `tests/test_gateway_sessions.py` | TRACE-AC11, AC 6 | Add a test, commented `# TRACE-AC11, AC 6`: two gateways with devices of the same name, each beginning a conversation at the same time, give different `session.id` values of 32 lower case hexadecimal digits | ✓ 2026-12-23 | |
| 2.9 | test | R10 | `tests/test_gateway_sessions.py` | FUP-AC14, AC 4 | Add a test, commented `# FUP-AC14, AC 4`: after a handed-over turn, a follow-up turn answered with the word of silence adds no entry to Phoenix and asks the brain nothing | ✓ 2026-12-23 | A follow-up turn not meant for the speaker leaves nothing in Phoenix |
| 2.10 | test | R11 | `tests/test_gateway_tracing.py` | AC 8 | In `test_without_the_phoenix_key_a_question_is_answered_and_nothing_is_sent`, let `send_and_tell` take `session: str \| None = None` and `context: tracing.TraceContext \| None = None` and forward both to `send_trace`; add `AC 8` to the comment | ✓ 2026-12-23 | Without the key a question is answered and nothing is sent |
| 2.11 | code | R3, R5, R12 | `src/homespeaker/gateway/turn.py` | | Add the class `SpokenSessions` with `name_for(earlier: tuple[Exchange, ...]) -> str`, which draws `tracing.new_session_name()` and keeps it when `earlier` is empty (or none is kept yet) and returns the kept name; add `sessions: SpokenSessions = field(default_factory=SpokenSessions)` as the last field of `TurnParts`. No test builds `TurnParts`, so none breaks | ✓ 2026-12-23 | |
| 2.12 | code | R2, R3, R12 | `src/homespeaker/gateway/turn.py` | | In `Turn.__init__`, right after `self.earlier`, set `self.session = parts.sessions.name_for(self.earlier)` once, and `self.trace_context: tracing.TraceContext \| None = None`; a follow-up turn taken over by the wake word keeps both. In `settle`, pass `session=self.session` and `context=self.trace_context` to `tracing.send_trace` | ✓ 2026-12-23 | |
| 2.13 | code | R2, R4, R11, R12 | `src/homespeaker/gateway/hand_over.py` | | In `_ask_brain`, only when `turn.parts.settings.phoenix_api_key` is set, set `turn.trace_context = tracing.new_trace_context()` and build `Incoming` with `trace_context=turn.trace_context.traceparent()` and `session_name=turn.session`; without the key both stay `None`. Import `tracing` from `homespeaker` | ✓ 2026-12-23 | |

## 3. Verification

- `make check`
- `uv run pytest tests/test_tracing.py tests/test_brain_client.py tests/test_brain_records.py`
- `uv run pytest tests/test_gateway_hand_over.py tests/test_gateway_tracing.py tests/test_gateway_sessions.py`
- `uv run pytest tests/test_agent_evaluation.py tests/test_brain_limits.py tests/test_brain_service.py tests/test_gateway_turn.py tests/test_journal.py tests/test_readme.py tests/test_stages.py tests/test_voice_check.py tests/test_unanswered_hand_over.py`

`make check` runs the lint, the format, the types, the shell syntax and the whole test suite, so every test that carries an id of a spec of this work, globs the spec files or names a changed file is run.

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_gateway_hand_over.py` | `uv run pytest tests/test_gateway_hand_over.py tests/test_gateway_tracing.py tests/test_gateway_sessions.py` |
| AC 2 | `tests/test_gateway_hand_over.py` | `uv run pytest tests/test_gateway_hand_over.py tests/test_gateway_tracing.py tests/test_gateway_sessions.py` |
| AC 3 | `tests/test_brain_records.py` | `uv run pytest tests/test_tracing.py tests/test_brain_client.py tests/test_brain_records.py` |
| AC 4 | `tests/test_gateway_sessions.py` | `uv run pytest tests/test_gateway_hand_over.py tests/test_gateway_tracing.py tests/test_gateway_sessions.py` |
| AC 5 | `tests/test_gateway_sessions.py` | `uv run pytest tests/test_gateway_hand_over.py tests/test_gateway_tracing.py tests/test_gateway_sessions.py` |
| AC 6 | `tests/test_gateway_sessions.py` | `uv run pytest tests/test_gateway_hand_over.py tests/test_gateway_tracing.py tests/test_gateway_sessions.py` |
| AC 7 | `tests/test_tracing.py` | `uv run pytest tests/test_tracing.py tests/test_brain_client.py tests/test_brain_records.py` |
| AC 8 | `tests/test_gateway_hand_over.py` | `uv run pytest tests/test_gateway_hand_over.py tests/test_gateway_tracing.py tests/test_gateway_sessions.py` |
| AC 9 | `tests/test_brain_records.py` | `uv run pytest tests/test_tracing.py tests/test_brain_client.py tests/test_brain_records.py` |
| AC 10 | `tests/test_brain_client.py` | `uv run pytest tests/test_tracing.py tests/test_brain_client.py tests/test_brain_records.py` |
| AC 11 | `tests/test_gateway_sessions.py` | `make check` |

## 4. Docs to update

- None: discovery has already written the specs, and `README.md` and the Traces section of `docs/setup-guide.md` say nothing that joining or sessions makes false
