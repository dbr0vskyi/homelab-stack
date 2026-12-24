---
task: conversation-feedback
complexity: complex
status: planned
specs: [docs/specs/conversation-reading.spec.md, docs/specs/answer-findings.spec.md, docs/specs/conversation-reading-evaluation.spec.md, docs/specs/marked-answers.spec.md, docs/specs/answer-buttons.spec.md, docs/specs/question-journal.spec.md, docs/specs/owner-alerts.spec.md, docs/specs/telegram-bot.spec.md, docs/specs/prompts.spec.md, docs/specs/brain-evaluation.spec.md, docs/specs/voice-turn.spec.md]
---

# Plan: read finished conversations for signs of good and bad answers

## 0. Hand-off

- Triage note: `docs/tasks/conversation-feedback.triage.md`; discovery hand-off: `docs/tasks/conversation-feedback.handoff.md`
- Specs read: the three new specs and `marked-answers.spec.md` whole; the ids the hand-off names in the others.
- Why this design: the reading is its own package, `src/homespeaker/reading/`, shaped like the check in `unanswered/`. The gateway and the bot each hold their conversations in memory and give the package a function that writes a finding. Findings stay in the store of kept answers.
- Complexity: more than 3 phases, 12 task rows and 10 files, over 200,000 bytes named, and heavy phases.
- Opened beyond the reading list: `marked/text.py` (output of the new command), `gateway/hand_over.py` (a pending reply is remembered but joins no conversation), `telegram/buttons.py` (the kept id), `brain/service.py` lines 699-800 (forms of a late message), `evaluation/suites.py` (a YAML file without `suite` is ignored), `README.md`, `.env.example`, `docs/prompts-guide.md`, and the tests that pin what changes.

### The package

- `reading/call.py`: the one call, as `unanswered/check.py`: structured output, `max_retries=0`, time limit `READING_SECONDS = 60.0`, model `llm_model`, `agent.MAX_TOKENS`, not traced. Questions and answers are given whole. The request is `{"exchanges": [{"number", "question", "answer", "spoken", "interrupted"}]}`. The reply is `{"findings": [{"answer", "verdict", "kind", "reasons", "sign"}], "conversation": "<one sentence>"}`, where `answer` and `sign` are exchange numbers. The schema lists the allowed words (`json_schema_extra` enums) while the fields are plain `str`, so one unknown word drops one finding and not the reply. A pure function applies READ-B15 to READ-B20; of two findings whose signs are in the same exchange, the first in the reply wins. A reply that did not end with `end_turn` or does not parse holds no result.
- `reading/held.py`: `ReadExchange` (question and answer with `repr=False`, spoken, interrupted, asked_at, the speaker's `Details`, the chat's kept id) and `Readings`, built with settings, client, journal, way in, quiet seconds, a blocking `keep(exchange, finding)` and `clock=time.monotonic`. `begin(key, question)` gives a token for a turn or text under way, `release(key, token)` drops it, `join(key, exchange, token)` appends, `check()` ends what is due. A conversation is due `quiet` seconds after the later of its last join and the starts of its tokens; `begin` and `join` call `check()` first, so READ-B7 does not wait for a tick. `start()` runs a task that calls `check()` every second, `close()` drops conversations and readings. Readings run one after another, under a lock of their own, apart from the checks. The call runs in a daemon thread as `Notes._check` does, and journals there before the reply is parsed; `close()` cancels a reading that waits for its reply and lets one that writes its findings finish. With `SPEAKER_CASE_DAYS=0` nothing is held. A failure logs one warning with the error's type only.
- Tests pass a fake `clock` and call `check()` themselves; none waits for real time to pass.

### The store (`marked/`)

- `Finding` in `marked/answers.py`: `verdict` (the mark's `Verdict`), `kind` (a new `SignKind`), `reasons`, `sentence` (`repr=False`, keys masked like every kept text), `read_at` (aware). `KeptAnswer` gains `finding: Finding | None = None`, and `chat` becomes `str | None = None` for a spoken answer. `shown()` leaves `finding` out (MARK-B43).
- A file without a finding is written with no `finding` key, so an older program still reads it; a file with one is refused by an older program, so the gateway and the bot are updated together (setup guide).
- A finding whose chat answer is not kept (never written, or deleted meanwhile) is dropped. A write that fails logs the MARK-B24 warning.
- The listing of answers with a finding skips a file that holds no kept answer, as `marked()` does (MARK-B37); its test covers both commands.
- Two processes now write and delete in one folder, so the in-process lock becomes `fcntl.flock` on the folder itself (no extra file in it), held over each read-then-write and read-then-unlink. A folder that does not exist needs no lock; `keep` makes it first.
- `tidy(at_start=False)` is the bot's pass: today's rules for answers without a finding and for unfinished writes, and for an unmarked answer with one the 30 days plus 24 hours after a take-back, or `SPEAKER_CASE_DAYS=0` at a start only (FIND-B11). `tidy_findings(at_start=False)` is the gateway's and touches only answers with a finding; a new `findings_tidied` context manager runs it at start and hourly. The bot's deletion after the waiting presses covers findings by the same pass; BTN-B19 allows the gateway to delete first. What an unfinished write of the gateway leaves is deleted by the bot only (FIND-B9, MARK-B39).

### What joins a conversation

- Speaker: `Turn` takes a token when it starts and the time it asked the agent. `remember` notes what it added and whether the wake word made it (`GatewayService._end_turn`). `settle` releases the token at once when nothing was remembered, and also releases it for a pending reply; otherwise it joins the exchange with `details_of` over every earlier exchange the turn came with, the tool calls of `hand_over.given` (`None` unless `every_call_known`), and the model calls of the turn and the reply. `details_of` gains `spoken`; here it is the remembered answer, the part that is read aloud, whole also when interrupted, as the memory keeps it. The raw tool calls go to `details_of`, which cuts them; the gateway must not import `brain/reply_parts.py`.
- Chat: a text takes a token on arrival, before the chat's lock. Once Telegram has taken a finished answer it joins with the id `send_answer` now returns; a failed or unsent one releases; a pending one keeps the token.
- Late answer in the outbox: it joins when the message has `details`, their `way_in` is `Telegram` and its text does not start with `Your request: ` (a background task's answer). That lead moves to a constant in `brain/messages.py`, used by `brain/service.py` too. The join drops the token with the same question. A message without details (a reminder, a notice, or details that could not be read or kept, whose question the bot cannot tell) joins nothing. A pending text that ends in a notice keeps its token, which holds nothing off past 30 minutes from its arrival.

### Measurement

- `homespeaker reading-eval` reads `evals/conversation-readings.yaml` through `call.py` as the home does, and builds no store or journal. It needs `ANTHROPIC_API_KEY`.
- A case: `id`, `sort`, `exchanges` (question, answer, `spoken`, `interrupted`), `expect` (a list of `answer`, `verdict`). The sorts of RDEV-B2 are `thanks after a bad answer` (that answer expects `bad`), `change of topic`, `joke`, `complaint about something else` and `builds on a good answer` (these four expect no `bad` for the answer in question).
- The report prints `Read`, `Wrong bad`, `Missed bad` and `No result`, each entry as case id and answer number. A case with no result also counts its expected `bad` as missed. Exit codes follow `case-eval`.

### Settled without a change

- `conversation.py` (the agent's memory is apart) and `docker-compose.yml` (both services already have the data volume, `SPEAKER_CASE_DAYS` and `SPEAKER_LLM_MODEL`; no new service).
- `homespeaker findings show` has no `--json`: no spec asks for it.

### Tests that pin what changes

- `tests/test_prompts.py` (`HOME_PROMPTS`), `tests/test_prompts_sent.py` (`TEN`, the request that carries each prompt), `tests/test_brain_suites.py` (`MEASURED_ELSEWHERE`), `tests/test_marked_answers.py` (the setup guide's words).
- Gateway tests that script the replies of a fake Claude and move the clock past 5 minutes after two exchanges (`tests/test_gateway_memory.py`; search the other `test_gateway_*.py` for `clock.advance`) would now get a reading call: they set `SPEAKER_CASE_DAYS=0` or keep reading requests apart, with what they assert unchanged.
- `tests/test_telegram_bot.py` `test_the_bot_asks_claude_for_the_check_only` stays true for one question; TGB-AC45 gains the case of two questions.
- `make check` runs every test file.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | A speaker's conversation ends after 5 quiet minutes and a chat's after 30, and a later exchange begins a new one | READ-B5, READ-B6, READ-B7, READ-AC1 |
| R2 | AC 1, AC 2, AC 3 | Answered turns and texts join their conversation, spoken ones marked interrupted when a wake word cut them; pending replies, failures and what the bot sends on its own do not | READ-B1, READ-B2, READ-B3, READ-B4, READ-AC2, READ-AC3, READ-AC6 |
| R3 | AC 2, AC 3 | A conversation of fewer than two exchanges is not read; any other is read with one call that gets its latest 20 in question order; the bot asks Claude for checks and readings only | READ-B8, READ-B9, READ-B10, READ-B11, TGB-B43 |
| R4 | AC 4 | The call asks for each finding's parts and one sentence, with the prompt `conversation-reading` and its instructions | READ-B12, READ-B13, READ-B14, PRM-B2, PRM-B8, PRM-B9 |
| R5 | AC 5 | Findings are dropped, stripped of reasons and reduced to one an answer as the spec says | READ-B15, READ-B16, READ-B17, READ-B18, READ-B19, READ-B20 |
| R6 | AC 6 | A finding is held in the kept answer beside any mark and survives marking and a later try; a spoken answer is kept only with a finding | FIND-B1, FIND-B2, FIND-B3, FIND-B4, FIND-B5, FIND-B6, MARK-B4, MARK-B6, MARK-B7, MARK-B8, MARK-B9, MARK-B10, MARK-B12, MARK-B13, MARK-B41 |
| R7 | AC 6, AC 7 | `homespeaker marked` shows marked answers only, prints no finding and deletes only the mark of an answer with one; files without a finding are read as before, and a damaged file is listed by no command | MARK-B26, MARK-B27, MARK-B28, MARK-B29, MARK-B30, MARK-B31, MARK-B32, MARK-B37, MARK-B42, MARK-B43 |
| R8 | AC 7 | An unmarked answer with a finding is deleted after 30 days by the bot or the gateway, the gateway deletes nothing else, and the rules for other answers leave findings alone | FIND-B8, FIND-B9, MARK-B18, MARK-B19, MARK-B35, MARK-B36, MARK-B38, MARK-B39, MARK-B40, BTN-B19 |
| R9 | AC 7 | `homespeaker findings` lists without words, shows one in full, and deletes one or all | FIND-B12, FIND-B13, FIND-B14, FIND-B15, FIND-B16, FIND-B18 |
| R10 | AC 8 | A reading delays nothing and a stop does not wait for it; a failed or late one keeps nothing, warns once and is not repeated; a restart reads nothing held before | READ-B21, READ-B22, READ-B23, READ-B24, READ-B25 |
| R11 | AC 9 | A reading's call adds a journal entry marked as a reading's, which is no question in the daily message and counts in the spending alerts | JRN-B20, TGB-B9, TGB-B10 |
| R12 | AC 10 | No word of a conversation or finding reaches a log line above DEBUG, an issue or a message, and nothing of a reading is traced | READ-B26, READ-B27 |
| R13 | AC 11 | With `SPEAKER_CASE_DAYS=0` nothing is held or read, a start deletes unmarked findings and a take-back removes only the mark of an answer with one | READ-B28, FIND-B10, FIND-B11, MARK-B21, MARK-B23 |
| R14 | AC 12 | `homespeaker reading-eval` measures the reading on at least 40 made-up conversations of all required sorts, reports wrong and missed `bad` apart, and reaches a model only when started | RDEV-B1, RDEV-B2, RDEV-B3, RDEV-B4, RDEV-B5, RDEV-B6, BEV-B32 |
| R15 | AC 13 | The setup guide says what the reading sends and keeps, for how long, and how to turn it off | READ-B29, MARK-B33 |

## 2. Phases

### Phase 1: Findings in the store

Goal: the store keeps, adds, lists and deletes findings under the folder lock, both deletion passes follow the spec, and files without a finding load and are written as before (`marked/answers.py`, `marked/store.py`; section 0, "The store").
Weight: heavy (many-tests)

### Phase 2: The findings command

Goal: `homespeaker findings`, with `show` and `delete`, lists, prints and deletes findings as FIND-B12 to FIND-B18 say, and `homespeaker marked` behaves as MARK-B42 and MARK-B43 say (`cli.py`, `marked/text.py`).
Weight: light

### Phase 3: The journal entry of a reading

Goal: `Journal.record` takes `reading` and writes it only when true, and the daily summary counts no such entry as a question while the spending counts it (`journal.py`, `telegram/watch.py`).
Weight: light

### Phase 4: The call and its prompt

Goal: `reading/call.py` asks once with `reading/instructions.md`, registered as `conversation-reading` in `prompts.py` and counted in `tests/test_brain_suites.py` as measured elsewhere, and turns the reply into the findings that READ-B15 to READ-B20 keep.
Weight: light

### Phase 5: Holding and reading conversations

Goal: `reading/held.py` ends conversations at their quiet times, reads each due one apart from all other work, journals the call, hands each finding to `keep`, and stops without waiting (section 0, "The package").
Weight: heavy (many-tests)

### Phase 6: The speaker

Goal: the gateway joins its remembered turns to a conversation, keeps a spoken answer only when it got a finding, and deletes old findings while it runs (`gateway/turn.py`, `gateway/service.py`, `details_of`).
Weight: heavy (large-context)

### Phase 7: The Telegram bot

Goal: the bot joins the answers Telegram took, late ones included and nothing else, writes their findings, and starts and stops its readings (`telegram/bot.py`, `telegram/buttons.py`, the task lead in `brain/messages.py` and `brain/service.py`).
Weight: heavy (large-context)

### Phase 8: The measurement

Goal: `homespeaker reading-eval` measures the reading on at least 40 made-up cases (`reading/evaluation.py`, `cli.py`, `evals/conversation-readings.yaml`).
Weight: light

### Phase 9: The guides

Goal: the setup guide, the prompts guide and the evaluation page say what the home now sends, keeps, counts and measures, each guide sentence that a behaviour asks for proved by a test.
Weight: light

## 3. Verification

- `make check`

## 4. Docs to update

- `docs/setup-guide.md`: a new part under the Telegram bot says what a reading sends to Claude (guests' words included), what is kept, 30 days, the forms of `homespeaker findings`, and `SPEAKER_CASE_DAYS=0` (READ-B29); "Marking answers" names the 30 days and that a start with 0 days deletes unmarked findings (MARK-B33); the bot's use of `ANTHROPIC_API_KEY` and both sentences on what the spending alerts count name readings, and `reading-eval` among the commands not counted; the gateway and the bot are updated together
- `docs/prompts-guide.md`: `conversation-reading` shows in no trace, and is measured by `homespeaker reading-eval`, not by a suite
- `evals/README.md`: describes the conversation cases, their fields and the report of `homespeaker reading-eval`
