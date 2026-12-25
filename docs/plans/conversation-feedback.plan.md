---
task: conversation-feedback
complexity: complex
status: in-progress
specs: [docs/specs/conversation-reading.spec.md, docs/specs/answer-findings.spec.md, docs/specs/conversation-reading-evaluation.spec.md, docs/specs/marked-answers.spec.md, docs/specs/answer-buttons.spec.md, docs/specs/question-journal.spec.md, docs/specs/owner-alerts.spec.md, docs/specs/telegram-bot.spec.md, docs/specs/prompts.spec.md, docs/specs/brain-evaluation.spec.md, docs/specs/voice-turn.spec.md]
---

# Plan: read finished conversations for signs of good and bad answers

## 0. Hand-off

- Triage note: `docs/tasks/conversation-feedback.triage.md`; discovery hand-off: `docs/tasks/conversation-feedback.handoff.md`
- Specs read: the three new specs and `marked-answers.spec.md` whole; the ids the hand-off names in the others.
- Why this design: the reading is its own package, `src/homespeaker/reading/`, shaped like the check in `unanswered/`. The gateway and the bot each hold their conversations in memory and give the package a function that writes a finding. Findings stay in the store of kept answers.
- Complexity: more than 3 phases, 12 task rows and 10 files, over 200,000 bytes named, and heavy phases.
- Opened beyond the reading list: `marked/text.py` (output of the new command), `gateway/hand_over.py` (a pending reply is remembered but joins no conversation), `telegram/buttons.py` (the kept id), `brain/service.py` lines 699-800 (forms of a late message), `evaluation/suites.py` (a YAML file without `suite` is ignored), `README.md`, `.env.example`, `docs/prompts-guide.md`, and the tests that pin what changes.
- MARK-AC25 and MARK-AC26: rows 1.6 and 1.7 add the tests that carry them. For this, and to make the plan say what is built, also opened: the code report, `tests/test_marked_answers.py`, `tests/test_answer_buttons.py`, `reading/held.py`, `gateway/turn.py` and `telegram/bot.py`.
- A row with an empty mark, other than 1.6 and 1.7, is in the code: its text changed, or its file changed after the row was first built. The code step checks it against its text and marks it.

### The package

- `reading/call.py`: the one call, as `unanswered/check.py`: structured output, `max_retries=0`, time limit `READING_SECONDS = 60.0`, model `llm_model`, `agent.MAX_TOKENS`, not traced. Questions and answers are given whole. The request is `{"exchanges": [{"number", "question", "answer", "spoken", "interrupted"}]}`. The reply is `{"findings": [{"answer", "verdict", "kind", "reasons", "sign"}], "conversation": "<one sentence>"}`, where `answer` and `sign` are exchange numbers. The schema lists the allowed words (`json_schema_extra` enums) while the fields are plain `str`, so one unknown word drops one finding and not the reply. A pure function applies READ-B15 to READ-B20; of two findings whose signs are in the same exchange, the first in the reply wins. A reply that did not end with `end_turn` or does not parse holds no result.
- `reading/held.py`: `ReadExchange` (question and answer with `repr=False`, spoken, interrupted, asked_at, the speaker's `Details`, the chat's kept id) and `Readings`, built with settings, client, journal, way in, quiet seconds, a blocking `keep(exchange, finding)` and `clock=time.monotonic`. `heard(key)` notes a turn or message, `join(key, exchange)` appends, `check()` ends what is due. A conversation is due `quiet` seconds after the later of its last join and its last `heard` (READ-B5, READ-B6); `heard` and `join` call `check()` first, so READ-B7 does not wait for a tick. `start()` runs a task that calls `check()` every `TICK_SECONDS`, `close()` drops conversations and readings. Readings run one after another, under a lock of their own, apart from the checks. The call runs in a daemon thread as `Notes._check` does, and journals there before the reply is parsed; `close()` cancels a reading that waits for its reply and lets one that writes its findings finish. With `SPEAKER_CASE_DAYS=0` nothing is held. A failure logs one warning with the error's type only.
- Tests pass a fake `clock` and call `check()` themselves; only the tests of the ticking task shorten `TICK_SECONDS` and wait for a tick.

### The store (`marked/`)

- `Finding` in `marked/answers.py`: `verdict` (the mark's `Verdict`), `kind` (a new `SignKind`), `reasons`, `sentence` (`repr=False`, keys masked like every kept text), `read_at` (aware). `KeptAnswer` gains `finding: Finding | None = None`, and `chat` becomes `str | None = None` for a spoken answer. `shown()` leaves `finding` out (MARK-B43).
- A file without a finding is written with no `finding` key, so an older program still reads it; a file with one is refused by an older program, so the gateway and the bot are updated together (setup guide).
- A finding whose chat answer is not kept (never written, or deleted meanwhile) is dropped. A write that fails logs the MARK-B24 warning.
- The listing of answers with a finding skips a file that holds no kept answer, as `marked()` does (MARK-B37); its test covers both commands.
- Two processes now write and delete in one folder, so the in-process lock becomes `fcntl.flock` on the folder itself (no extra file in it), held over each read-then-write and read-then-unlink. A folder that does not exist needs no lock; `keep` makes it first.
- `tidy(at_start=False)` is the bot's pass: today's rules for answers without a finding and for unfinished writes, and for an unmarked answer with one the 30 days plus 24 hours after a take-back, or `SPEAKER_CASE_DAYS=0` at a start only (FIND-B11). `tidy_findings(at_start=False)` is the gateway's and touches only answers with a finding; a new `findings_tidied` context manager runs it at start and hourly. The bot's deletion after the waiting presses covers findings by the same pass; BTN-B19 allows the gateway to delete first. What an unfinished write of the gateway leaves is deleted by the bot only (FIND-B9, MARK-B39).

### What joins a conversation

- Speaker: every turn that starts, a `say` turn included, calls `heard`. `Turn` notes the time it asked the agent. `remember` notes what it added and whether the wake word made it (`GatewayService._end_turn`). `settle` joins the exchange when something was remembered, the turn was meant for the speaker and the reply is not pending, with `details_of` over every earlier exchange the turn came with, the tool calls of `hand_over.given` (`None` unless `every_call_known`), and the model calls of the turn and the reply. `details_of` gains `spoken`; here it is the remembered answer, and for one cut short the sentences sent whole (MARK-B44). The raw tool calls go to `details_of`, which cuts them; the gateway must not import `brain/reply_parts.py`.
- Chat: every message of an approved account calls `heard` on arrival, a text before the chat's lock. Once Telegram has taken a finished answer it joins with the id `send_answer` now returns; a failed, pending or unsent one joins nothing.
- Late answer in the outbox: it joins when the message has `details`, their `way_in` is `Telegram` and its text does not start with `Your request: ` (a background task's answer). That lead moves to a constant in `brain/messages.py`, used by `brain/service.py` too. A message without details (a reminder, a notice, or details that could not be read or kept) joins nothing and restarts no quiet time (READ-B30, READ-B31).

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
| R2 | AC 1, AC 2, AC 3 | Answered turns and texts join their conversation, spoken ones marked interrupted when a wake word cut them; pending replies, failures, what the bot sends on its own and late answers without details do not | READ-B1, READ-B2, READ-B3, READ-B4, READ-B30, READ-B31, READ-AC2, READ-AC3, READ-AC6, READ-AC17 |
| R3 | AC 2, AC 3 | A conversation of fewer than two exchanges is not read; any other is read with one call that gets its latest 20 in question order; the bot asks Claude for checks and readings only | READ-B8, READ-B9, READ-B10, READ-B11, TGB-B43 |
| R4 | AC 4 | The call asks for each finding's parts and one sentence, with the prompt `conversation-reading` and its instructions | READ-B12, READ-B13, READ-B14, PRM-B2, PRM-B8, PRM-B9 |
| R5 | AC 5 | Findings are dropped, stripped of reasons and reduced to one an answer as the spec says | READ-B15, READ-B16, READ-B17, READ-B18, READ-B19, READ-B20 |
| R6 | AC 6 | A finding is held in the kept answer beside any mark and survives marking and a later try; a spoken answer is kept only with a finding | FIND-B1, FIND-B2, FIND-B3, FIND-B4, FIND-B5, FIND-B6, MARK-B4, MARK-B6, MARK-B7, MARK-B8, MARK-B9, MARK-B10, MARK-B12, MARK-B13, MARK-B41, MARK-B44 |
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

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 1.1 | test | R6, R8, R13 | `tests/test_answer_findings.py` | FIND-AC1, FIND-AC2, FIND-AC3, FIND-AC5, FIND-AC6, AC 6, AC 7, AC 11 | New file, naming `answer-findings.spec.md` in its docstring, with each test's criterion ids in a comment, on a temporary data folder and a set clock. `add_finding` writes `finding` (verdict, kind, reasons, sentence with a set key masked, `read_at` with zone) beside an unchanged mark; a finding for an answer that is not held is dropped; a write that fails logs one MARK-B24 warning; marking, reasons, take-back and keeping anew under the id keep the finding; `keep_finding` keeps a spoken answer with `chat` null and keeps nothing with 0 days; `tidy` and `tidy_findings` keep an unmarked finding at 29 days and within 24 hours of a take-back, delete it at 31 days, keep a marked one at 40 days; `tidy_findings` deletes no answer without a finding and no `.tmp`; with 0 days only an `at_start` pass deletes unmarked findings and a take-back removes the mark only; `findings_tidied` runs a pass at start and again after `TIDY_SECONDS` (patched short) | ✓ 2026-12-25 | |
| 1.2 | test | R6, R7, R8, R13 | `tests/test_marked_answers.py` | MARK-AC11, MARK-AC14, MARK-AC18, MARK-AC24, MARK-AC27 | Add store tests: a file without a finding is loaded and written with no `finding` key; `marked()` and `with_findings()` both skip a damaged file and no pass deletes it for its age; `delete_marked` and `delete_all_marked` remove only the mark of an answer with a finding, leaving `taken_back_at` as it is, and still delete one without; `shown()` holds no `finding`; the 48-hour, after-start and 0-day rules leave an unmarked answer with a finding to the finding's rules | ✓ 2026-12-25 | |
| 1.3 | test | R8 | `tests/test_answer_buttons.py` | BTN-AC12 | `watch_deletion`'s stand-in for `AnswerStore.tidy` takes the keyword arguments it is given and passes them on, so that it also serves a pass that says it is at a start | ✓ 2026-12-25 | BTN-B19: at a start the deletion runs only after a waiting press is done |
| 1.6 | test | R8 | `tests/test_marked_answers.py` | MARK-AC25, AC 7 | Add a test with the comment `# MARK-AC25, AC 7`, on files whose age the test sets: the running bot's pass (`tidy` on a set clock) deletes what an unfinished write left 49 hours ago and keeps what one left 47 hours ago; with `SPEAKER_CASE_DAYS=0` it deletes a new one; `homespeaker marked delete --all`, run through `cli.main`, deletes one written a minute ago | ✓ 2026-12-25 | MARK-B39, MARK-B40: what unfinished writes left is deleted as before |
| 1.7 | test | R6 | `tests/test_marked_answers.py` | MARK-AC26, AC 6 | Add a test with the comment `# MARK-AC26, AC 6`, on a set clock: an answer kept under an id and kept again under it a day later, as a later try of an outbox message does, is one file under that id; `tidy` keeps it 47 hours after the later try and deletes it 49 hours after it; a later try of a marked answer leaves its file byte for byte | ✓ 2026-12-25 | MARK-B41: a later try keeps the answer under its id as before |
| 1.4 | code | R6, R13 | `src/homespeaker/marked/answers.py` | | Add `SignKind(StrEnum)` with `corrected`, `asked_again`, `interrupted`, `praised`, `complained`, `thanked`; add the frozen, extra-forbidding model `Finding` (`verdict: Verdict`, `kind: SignKind`, `reasons: list[Reason]`, `sentence: str` with `repr=False`, `read_at: AwareDatetime`); `KeptAnswer` gains `finding: Finding \| None = None` and `chat` becomes `str \| None` with default `None` and `repr=False`; `shown()` leaves `finding` out. No test constructs `KeptAnswer` by position or field list | ✓ 2026-12-25 | |
| 1.5 | code | R6, R7, R8, R13 | `src/homespeaker/marked/store.py` | | Replace the in-process lock with `fcntl.flock` on the folder itself, held over each read-then-write and read-then-unlink (no lock where the folder does not exist; `keep` makes it first). Write no `finding` key when there is none; keys masked in the sentence too. `keep` keeps the finding of the earlier file under the same id. Add `add_finding(answer_id, finding)` (drops it when the answer is not held, warns as MARK-B24 on a failed write), `keep_finding(details, *, answer, finding)` (new kept answer with no chat, nothing with 0 days), `with_findings()`, `delete_finding(answer_id) -> bool` (unmarked: delete the file; marked: remove the finding) and `delete_all_findings()`. `delete_marked` and `delete_all_marked` remove only the mark of an answer with a finding. `take_back` of an answer with a finding removes the mark only, also with 0 days. `tidy(at_start=False)` keeps today's rules for answers without a finding and for `.tmp` files, and deletes an unmarked answer with a finding after 30 days from `read_at` plus 24 hours from a take-back, or with 0 days when `at_start`; `tidy_findings(at_start=False)` applies only the finding rules. `tidied` calls `tidy(at_start=True)` at a start with 0 days; add the context manager `findings_tidied(settings)` that runs `tidy_findings` at start (`at_start=True`) and every `TIDY_SECONDS` | ✓ 2026-12-24 | |

### Phase 2: The findings command

Goal: `homespeaker findings`, with `show` and `delete`, lists, prints and deletes findings as FIND-B12 to FIND-B18 say, and `homespeaker marked` behaves as MARK-B42 and MARK-B43 say (`cli.py`, `marked/text.py`).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 2.1 | test | R7, R9 | `tests/test_answer_findings.py` | FIND-AC7, FIND-AC8, MARK-AC27, AC 7 | Add command tests through `cli.main`: `findings` lists marked and unmarked answers with a finding with id, local `asked_at`, `way_in`, verdict and kind and no word of question, answer, earlier or sentence, and not a marked answer without one; `findings show <id>` prints id, details, finding with its sentence and, when marked, the mark; `delete <id>` and `delete --all` delete an unmarked one and keep a marked one with its mark; an id without a finding prints a message and exits non-zero; every form of `marked` prints nothing of a finding and `marked delete` removes only the mark, after which `findings` still lists the answer | ✓ 2026-12-25 | |
| 2.2 | code | R9 | `src/homespeaker/marked/text.py` | | Add `findings_listing(answers, zone)` (one line per answer: id, local `asked_at`, `way_in`, the finding's verdict and kind, no words) and `findings_in_full(answer, zone)` (`name: value` for every shown field, mark fields only when marked, then `finding` with all its parts, `read_at` in local time) | ✓ 2026-12-24 | |
| 2.3 | code | R7, R9 | `src/homespeaker/cli.py` | | Add the command `findings` with no action (list, "No findings." when empty), `show <id>` and `delete` (`<id>` or `--all`, mutually exclusive, required), over `AnswerStore` and the two printers; an id without a finding prints `No finding has the id <id>.` and returns `EXIT_UNKNOWN_ANSWER`. No `--json` | ✓ 2026-12-25 | |

### Phase 3: The journal entry of a reading

Goal: `Journal.record` takes `reading` and writes it only when true, and the daily summary counts no such entry as a question while the spending counts it (`journal.py`, `telegram/watch.py`).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 3.1 | test | R11 | `tests/test_journal.py` | JRN-AC23, AC 9 | Add a test: `record(..., reading=True)` writes one line with `reading` true, the model and tokens and no other key beside `at`, `source`, `usage`; a line without it holds no `reading` key and reads back as `None` | ✓ 2026-12-24 | |
| 3.2 | test | R11 | `tests/test_telegram_watch.py` | TGB-AC8, ALR-AC7, AC 9 | Extend the test of checks in the summary and the cost: entries of readings count as no question in the daily message and their cost counts towards the spending amounts | ✓ 2026-12-24 | |
| 3.3 | code | R11 | `src/homespeaker/journal.py` | | `Entry` gains `reading: bool \| None = None`; `Journal.record` gains keyword `reading: bool = False`, written only when true; the docstrings name readings. No test pins the signature by position | ✓ 2026-12-24 | |
| 3.4 | code | R11 | `src/homespeaker/telegram/watch.py` | | `summary` leaves out entries of readings as it leaves out those of checks; the cost keeps counting every entry | ✓ 2026-12-24 | |

### Phase 4: The call and its prompt

Goal: `reading/call.py` asks once with `reading/instructions.md`, registered as `conversation-reading` in `prompts.py` and counted in `tests/test_brain_suites.py` as measured elsewhere, and turns the reply into the findings that READ-B15 to READ-B20 keep.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 4.1 | test | R3, R4, R5 | `tests/test_conversation_reading.py` | READ-AC7, READ-AC8, READ-AC9, READ-AC10, AC 4, AC 5 | New file, naming `conversation-reading.spec.md` in its docstring, with criterion ids in comments. On a fake Claude: the request numbers the exchanges from 1 with question, answer, `spoken`, `interrupted`, names `llm_model`, has no retry, time limit `READING_SECONDS` and a schema that lists the allowed words; the instructions ask for how the person reacted and not whether the answer was right, and say silence and a change of topic are no sign. `findings_of` drops a word on no list (only that finding), an exchange not given (0 and past the end), a sign not after its answer, an `interrupted` one on another exchange or an answer not interrupted; keeps a `bad` `thanked` one without reason; strips reasons of a `good` one; keeps the latest sign of several and the first of equal signs; a reply not ended with `end_turn` or not parsing raises | ✓ 2026-12-25 | |
| 4.2 | test | R4 | `tests/test_prompts.py` | PRM-AC3, AC 4 | Add `"conversation-reading": "SPEAKER_LLM_MODEL"` to `HOME_PROMPTS` | ✓ 2026-12-24 | |
| 4.3 | test | R4 | `tests/test_prompts_sent.py` | PRM-AC10, AC 4 | Add `conversation-reading` to the tuple of prompts (renamed from `TEN` to `HOME`, docstring says eleven) and send it in `system_texts` through `reading.call.call`, so that its system text is the file's body, also after an edit | ✓ 2026-12-24 | |
| 4.4 | test | R4, R14 | `tests/test_brain_suites.py` | BEV-AC21 | Add `conversation-reading` to `MEASURED_ELSEWHERE` | ✓ 2026-12-24 | BEV-B32: every prompt of the package is named by a suite or excepted |
| 4.5 | code | R4 | `src/homespeaker/reading/__init__.py` | | New package with a docstring that says what the reading is | ✓ 2026-12-24 | |
| 4.6 | code | R4 | `src/homespeaker/reading/instructions.md` | | New prompt with front matter `name: conversation-reading`, `purpose`, `used_by`, `model_setting: SPEAKER_LLM_MODEL`; the text describes the request's fields, asks for one finding per answer that got a sign (`answer`, `verdict`, `kind` with the meaning of each of the six, `reasons` of a bad one from the four of MARK-B15, `sign`) and one sentence on the conversation, says to judge by how the person reacted and not by whether the answer was right, and that silence and a change of topic are no sign | ✓ 2026-12-24 | |
| 4.7 | code | R3, R4, R5 | `src/homespeaker/reading/call.py` | | `READING_SECONDS = 60.0`; a protocol `Asked` (question, answer, spoken, interrupted); `call(client, settings, exchanges)` as `unanswered/check.py` does (structured output, `max_retries=0`, `agent.MAX_TOKENS`, not traced), questions and answers whole, request `{"exchanges": [...]}`; reply models with plain `str` fields and `json_schema_extra` enums, `{"findings": [...], "conversation": str}`; the pure `findings_of(message, exchanges, read_at) -> dict[int, Finding]`, keyed by answer number, which raises `ValueError` for a reply without a result and applies READ-B15 to READ-B20 | ✓ 2026-12-24 | |
| 4.8 | code | R4 | `src/homespeaker/prompts.py` | | Register `"conversation-reading": "reading/instructions.md"` in `FILES` | ✓ 2026-12-24 | |

### Phase 5: Holding and reading conversations

Goal: `reading/held.py` ends conversations at their quiet times, reads each due one apart from all other work, journals the call, hands each finding to `keep`, and stops without waiting (section 0, "The package").
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 5.1 | test | R1, R3, R10, R11, R12, R13 | `tests/test_conversation_reading.py` | READ-AC1, READ-AC4, READ-AC5, READ-AC11, READ-AC12, READ-AC13, READ-AC14, READ-AC15, PRM-AC25, JRN-AC23, AC 1, AC 2, AC 3, AC 8, AC 10 | Add tests of `Readings` with a fake `clock`, calling `check()` and never waiting for time to pass: due `quiet` seconds after the later of the last join and the last `heard`, `heard` and `join` ending what is due first, a later exchange beginning a new conversation; one exchange not read, two read once; 21 give the second to last in `asked_at` order; readings run one after another and hold up no `heard` or `join`; `close()` returns while a call has not returned and keeps nothing, and lets a write under way finish; an error, a time limit, a cut-off reply and a missing prompt keep nothing, log one warning with the error's type only and are not repeated; a new `Readings` reads nothing held before; a call with a reply adds one journal entry marked `reading`, also without a result, and a call without a reply adds none; no word or account number above DEBUG and nothing sent to Phoenix; with 0 days nothing is held | ✓ 2026-12-25 | |
| 5.2 | code | R1, R3, R10, R11, R12, R13 | `src/homespeaker/reading/held.py` | | `ReadExchange` (frozen: `question` and `answer` with `repr=False`, `spoken`, `interrupted`, `asked_at`, `details: Details \| None`, `kept_id: str \| None`); `TICK_SECONDS = 1.0`; `Readings(settings, client, journal, way_in, quiet_seconds, keep, clock=time.monotonic)` with `heard(key)` (ends what is due, then starts the quiet time of a held conversation anew), `join(key, exchange)`, `check()`, `start()` (a task that calls `check()` every `TICK_SECONDS`) and `close()`, as section 0, "The package", says: order by `asked_at`, latest 20, a lock of its own for readings, the call in a daemon thread that journals with `reading=True` before the reply is parsed, a time limit of `call.READING_SECONDS`, `keep(exchange, finding)` run in a thread for each finding, `close()` cancelling a reading that waits for its reply and awaiting one that writes, one warning with the type only, nothing held with 0 days | ✓ 2026-12-25 | |

### Phase 6: The speaker

Goal: the gateway joins its remembered turns to a conversation, keeps a spoken answer only when it got a finding, and deletes old findings while it runs (`gateway/turn.py`, `gateway/service.py`, `details_of`).
Weight: heavy (large-context)

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 6.1 | test | R1, R2, R6, R8, R10, R13 | `tests/test_gateway_reading.py` | READ-AC1, READ-AC2, READ-AC6, READ-AC11, READ-AC15, FIND-AC3, FIND-AC5, AC 1, AC 3, AC 6, AC 7, AC 11 | New file, naming `conversation-reading.spec.md`, on the fake device and a stepping clock, calling `service.readings.check()`: two answered turns are read after 5 quiet minutes and a turn under way holds the reading off; a failed turn, words of ending, a pending reply and speech not meant join nothing; an answer cut by a wake word after audio is given whole and interrupted, one sent to its end is not; only the answer with a finding is kept, with question, earlier, tool calls, prompts, models, `spoken` and no chat; a question is answered while a reading waits and `close()` does not wait for it; with 0 days nothing is read; `homespeaker gateway` deletes a 31-day-old finding and no answer without a finding, and at a start with 0 days the unmarked findings | ✓ 2026-12-25 | |
| 6.2 | test | R2 | `tests/test_gateway_memory.py` | TURN-AC30 | In `test_a_question_comes_with_the_turns_of_the_last_5_minutes` set `SPEAKER_CASE_DAYS=0`, so that no reading takes a scripted reply when the clock passes 5 minutes; what it asserts stays | ✓ 2026-12-24 | TURN-B30: a question comes with the turns of the last 5 minutes |
| 6.3 | code | R6 | `src/homespeaker/marked/answers.py` | | `details_of` gains keyword `spoken: str \| None = None` and puts it into `Details`; the existing callers give none. The tests call it by keyword only | ✓ 2026-12-24 | |
| 6.4 | code | R1, R2, R6, R10 | `src/homespeaker/gateway/turn.py` | | `TurnParts` gains `readings: Readings` (only the service constructs it). `_AgentStage` notes `utc_now()` as when the agent was asked; `remember(wake_word=False)` notes the exchange it added and whether the wake word made it; `settle`, before noting and tracing, joins a `ReadExchange` (spoken, interrupted) under the key `speaker` when something was remembered, the turn was meant for the speaker and the reply is not pending. Its details come from `details_of` with `way_in` speaker, `earlier=self.earlier`, the calls of `hand_over.given` or `None` unless `every_call_known`, the model calls of turn and reply, and `spoken` set to the remembered answer, or for one cut short to the sentences of it whose audio was sent whole (MARK-B44). The gateway imports nothing of `brain/reply_parts.py` | ✓ 2026-12-25 | |
| 6.5 | code | R1, R2, R6, R8, R10 | `src/homespeaker/gateway/service.py` | | `GatewayService` builds `Readings` (way in speaker, `CONVERSATION_QUIET_SECONDS`, the same `clock`, a `keep` that calls `AnswerStore.keep_finding` with the exchange's details and answer), exposes it as `readings`, starts it in `start()` and closes it in `close()` after the turns' tasks have ended; every turn that starts, a `say` turn included, calls `readings.heard` once the turn before it has ended (READ-B5); `_end_turn` calls `turn.remember(wake_word=True)` for a wake word; `run` holds `findings_tidied(settings)` beside `tidied(settings)` | ✓ 2026-12-25 | |

### Phase 7: The Telegram bot

Goal: the bot joins the answers Telegram took, late ones included and nothing else, writes their findings, and starts and stops its readings (`telegram/bot.py`, `telegram/buttons.py`, the task lead in `brain/messages.py` and `brain/service.py`).
Weight: heavy (large-context)

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 7.1 | test | R1, R2, R3, R6, R10, R13 | `tests/test_telegram_bot.py` | TGB-AC45, READ-AC1, READ-AC2, READ-AC3, READ-AC4, READ-AC11, AC 1, AC 2 | Change `test_the_bot_asks_claude_for_the_check_only` to two questions (checks and, with cases kept, one reading; with 0 days none), with `bot.CONVERSATION_QUIET_SECONDS` patched short. Add tests: answers that Telegram took and a late answer from the outbox with details are read and their findings written into the kept answers; a failed, pending or unsent answer, a background task's answer, a reminder, an alert and a late spoken answer join nothing; one question is not read; a stop does not wait for a reading | ✓ 2026-12-25 | |
| 7.2 | code | R2 | `src/homespeaker/brain/messages.py` | | Add `TASK_LEAD = "Your request: "`, what a message about a background task starts with | ✓ 2026-12-24 | |
| 7.3 | code | R2 | `src/homespeaker/brain/service.py` | | `_task_message` builds its lead from `TASK_LEAD`; the sent text is unchanged | ✓ 2026-12-25 | |
| 7.4 | code | R2, R6 | `src/homespeaker/telegram/buttons.py` | | `send_answer` returns the id under which the answer is kept, or `None`, once Telegram has taken every part; it fails as before. The test that calls it ignores the result | ✓ 2026-12-24 | |
| 7.5 | code | R1, R2, R3, R6, R10, R13 | `src/homespeaker/telegram/bot.py` | | `CONVERSATION_QUIET_SECONDS = 30 * 60.0`; `build` makes `Readings` (way in Telegram, a `keep` that calls `AnswerStore.add_finding` with the kept id and drops a finding without one) with the bot's Claude client, starts it in `start` and closes it in `stop`. Every message of an approved account, a text, a command, a photo or other content, calls `readings.heard` for its chat when it arrives, a text before the chat's lock (READ-B6). `Chat.answer` joins once Telegram has taken the answer (`asked_at`, not spoken, not interrupted, the returned id); a failed, pending or unsent one joins nothing. `deliver` takes the readings and joins a delivered message that has `details` with `way_in` Telegram and a text not starting with `TASK_LEAD`, with the details' question and `asked_at`; a message without details joins nothing and is not heard (READ-B30, READ-B31) | ✓ 2026-12-25 | |

### Phase 8: The measurement

Goal: `homespeaker reading-eval` measures the reading on at least 40 made-up cases (`reading/evaluation.py`, `cli.py`, `evals/conversation-readings.yaml`).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 8.1 | test | R14 | `tests/test_conversation_reading_evaluation.py` | RDEV-AC1, RDEV-AC2, RDEV-AC3, RDEV-AC4, RDEV-AC5, RDEV-AC6, AC 12 | New file, naming `conversation-reading-evaluation.spec.md`: the repository's file holds at least 40 cases with expected verdicts and each of the five sorts; a thanks case expects `bad`, the other four sorts expect none for the answer in question; with a fake Claude one call per case with its exchanges and marks, naming `llm_model`; the report lists `Wrong bad` and `Missed bad` apart by case id and answer number, a case with no result under `No result` with its expected `bad` as missed; exit codes as `case-eval`, also for a missing key and a file that cannot be loaded; no kept answer, journal entry or issue; neither the Makefile, the CI workflows nor a service module runs or imports the evaluation | ✓ 2026-12-25 | |
| 8.2 | code | R14 | `src/homespeaker/reading/evaluation.py` | | `CASES_PATH = Path("evals/conversation-readings.yaml")`, strict pydantic models of a case (`id`, `sort`, `exchanges` of question, answer, `spoken`, `interrupted`, `expect` of `answer`, `verdict`; unique ids), `load_cases`, a `Report` with `Read`, `Wrong bad`, `Missed bad`, `No result`, and `evaluate(client, settings, cases)` that reads each through `call.py` as the home does (latest 20, `findings_of`); builds no store or journal | ✓ 2026-12-24 | |
| 8.3 | code | R14 | `evals/conversation-readings.yaml` | | At least 40 made-up conversations with expected verdicts, no `suite` key, covering `thanks after a bad answer`, `change of topic`, `joke`, `complaint about something else` and `builds on a good answer`, with spoken and written ones and some interrupted answers; no real name, place or event of the home | ✓ 2026-12-24 | |
| 8.4 | code | R14 | `src/homespeaker/cli.py` | | Add `reading-eval`, as `case-eval`: needs `ANTHROPIC_API_KEY`, loads the cases, runs with redacted logs, prints the report, exit 0 when nothing is wrong, missed or without result, 1 otherwise, 2 for a missing key or a file that cannot be loaded | ✓ 2026-12-24 | |

### Phase 9: The guides

Goal: the setup guide, the prompts guide and the evaluation page say what the home now sends, keeps, counts and measures, each guide sentence that a behaviour asks for proved by a test.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 9.1 | test | R11, R15 | `tests/test_conversation_reading.py` | READ-AC16, ALR-AC7, AC 13 | Add a test of the setup guide: its part under the Telegram bot says that a finished conversation is sent to Claude once more as a whole, guests' words included, what is kept, 30 days, the forms of `homespeaker findings`, `SPEAKER_CASE_DAYS=0` and that gateway and bot are updated together; the bot's use of `ANTHROPIC_API_KEY` and both sentences on what the spending alerts count name readings, and `reading-eval` is among the commands not counted | ✓ 2026-12-25 | |
| 9.2 | test | R8, R15 | `tests/test_marked_answers.py` | MARK-AC20, AC 13 | The test of "Marking answers" also asks for `30 days`, and that a start with `SPEAKER_CASE_DAYS=0` deletes the unmarked answers with a finding | ✓ 2026-12-25 | |
| 9.3 | test | R4, R14 | `tests/test_prompts_guide.py` | PRM-AC22 | Add a test that the guide says `conversation-reading` shows in no trace and is measured by `homespeaker reading-eval`, not by a suite | ✓ 2026-12-24 | |
| 9.4 | test | R14 | `tests/test_conversation_reading_evaluation.py` | RDEV-AC4 | Add a test that `evals/README.md` names the case file, the case fields, `homespeaker reading-eval` and the four lines of its report | ✓ 2026-12-25 | |
| 9.5 | docs | R8, R11, R15 | `docs/setup-guide.md` | | Add the part under the Telegram bot on reading conversations (what is sent, guests included, what is kept, 30 days, `homespeaker findings`, `show`, `delete <id>`, `delete --all`, `SPEAKER_CASE_DAYS=0`, gateway and bot updated together); "Marking answers" names the 30 days and that a start with 0 days deletes unmarked findings; the bot's use of the key and both spending sentences name readings, with `reading-eval` among the commands not counted | ✓ 2026-12-25 | |
| 9.6 | docs | R4, R14 | `docs/prompts-guide.md` | | `conversation-reading` shows in no trace and is measured by `homespeaker reading-eval`, not by a suite; the sentences that except prompts from suites name it too | ✓ 2026-12-24 | |
| 9.7 | docs | R14 | `evals/README.md` | | Add a section on the conversation cases: the file, the fields of a case, the five sorts, how to run `homespeaker reading-eval`, its report lines and exit codes | ✓ 2026-12-24 | |

## 3. Verification

- `uv run pytest`
- `make check`

`uv run pytest` runs every test file under `tests/`, so every test that carries an id of an edited spec. `make check` adds ruff, the format check, mypy and the shell syntax check.

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_conversation_reading.py` | `uv run pytest` |
| AC 2 | `tests/test_telegram_bot.py` | `uv run pytest` |
| AC 3 | `tests/test_conversation_reading.py` | `uv run pytest` |
| AC 4 | `tests/test_conversation_reading.py` | `uv run pytest` |
| AC 5 | `tests/test_conversation_reading.py` | `uv run pytest` |
| AC 6 | `tests/test_answer_findings.py` | `uv run pytest` |
| AC 7 | `tests/test_answer_findings.py` | `uv run pytest` |
| AC 8 | `tests/test_conversation_reading.py` | `uv run pytest` |
| AC 9 | `tests/test_journal.py` | `uv run pytest` |
| AC 10 | `tests/test_conversation_reading.py` | `uv run pytest` |
| AC 11 | `tests/test_answer_findings.py` | `uv run pytest` |
| AC 12 | `tests/test_conversation_reading_evaluation.py` | `uv run pytest` |
| AC 13 | `tests/test_conversation_reading.py` | `uv run pytest` |

## 4. Docs to update

- `docs/setup-guide.md`: a new part under the Telegram bot says what a reading sends to Claude (guests' words included), what is kept, 30 days, the forms of `homespeaker findings`, and `SPEAKER_CASE_DAYS=0` (READ-B29); "Marking answers" names the 30 days and that a start with 0 days deletes unmarked findings (MARK-B33); the bot's use of `ANTHROPIC_API_KEY` and both sentences on what the spending alerts count name readings, and `reading-eval` among the commands not counted; the gateway and the bot are updated together
- `docs/prompts-guide.md`: `conversation-reading` shows in no trace, and is measured by `homespeaker reading-eval`, not by a suite
- `evals/README.md`: describes the conversation cases, their fields and the report of `homespeaker reading-eval`
