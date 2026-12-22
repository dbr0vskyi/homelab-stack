---
task: short-term-memory
complexity: complex
status: in-progress
specs: [docs/specs/conversation-memory.spec.md, docs/specs/text-agent.spec.md, docs/specs/voice-turn.spec.md, docs/specs/evaluation.spec.md, docs/specs/agent-evaluation.spec.md]
---

# Plan: a short memory for follow-up questions

## 0. Hand-off

- Triage note: `docs/tasks/short-term-memory.triage.md`
- Discovery hand-off: `docs/tasks/short-term-memory.handoff.md`
- Specs read: `docs/specs/conversation-memory.spec.md`, `docs/specs/text-agent.spec.md`, `docs/specs/voice-turn.spec.md`, `docs/specs/evaluation.spec.md`, `docs/specs/agent-evaluation.spec.md`; also `docs/adr/cut-short-answers-are-remembered-whole.adr.md` and `docs/research/earlier-exchanges-and-answer-quality.rsrch.md`
- Why this design: the memory is a small class with no knowledge of the agent or the gateway, and the agent only receives a sequence of exchanges. The gateway adds an exchange from two places only (the answer was sent to its end, or a wake word ends the turn), both through one method that adds at most once, so the change to `turn.py` and `service.py` stays small and `say.py` and `control.py` stay as they are.
- Opened beyond the reading list: `firmware/speaker.yaml` (lines 340-360 and 465-500), to confirm that an interruption reports `barge_in` before any stop request; `Makefile` and `tempergraph.commands.json` for the commands; `tests/test_eval_run.py`, `tests/test_eval_report.py`, `tests/test_eval_sample.py` and `tests/test_stages.py`, to find tests that pin a changed signature; `src/homespeaker/gateway/say.py` (from the hand-off's Reach).

Design the rows follow. Names, the conversation module (U8):

- `Exchange`: a frozen dataclass with `question: str` and `answer: str`, both declared `field(repr=False)`.
- `Conversation(quiet_seconds: float, *, clock: Callable[[], float] = time.monotonic)` with `add(exchange: Exchange) -> None`, `exchanges() -> tuple[Exchange, ...]` (oldest first) and `clear() -> None`. It holds a `deque` of at most `MAX_EXCHANGES = 4` and the clock value of the last `add`. Both `add` and `exchanges` first empty the deque when `clock() - last_add > quiet_seconds`. It defines no `__repr__`: the default one shows no words.
- The clock is `time.monotonic`, which does not jump when the system time is set. A quiet time of zero or less gets no check, and there is no lock: no criterion asks for either, and the gateway touches its conversation on the event loop only. `exchanges()` returns a tuple, a copy, so the agent's thread does not see a later `add` or `clear`.

The agent and the stages:

- `run_turn(..., earlier: Sequence[Exchange] = ())` puts, before the question, `{"role": "user", "content": question}` and `{"role": "assistant", "content": answer}` for each exchange. Nothing else of the turn changes. `stages.answer` takes the same optional keyword and passes it on. `homespeaker ask` and `voice-check` pass none, so `cli.py` and `voice/check.py` do not change.
- `instructions.md` gets the two sentences of finding F2 of the research note, word for word, as two lines at its end. They are the wording that was measured; "the tool" in the second is the tram departures tool.
- The trace is unchanged (triage A2): `tracing.py` receives the turn's own question and answer. The fingerprint of the instructions in an evaluation report changes, as expected.

The gateway (`turn.py`, `service.py`):

- `GatewayService` takes a keyword `clock: Callable[[], float] = time.monotonic` and makes one `Conversation(CONVERSATION_QUIET_SECONDS, clock=clock)`, the constant being `5 * 60.0` in `service.py`. It is a new field `conversation` of `TurnParts`, so it lasts as long as the service, over lost connections and whatever `conversation_id` a start request carries.
- U5: the 5 minutes are measured up to the agent call. `_AgentStage` passes `earlier=turn.parts.conversation.exchanges()` to `stages.answer`.
- `Turn` gets two private fields: `_answer: str | None = None` and `_audio_sent = False`. `_AgentStage` sets `_answer` after its checks for a closed or failed turn, only when the answer is not equal to `agent.COULD_NOT_FINISH` (U7). A shielded agent call that outlives its turn therefore never sets it.
- `Turn._send_audio` sets `_audio_sent` after a send that succeeds. A send that raises `APIConnectionError` sets `_answer = None`: the answer does not arrive whole.
- `Turn.remember()` does nothing when `_answer` is `None`, `_audio_sent` is false or `_failed` is set; otherwise it adds `Exchange(self.question, self._answer)` and sets `_answer = None`, so one turn adds at most once. The apology is sent only by a failed turn, so its audio needs no separate count.
- Call 1: `_DeviceStage.process_frame`, on `_DoneFrame`, calls `remember()` when the turn is not `over` (all answer audio has then been sent).
- Call 2: `GatewayService._end_turn(*, close, wake_word=False)` calls `turn.remember()` before `turn.end(close=close)` when `wake_word` and the turn is a `Turn`. `barge_in` passes `wake_word=True`; `handle_start` passes `wake_word=wake_word_phrase != say_turns.SAY_PHRASE`; stop requests, lost connections and shutdown pass nothing. The add happens here, at once, so the next turn reads it; `settle` is not involved. `Turn.end` keeps its signature.

The evaluation:

- `cases.py`: a model `EarlierExchange(_Model)` with `question: str` and `answer: str`, and `Case.earlier: list[EarlierExchange] = Field(default_factory=list)`. The loader's messages already name the case and the field.
- U6: an empty `earlier` list means no earlier exchange. Empty texts are accepted, as an empty `question` of a case is today; the Claude API is expected to refuse an empty message (not checked, no network), which fails that run with its cause (EVAL-B17). A list longer than 4 is given whole: the limit is the conversation's.
- U9: `AnswerFunction` becomes `Callable[[str, Sequence[Exchange]], AgentResult]`, both arguments always passed. `runner.py` builds the `Exchange` tuple from the case. `agent_evaluation.py` passes it to `run_turn` as `earlier`.

Tests:

- A changed signature pins these: every one-argument answer function or lambda given to `run_cases` in `tests/test_eval_run.py`, `tests/test_eval_report.py` and `tests/test_eval_cases.py` takes the second argument, so each of the three files gets a row. The new arguments of `run_turn`, `stages.answer`, `GatewayService` and `Case` are optional and break no test.
- New files: `tests/test_conversation.py` (CONV-AC1 to CONV-AC7) and `tests/test_gateway_memory.py` (TURN-AC30 to TURN-AC34). Extended: `tests/test_agent.py` (AGT-AC39 to AGT-AC41), `tests/test_gateway_privacy.py` (TURN-AC20, the answer too), `tests/test_eval_cases.py` (EVAL-AC33), `tests/test_eval_run.py` (EVAL-AC34), `tests/test_eval_sample.py` (EVAL-AC29) and `tests/test_agent_evaluation.py` (AEV-AC1).
- `tests/fake_device.py`: `served` and `gateway` take `clock` and pass it to `GatewayService`; `FakeDevice.wake` takes an optional conversation id. The gateway tests move time with `SteppingClock` of `tests/test_agent.py`.
- Boundaries to test: the lost-connection case uses an answer of several seconds, so its audio is still being sent when the connection drops; a wake word after all audio was sent and before the turn ends adds one exchange, not two; a wake word after the agent answered and before the first audio adds none; a turn whose speech fails after its first sentence adds none.
- AC 10 is proven by the `git diff` command below. Its test row is in `tests/test_golden_cases.py`: the existing test that loads the 20 golden cases also carries `AC 10`, as a row with `Guard` text (AEV-B12), since it passes before the change too.

Other lines of the hand-off:

- `TurnResult` prints its answer by default: no log line prints one and CONV-B7 covers exchanges and conversations only, so `records.py` does not change.
- Piper's lines are logged at the level each names (`text_to_speech.py`). The code depends on one INFO line, "Wrote <file>". Piper's own source is not in the working directory, so whether it quotes a sentence in another line above DEBUG was not read; this task changes nothing that reaches Piper.
- A golden case with earlier exchanges is the owner's to add; `evals/golden.yaml` is not touched.
- The record of the cut-short answer describes under "Current state" the code as it was when the choice was made, so it is not listed under Docs to update.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | A turn given earlier exchanges sends each question and answer to the model before its own question, oldest first; a turn given none sends what it sends today | AGT-B40, AGT-AC39 |
| R2 | AC 6 | The instructions say what earlier exchanges are for, that a question with its own stop or line or about something else stands on its own, and that trams are looked up for every question without repeating an earlier time | AGT-B41, AGT-B42, AGT-AC40, AGT-AC41 |
| R3 | AC 3, AC 8 | A conversation gives its 4 latest exchanges, oldest first, can be emptied at once and shares nothing with another; an exchange gives `question` and `answer` | CONV-B1, CONV-B2, CONV-B4, CONV-B5, CONV-AC1, CONV-AC2, CONV-AC4, CONV-AC5 |
| R4 | AC 2 | A conversation forgets every exchange once more than its quiet time has passed since the last one was added | CONV-B3, CONV-AC3 |
| R5 | AC 7 | A conversation is in memory only, printing an exchange or a conversation shows no words, and no log line above DEBUG quotes a question or an answer | CONV-B6, CONV-B7, CONV-AC6, CONV-AC7, TURN-B20, TURN-AC20 |
| R6 | AC 2, AC 3 | The gateway keeps one conversation for the device with a quiet time of 5 minutes and gives its exchanges to the agent with each spoken question | TURN-B30, TURN-AC30, TURN-AC31 |
| R7 | AC 2, AC 4 | A finished answer sent to its end is remembered with its transcript, and one that says the agent could not finish is not | TURN-B31, TURN-AC32 |
| R8 | AC 5 | A wake word, reported or starting a turn, that ends a turn after part of its finished answer was sent makes the whole answer remembered, once; with nothing sent, nothing is | TURN-B32, TURN-AC33 |
| R9 | AC 4 | No other turn is remembered: a failed one, one without speech or words, one cut short by a lost connection or a stop request, and a `say` turn | TURN-B33, TURN-AC34 |
| R10 | AC 9 | A case may list `earlier` exchanges, each with a question and an answer, and a wrong format refuses the file and names the case | EVAL-B33, EVAL-B3, EVAL-AC33 |
| R11 | AC 9 | The function under test receives a case's earlier exchanges, none for a case without them, and `homespeaker eval` gives them to the agent's turn | EVAL-B13, AEV-B1, EVAL-AC34, AEV-AC1 |
| R12 | AC 9 | `evals/README.md` explains the field `earlier` with an example and shows a function under test that takes it | EVAL-B29, EVAL-AC29 |
| R13 | AC 10 | `evals/golden.yaml` stays as it is and still loads with its 20 cases | AEV-B12, AEV-B16, AEV-AC14 |

## 2. Phases

### Phase 1: The conversation memory

Goal: `src/homespeaker/conversation.py` holds `Exchange` and `Conversation` as section 0 defines them, proven by CONV-AC1 to CONV-AC7 (R3, R4, R5).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 1.1 | test | R3, R4, R5 | `tests/test_conversation.py` | CONV-AC1, CONV-AC2, CONV-AC3, CONV-AC4, CONV-AC5, CONV-AC6, CONV-AC7, AC 7, AC 8 | New file, one test or more for each criterion, each with a comment that holds its `CONV-AC<n>` (the test of emptying and independence also `AC 8`, those of files, logs and printing also `AC 7`): the two names of an exchange; a new conversation is empty and five adds give the last four, oldest first; with a quiet time of 300 and `SteppingClock().monotonic` of `tests/test_agent.py` as `clock`, adds at 0 and 200 seconds are both given at 500, none at 501, and an add at 501 gives that one only; `clear` empties and a later add is given; adding to and clearing one of two conversations leaves the other; with `caplog` at INFO and an empty working directory, adding and reading writes no file and no line quotes a text; `repr` and `str` of an exchange and of a conversation hold no part of the question or the answer | ✓ 2026-12-22 |
| 1.2 | code | R3, R4, R5 | `src/homespeaker/conversation.py` | | New module with a docstring naming `conversation-memory.spec.md`: `MAX_EXCHANGES = 4`; a frozen dataclass `Exchange` with `question: str = field(repr=False)` and `answer: str = field(repr=False)`; `Conversation(quiet_seconds: float, *, clock: Callable[[], float] = time.monotonic)` holding a `deque[Exchange]` with `maxlen=MAX_EXCHANGES` and the clock value of the last `add`; `add(exchange: Exchange) -> None`, `exchanges() -> tuple[Exchange, ...]` (oldest first) and `clear() -> None`; `add` and `exchanges` first empty the deque when `clock() - last_add > quiet_seconds`; no `__repr__`, no logging, no file, no lock; every function annotated | ✓ 2026-12-22 |

### Phase 2: The agent takes earlier exchanges

Goal: `run_turn` sends earlier exchanges before the question and `instructions.md` carries the two measured sentences (R1, R2).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 2.1 | test | R1 | `tests/test_agent.py` | AGT-AC39, AC 1 | Comment `# AGT-AC39, AC 1`: the helper `run` takes `earlier: Sequence[Exchange] = ()` and passes it to `agent.run_turn` only when it is not empty, so the other tests of the file keep their call. With two earlier exchanges the first model call's `messages` are the older question (`user`), its answer (`assistant`), the newer question, its answer and the turn's question; with one exchange and a tool call, the second model call holds the exchange before the question and the tool call and result after it; with none, the question is the only message of the first call | ✓ 2026-12-22 |
| 2.2 | test | R2 | `tests/test_agent.py` | AGT-AC40, AGT-AC41, AC 6 | A new test with the comment `# AGT-AC40, AGT-AC41, AC 6`: the `system` of a model call holds, word for word, the sentences "Use the earlier questions and answers only to understand a question that refers to them", "A question that names its own stop or line, or is about something else, stands on its own." and "Trams have left since an earlier answer, so call the tool again for every question about trams, and never repeat a time from an earlier answer." | ✓ 2026-12-22 |
| 2.3 | code | R1 | `src/homespeaker/agent.py` | | `run_turn` takes the keyword `earlier: Sequence[Exchange] = ()` (import `Exchange` from `homespeaker.conversation`, `Sequence` from `collections.abc`) and builds `messages` as, for each exchange in order, `{"role": "user", "content": exchange.question}` and `{"role": "assistant", "content": exchange.answer}`, then the question; the docstring says so; nothing else of the turn changes, and `tracing.py` still gets the turn's own question and answer. The argument is optional, so no test that calls `run_turn` breaks | ✓ 2026-12-22 |
| 2.4 | code | R2 | `src/homespeaker/instructions.md` | | Add two lines at the end, each exactly: `Use the earlier questions and answers only to understand a question that refers to them, such as "and the one after that?" or "what about line 4?". A question that names its own stop or line, or is about something else, stands on its own.` and `Trams have left since an earlier answer, so call the tool again for every question about trams, and never repeat a time from an earlier answer.` | ✓ 2026-12-22 |
| 2.5 | code | R1 | `src/homespeaker/voice/stages.py` | | `answer` takes the keyword `earlier: Sequence[Exchange] = ()` and hands it to `_answer`, which passes `earlier=earlier` to `run_turn` in `asyncio.to_thread`. The argument is optional, so the calls in `tests/test_stages.py` and `voice/check.py` stay as they are | ✓ 2026-12-22 |

### Phase 3: Cases with earlier exchanges

Goal: a case file can list `earlier`, the function under test and `homespeaker eval` receive it, every test that gives a one-argument function is updated, `evals/README.md` explains the field, and the golden cases are untouched (R10, R11, R12, R13).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 3.1 | test | R10, R11 | `tests/test_eval_cases.py` | EVAL-AC33, AC 9 | Comment `# EVAL-AC33, AC 9`: a case with two `earlier` items loads two `EarlierExchange`s in the order written and a case without the field an empty list; add to the refusal parameters an item without `question`, one without `answer`, one with another field and an `earlier` that is no list, each naming `case 'a'` and the field, with no call of the function. The lambda at `run_cases` and `fake_answer` take a second argument `earlier: Sequence[Exchange]` | ✓ 2026-12-22 | |
| 3.2 | test | R11 | `tests/test_eval_run.py` | EVAL-AC34, AC 9 | Every function and lambda given to `run_cases` takes the second argument `earlier: Sequence[Exchange]`. New test with the comment `# EVAL-AC34, AC 9`: a case built with two `EarlierExchange`s gives the function a tuple of the two `Exchange`s in that order with the question, in each run, and a case without them gives an empty one | ✓ 2026-12-22 | |
| 3.3 | chore | R11 | `tests/test_eval_report.py` | | The functions `answer` (in `report_of`, `test_text_and_json_file_hold_the_same` and `test_report_sums_the_tokens_and_their_cost`) and the lambda of `written` take the second argument `earlier: Sequence[Exchange]`; the assertions stay | ✓ 2026-12-22 | |
| 3.4 | test | R11 | `tests/test_agent_evaluation.py` | AEV-AC1, AC 9 | New test with the comment `# AEV-AC1, AC 9`: write a golden case file with one case that lists an earlier exchange and one without, run `main(["eval"])`, and check that the first model call's `messages` hold the earlier question, its answer and the case's question, and the other case's hold its question only | ✓ 2026-12-22 | |
| 3.5 | test | R12 | `tests/test_eval_sample.py` | EVAL-AC29, AC 9 | In the page test (comment `# EVAL-AC29, AC 9`): the page names the field `earlier` and has a `yaml` block with it; that block, written to `tmp_path`, loads with `load_cases` and gives a case with at least one earlier exchange; the page's Python function under test takes `earlier` | ✓ 2026-12-22 | |
| 3.6 | test | R13 | `tests/test_golden_cases.py` | AEV-AC14, AC 10 | Add `AC 10` to the comment of `test_the_golden_case_file_holds_20_cases` (`# AEV-AC14, AC 9, AC 10`); no assertion changes | ✓ 2026-12-22 | The repository's golden case file still loads with its 20 cases (AEV-B12) |
| 3.7 | code | R10 | `src/homespeaker/evaluation/cases.py` | | Add the model `EarlierExchange(_Model)` with `question: str` and `answer: str`, and the field `earlier: list[EarlierExchange] = Field(default_factory=list)` to `Case`; an empty list and empty texts are accepted and a longer list than 4 is kept whole. The field is optional, so no test that builds a `Case` breaks; the module docstring names EVAL-B33 | ✓ 2026-12-22 | |
| 3.8 | code | R11 | `src/homespeaker/evaluation/interface.py` | | `AnswerFunction` becomes `Callable[[str, Sequence[Exchange]], AgentResult]` (import `Exchange` from `homespeaker.conversation`); the comment says it takes the question of a case and its earlier exchanges. The tests that pin the old signature have rows 3.1 to 3.3 | ✓ 2026-12-22 | |
| 3.9 | code | R11 | `src/homespeaker/evaluation/runner.py` | | `_run` builds `earlier = tuple(Exchange(item.question, item.answer) for item in case.earlier)` and calls `answer(case.question, earlier)`, both arguments always passed; the module docstring names EVAL-B33 | ✓ 2026-12-22 | |
| 3.10 | code | R11 | `src/homespeaker/agent_evaluation.py` | | The inner `answer(question: str, earlier: Sequence[Exchange])` passes `earlier=earlier` to `run_turn`; the traces keep the case's question and the turn's answer only; the module docstring says the function takes the earlier exchanges too | ✓ 2026-12-22 | |
| 3.11 | docs | R12 | `evals/README.md` | | Under "Add a case": a step and a second small `yaml` block, a whole file with `cases:` and one case whose `earlier` holds one invented exchange before a follow-up question; a row `earlier` in the fields table (optional list of earlier exchanges, each with `question` and `answer`, both text, oldest first; none by default; given to your function). Under "Run the cases": the text and the script say the function takes the question and the earlier exchanges (`def fake_answer(question: str, earlier: Sequence[Exchange]) -> AgentResult`, with the imports of `Sequence` and `Exchange`), and the `async` wrapper takes and passes both to `ask_agent`. Keep the sample file and `golden.yaml` as they are | ✓ 2026-12-22 | |

### Phase 4: The speaker remembers

Goal: the gateway gives its device's conversation to the agent with each question and adds to it exactly the turns that TURN-B31 to TURN-B33 name (R6, R7, R8, R9, and TURN-B20 of R5).
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 4.1 | chore | R6, R8 | `tests/fake_device.py` | | `served` and `gateway` take `clock: Callable[[], float] = time.monotonic`; `served` passes it to `GatewayService(clock=clock)` (the `FakeDevice` keeps its own playback clock). `FakeDevice.wake` takes `conversation_id: str = ""` and gives it to the start handler. Both are optional, so no existing caller changes | ✓ 2026-12-22 | |
| 4.2 | test | R6 | `tests/test_gateway_memory.py` | TURN-AC30, TURN-AC31, AC 2, AC 3 | New file, with the API key fixture of `tests/test_gateway_ending.py` and `SteppingClock` of `tests/test_agent.py` as `clock=SteppingClock().monotonic`; read what the agent got from `claude.requests[n]["messages"]`. Comment `# TURN-AC30, AC 2`: after an answered turn, a question 300 seconds later, after `device.drop()` and `serve(device, service)` again and with another conversation id, carries that transcript and answer; 301 seconds after the last remembered turn it carries none. Comment `# TURN-AC31, AC 3`: after five remembered turns with different transcripts, the sixth carries exactly the last four, oldest first | ✓ 2026-12-22 | |
| 4.3 | test | R7 | `tests/test_gateway_memory.py` | TURN-AC32, AC 4 | Comment `# TURN-AC32, AC 4`: an answer spoken to its end is given with the next question; after a turn whose reply has no words, so that its answer is `COULD_NOT_FINISH`, the next question carries nothing of it | ✓ 2026-12-22 | |
| 4.4 | test | R8 | `tests/test_gateway_memory.py` | TURN-AC33, AC 5 | Comment `# TURN-AC33, AC 5`, with `LabelledVoice(seconds=3.0)` and an answer of two sentences: a wake word after the first audio, once by `device.barge_in()` and once by `device.wake()` with no `barge_in`, gives the next question the transcript and both sentences, once; that add restarts the 5 minutes (an earlier exchange 8 minutes old is still given 4 minutes after it); a wake word after all audio was sent and before the turn ends gives one exchange, not two; a wake word after the agent answered and before the first audio (a slow voice, set after the gateway started) gives none | ✓ 2026-12-22 | |
| 4.5 | test | R9 | `tests/test_gateway_memory.py` | TURN-AC34, AC 4, AC 5 | Comment `# TURN-AC34, AC 4`: after a remembered turn, a failed model call, silence with no speech, an empty transcript, a speech failure after the first sentence (`voice.fail_on` names the second), a `device.drop()` while several seconds of answer are still being sent (then `serve` again), a `device.stop_request()` during an answer and a `service.say` turn each add nothing: the next question carries the first exchange only, and none once 301 seconds have passed since it, although those turns came in between | ✓ 2026-12-22 | |
| 4.6 | test | R5 | `tests/test_gateway_privacy.py` | TURN-AC20, AC 7 | In `test_no_line_above_debug_quotes_the_transcript` (comment `# TURN-AC20, AC 7, AC 12`): the answer is a sentence with a word of its own that the question does not hold, no INFO or higher line holds it, and in the case where nothing fails a second question is asked, so that the first exchange is given as earlier; neither the transcript nor the answer is quoted then | ✓ 2026-12-22 | No log line at INFO or higher quotes a transcript or an answer, also when an earlier exchange goes with the question (TURN-B20) |
| 4.7 | code | R6, R7, R8, R9 | `src/homespeaker/gateway/turn.py` | | `TurnParts` gets the field `conversation: Conversation`, placed before `answer_seconds`. `Turn` gets `_answer: str \| None = None` and `_audio_sent = False`. `_AgentStage` passes `earlier=turn.parts.conversation.exchanges()` to `stages.answer` and, after its checks for a closed or failed turn, sets `turn._answer` when the answer is not `agent.COULD_NOT_FINISH`. `_send_audio` sets `_audio_sent` after a send that succeeds and sets `_answer = None` when the send raises `APIConnectionError`. New method `remember() -> None`: nothing when `_answer` is `None`, `_audio_sent` is false or `_failed` is set; else `parts.conversation.add(Exchange(self.question, self._answer))` and `_answer = None`. `_DeviceStage.process_frame` calls `remember()` on `_DoneFrame` when the turn is not `over`. `Turn.end` keeps its signature; only `service.py` builds `TurnParts`, and no test does | ✓ 2026-12-22 | |
| 4.8 | code | R6, R8, R9 | `src/homespeaker/gateway/service.py` | | Constant `CONVERSATION_QUIET_SECONDS = 5 * 60.0`; `GatewayService.__init__` takes `clock: Callable[[], float] = time.monotonic` and gives `TurnParts` a `Conversation(CONVERSATION_QUIET_SECONDS, clock=clock)`. `_end_turn(*, close: bool, wake_word: bool = False)` calls `turn.remember()` before `turn.end(close=close)` when `wake_word` and the turn is a `Turn`. `barge_in` passes `wake_word=True`; `handle_start` passes `wake_word=wake_word_phrase != say_turns.SAY_PHRASE`; stop requests, lost connections and shutdown pass nothing. The new argument is optional, so the `GatewayService` calls in the tests stay as they are | ✓ 2026-12-22 | |

## 3. Verification

- `uv run pytest`
- `make check`
- `git diff --exit-code --merge-base main -- evals/golden.yaml`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_agent.py` | `uv run pytest` |
| AC 2 | `tests/test_gateway_memory.py` | `uv run pytest` |
| AC 3 | `tests/test_gateway_memory.py` | `uv run pytest` |
| AC 4 | `tests/test_gateway_memory.py` | `uv run pytest` |
| AC 5 | `tests/test_gateway_memory.py` | `uv run pytest` |
| AC 6 | `tests/test_agent.py` | `uv run pytest` |
| AC 7 | `tests/test_conversation.py` | `uv run pytest` |
| AC 8 | `tests/test_conversation.py` | `uv run pytest` |
| AC 9 | `tests/test_eval_cases.py` | `uv run pytest` |
| AC 10 | `tests/test_golden_cases.py` | `uv run pytest` |

## 4. Docs to update

- `evals/README.md`: the table of a case's fields lacks `earlier`, and the script and the `async` wrapper show a function under test that takes only the question
