---
task: ask-the-smart-agent
complexity: complex
status: planned
specs: [docs/specs/voice-hand-over.spec.md, docs/specs/text-agent.spec.md, docs/specs/voice-turn.spec.md, docs/specs/question-journal.spec.md, docs/specs/agent-evaluation.spec.md, docs/specs/evaluation.spec.md, docs/specs/voice-gateway.spec.md, docs/specs/brain-client.spec.md]
---

# Plan: the speaker hands over what it cannot look up

## 0. Hand-off

- Triage note: `docs/tasks/ask-the-smart-agent.triage.md`; hand-off: `docs/tasks/ask-the-smart-agent.handoff.md`
- Specs read: the files in `specs` above
- Why this design: the agent only learns that a program's tool can end its turn, and the gateway does the rest in a module of its own, so `gateway/turn.py` changes little. `TurnResult.answer` stays a `str` (empty after a hand-over), because `telegram/brain.py` and `tracing.py` may not change and `str | None` would break the first under mypy.
- Complex: more than 10 files and 12 rows. The exact tool description and both instruction lines are in `docs/tasks/ask-the-smart-agent.task.md` (lines 15-19, 23, 63); copy them from there, character for character, keeping the description's line breaks.

### Design: agent and evaluation

- `src/homespeaker/tools.py`: `ToolRegistry.with_tool(function) -> ToolRegistry` returns a new registry with one tool more and leaves the old one as it is.
- `src/homespeaker/agent.py`: `run_turn(..., hand_over: Callable[..., object] | None = None, lines: Sequence[str] = ())`. The instructions are the file's text followed by each line and `\n`; with no line, exactly the file's text. With `hand_over`, the turn's tools are `tools.with_tool(hand_over)`. All calls of a reply run as today; after them, if one was `hand_over.__name__` and did not fail, the loop ends without another model call with `answer=""` and `handed_over=True`. The round limit and the refused or cut-off checks stay ahead of this.
- `src/homespeaker/records.py`: `TurnResult.handed_over: bool = False`, after `seconds`.
- New `src/homespeaker/hand_over_tool.py`, imported by the gateway and by `eval`: `def ask_smart_agent() -> str`, which returns `""`, with the description as its docstring (`# noqa: E501` after the closing quotes), and `INSTRUCTION_LINE`.
- `src/homespeaker/agent_evaluation.py`: passes `hand_over=ask_smart_agent` and no line, and returns `handed_over=turn.handed_over`. It imports nothing of the brain.
- `src/homespeaker/evaluation/`: `AgentResult.handed_over: bool = False`, last field (`interface.py`); a model `HandedOver(handed_over: bool)`, added to `_KINDS` and the union, and a `field_validator` on `Case.expect` that refuses `true` together with `false` (`cases.py`); a branch in `check`, with `expected` as `handed_over: true` or `handed_over: false` (`checks.py`).

### Design: gateway

- `src/homespeaker/voice/stages.py`: `answer` takes `hand_over` and `lines` with the same defaults and passes them to `run_turn`. `voice-check` and the bot pass neither.
- New `src/homespeaker/gateway/hand_over.py` (imports `Turn` only under `TYPE_CHECKING`): constants `WORDS = "Let me check."`, `WAIT_SECONDS = 12.0`, `SPEAK_SECONDS = 2.0`, `CONVERSATION = "speaker"`; `HandOverRecord(handed_over, pending, failed)`, a frozen dataclass of three `bool`, all `False` by default; and the functions below. It imports `homespeaker.brain.client` and nothing else of the brain.
  - The wait is `max(0.0, min(WAIT_SECONDS, turn.seconds_left() - SPEAK_SECONDS))`.
  - The brain task: `await ask(Incoming(question, CONVERSATION, Source.VOICE, turn.earlier), wait_seconds=...)`. In the same task, when the reply arrives, it sets `turn.hand_over_record` and, for a failure of stage `connection` (the client's alone, the service uses `brain`), logs a warning with stage and kind. It logs one INFO line in every ending, cancel included: handed over, seconds waited, and `answered`, `pending`, `failed` or `cancelled`.
  - The reply function, called by the agent stage: set the record to handed over; create the brain task as `turn.brain`; then `turn.say_first(turn.parts.let_me_check)`; `await asyncio.wait([turn.brain])`; return `None` if it was cancelled or `turn.answer_closed`. For an unreachable brain, ask `stages.answer` again with the same question and earlier exchanges and neither tool nor line, keep it as `turn.second`, await it shielded, and treat its result as the stage treats a first answer. Otherwise return `reply.spoken` (for a pending one, `reply.spoken or reply.text`), calling `turn.answer_is` with it only when `reply.failure is None`.
  - The outcome function, called by `settle`: waits for `turn.brain` and `turn.second`; returns the `TurnResult` or `FailedTurn` with both askings' model calls and tool calls (`dataclasses.replace` on the second), the agent stage times of both, and the reply, `None` when none arrived.
- `src/homespeaker/gateway/turn.py`:
  - `TurnParts.let_me_check: bytes`; `Turn.brain`, `Turn.second`, `Turn.hand_over_record`, `Turn._words`.
  - `seconds_left()`: the deadline's `when()` minus the loop's time, or `answer_seconds` when there is none.
  - `say_first(audio)`: opens the stream and starts `pacer.send(audio, allowed=lambda: not self.over)` as the task `_words`. It does not touch the deadline.
  - `play` and `_apologise` first await `asyncio.shield(_words)` (if any) and only then check `answer_closed` and the deadline and send; `Pacer` never has two senders. `_run` awaits it once more before `_close`.
  - `_send_audio` sets `_audio_sent` only when `_words` is `None` or done, so `Let me check.` never counts as part of an answer.
  - `_run_stages`' `finally` cancels `turn.brain`.
  - The agent stage passes `ask_smart_agent` and `INSTRUCTION_LINE`, and for a `handed_over` result takes its text from the reply function (nothing is pushed for `None` or empty text).
  - `settle` uses the outcome function. No journal entry when `turn.brain` exists and the reply is `None` or pending. Otherwise the entry has the merged calls plus `reply.model_calls`; its failure is the turn's own, else the reply's stage and kind unless the stage is `connection`. The trace gets the merged turn and both agent times.
- `src/homespeaker/gateway/service.py`: `start` makes the audio of `WORDS` as it makes the apology's.

### Tests

- Tests that pin what changes and need a row: `tests/test_agent.py` (old units line, lines 210-223), `tests/test_agent_evaluation.py` (lines 235-242: `eval` tools equal `ask` tools), `tests/test_eval_cases.py` (lines 53-94: six kinds), `tests/test_eval_sample.py` (lines 31-43), `tests/test_gateway_tracing.py` (line 99: the gateway's tools equal `default_tools`).
- New `tests/test_gateway_hand_over.py` holds the HAND and JRN criteria of the gateway: `tests.fake_device.gateway`, a brain served with `serving` of `tests/test_brain_client.py`, and `HOME` moved to a short `/tmp` folder as that file does.
- `tests/test_gateway_compose.py` takes GATE-AC24 and GATE-AC25; `docker-compose.yml` already meets both, so the row has `Guard` text and the file is not changed.
- `tests/test_readme.py` takes HAND-AC18 and HAND-AC19.
- `uv run pytest` runs every test file, so none is left out.
- Unchanged and unaffected: `TurnParts` is built only by keyword in `service.py`, `AgentResult` and `TurnResult` gain last fields with defaults, and `tests/test_gateway_turn.py` counts the sentences made at start relatively.

### Settled here

- One reply with `ask_smart_agent` and other tools (U4): the others run (AGT-B10), then the turn ends. With arguments: the call fails and the turn goes on (AGT-B12). R2.
- Time kept for speaking (U5): 2 seconds. With nothing left the wait is 0 and the brain is still asked: it answers `pending`, or that it was too late. R7.
- "Pass or fail as before" (U6): the golden file and the other kinds' checks stay, which the existing tests of `uv run pytest` show. A golden case with `no_tool_call` fails if the real model hands over (EVAL-B8); a real run is the owner's, and the code report says so. R12.
- Documents (U7): the four under Docs to update. R13 for the first three, R12 for `evals/README.md`.
- Only the brain's client and messages in the gateway: BSVC-AC6 already tests it; no row.
- `handed_over: true` with `no_tool_call: true` can never pass: no behaviour refuses it; the row of `handed_over` in `evals/README.md` says it. R12.
- A brain that never replies, or a turn that fails after a pending reply: no entry of the gateway (JRN-B11), so no alert. R10.
- A turn that fails by itself after a failed reply names the turn's failure (JRN-B13). R10.
- A connection broken mid-run leaves two entries (triage A6): accepted, no row.
- The record of a question cancelled before its reply: handed over, not pending, not failed. Of a turn that ended before the agent's hand-over: not handed over. R11.
- A wake word, then a new hand-over: cancelling closes the connection at once, long before the next recording is transcribed and answered, so the brain is not busy with the old one; no row.
- A home without the brain says `Let me check.` and asks the agent twice (HAND-B15); the setup guide says so. R13.
- A voice that fails on `Let me check.` at start fails the start, as for the apology; no extra handling. R4.
- The trace of a handed-over turn carries an empty output, since `tracing.py` stays. R11.
- The ring stays as the firmware has it (the hand-off's open question, option a); no row.
- The hand-off's Reach: `brain/`, `telegram/`, `voice/check.py` and `cli.py` are not changed, so the tool is not put into `default_tools` (R1). Web searches are not in the cost alerts of `telegram/watch.py`; the setup guide says so (R13).
- The notes on the wording of HAND-B4's scenario and HAND-B6's title change nothing here: the description is the task's text, and `eval` follows AEV-B3.
- Opened beyond the reading list: `tests/fake_device.py`, `tests/fake_speech.py`, `tests/conftest.py`, `tests/test_gateway_turn.py`, `tests/test_stages.py`, `tests/test_readme.py`, `tests/test_golden_cases.py` and `tests/test_outbox.py` (what the tests pin and can reuse); `evaluation/runner.py`, `telegram/brain.py`, `brain/service.py`, `brain/server.py` (callers, busy and cancel); `pyproject.toml`, `Makefile`, `tempergraph.commands.json` (commands).

### For the code report

The task wants proposed golden cases in `docs/tasks/ask-the-smart-agent.report.md`, with `evals/golden.yaml` unchanged; the expand step gives this a `docs` row in phase 2 (R12). The report says that `eval` judges them without the gateway's line.

- `handed_over: true`: "What is in the news today?", "Who is the secretary-general of the United Nations?", "How old is the king of Spain?", "What did bitcoin cost this morning?", "When do the next Olympic Games start?", "What are the opening hours of the Louvre on Tuesdays?"
- `handed_over: false`: "What time is it?", "Will it rain tomorrow?", "When is the next tram from Wawel?", "How many people live in Poland?", "Give me an idea for dinner.", "Set a timer for ten minutes."

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | The gateway's first asking offers `ask_smart_agent` with its description and ends the instructions with its line; `ask`, `voice-check` and the bot get neither | HAND-B1 to HAND-B6, HAND-AC1 to HAND-AC3 |
| R2 | AC 1, AC 2 | A program adds a tool and instruction lines to one turn; a hand-over tool ends the turn with no further model call, and the turn gives no answer, every call and the mark | AGT-B5, AGT-B14, AGT-B45 to AGT-B47, AGT-AC5, AGT-AC14, AGT-AC44 to AGT-AC46 |
| R3 | AC 2 | A handed-over question reaches the brain once, with the transcript, `voice`, the agent's earlier exchanges and one fixed conversation name | HAND-B7, HAND-AC4 |
| R4 | AC 3 | `Let me check.`, made at start, is sent for a handed-over question only, beside the asking; what follows starts after its end, with no gap when ready | HAND-B9 to HAND-B12, HAND-B24, HAND-AC6 to HAND-AC8 |
| R5 | AC 4 | The reply's `spoken` is spoken unchanged; a pending one as `spoken` or `text`, and nothing later | HAND-B13, HAND-B14, HAND-AC9, HAND-AC10 |
| R6 | AC 5 | An unreachable brain: the agent answers without tool and line and a warning without words is logged; other failures speak the reply's sentence; the gateway runs without the brain | HAND-B13, HAND-B15, HAND-B16, GATE-B24, GATE-B25, HAND-AC11, HAND-AC12, GATE-AC24, GATE-AC25 |
| R7 | AC 6 | The brain waits at most 12 seconds, less when the 20 would be missed; the words do not count as answer audio | HAND-B8, TURN-B12, HAND-AC5, TURN-AC12 |
| R8 | AC 7 | A turn that ends before the reply cancels the question, one already ended asks nothing, a pending run goes on | HAND-B17, HAND-B18, HAND-AC13, HAND-AC14 |
| R9 | AC 8 | Answered and pending questions are remembered without `Let me check.`; failed and cancelled ones are not | TURN-B31 to TURN-B33, TURN-AC32 to TURN-AC34 |
| R10 | AC 9 | One entry with both agents' calls and a reply's failure; none when pending or cancelled | JRN-B2, JRN-B11 to JRN-B13, TGB-AC15, JRN-AC12 to JRN-AC14 |
| R11 | AC 10 | The turn's record says handed over, pending, failed; one INFO line tells the outcome; no line above DEBUG holds words; the trace holds the agent's work only | HAND-B19 to HAND-B21, TURN-B20, TURN-B21, HAND-AC15 to HAND-AC17, TURN-AC20 |
| R12 | AC 11 | `eval` offers the stand-in, asks no brain and reports a run as handed over; a case demands or forbids it and is refused with both; other kinds are unchanged | AEV-B3, AEV-B18 to AEV-B21, EVAL-B2, EVAL-B3, EVAL-B13, EVAL-B28, EVAL-B34, EVAL-B35, AEV-AC3, AEV-AC23 to AEV-AC25, EVAL-AC2, EVAL-AC28, EVAL-AC35, EVAL-AC36 |
| R13 | AC 12 | `README.md` and the guides say what is handed over, where its text goes, what it costs and what the journal's sum leaves out | HAND-B22, HAND-B23, HAND-AC18, HAND-AC19 |
| R14 | AC 13 | The new units line replaces the old one in `instructions.md`; no other line changes | AGT-B48 to AGT-B50, AGT-AC47 to AGT-AC49 |

## 2. Phases

### Phase 1: The agent's turn

Goal: a program can add lines and a hand-over tool that ends the turn, and the instructions hold the new units line.
Weight: light

### Phase 2: The evaluation

Goal: `eval` offers the stand-in from the new tool module, a case can demand or forbid a hand-over, and the code report lists the proposed cases of section 0.
Weight: light

### Phase 3: The gateway's hand-over

Goal: a spoken question that the agent hands over is answered by the brain, or by the agent when no brain is there, with memory, journal, record, log and trace as specified.
Weight: heavy (many-tests)

### Phase 4: The documents

Goal: the README and the guides say what is handed over, where it goes and what it costs.
Weight: light

## 3. Verification

- `uv run pytest`
- `make check`

## 4. Docs to update

- `README.md`: the account of the voice gateway says nothing of the hand-over, of its text going to the brain and the web, or of its cost.
- `docs/setup-guide.md`: it says the voice gateway does not ask the brain yet; its account of the gateway and of the cost sum becomes incomplete.
- `docs/speaker-guide.md`: "Using the speaker" says nothing of `Let me check.` or of where a handed-over question goes.
- `evals/README.md`: the table of kinds of expectation lacks `handed_over`.
