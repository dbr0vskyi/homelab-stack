---
task: telegram-bot
complexity: complex
status: planned
specs: [docs/specs/telegram-bot.spec.md, docs/specs/owner-alerts.spec.md, docs/specs/outbox.spec.md, docs/specs/question-journal.spec.md, docs/specs/settings.spec.md, docs/specs/overview.spec.md, docs/specs/tram-departures.spec.md, docs/specs/voice-turn.spec.md, docs/specs/voice-gateway.spec.md]
---

# Plan: finish the draft of the Telegram bot and prove its criteria

## 0. Hand-off

- Triage note: `docs/tasks/telegram-bot.triage.md`; hand-off of discovery: `docs/tasks/telegram-bot.handoff.md`
- Specs read: `docs/specs/telegram-bot.spec.md`, `docs/specs/owner-alerts.spec.md`, `docs/specs/outbox.spec.md`, `docs/specs/question-journal.spec.md`, `docs/specs/settings.spec.md`, `docs/specs/overview.spec.md`, and by id `docs/specs/tram-departures.spec.md`, `docs/specs/voice-turn.spec.md`, `docs/specs/voice-gateway.spec.md`, `docs/specs/text-agent.spec.md`; both decision records and `docs/research/telegram-polling-across-restarts.rsrch.md`
- Why this design: the draft already does what nearly every behaviour states, so it stays and gets the tests that prove the criteria. Code changes only where reading it against a behaviour found a gap. No interface of assumption A1 changes, and no spec, decision record or dependency changes.
- Complexity signs: more than 3 phases, more than 6 test rows, more than 12 task rows and more than 10 files.
- Files opened beyond the reading list: `src/homespeaker/voice/stages.py`, `src/homespeaker/agent.py`, `src/homespeaker/tracing.py`, `src/homespeaker/agent_evaluation.py`, `src/homespeaker/redaction.py` and `src/homespeaker/trams/board.py` (leads under Reach: what can raise, what is logged, which model name the prices match); `tempergraph.commands.json`, `Makefile` and `pyproject.toml` (the check commands); `tests/test_gateway_ending.py` and `tests/test_tracing.py` (helpers for new tests).

### The code changes

1. `src/homespeaker/journal.py` (TGB-B14): removing old files takes the date of the entry being added, in the home's time zone, and deletes every `????-??.jsonl` whose month is before the month two months before that date's, however many files are left. `MONTHS_KEPT` stays 3. In the same file, the module docstring names `question-journal.spec.md` and `owner-alerts.spec.md`, and cites JRN-B1 for the content rule.
2. `src/homespeaker/gateway/turn.py`, `Turn.settle` (JRN-B1, JRN-B2): when no failure was noted and the agent's turn is a `FailedTurn`, the journal entry takes the stage `stages.AGENT` and the part of the cause before the first colon. This is the turn that a wake word ended before its model call failed. A failure already noted stays. Nothing more is spoken (TURN-B15).
3. `src/homespeaker/telegram/watch.py` (TGB-B11): `CHECK_SECONDS` becomes 30.0, and `run` starts each check that long after the one before began (by the event loop's clock, at once when a check took longer), so the time a failing send takes is not added to the wait. `check` does not change. The docstrings that say "once a minute" say what `run` then does.
4. `src/homespeaker/telegram/bot.py`, `_parts` (TGB-B23): a piece that holds only white space is left out. Telegram refuses such a message as empty, so a long outbox message ending in one would stay first for good.
5. `src/homespeaker/telegram/bot.py`, `run` (ALR-B2): the warning about an unpriced model says that its calls count as costing nothing. It still names the model. It no longer claims that there are no spending alerts, since priced calls still raise them.

### For the task rows

- Tests of changes 1 to 4 fail at the base commit: entries of two old months with months between them and a first entry of December; a turn ended by a wake word whose model call then fails; the time between the starts of two attempts of an alert whose failing send takes long (with `CHECK_SECONDS` patched to a fraction of a second and `run` driven for a bounded time); an outbox message of the largest length followed by a line end, against a fake Telegram that refuses a blank text. Each has a row without `Guard` text.
- Every other test proves what the draft already does: it goes in a row with `Guard` text, apart from the four above. Change 5 alters wording only, which no test pins.
- An existing test that proves a criterion gets that id in its comment and is widened where the criterion asks more (the rejected token also with `--list-accounts`, for TGB-AC19; the timetable test of two refreshes, for TRAM-AC47). No existing test breaks: none pins the number of seconds, `_parts`, the warning's words or the removal of old files by count.
- Tests replace Telegram at `FakeTelegram` in `tests/test_telegram_bot.py`, the model at `FakeClaude` and Langfuse at the exporter. No test reaches the network, and all data is invented.

### Left to the plan

- TGB-B14 keeps files by count: change 1. TGB-B11 retries late: change 3. The warning of ALR-B2: change 5. The comment citing TGB-B12: change 1.
- TGB-B12 and library log lines: R14, a test that reads every logger at INFO.
- A wake-word-ended turn journalled without its failure: change 2.
- A long message cut every 4096 characters: all its text arrives in order, which is what TGB-B23 states, so cutting inside a word stays; a blank piece is change 4.
- U6, the failed-download record: no row. It is not the timetable, and a half-read one only means one more download.
- A departures answer that mixes two timetables, and two downloads at once: no row. TRAM-B38 and criterion 13 are about each read being complete.
- Alerts not split: no row. The summary has one line per place, stage and short kind, and passing one Telegram message would take about 80 different ones in a day. TGB-B23 is about answers and the outbox.
- A message or alert sent twice after a crash, or a damaged state file: no row. Recording before sending would lose messages (TGB-B11, TGB-B18).
- An outbox file of another user: no row. Assumption A2 has one user, and OUT-B6 holds the later ones.
- Messages piling up while the bot is off, a container left running after `ENABLE_TELEGRAM=false`, two bots on one data folder: no row. No behaviour covers them, the gateway's switch works the same way, and Compose runs one bot.
- An agent that raises: no row for code. `Brain` does not raise for a failed question, and `voice_agent` gets every exception of the turn as a failed turn; R1's test covers one that is not the model's reply.
- A stop during a question: no row. No behaviour asks that the question finishes; TGB-B30 and JRN-B3 hold as written.
- A token revoked while running: no row. TGB-B20 is about the start.
- `--list-accounts` beyond the first batch: no row. Its one request already takes Telegram's largest batch, 100, and asking further would confirm messages the bot must still answer (TGB-B22). Beside a running bot, Telegram's refusal falls under TGB-B34.
- The guide's missing Claude key: docs row (R16). `scripts/manage.sh start`: no row; SYS-B8 and SYS-B9 are about `scripts/setup.sh`.

### Notes of the previous review

They are about wording inside specs and change nothing in the design; this plan edits no spec. One test may carry TGB-AC16 with OUT-AC8 and OUT-AC9. The test of TGB-AC25 reads what the model is asked.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | An approved account's private text is asked of the agent once, with the source `telegram` and the conversation `telegram-<account>`, and the chat gets the reply's text only, with no earlier message given to the agent; any failure of the turn gives the apology without its cause | TGB-B2, TGB-B5, TGB-B24, TGB-B25, TGB-B26, TGB-AC2, TGB-AC5, TGB-AC23, TGB-AC24, TGB-AC25 |
| R2 | AC 1, AC 4 | An answer or outbox message longer than one Telegram message arrives whole, in several messages in the order of the text, none of them blank | TGB-B23, TGB-AC2, TGB-AC22 |
| R3 | AC 1 | A command or a message that is not text gets its fixed sentence; a waiting question shows the typing sign; each question is traced without delaying the answer; texts that waited for a stopped bot are answered, and an answer that did not arrive is not sent later | TGB-B6, TGB-B22, TGB-B27, TGB-B28, TGB-B29, TGB-B30, TGB-AC6, TGB-AC21, TGB-AC26, TGB-AC27, TGB-AC28, TGB-AC29 |
| R4 | AC 2 | Messages of accounts that are not approved, of groups and edits get nothing and reach no agent; without the token, an account or the Claude key the bot exits 2 and names each; the list settings are read and refused as stated | TGB-B1, TGB-B3, TGB-B31, CFG-B9, CFG-B10, TGB-AC1, TGB-AC3, TGB-AC30, CFG-AC10, CFG-AC11 |
| R5 | AC 3 | The bot only makes requests, with no webhook and no port; a start waits for Telegram, and a rejected token ends the program without showing it | TGB-B4, TGB-B20, TGB-B21, TGB-AC4, TGB-AC19, TGB-AC20 |
| R6 | AC 4 | A message left through `homespeaker.outbox.send` arrives once in the approved chat it names or at the owner, in the order left, survives a stopped bot and failed sends, and is dropped when its chat is not approved or its file is damaged | TGB-B18, TGB-B11, OUT-B1, OUT-B2, OUT-B3, OUT-B4, OUT-B5, OUT-B6, OUT-B7, OUT-B8, OUT-B9, TGB-AC16, TGB-AC17, OUT-AC1, OUT-AC2, OUT-AC3, OUT-AC4, OUT-AC5, OUT-AC6, OUT-AC7, OUT-AC8, OUT-AC9 |
| R7 | AC 5 | A long answer or a slow journal write holds up no other chat, and one chat's answers keep the order of its questions | TGB-B19, JRN-B7, TGB-AC18, JRN-AC7 |
| R8 | AC 6 | The owner is told once after 3 minutes without the speaker and once when it is back, repeating nothing after a restart; one alert that fails holds up no other; the control socket answers `connected` or `not connected`, also during a turn | TGB-B7, TGB-B8, ALR-B3, ALR-B4, GATE-B22, TGB-AC7, ALR-AC4, ALR-AC5, ALR-AC6, GATE-AC22 |
| R9 | AC 6, AC 7, AC 8 | An alert that cannot be sent is tried again for as long as it is due, the attempts at most one minute apart also when a failing send takes long | TGB-B11, TGB-AC10 |
| R10 | AC 7 | From 9:00 the owner gets one summary of the day before by place, stage and kind, and none without failures; each spoken or Telegram question adds one entry, with the failure of every question whose model call failed, and other commands add none | TGB-B9, JRN-B1, JRN-B2, JRN-B3, JRN-B4, TGB-AC8, TGB-AC15, JRN-AC2, JRN-AC3, JRN-AC4 |
| R11 | AC 8 | Each amount of `SPEAKER_SPEND_ALERTS` that the month's cost reaches is told at most once a month, only the highest of several, with an unpriced model counted as 0 and warned about at start | TGB-B10, ALR-B1, ALR-B2, TGB-AC9, ALR-AC1, ALR-AC2, ALR-AC3 |
| R12 | AC 9 | The journal holds no question, answer, account or error text, takes whole lines from two processes, takes no line for a month over 5,000,000 bytes, and a failed write changes no answer and leaves one warning | JRN-B1, JRN-B5, JRN-B6, TGB-B13, TGB-AC12, JRN-AC1, JRN-AC5, JRN-AC6 |
| R13 | AC 9 | The first entry of a month removes every month before the two that precede it, also when months without entries lie between | TGB-B14, TGB-AC13 |
| R14 | AC 10 | No log line at INFO or higher, of the program or a library, holds a message's words or an account number, and the token appears in no output | TGB-B12, CFG-B5, TGB-AC11, TGB-AC31 |
| R15 | AC 11 | The `telegram` service is optional, bounded and gets exactly its four secrets, no other service gets the Telegram token and only the gateway the speaker's key; setup prepares and starts an enabled bot | TGB-B16, TGB-B17, GATE-B20, SYS-B8, SYS-B9, SYS-B10, TGB-AC4, GATE-AC20, SYS-AC8, SYS-AC9, SYS-AC10 |
| R16 | AC 12 | `--list-accounts` lists once each account whose message waits, needs only the token, says when nobody wrote or Telegram cannot be asked, and the setup guide gives the steps to create, fill in and start the bot | TGB-B15, TGB-B32, TGB-B33, TGB-B34, TGB-B35, TGB-B36, TGB-AC14, TGB-AC32, TGB-AC33, TGB-AC34, TGB-AC35, TGB-AC36, TGB-AC37 |
| R17 | AC 13 | While two runs replace the timetable in one data folder, every read sees a complete one | TRAM-B38, TRAM-AC47 |

## 2. Phases

### Phase 1: The journal

Goal: the journal is bounded in age across gaps, records the failure of every question whose model call failed, and is proven to hold no words, take two writers, stay within its size and harm no question (R10, R12, R13; code changes 1 and 2).
Weight: light

### Phase 2: The owner's alerts

Goal: a failing alert is tried at most a minute apart, the unpriced-model warning is accurate, and the speaker, summary and spending alerts and the gateway's status are proven, also across restarts (R8, R9, R10, R11; code changes 3 and 5).
Weight: light

### Phase 3: The chat

Goal: who is answered, what the agent is given, what the chat and the log get, starting, stopping and concurrency of chats are proven against the fake Telegram (R1, R3, R4, R5, R7, R14).
Weight: heavy (many-tests)

### Phase 4: The outbox and long messages

Goal: a long message never sends a blank piece, and the outbox contract that other programs depend on is proven (R2, R6; code change 4).
Weight: light

### Phase 5: Listing, setup and the shared timetable

Goal: listing accounts, the Compose service, the setup scripts, the list settings and the replaced timetable are proven, the setup guide says the bot needs `ANTHROPIC_API_KEY` in `.env`, and the research note names `_UPDATES` and `run` of `bot.py` where it cited line numbers (R4, R15, R16, R17).
Weight: light

## 3. Verification

- `make check`

It runs lint, format, types, shell syntax and every test file. It leaves out only the tests marked `real_models` (`tests/test_real_models.py`), which carry no id of a spec of this run and name no file the plan changes.

## 4. Docs to update

- `docs/setup-guide.md`: the steps to start the bot do not say that it needs `ANTHROPIC_API_KEY` (TGB-B1, TGB-B35).
- `docs/research/telegram-polling-across-restarts.rsrch.md`: it cites lines of `src/homespeaker/telegram/bot.py` that changes 4 and 5 move.
