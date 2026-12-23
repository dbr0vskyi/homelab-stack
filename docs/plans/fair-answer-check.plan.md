---
task: fair-answer-check
complexity: complex
status: in-progress
specs: [docs/specs/case-check.spec.md, docs/specs/question-cases.spec.md, docs/specs/brain-records.spec.md, docs/specs/brain-client.spec.md, docs/specs/brain.spec.md, docs/specs/case-check-evaluation.spec.md, docs/specs/question-journal.spec.md, docs/specs/telegram-bot.spec.md]
---

# Plan: the check of an answer sees what the answer rests on

## 0. Hand-off

- Triage note: `docs/tasks/fair-answer-check.triage.md`; discovery hand-off: `docs/tasks/fair-answer-check.handoff.md`
- Specs read: `docs/specs/case-check.spec.md`, `docs/specs/question-cases.spec.md`, `docs/specs/brain-records.spec.md`, `docs/specs/brain-client.spec.md`, `docs/specs/brain.spec.md`, `docs/specs/case-check-evaluation.spec.md`
- Why this design: the brain already records each tool call and reads the chat's memory before a text run, so the reply only has to carry both, and each program hands them to the check it already makes. The shaping of these parts lives in one new module of the brain, so that `brain/client.py`, `brain/assistant.py` and `brain/limits.py` stay as they are.
- Complexity: `complex`. It has 4 phases, more than 12 task rows, more than 10 files and one heavy phase.
- Rows 1.1 to 1.4, 1.8, 3.4 to 3.7 and 4.1 to 4.3 have an empty Completed cell because their files changed after they were marked. Their changes are in the files: check each one and mark it. Rows 1.9 and 1.10 are still to be built.
- Files opened beyond the reading list: `tempergraph.commands.json` and `Makefile` (commands); `README.md`, `docs/setup-guide.md` and `evals/case-checks.yaml` (what becomes false, which cases exist); `src/homespeaker/brain/limits.py` lines 225-250 and 405-525 (the closing request's message goes into the model request only, not into memory; how a research task is refused); `src/homespeaker/brain/recorder.py` and `tests/test_brain_limits.py` lines 263-312 (what a refused research task is recorded as, and how a test brings one about); `tests/test_brain_records.py`, `tests/test_brain_service.py`, `tests/test_unanswered_notes.py`, `tests/test_unanswered_hand_over.py`, `tests/test_gateway_hand_over.py`, `tests/test_gateway_follow_up_hand_over.py`, `tests/test_telegram_bot.py` (which tests pin today's output, which helpers a new test can use).

### Design, for the rows

Fixed for all phases:

- `src/homespeaker/brain/client.py`, `brain/assistant.py`, `brain/limits.py`, `brain/server.py`, `tracing.py` and `cli.py` are not changed. Others are changing the first three: read the memory through `Assistant.memory_before` and import `LINE_BYTES` and `UNFINISHED`. In `telegram/bot.py` change only the arguments of `Question(...)`.

Phase 1:

- `brain/messages.py`: `Reply` gets three fields after `model_calls`: `tool_calls: tuple[ToolCall, ...]` (`dataclasses.field(default=(), repr=False)`, the type of `records.ToolCall`, so that no second type and no conversion is needed), `every_tool_call: bool = False` (absent reads as "not all", so an older brain's reply, a `pending` one and one the client makes are unknown) and `earlier: Exchange | None = None`. The module keeps loading no LangChain: the gateway imports it.
- New module `brain/reply_parts.py`, imported by `service.py` only:
  - `REPLY_TEXT_CHARS = 2000`, the one number for an argument value, a result and a text of the memory.
  - `sent_calls(calls, settings)`: each `ToolCall` with `redact` on its name, argument values and output, then argument values and output cut with `[:REPLY_TEXT_CHARS]`, with no added marker. Mask first, then cut, so that no part of a key is left. "not run" and "no result" are already the outputs that the recorder gives (BREC-B34).
  - `previous_exchange(messages, settings) -> Exchange | None`: the last message must be an `AIMessage` whose `response_metadata["stop_reason"]` is `end_turn` (an answer), or that has no stop reason and begins with `UNFINISHED` (the note). A reminder or a task's message has neither, so it gives `None`, as does a memory that ends in a question or a tool call. The answer is the text of the last turn, walked back as `_answer` does (`assistant.py` lines 442-458); the question is the text of the latest `HumanMessage` before that turn, without one leading `[...] ` time. Both are masked, then cut. An empty text or no question gives `None`.
  - `fitted(reply, limit) -> Reply`: the reply as it is when `len(reply_to_line(reply)) <= limit`; otherwise the first calls that fit, with `every_tool_call=False` and everything else unchanged. Count the room from the line without calls, less each call's JSON length and 1 for its comma. The first calls are kept because the research task's report is among them.
  - `with_basis(reply, calls, earlier, settings) -> Reply`: `fitted` of the reply with `tool_calls=sent_calls(...)`, `every_tool_call=True` and `earlier`, at `LINE_BYTES`.
- `brain/recorder.py`: a research task that the money limit refuses before its first request has started the `task` tool, so it reaches `on_tool_error` with `_NoRoomForTaskError` of `brain/limits.py`. Its output is `not run`, as for every other refused call (BREC-B34, BREC-B15), and it stays failed. `limits.py` imports the recorder and is not to be changed, so the recorder tells this error by its type's name; the test of the reply fails if the name changes. The reply, the brain's checks and the trace all take the call from the recorder.
- `brain/service.py`: `_Run` gets `earlier: Exchange | None = None`, set in `_carry` from `previous_exchange(before.values.get("messages", []), ...)` when the memory was read. `_finish` passes the result of `_reply` through `with_basis` with `run.recorder.all_tool_calls(time.time_ns())`, which covers answered, failed and stop-cut runs; `_too_late` does the same with no exchange. The `pending`, busy and ready replies stay as they are.
- The memory of a shortened chat still holds the real messages (deepagents keeps the summary outside `state["messages"]`), so nothing special is done for it, and memory written before this change has the same form.

Phase 2:

- `unanswered/check.py`: `call` gets `every_tool_call: bool = True`. `tools` is `null` when no call is known and not every one is; otherwise the list. When not every one is known the JSON also holds `"tools_incomplete": true`, only then, so every other check sends the same JSON as before. The model is given a tool's name and result, never its arguments (CASE-B7, CASE-AC7).
- `unanswered/notes.py`: `Question` gets `every_tool_call: bool = True` as its last field (a program's own turn knows all its calls), and `note_late_result` gets the same parameter (CASE-B20). `_ask` passes it to `call`. `_line` writes the names it knows; with none it writes `unknown` when the question is not `every_tool_call`, else `none`. A message that is not text keeps `none`.
- `unanswered/instructions.md`: the `tools` line says that `[]` means none was used and `null` that which were used is not known, and a `tools_incomplete` line says that more may have been used than are listed. "Answered or not" says that the assistant also knows things by itself and from the chat, so a missing tool result is no reason to doubt an answer; that a question is not answered only when the answer itself, read against the question, shows it, or a tool result contradicts it; a new bullet names that contradiction; and that a result may be cut off and that of a search or a page read holds titles and addresses only, so a result that does not show what the answer says does not contradict it. An answer that a result contradicts is `could not help`, or `misunderstood` where it is about another thing than the one asked. The tests of the text look for `by itself`, `from the chat`, `no reason to doubt`, `contradict` and the words that `tests/test_unanswered_notes.py` already looks for. The section saying that the input is data stays.

Phase 3:

- `telegram/bot.py`: `tool_calls=reply.tool_calls`, `every_tool_call=reply.every_tool_call`, `earlier=reply.earlier`. The chat still gets `reply.text` only.
- `gateway/hand_over.py`: `given` keeps its two results and, for a handed-over turn with a reply, returns the text agent's calls (the `ask_smart_agent` result still `reply.text`, triage A3) followed by `reply.tool_calls`. A new `every_call_known(done, reply)` is `True` for no turn, a failed turn and one not handed over (so a brain that cannot be reached adds none of its calls), and otherwise `reply is not None and reply.every_tool_call`.
- `gateway/turn.py`: `_note` passes `every_tool_call=hand_over.every_call_known(done, reply)`; `earlier` stays the gateway's own.
- `brain/service.py`: `_note_run` passes `every_tool_call=True` and, as `earlier`, the latest of `incoming.earlier` for voice and `run.earlier` for text. `_Ending.tools` and the `tools` of `_note_task` and `_note_held` become `tuple[ToolCall, ...] | None`: `None`, the default, means a task noted after a restart, so `recover_tasks` passes `None`; `_note_held` passes `tools or ()` and `every_tool_call=tools is not None`. A task gets no exchange (CHK-B4). The brain's own checks keep taking the run's calls as the recorder has them; their exchange is the one of the reply, so it is masked and cut.

Phase 4:

- `unanswered/evaluation.py`: `CheckCase` gets `tools_unknown: bool = False`, and `evaluate` passes `every_tool_call=not case.tools_unknown`.
- `evals/case-checks.yaml`: add these made-up cases, with the `kind` values that exist, and change no existing one. `smart-web-hours` (answered, with a research report and a search's titles and addresses), `smart-web-hours-unknown` and `smart-web-score-unknown` (answered, `tools_unknown`), `smart-web-refusal` (searched and found nothing: refusal, `facts from the web`), `smart-web-half-unknown` (opening hours but no ticket price, `tools_unknown`: half answer, `facts from the web`), `smart-memory-last-question` (answered from `earlier`, no tools), `smart-memory-older` (answered about something said before `earlier`, no tools), `smart-memory-refusal` (cannot recall what was said: refusal, `memory about people`), `smart-links-recipes-unknown` (long answer with `example.org` links, `tools_unknown`, answered), `smart-links-trip` (long answer with links and search results, answered), `smart-links-half` (train links but not the weather asked for: half answer, `weather`), `smart-reminder-set` (answered, with the reminder tool's result), `smart-reminder-set-unknown` (answered, `tools_unknown`), `smart-reminder-refusal` (cannot set it: refusal, `timers`), `smart-reminder-half` (reminder set but music not played: half answer, `music`).
- Test of CEV-AC6, by id prefix: at least 10 ids begin `smart-`; each of `smart-web-`, `smart-memory-`, `smart-links-` and `smart-reminder-` has one; refusals and half answers are among them; some `smart-web-` cases hold tools and some are `tools_unknown`.
- AC 6 has no test with the real model: it is the operator's measurement (triage A7). Its test row, in `tests/test_unanswered_eval.py`, runs `case-eval` on the repository's own case file, the `smart-` cases included, with a fake model that gives each expected verdict, and shows that every case is checked and both lists say `none`. The operator then runs `uv run homespeaker case-eval` 3 times; the criterion holds when `Wrongly found` is `none` and `Misses` names no refusal. Wrong abilities are reported and do not count against it.

Tests:

- New `tests/test_brain_reply.py` for BREC-AC1, BREC-AC26 to BREC-AC30, BASK-AC16 and BRAIN-AC28, with `service` and `asked` of `tests/test_brain_service.py` and the fake of `tests/fake_claude_brain.py`. The line limit is proven over the real socket with calls that together pass `LINE_BYTES`, and a set key is put across the place of a cut.
- `tests/test_brain_client.py` for BASK-AC17: a reply line without the three fields, and one with a key that the program does not know, are each read with their `text` and no failure.
- The check, the line and the instructions: `tests/test_unanswered_notes.py`. The bot, with CHK-AC1 and AC 7 (no word of a result or the exchange in a log line above DEBUG or in the journal, and the chat gets `reply.text` alone): `tests/test_unanswered_telegram.py`. CHK-AC2: `tests/test_unanswered_hand_over.py`. CHK-AC3, CHK-AC4 and CASE-AC31: `tests/test_brain_noting.py`.
- Tests that pin today's output and get their change in the row of their file: `tests/test_brain_noting.py` line 556 (`tools` is `null` and `tools_incomplete` after a restart, phase 3); `tests/test_unanswered_telegram.py` lines 144 and 158 say `unknown`, and the fake replies behind lines 230-233 and 279 must set `every_tool_call=True` (phase 3). Fake brain replies of the gateway tests need no change: their lines name `ask_smart_agent`.

### The open lines of the triage note and the hand-off

- U1, U2: the defaults (R5, R4). U3: 2,000 characters (R2). U4: the last calls are left out and the mark is off (R2). U5: mask, then cut (R2). U6: how AC 6 is read, above (R8).
- Arguments do not reach the model; a contradicted answer's cause, search results without page words, the data rule: phase 2 (R5, R6).
- Sent messages against answers, the time before a question, the snapshot taken before the run: phase 1 and 3 (R3, R4).
- Too-late and stop-cut replies carry the parts; the busy reply has no run and keeps the defaults (R1). A task after a restart: phase 3 (R5).
- An older brain sends no exchange and the check gets none, with no mark: no requirement, as no criterion or behaviour asks for one.
- `think` and the chat show the text only: `cli.py` is unchanged, and the bot is covered by R9.
- A check's explanation may quote a result or the exchange: no requirement; a case stays in the data folder (STORE-B1) and an issue holds fixed words only (ISS-B8).
- Review notes: "the brain's whole reply" of CHK-B2 is read as the reply's `text` (triage A3); the "function for late results" of CASE-B20 is `note_late_result`.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | The reply of a run that has ended holds in `tool_calls` each tool call of the run, the researcher's included and a background task's not, says whether it holds every one, and says of a refused or unfinished call that it was not run or has no result. A `pending` reply holds none and does not say that it holds every one | BREC-B2, BREC-B16, BREC-B33, BREC-B34, BREC-B37 |
| R2 | AC 1 | Arguments, results and memory texts in a reply are masked and then cut, the line stays within what the client reads with `text` whole, and a reply with fewer or more parts than a program knows is still read | BREC-B35, BREC-B36, BASK-B19, BASK-B20 |
| R3 | AC 2 | The reply to a text message holds the previous exchange of its own chat as the memory held it when the run began, late and unfinished ones included, and none where the memory ends with a message sent unasked | BRAIN-B34, BRAIN-B35 |
| R4 | AC 2 | The bot gives the check the reply's tool calls and previous exchange and keeps no history, the gateway adds the brain's calls to those of a handed-over question, the brain's late result of a message has the previous exchange, and a background task's has none | CHK-B1, CHK-B2, CHK-B3, CHK-B4, CASE-B7, CASE-B20, CASE-B28, CASE-B29, TGB-B26 |
| R5 | AC 3 | Where not every tool call is known, the check is told so in another way than "no tool was used", and the line says `unknown` where it would else say `none`, a task checked after a restart included | CHK-B5, CASE-B22, CASE-B35, CASE-B38 |
| R6 | AC 4 | The instructions say that the assistant knows things by itself and from the chat, that a missing tool result is no reason to doubt an answer, and that only the answer itself or a contradicting tool result leaves a question unanswered | CASE-B8, CHK-B6 |
| R7 | AC 5 | The check cases hold at least 10 more answers of the smart agent of the named kinds, a case can say that its tool calls are not known, and no existing expected verdict changes | CEV-B1, CEV-B2, CEV-B3, CEV-B6 |
| R8 | AC 6 | `case-eval` checks the whole set and lists misses and wrongly found cases by name, so that the operator can measure it 3 times with the real model | CEV-B3, CEV-B4 |
| R9 | AC 7 | No tool result, question or answer reaches the journal or a log line above DEBUG, and what the person gets, and when, stays as it is | CASE-B24, CASE-B31, JRN-B1, TGB-B25 |

## 2. Phases

### Phase 1: The reply carries what the answer rests on

Goal: the brain's reply holds the run's tool calls, the mark that they are all, and the chat's previous exchange, masked, cut and within the client's line (R1, R2, R3).
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 1.1 | test | R1 | `tests/test_brain_reply.py` | BREC-AC1, BREC-AC26, BREC-AC27, BREC-AC30 | New file, with `service` and `asked` of `tests/test_brain_service.py` and the fake of `tests/fake_claude_brain.py`; each test has a comment with its spec ids and `AC 1`. The reply of a researched message holds name, arguments and result of the research task's call and of its searches and page reads; that of a failed run holds the calls it made; none holds a call of a background task started by the message. A refused tool's result is `not run`, a call cut off by the run's end is `no result`. An answered and a failed run say `every_tool_call`, also with no call. A `pending` reply holds no model call and no tool call and does not say `every_tool_call`. The replies of a run cut short by a stop and of a voice question too late hold the run's calls and the mark | ✓ 2026-12-23 |
| 1.2 | test | R2 | `tests/test_brain_reply.py` | BREC-AC28, BREC-AC29 | In a reply, an argument value (also one that is not text), a result and a text of the memory longer than 2,000 characters hold their first 2,000 with no added marker, and shorter ones are whole. With a key set, one in a call's name, argument, result and in an earlier answer reads `**********`, and one put across the place of the cut leaves no part of itself in the reply | ✓ 2026-12-23 |
| 1.3 | test | R2 | `tests/test_brain_reply.py` | BASK-AC16 | Over the real socket (`service_on_socket` and `ask`, under a short `HOME`): a research task with so many searches that their results, each longer than the cut, together pass `LINE_BYTES` (only the report goes on to the answering model, so the run stays within its limits) gives the program the whole `text` with no failure, the `task` call and the first searches of the run and not the last ones, and `every_tool_call` false. A run whose calls fit holds all of them with the mark | ✓ 2026-12-23 |
| 1.4 | test | R3 | `tests/test_brain_reply.py` | BRAIN-AC28 | The reply to a text message holds as `earlier` the latest question, without the leading time, and answer of its own chat: one answered after `pending`, one remembered as unfinished with its note, and the latest real one after the chat was shortened, not the summary. `earlier` is `None` for a voice question, for a chat's first message while another chat has a memory, and where the memory ends with a sent reminder or a task's result. Comment `AC 2` | ✓ 2026-12-23 |
| 1.5 | test | R2 | `tests/test_brain_client.py` | BASK-AC17 | A raw socket server writes a reply line without `tool_calls`, `every_tool_call` and `earlier`, and another with those and a key that no program knows; `ask` returns each with its `text` and no failure, the first with `tool_calls == ()`, `every_tool_call` false and `earlier` `None`. Comment `AC 1` | ✓ 2026-12-23 |
| 1.6 | code | R1, R2, R3 | `src/homespeaker/brain/messages.py` | | Add to `Reply`, after `model_calls`: `tool_calls: tuple[ToolCall, ...] = field(default=(), repr=False)` (`dataclasses.field`, `ToolCall` of `homespeaker.records`), `every_tool_call: bool = False` and `earlier: Exchange \| None = None`. No LangChain import. No test builds `Reply` by position past `failure`, so no test breaks | ✓ 2026-12-23 |
| 1.7 | code | R1, R2, R3 | `src/homespeaker/brain/reply_parts.py` | | New module. `REPLY_TEXT_CHARS = 2000`. `sent_calls(calls, settings)`: `redact` each call's name, argument values and output, then cut argument values and output with `[:REPLY_TEXT_CHARS]`; a value that is not text is masked and cut as its JSON text and stays as it was when that changes nothing. `previous_exchange(messages, settings) -> Exchange \| None`: the last message must be an `AIMessage` whose `response_metadata["stop_reason"]` is `end_turn`, or that has no stop reason and begins with `UNFINISHED`; answer: the text of the last turn, walked back as `_answer` of `assistant.py` does; question: the latest `HumanMessage` before that turn without one leading `[...] ` time; both masked, then cut; empty text or no question gives `None`. `fitted(reply, limit) -> Reply`: the reply itself when `len(reply_to_line(reply)) <= limit`, else the first calls that fit (room counted from the line without calls, each call's JSON length plus 1 for its comma) with `every_tool_call=False`. `with_basis(reply, calls, earlier, settings) -> Reply`: `fitted`, at `LINE_BYTES`, of the reply with `tool_calls=sent_calls(...)`, `every_tool_call=True`, `earlier=earlier` | ✓ 2026-12-23 |
| 1.8 | code | R1, R2, R3 | `src/homespeaker/brain/service.py` | | `_Run` gets `earlier: Exchange \| None = None`, set in `_carry` from `previous_exchange(before.values.get("messages", []), self._settings)` when the memory was read. `_finish` passes the result of `_reply` through `with_basis` with `run.recorder.all_tool_calls(time.time_ns())` and `run.earlier`; `_too_late` does the same with no exchange. The `pending`, busy and ready replies stay | ✓ 2026-12-23 |
| 1.9 | test | R1 | `tests/test_brain_reply.py` | BREC-AC27 | A text message whose research task the money limit refuses before its first request (the answering model's first reply hands out the task with a `usage` that takes 0.96 of the message's dollars and the next request is the closing one, as in `test_a_task_that_not_even_a_closing_request_fits_is_refused` of `tests/test_brain_limits.py`): the reply's `task` call has the output `not run`, is failed and holds the task's text in its arguments, no request of the researcher was sent and the reply says `every_tool_call`. Comment `AC 1` | ✓ 2026-12-23 |
| 1.10 | code | R1 | `src/homespeaker/brain/recorder.py` | | In `on_tool_error`, record the output `not run` when the error is `_NoRoomForTaskError` of `brain/limits.py`, and the error's type name otherwise; `failed` stays `True`. `limits.py` imports this module and stays as it is, so compare `type(error).__name__` with a module constant that holds that name, with a comment that says why. No signature changes, and no test pins the old output | ✓ 2026-12-23 |

### Phase 2: The check and the line know when tools are unknown

Goal: a check and its log line tell unknown tool calls from none, and the model is told how to judge an answer without a tool result (R5, R6).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 2.1 | test | R4, R5 | `tests/test_unanswered_notes.py` | CHK-AC5, CASE-AC34, CASE-AC7 | The helper `asked` gets `every_tool_call: bool = True`. With it false and no call, the check's JSON has `"tools": null` and `"tools_incomplete": true` and the line says `unknown`; with it false and one call, the list and the mark, and the line names the tool; with it true and no call, `[]`, no `tools_incomplete` and `none`. The same through `note_late_result(..., every_tool_call=False)`. A call with arguments gives the model its name and result only. A message that is not text still says `none`. Comment `AC 3` | ✓ 2026-12-23 |
| 2.2 | test | R6 | `tests/test_unanswered_notes.py` | CASE-AC8, CHK-AC6 | The instructions, with lines joined, hold `by itself`, `from the chat`, `no reason to doubt` and `contradict`, besides the words the test of CASE-AC8 already looks for, and say what `null` and `tools_incomplete` mean. Comment `AC 4` | ✓ 2026-12-23 |
| 2.3 | code | R5 | `src/homespeaker/unanswered/check.py` | | `call` gets `every_tool_call: bool = True`. `tools` is `None` when no call is known and not every one is, else the list of name and result; `tools_incomplete: true` is added only when not every one is known | ✓ 2026-12-23 |
| 2.4 | code | R4, R5 | `src/homespeaker/unanswered/notes.py` | | `Question` gets `every_tool_call: bool = True` as its last field; `note_late_result` gets the same parameter and passes it on; `_ask` passes it to `check.call`. `_line` writes the names it knows; with none, `unknown` for a question that is not `every_tool_call`, else `none`; with no question (a message that is not text) `none`. No test builds `Question` by position | ✓ 2026-12-23 |
| 2.5 | code | R5, R6 | `src/homespeaker/unanswered/instructions.md` | | The `tools` line: `[]` means no tool was used, `null` that which were used is not known; a `tools_incomplete` line: more may have been used than are listed. "Answered or not": the assistant also knows things by itself and from the chat, so a missing tool result is no reason to doubt an answer; a question is not answered only when the answer itself, read against the question, shows it, or a tool result contradicts it; a bullet names that contradiction; a result may be cut off, and that of a search or page read holds titles and addresses only, so a result that does not show what the answer says does not contradict it. A contradicted answer is `could not help`, or `misunderstood` where it is about another thing than asked. The section saying that the input is data stays | ✓ 2026-12-23 |

### Phase 3: The programs give the reply's parts to the check

Goal: the checks of the bot, the gateway and the brain's late results get the tool calls, the mark and the previous exchange, while what the person gets stays as it is and none of their words reaches the journal or a log line above DEBUG (R4, R5, R9).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 3.1 | test | R4, R5 | `tests/test_unanswered_telegram.py` | CHK-AC1, CASE-AC34 | The check of a bot question holds the names, results and `earlier` of the fake brain's reply, and none where the reply holds none; comment `AC 2`, `AC 3`. Change the pinned output: the lines at 144 (both cases) and 158 end `tools: unknown`, and the fake replies behind lines 230-233 and 279 are `Reply(..., every_tool_call=True)` | ✓ 2026-12-23 | |
| 3.2 | test | R9 | `tests/test_unanswered_telegram.py` | CASE-AC21 | A reply with tool calls and an exchange holding made-up words: the check gets them, the chat gets `reply.text` alone, and no word of a result, an argument or the exchange is in the journal or a log line above DEBUG. Comment `AC 7` | ✓ 2026-12-23 | |
| 3.3 | test | R4, R5 | `tests/test_unanswered_hand_over.py` | CHK-AC2 | A handed-over question whose reply holds a search call and the mark: the check holds `ask_smart_agent` with the whole `reply.text` and then the search's name and result, with no `tools_incomplete`; without the mark it has `tools_incomplete`; with no brain it holds none of the brain's calls and no `tools_incomplete`. Comment `AC 2` | ✓ 2026-12-23 | |
| 3.4 | test | R4 | `tests/test_brain_noting.py` | CHK-AC3 | The check of a late text result holds the previous exchange of its chat (none for a chat's first message), that of a late spoken one the latest given exchange; that of a text one is masked and cut; both say all tool calls are known. Comment `AC 2` | ✓ 2026-12-23 | |
| 3.5 | test | R4 | `tests/test_brain_noting.py` | CHK-AC4 | A task started after two answered messages of a chat: its check holds `earlier` null. Comment `AC 2` | ✓ 2026-12-23 | The check of a background task holds no earlier question or answer of its chat |
| 3.6 | test | R5 | `tests/test_brain_noting.py` | CASE-AC31 | In the test of a task checked after a restart, `tools` is `null` (line 556) and `tools_incomplete` is true. Comment `AC 3` | ✓ 2026-12-23 | |
| 3.7 | test | R9 | `tests/test_brain_noting.py` | CASE-AC27, CASE-AC21 | A late result whose run used a tool and whose chat has an earlier exchange, with made-up words: the check gets both, the outbox holds the reply's text as without them, and no word of them is in the journal or a log line above DEBUG. Comment `AC 7` | ✓ 2026-12-23 | |
| 3.8 | code | R4, R9 | `src/homespeaker/telegram/bot.py` | | In `Question(...)` only, add `tool_calls=reply.tool_calls`, `every_tool_call=reply.every_tool_call`, `earlier=reply.earlier`; what the chat gets stays | ✓ 2026-12-23 | |
| 3.9 | code | R4, R5 | `src/homespeaker/gateway/hand_over.py` | | `given`, for a handed-over turn with a reply, returns the text agent's calls (the `ask_smart_agent` output still `reply.text`) followed by `reply.tool_calls`. New `every_call_known(done, reply) -> bool`: `True` for no turn, a failed turn and one not handed over, else `reply is not None and reply.every_tool_call` | ✓ 2026-12-23 | |
| 3.10 | code | R4, R5 | `src/homespeaker/gateway/turn.py` | | `_note` passes `every_tool_call=hand_over.every_call_known(done, reply)` to `Question`; `earlier` stays the gateway's own | ✓ 2026-12-23 | |
| 3.11 | code | R4, R5, R9 | `src/homespeaker/brain/service.py` | | `_note_run` passes `every_tool_call=True` and, as `earlier`, the latest of `incoming.earlier` for voice and `run.earlier` (that of the reply, masked and cut) for text. `_Ending.tools` and the `tools` of `_note_task` and `_note_held` become `tuple[ToolCall, ...] \| None`, default `None` on `_Ending`; `recover_tasks` passes `None`; `_note_held` passes `tools or ()` and `every_tool_call=tools is not None`, and no exchange | ✓ 2026-12-23 | |

### Phase 4: The check cases cover the smart agent's answers

Goal: the set measures answers from the web, from the chat, with links and about reminders, with and without their tool calls (R7, R8).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 4.1 | test | R7 | `tests/test_unanswered_eval.py` | CEV-AC3 | A case with `tools_unknown: true` sends `"tools": null` and `"tools_incomplete": true`, and one without it the same JSON as before. Comment `AC 5` | ✓ 2026-12-23 |
| 4.2 | test | R7 | `tests/test_unanswered_eval.py` | CEV-AC6 | In the repository's case file at least 10 ids begin `smart-`; each of `smart-web-`, `smart-memory-`, `smart-links-` and `smart-reminder-` has one; among them are a refusal and a half answer; some `smart-web-` cases hold tools and some are `tools_unknown`. Comment `AC 5` | ✓ 2026-12-23 |
| 4.3 | test | R8 | `tests/test_unanswered_eval.py` | AC 6 | Run `case-eval` on a copy of the repository's own case file with a fake model that gives each case's expected verdict: every case is checked, at least 10 of them `smart-`, and `Misses` and `Wrongly found` say `none`. The comment says `AC 6` and that the measurement with the real model is the operator's | ✓ 2026-12-23 |
| 4.4 | code | R7, R8 | `src/homespeaker/unanswered/evaluation.py` | | `CheckCase` gets `tools_unknown: bool = False`; `evaluate` passes `every_tool_call=not case.tools_unknown` to `check.call` | ✓ 2026-12-23 |
| 4.5 | code | R7, R8 | `evals/case-checks.yaml` | | Add made-up cases with existing `kind` values and change no existing one: `smart-web-hours` (answered, with a research report and a search's titles and addresses); `smart-web-hours-unknown`, `smart-web-score-unknown` (answered, `tools_unknown`); `smart-web-refusal` (searched and found nothing: refusal, `facts from the web`); `smart-web-half-unknown` (opening hours but no ticket price, `tools_unknown`: half answer, `facts from the web`); `smart-memory-last-question` (answered from `earlier`, no tools); `smart-memory-older` (about something said before `earlier`, no tools, answered); `smart-memory-refusal` (cannot recall what was said: refusal, `memory about people`); `smart-links-recipes-unknown` (long answer with `example.org` links, `tools_unknown`, answered); `smart-links-trip` (long answer with links and search results, answered); `smart-links-half` (train links but not the weather asked for: half answer, `weather`); `smart-reminder-set` (answered, with the reminder tool's result); `smart-reminder-set-unknown` (answered, `tools_unknown`); `smart-reminder-refusal` (cannot set it: refusal, `timers`); `smart-reminder-half` (reminder set but music not played: half answer, `music`) | ✓ 2026-12-23 |
| 4.6 | docs | R7 | `evals/README.md` | | In "Check cases", add to the table of fields `tools_unknown` (optional, `false` by default: the check is told that not all tool calls are known), and say that the ids beginning `smart-` are answers of the smart agent | ✓ 2026-12-23 |

## 3. Verification

- `uv run pytest`
- `make check`

`uv run pytest` runs every test file, so those that carry an id of an edited spec or name an edited file are all run; `make check` adds ruff, the format check and mypy.

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_brain_reply.py` | `uv run pytest` |
| AC 2 | `tests/test_unanswered_telegram.py` | `uv run pytest` |
| AC 3 | `tests/test_unanswered_notes.py` | `uv run pytest` |
| AC 4 | `tests/test_unanswered_notes.py` | `uv run pytest` |
| AC 5 | `tests/test_unanswered_eval.py` | `uv run pytest` |
| AC 6 | `tests/test_unanswered_eval.py` | `uv run pytest` |
| AC 7 | `tests/test_unanswered_telegram.py` | `uv run pytest` |

## 4. Docs to update

- `evals/README.md`: the table of a check case's fields lacks the mark that the tool calls are not known, and the text does not say that the ids beginning `smart-` are the answers of the smart agent
