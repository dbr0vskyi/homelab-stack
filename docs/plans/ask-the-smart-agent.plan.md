---
task: ask-the-smart-agent
complexity: complex
status: in-progress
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
- `tests/test_gateway_command.py` and `tests/test_text_to_speech.py` pin the sentences turned into speech at start, `Let me check.` of row 3.17 among them; no row names them, and the code report records their expectations.
- `uv run pytest` runs every test file, so none is left out.
- Unchanged and unaffected: `TurnParts` is built only by keyword in `service.py`, `AgentResult` and `TurnResult` gain last fields with defaults, and `tests/test_gateway_turn.py` counts the sentences made at start relatively.

### Settled here

- One reply with `ask_smart_agent` and other tools (U4): the others run (AGT-B10), then the turn ends, also when one of them fails (AGT-B12). With arguments, or when the hand-over tool raises an error: the call fails and the turn goes on (AGT-B12, AGT-B46). R2.
- A hand-over beside a failed call, and a hand-over tool that raises: `agent.py` does both, so row 1.9 tests them and no code row is needed. R2.
- The gateway traps the hand-off names (the 20 seconds lifted at first audio, the flag `remember` checks, the shielded agent run, `Pacer` without a lock): the gateway design above answers each. R4, R7, R8, R9.
- `tracing.py` stays and `TurnResult.answer` stays a `str` (Why this design, R11); the change to `gateway/turn.py` stays small, with the hand-over in `gateway/hand_over.py`.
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
- The pacing test of HAND-AC8 asserts on a moved clock, not on elapsed time, so that a loaded machine cannot fail it; the code step runs `tests/test_gateway_hand_over.py` 10 times in a row before it reports it as passing. R4.
- The other findings of the review note are not blocking and follow the task's criteria and the specs as they stand; no row.
- The hand-off's Reach: `brain/`, `telegram/`, `voice/check.py` and `cli.py` are not changed, so the tool is not put into `default_tools` (R1). Web searches are not in the cost alerts of `telegram/watch.py`; the setup guide says so (R13).
- The notes on the wording of HAND-B4's scenario and HAND-B6's title change nothing here: the description is the task's text, and `eval` follows AEV-B3.
- Opened beyond the reading list: `tests/fake_device.py`, `tests/fake_speech.py`, `tests/conftest.py`, `tests/test_gateway_turn.py`, `tests/test_stages.py`, `tests/test_readme.py`, `tests/test_golden_cases.py` and `tests/test_outbox.py` (what the tests pin and can reuse); `evaluation/runner.py`, `telegram/brain.py`, `brain/service.py`, `brain/server.py` (callers, busy and cancel); `pyproject.toml`, `Makefile`, `tempergraph.commands.json` (commands); the code report, the review note and `.tempergraph/review/change.diff` (what is built, and the specs it was reviewed against); `gateway/pacing.py` and `tests/test_gateway_pacing.py` (the clock the pacing test moves).

### For the code report

The task wants proposed golden cases in `docs/tasks/ask-the-smart-agent.report.md`, with `evals/golden.yaml` unchanged; the expand step gives this a `docs` row in phase 2 (R12). The report says that `eval` judges them without the gateway's line.

- `handed_over: true`: "What is in the news today?", "Who is the secretary-general of the United Nations?", "How old is the king of Spain?", "What did bitcoin cost this morning?", "When do the next Olympic Games start?", "What are the opening hours of the Louvre on Tuesdays?"
- `handed_over: false`: "What time is it?", "Will it rain tomorrow?", "When is the next tram from Wawel?", "How many people live in Poland?", "Give me an idea for dinner.", "Set a timer for ten minutes."

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | The gateway's first asking offers `ask_smart_agent` with its description and ends the instructions with its line; `ask`, `voice-check` and the bot get neither | HAND-B1 to HAND-B6, HAND-AC1 to HAND-AC3 |
| R2 | AC 1, AC 2 | A program adds a tool and instruction lines to one turn; a hand-over tool whose call does not fail ends the turn with no further model call, also beside a failed call, and the turn gives no answer, every call and the mark; a hand-over call that fails leaves the turn going | AGT-B5, AGT-B11, AGT-B12, AGT-B14, AGT-B45 to AGT-B47, AGT-AC5, AGT-AC11, AGT-AC12, AGT-AC14, AGT-AC44 to AGT-AC46 |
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

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 1.1 | test | R2 | `tests/test_tools.py` | AGT-AC44 | Comment `# AGT-AC44, AC 2`: `ToolRegistry([say_hello]).with_tool(set_timer)` defines both tools in that order and runs both, the first registry still defines only `say_hello`, and adding a name the registry already has raises `ValueError` | ✓ 2026-12-23 |
| 1.2 | test | R2 | `tests/test_agent.py` | AGT-AC5 | Give the helper `run` the optional keywords `hand_over` and `lines`, passed on only when set. Comment `# AGT-AC5, AC 1`: with two added lines every model call's `system` is the instructions file's text followed by each line and `\n`, and the next turn without lines sends exactly the file's text | ✓ 2026-12-23 |
| 1.3 | test | R2 | `tests/test_agent.py` | AGT-AC44, AGT-AC45, AGT-AC46, AGT-AC14 | Comment `# AGT-AC44, AGT-AC45, AGT-AC46, AGT-AC14, AC 2`, with a hand-over function without arguments: it is offered after the agent's tools in that turn and not in the next one; a reply that asks for it makes no further model call and gives `answer == ""`, `handed_over is True`, the call, tokens and seconds, also after an earlier round of another tool; in one reply with another tool both run and the turn then ends; with arguments the call fails, the turn goes on and is not marked; a cut-off reply that asks for it gives the could-not-finish answer, not marked; a turn that ends in words has `handed_over is False` | ✓ 2026-12-23 |
| 1.4 | test | R14 | `tests/test_agent.py` | AGT-AC47, AGT-AC48, AGT-AC49 | In `test_instructions_say_how_to_answer_about_the_weather` replace the pinned units line by `For the weather, say only what was asked, with units in words, such as "three degrees". Say "minus" only for a temperature below zero, and "zero degrees" for 0.`, assert that `minus three degrees` is no longer in the instructions, and add `AGT-AC47, AGT-AC48, AGT-AC49, AC 13` to its comment | ✓ 2026-12-23 |
| 1.9 | test | R2 | `tests/test_agent.py` | AGT-AC45, AGT-AC12 | Comment `# AGT-AC45, AGT-AC12, AC 2`: a reply that asks for the hand-over function and for `broken` makes no further model call and gives `answer == ""`, `handed_over is True` and both calls, only `broken` marked as failed; a hand-over function that raises an error sends the model one line that starts with `Error: ` as its result, and the turn ends with the next reply's words, `handed_over is False` | ✓ 2026-12-23 |
| 1.5 | code | R2 | `src/homespeaker/tools.py` | | Add `ToolRegistry.with_tool(function: Callable[..., object]) -> ToolRegistry`: a new registry with the tools of this one and then `function`, refusing a name already there as the constructor does; this registry is left unchanged | ✓ 2026-12-23 |
| 1.6 | code | R2 | `src/homespeaker/records.py` | | Add `handed_over: bool = False` to `TurnResult` after `seconds` (no test or caller builds it by position) and name AGT-B47 in a comment | ✓ 2026-12-23 |
| 1.7 | code | R2 | `src/homespeaker/agent.py` | | `run_turn` takes `hand_over: Callable[..., object] \| None = None` and `lines: Sequence[str] = ()`. Instructions are the file's text followed by each line and `\n`. With `hand_over` the turn uses `tools.with_tool(hand_over)` for the model calls and the runs. After all calls of a reply have run, if one was named `hand_over.__name__` and did not fail, leave the loop without another model call with `answer=""` and `handed_over=True`; the round limit and the refused or cut-off checks stay ahead. The docstring says what both arguments do | ✓ 2026-12-23 |
| 1.8 | code | R14 | `src/homespeaker/instructions.md` | | Replace the line about units (line 10) by `For the weather, say only what was asked, with units in words, such as "three degrees". Say "minus" only for a temperature below zero, and "zero degrees" for 0.`; no other line changes | ✓ 2026-12-23 |

### Phase 2: The evaluation

Goal: `eval` offers the stand-in from the new tool module, a case can demand or forbid a hand-over, and the code report lists the proposed cases of section 0.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 2.1 | test | R12 | `tests/test_agent_evaluation.py` | AEV-AC3 | Rewrite `test_eval_offers_the_tools_of_ask` (comment `# AEV-AC3, AC 11`): the tools of `eval` are those of `ask` followed by `ask_smart_agent`, whose `input_schema` has no property and whose description is the task's text, written out in the test with its line breaks | ✓ 2026-12-23 | |
| 2.2 | test | R12 | `tests/test_agent_evaluation.py` | AEV-AC25 | Comment `# AEV-AC25, AC 11`: with a case file of one case expecting `handed_over: true` and one expecting `handed_over: false`, a model that asks for `ask_smart_agent` in the first and answers in words in the second passes both; the first run makes one model call and its report holds an empty answer (seen through an added `matches: '\A\Z'` expectation, which no answer with a word in it passes), and the report's tokens count its call | ✓ 2026-12-23 | |
| 2.3 | test | R12 | `tests/test_agent_evaluation.py` | AEV-AC23, AEV-AC24 | Comment `# AEV-AC23, AEV-AC24, AC 11`: the `system` of an `eval` model call equals that of `ask` and does not name `ask_smart_agent`; with a brain served by `serving` and `Recording` of `tests.test_brain_client` under a short `/tmp` `HOME`, an evaluation whose model asks for `ask_smart_agent` leaves the brain with no request | ✓ 2026-12-23 | `eval` sends the instructions of `ask` and reaches no brain, which the change must not alter |
| 2.4 | test | R12 | `tests/test_eval_cases.py` | EVAL-AC2 | `test_one_item_of_each_kind_gives_six_expectations` becomes `..._seven_expectations` (comment also `AC 11`): add the item `handed_over: true`, the type `HandedOver`, and `handed_over` to the failed kinds of the run that is not handed over, with the other run's result built with `handed_over=True` | ✓ 2026-12-23 | |
| 2.5 | test | R12 | `tests/test_eval_cases.py` | EVAL-AC36 | Comment `# EVAL-AC36, AC 11`, as parameters of the refused files: a case with both `handed_over: true` and `handed_over: false` is refused before any run with a message that holds `case 'a'` and `both true and false`; `handed_over: maybe` is refused and names the case | ✓ 2026-12-23 | |
| 2.6 | test | R12 | `tests/test_eval_checks.py` | EVAL-AC35 | Comment `# EVAL-AC35, AC 11`: `HandedOver(handed_over=True)` holds for a result with `handed_over=True` and not for one without, `False` the other way round, and a failure's `expected` is `handed_over: true` or `handed_over: false` while `seen` says whether it was handed over | ✓ 2026-12-23 | |
| 2.7 | test | R12 | `tests/test_eval_sample.py` | EVAL-AC28 | Add `HandedOver` to the set of kinds that the sample file must use (comment also `AC 11`) | ✓ 2026-12-23 | |
| 2.8 | code | R1, R12 | `src/homespeaker/hand_over_tool.py` | | New module: `def ask_smart_agent() -> str` returning `""`, its docstring the task's description character for character with its line breaks and `# noqa: E501` after the closing quotes, and the constant `INSTRUCTION_LINE` with the task's line | ✓ 2026-12-23 | |
| 2.9 | code | R12 | `src/homespeaker/evaluation/interface.py` | | Add `handed_over: bool = False` as the last field of `AgentResult` (existing callers pass the earlier fields only) | ✓ 2026-12-23 | |
| 2.10 | code | R12 | `src/homespeaker/evaluation/cases.py` | | Add the model `HandedOver(handed_over: bool)`, add `handed_over` to `_KINDS` and the `Expectation` union, and a `field_validator` on `Case.expect` that raises `handed_over cannot be both true and false` | ✓ 2026-12-23 | |
| 2.11 | code | R12 | `src/homespeaker/evaluation/checks.py` | | Add the `HandedOver` branch to `check`: it holds when `result.handed_over` equals the expected value, `expected` is `handed_over: true` or `handed_over: false`, and `seen` says `handed over` or `not handed over` | ✓ 2026-12-23 | |
| 2.12 | code | R12 | `src/homespeaker/agent_evaluation.py` | | `answer_function` passes `hand_over=ask_smart_agent` and no lines to `run_turn` and returns `handed_over=turn.handed_over`; nothing of `homespeaker.brain` is imported | ✓ 2026-12-23 | |
| 2.13 | chore | R12 | `evals/sample.yaml` | | Add `handed_over: false` to the case `greeting` and an invented case `news` (question `What is in the news today?`) that expects `handed_over: true` | ✓ 2026-12-23 | |
| 2.14 | docs | R12 | `evals/README.md` | | Add the row `handed_over: true` or `false` to the table of kinds (holds when the run was handed over, or was not), say that a case cannot demand both and that `true` beside `no_tool_call: true` can never pass, say in the opening that a case also expects whether the question is handed over, and that `AgentResult` has `handed_over`, `False` by default | ✓ 2026-12-23 | |
| 2.15 | docs | R12 | `docs/tasks/ask-the-smart-agent.report.md` | | The code report holds a section of proposed golden cases, the six `handed_over: true` and six `handed_over: false` questions of section 0, saying that `evals/golden.yaml` is unchanged, that `eval` judges them without the gateway's instruction line and that a run with the real model is the owner's; its Verification and Deviations sections are the code step's, in the same file | ✓ 2026-12-23 | |

### Phase 3: The gateway's hand-over

Goal: a spoken question that the agent hands over is answered by the brain, or by the agent when no brain is there, with memory, journal, record, log and trace as specified.
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 3.1 | test | R1 | `tests/test_stages.py` | HAND-AC3 | Comment `# HAND-AC3, AC 1`: `ask`, `voice-check` and the bot, each run through its own command with a brain serving (fakes of `tests/test_voice_check.py`, `tests/test_telegram_bot.py` and `tests/test_brain_client.py`), offer only `default_tools` and send exactly the instructions file's text, and the brain gets no request | ✓ 2026-12-23 | `ask`, `voice-check` and the bot keep their tools and instructions |
| 3.2 | test | R4 | `tests/test_gateway_turn.py` | HAND-AC7 | Comment `# HAND-AC7, AC 3`: for a question that the text agent answers in words the device receives that answer's audio and nothing before it | ✓ 2026-12-23 | A question that the agent answers itself brings no `Let me check.` |
| 3.3 | test | R1 | `tests/test_gateway_tracing.py` | HAND-AC1 | Line 99: the gateway's offered tools equal `default_tools(Settings()).with_tool(ask_smart_agent).definitions()` | ✓ 2026-12-23 | |
| 3.4 | test | R1 | `tests/test_gateway_hand_over.py` | HAND-AC1, HAND-AC2 | New file: an autouse fixture with `ANTHROPIC_API_KEY` and a short `/tmp` `HOME`; a brain is this file's own `Brain` handler, which can hold, see a cancel and go on after a pending reply, served with `serving` of `tests.test_brain_client`, the gateway `tests.fake_device.gateway`, a hand-over the model reply `asks(use("ask_smart_agent", {}))`. Comment `# HAND-AC1, HAND-AC2, AC 1`: the first asking offers `ask_smart_agent` with no property and the task's description, and its `system` ends with the task's line and `\n` | ✓ 2026-12-23 | |
| 3.5 | test | R3 | `tests/test_gateway_hand_over.py` | HAND-AC4 | Comment `# HAND-AC4, AC 2`: a handed-over question after a remembered turn reaches the brain once, with the transcript, `Source.VOICE` and that exchange, the model is not called again, and two handed-over questions name the conversation `speaker` | ✓ 2026-12-23 | |
| 3.6 | test | R4 | `tests/test_gateway_hand_over.py` | HAND-AC6, HAND-AC8 | Comment `# HAND-AC6, HAND-AC8, AC 3`: `Let me check.` comes from audio made at the start (a voice set to fail on it afterwards still says it) and is played while the brain's handler is held. The test with long words (`LabelledVoice(seconds=1.0)`) reads no elapsed time: its clock starts at `time.monotonic()` and its `sleep` waits for an `asyncio.Event`, then adds the seconds and yields; `homespeaker.gateway.turn.Pacer` is patched to `functools.partial(Pacer, clock=..., sleep=...)` and `rig.device.clock` is set to the same clock. The brain gets the question while the words are still being sent (wait for the request, assert that less than the words was sent, then set the event); a reply that is ready at once is sent only after the whole of the words and with no pause (nothing dropped, received equals the words then the reply, and on that clock the reply's first chunk is sent `(len(words) + 1024 - 8192) / 32000` seconds, 0.776, after the first chunk of the words, asserted with `pytest.approx`) | ✓ 2026-12-23 | |
| 3.7 | test | R5 | `tests/test_gateway_hand_over.py` | HAND-AC9, HAND-AC10 | Comment `# HAND-AC9, HAND-AC10, AC 4`, parametrized: the `spoken` of an answered reply of 40 words with a longer `text`, and of a failed reply (`failed(...)` with stage `brain`, as for a busy brain), is played whole after the words; a pending reply plays its `spoken`, or its `text` when `spoken` is empty, then the turn ends and nothing else is sent | ✓ 2026-12-23 | |
| 3.8 | test | R6 | `tests/test_gateway_hand_over.py` | HAND-AC11, HAND-AC12 | Comment `# HAND-AC11, HAND-AC12, AC 5`: with no brain serving, and with a handler that raises `CancelledError` (connection breaks), the model is asked a second time with the same question and earlier exchanges, without the tool and the line, and that answer is played after the words with no apology; the next question is offered both again; at INFO one warning names `connection` and the kind, and no line at INFO or above holds a word of the question | ✓ 2026-12-23 | |
| 3.9 | test | R7 | `tests/test_gateway_hand_over.py` | HAND-AC5, TURN-AC12 | Comment `# HAND-AC5, TURN-AC12, AC 6`: the brain receives `wait_seconds` 12 with 20 seconds to answer, and less than the time left (for `answer_seconds=8`, under 8; 0 when under 2 are left); with a brain that never replies and a short `answer_seconds` the words are played and then the apology, so the words did not meet the deadline | ✓ 2026-12-23 | |
| 3.10 | test | R8 | `tests/test_gateway_hand_over.py` | HAND-AC13, HAND-AC14 | Comment `# HAND-AC13, HAND-AC14, AC 7`: a wake word, a stop request, a lost connection and the apology before the reply each cancel the brain's handler and nothing of its reply is sent; after a pending reply a wake word leaves the handler's later work running; a turn ended by a wake word while the model is held, which then asks for the hand-over, sends the brain nothing and its record says not handed over | ✓ 2026-12-23 | |
| 3.11 | test | R9 | `tests/test_gateway_hand_over.py` | TURN-AC32, TURN-AC33, TURN-AC34 | Comment `# TURN-AC32, TURN-AC33, TURN-AC34, AC 8`: the next question carries an answered reply's `spoken` and a pending one as spoken, without `Let me check.`; an answer of the second asking is carried; a failed reply, a turn cancelled after the words were sent and a turn that ended in the apology carry nothing; a wake word during the reply's audio remembers the whole reply | ✓ 2026-12-23 | |
| 3.12 | test | R10 | `tests/test_gateway_hand_over.py` | JRN-AC12, JRN-AC13, JRN-AC14, TGB-AC15 | Comment `# JRN-AC12, JRN-AC13, JRN-AC14, TGB-AC15, AC 9`, reading the journal as `tests/test_journal.py` does: an answered reply with two model calls gives one entry of three calls; a failed reply gives its calls and its stage and kind; no brain gives one entry with both askings' calls and no failure; a turn failing by itself after a failed reply names the turn's failure; a pending reply, a wake word while the brain works and a brain that never replies give no entry | ✓ 2026-12-23 | |
| 3.13 | test | R11 | `tests/test_gateway_hand_over.py` | HAND-AC15, HAND-AC16, HAND-AC17, TURN-AC20 | Comment `# HAND-AC15, HAND-AC16, HAND-AC17, TURN-AC20, AC 10`: the `hand_over_record` of the turn (read through a `Turn` subclass patched into the service) is `HandOverRecord(True, False, False)` answered, `(True, True, False)` pending, `(True, False, True)` failed and unreachable, `(True, False, False)` cancelled; each leaves one INFO line with `handed over`, the seconds and `answered`, `pending`, `failed` or `cancelled`; no line at INFO or above holds a word of the question, the answer or the reply; with Langfuse keys the trace holds the question and the `ask_smart_agent` call and no word of the reply, and with no brain one trace holds the model calls of both askings and the answer | ✓ 2026-12-23 | |
| 3.14 | test | R6 | `tests/test_gateway_compose.py` | GATE-AC24, GATE-AC25 | Comment `# GATE-AC24, GATE-AC25, AC 5`: `gateway` and `brain` mount the same host folder at the container path where `brain.client.SOCKET_PATH` lies for that container's `HOME` (as the existing tests and compose file give it), and `gateway` has no `depends_on` naming `brain` | ✓ 2026-12-23 | `docker-compose.yml` already shares the socket's folder and has no dependency on the brain, which the change must not alter |
| 3.15 | code | R3, R6 | `src/homespeaker/gateway/hand_over.py` | | New module importing `Turn` only under `TYPE_CHECKING` and of the brain only `homespeaker.brain.client`: `WORDS`, `WAIT_SECONDS`, `SPEAK_SECONDS`, `CONVERSATION`, the frozen dataclass `HandOverRecord(handed_over, pending, failed)` with `False` defaults, the brain task (wait, record, warning for stage `connection`, one INFO line in every ending), the reply function and the outcome function, each as section 0's gateway design says | ✓ 2026-12-23 | |
| 3.16 | code | R1, R6 | `src/homespeaker/voice/stages.py` | | `answer` and `_answer` take `hand_over: Callable[..., object] \| None = None` and `lines: Sequence[str] = ()` and pass them to `run_turn`; `voice/check.py` and `telegram/brain.py` pass neither | ✓ 2026-12-23 | |
| 3.17 | code | R4 | `src/homespeaker/gateway/service.py` | | `start` makes the audio of `hand_over.WORDS` as it makes the apology's and puts it into `TurnParts.let_me_check`; the constructor passes `let_me_check=b""` | ✓ 2026-12-23 | |
| 3.18 | code | R4, R7, R9 | `src/homespeaker/gateway/turn.py` | | Speaking: `TurnParts.let_me_check: bytes`; `Turn._words`; `seconds_left()`; `say_first(audio)` opens the stream and sends in the task `_words` without touching the deadline; `play` and `_apologise` await `asyncio.shield(_words)` first and only then check `answer_closed` and the deadline; `_run` awaits it before `_close`; `_send_audio` sets `_audio_sent` only when `_words` is `None` or done | ✓ 2026-12-23 | |
| 3.19 | code | R1, R3, R5, R6, R8 | `src/homespeaker/gateway/turn.py` | | Asking: `Turn.brain`, `Turn.second` and `Turn.hand_over_record`; the agent stage passes `ask_smart_agent` and `INSTRUCTION_LINE`, and for a `handed_over` result takes the text from the reply function of `gateway/hand_over.py`, pushing nothing for `None` or empty text; a turn already over asks no brain; `_run_stages`' `finally` cancels `turn.brain` | ✓ 2026-12-23 | |
| 3.20 | code | R10, R11 | `src/homespeaker/gateway/turn.py` | | `settle` uses the outcome function: no journal entry when `turn.brain` exists and the reply is `None` or pending; otherwise the entry has the merged model calls plus `reply.model_calls` and the failure of the turn, else the reply's stage and kind unless the stage is `connection`; the trace gets the merged turn and both agent stage times | ✓ 2026-12-23 | |

### Phase 4: The documents

Goal: the README and the guides say what is handed over, where it goes and what it costs.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 4.1 | test | R13 | `tests/test_readme.py` | HAND-AC18 | Comment `# HAND-AC18, AC 12`: the section `## Voice gateway` of `README.md`, the section `## The voice gateway` of `docs/setup-guide.md` and the section `## 5. Using the speaker` of `docs/speaker-guide.md` each say `handed over`, `current information`, `brain`, `web` and the cost `3 to 4 cents` beside `0.1 cent` | ✓ 2026-12-23 |
| 4.2 | test | R13 | `tests/test_readme.py` | HAND-AC19 | Comment `# HAND-AC19, AC 12`: the same three sections each say that the sum added up from the journal leaves out the text agent's model calls of a question whose reply was pending or that was cancelled while the brain worked on it (assert `journal`, `leaves out`, `pending` and `cancelled`) | ✓ 2026-12-23 |
| 4.3 | docs | R13 | `README.md` | | Under `## Voice gateway`: a spoken question that needs current information the agent does not surely have is handed over to the brain (`--profile brain`), its text then goes to the brain and to web searches, a hand-over with one search costs 3 to 4 cents against 0.1 cent for a normal question, and the sum from the journal leaves out the text agent's calls of pending or cancelled questions; the list of what the project does stays true | ✓ 2026-12-23 |
| 4.4 | docs | R13 | `docs/setup-guide.md` | | In `## The voice gateway`: which questions are handed over, `Let me check.`, what stays with the quick agent (time, trams, weather, general knowledge, wishes to do something), that the text goes to the brain and web searches, that the brain has to run (`## The smart agent`) and that without it the speaker says `Let me check.` and asks the quick agent twice, the cost of 3 to 4 cents against 0.1 cent and what the journal's sum leaves out. In `## The smart agent` replace the sentence that the voice gateway does not ask the brain yet (the bot still does not), and keep the note on web searches in the spending alerts true | ✓ 2026-12-23 |
| 4.5 | docs | R13 | `docs/speaker-guide.md` | | In `## 5. Using the speaker`: for a question that needs current information the speaker says `Let me check.`, the question is handed over to the brain and its text goes to it and to web searches, it costs 3 to 4 cents against 0.1 cent, a longer answer comes by Telegram, saying "Hey Jarvis" cancels it while it is awaited, and the journal's sum leaves out the text agent's calls of pending or cancelled questions | ✓ 2026-12-23 |

## 3. Verification

- `uv run pytest`
- `make check`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_gateway_hand_over.py` | `uv run pytest` |
| AC 2 | `tests/test_gateway_hand_over.py` | `uv run pytest` |
| AC 3 | `tests/test_gateway_hand_over.py` | `uv run pytest` |
| AC 4 | `tests/test_gateway_hand_over.py` | `uv run pytest` |
| AC 5 | `tests/test_gateway_hand_over.py` | `uv run pytest` |
| AC 6 | `tests/test_gateway_hand_over.py` | `uv run pytest` |
| AC 7 | `tests/test_gateway_hand_over.py` | `uv run pytest` |
| AC 8 | `tests/test_gateway_hand_over.py` | `uv run pytest` |
| AC 9 | `tests/test_gateway_hand_over.py` | `uv run pytest` |
| AC 10 | `tests/test_gateway_hand_over.py` | `uv run pytest` |
| AC 11 | `tests/test_agent_evaluation.py` | `uv run pytest` |
| AC 12 | `tests/test_readme.py` | `uv run pytest` |
| AC 13 | `tests/test_agent.py` | `uv run pytest` |

## 4. Docs to update

- `README.md`: the account of the voice gateway says nothing of the hand-over, of its text going to the brain and the web, or of its cost.
- `docs/setup-guide.md`: it says the voice gateway does not ask the brain yet; its account of the gateway and of the cost sum becomes incomplete.
- `docs/speaker-guide.md`: "Using the speaker" says nothing of `Let me check.` or of where a handed-over question goes.
- `evals/README.md`: the table of kinds of expectation lacks `handed_over`.
