---
task: joined-traces
complexity: complex
status: planned
specs: [docs/specs/agent-traces.spec.md, docs/specs/voice-hand-over.spec.md, docs/specs/brain-records.spec.md, docs/specs/brain-client.spec.md, docs/specs/follow-up-turn.spec.md, docs/specs/voice-turn.spec.md, docs/specs/text-agent.spec.md, docs/specs/dev-checks.spec.md]
---

# Plan: one trace for a handed-over question, one session for a spoken conversation

## 0. Hand-off

- Triage note: `docs/tasks/joined-traces.triage.md`. Hand-off: `docs/tasks/joined-traces.handoff.md`.
- Specs read: `agent-traces`, `voice-hand-over`, `brain-client`, `brain-records`, `follow-up-turn` and `dev-checks` (`DEV-B1`), and the note `docs/research/phoenix-traces-in-parts-and-sessions.rsrch.md`.
- Opened beyond the reading list: `brain/server.py`, `brain/client.py`, `agent.py`, `records.py`, `conversation.py` and `brain/assistant.py` (where a request is read, how a turn is marked handed over, what else reads `Incoming`); `tests/test_brain_client.py`, `tests/test_brain_records.py`, `tests/test_gateway_tracing.py`, `tests/test_gateway_follow_up.py` and `tests/test_gateway_follow_up_hand_over.py` (helpers and pinned signatures); `docs/setup-guide.md` (whether its Traces section becomes false); `Makefile`, `pyproject.toml` and `tempergraph.commands.json` (commands).
- Why this design: the gateway chooses the trace id and the id of the hand-over entry before it asks, passes them as a W3C `traceparent`, and uses them when it builds its trace later, so neither program waits for the other. Phoenix puts the parts together in either order (research F1 to F4).
- Complexity: 2 phases, but more than 12 rows, more than 6 test rows, 11 files and more than 200,000 bytes of named files (`tests/test_brain_records.py`, `tests/test_tracing.py`, `brain/service.py`, `gateway/turn.py` and the rest).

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

### Phase 2: The gateway's share

Goal: the gateway tells the brain where the turn's trace is, and each spoken conversation is one session over both programs.
Weight: heavy (many-tests)

## 3. Verification

- `make check`
- `uv run pytest tests/test_tracing.py tests/test_brain_client.py tests/test_brain_records.py`
- `uv run pytest tests/test_gateway_hand_over.py tests/test_gateway_tracing.py tests/test_gateway_sessions.py`

## 4. Docs to update

- None: discovery has already written the specs, and `README.md` and the Traces section of `docs/setup-guide.md` say nothing that joining or sessions makes false
