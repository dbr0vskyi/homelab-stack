---
task: telegram-bot
complexity: complex
status: in-progress
specs: [docs/specs/telegram-bot.spec.md, docs/specs/owner-alerts.spec.md, docs/specs/outbox.spec.md, docs/specs/question-journal.spec.md, docs/specs/settings.spec.md, docs/specs/overview.spec.md, docs/specs/tram-departures.spec.md, docs/specs/voice-turn.spec.md, docs/specs/voice-gateway.spec.md]
---

# Plan: finish the draft of the Telegram bot and prove its criteria

## 0. Hand-off

- Triage note: `docs/tasks/telegram-bot.triage.md`; hand-off of discovery: `docs/tasks/telegram-bot.handoff.md`
- Specs read: `docs/specs/telegram-bot.spec.md`, `docs/specs/owner-alerts.spec.md`, `docs/specs/outbox.spec.md`, `docs/specs/question-journal.spec.md`, `docs/specs/settings.spec.md`, `docs/specs/overview.spec.md`, and by id `docs/specs/tram-departures.spec.md`, `docs/specs/voice-turn.spec.md`, `docs/specs/voice-gateway.spec.md`, `docs/specs/text-agent.spec.md`; both decision records and `docs/research/telegram-polling-across-restarts.rsrch.md`
- Why this design: the draft already does what nearly every behaviour states, so it stays and gets the tests that prove the criteria. Code changes only where reading it against a behaviour found a gap. No interface of assumption A1 changes, and no spec, decision record or dependency changes.
- Complexity signs: more than 3 phases, more than 6 test rows, more than 12 task rows and more than 10 files.
- Files opened beyond the reading list: `src/homespeaker/voice/stages.py`, `src/homespeaker/agent.py`, `src/homespeaker/tracing.py`, `src/homespeaker/agent_evaluation.py`, `src/homespeaker/redaction.py` and `src/homespeaker/trams/board.py` (leads under Reach: what can raise, what is logged, which model name the prices match); `tempergraph.commands.json`, `Makefile` and `pyproject.toml` (the check commands); `tests/test_gateway_ending.py` and `tests/test_tracing.py` (helpers for new tests); `docs/tasks/telegram-bot.review.md` (its findings on the listing and on stopping); `docs/tasks/telegram-bot.report.md` (which test files changed after their rows were built) and `telegram/constants.py` of the installed python-telegram-bot (the name of Telegram's limit).

### The code changes

1. `src/homespeaker/journal.py` (TGB-B14): removing old files takes the date of the entry being added, in the home's time zone, and deletes every `????-??.jsonl` whose month is before the month two months before that date's, however many files are left. `MONTHS_KEPT` stays 3. In the same file, the module docstring names `question-journal.spec.md` and `owner-alerts.spec.md`, and cites JRN-B1 for the content rule.
2. `src/homespeaker/gateway/turn.py`, `Turn.settle` (JRN-B1, JRN-B2): when no failure was noted and the agent's turn is a `FailedTurn`, the journal entry takes the stage `stages.AGENT` and the part of the cause before the first colon. This is the turn that a wake word ended before its model call failed. A failure already noted stays. Nothing more is spoken (TURN-B15).
3. `src/homespeaker/telegram/watch.py` (TGB-B11): `CHECK_SECONDS` becomes 30.0, and `run` starts each check that long after the one before began (by the event loop's clock, at once when a check took longer), so the time a failing send takes is not added to the wait. `check` does not change. The docstrings that say "once a minute" say what `run` then does.
4. `src/homespeaker/telegram/bot.py`, `_parts` (TGB-B23): a piece that holds only white space is left out. Telegram refuses such a message as empty, so a long outbox message ending in one would stay first for good.
5. `src/homespeaker/telegram/bot.py`, `run` (ALR-B2): the warning about an unpriced model says that its calls count as costing nothing. It still names the model. It no longer claims that there are no spending alerts, since priced calls still raise them.
6. `src/homespeaker/telegram/bot.py`, `list_accounts` (TGB-B37): when the one request gives `PollingLimit.MAX_LIMIT` updates (100), a line after the list says that accounts may be missing and how to reach one. The request itself stays as it is, with no `offset` and no `limit`, so it reads the 100 oldest and takes none (TGB-B15, TGB-B38).

### For the task rows

- Row 3.15 proves `AC 3`. TGB-AC4 is the criterion of the Compose service, which row 5.12 proves.
- The test of change 6 (row 6.2) fails at the base commit and has no `Guard` text. The other tests of phase 6 guard what the one request already does.
- Tests of changes 1 to 4 fail at the base commit: entries of two old months with months between them and a first entry of December; a turn ended by a wake word whose model call then fails; the time between the starts of two attempts of an alert whose failing send takes long (with `CHECK_SECONDS` patched to a fraction of a second and `run` driven for a bounded time); an outbox message of the largest length followed by a line end, against a fake Telegram that refuses a blank text. Each has a row without `Guard` text.
- Every other test proves what the draft already does: it goes in a row with `Guard` text, apart from those named above. Change 5 alters wording only, which no test pins.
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
- A stop during a question, with its trace not awaited and no `stop_grace_period` on the service: no row. No behaviour asks that the question finishes; TGB-B30 and JRN-B3 hold as written.
- A token revoked while running, and a rejected one restarted by Compose over and over: no row. TGB-B20 is about the start, and the program ends as it states.
- `--list-accounts` at Telegram's limit: R16 (TGB-B15, TGB-B37, TGB-B38), change 6 and phase 6. Beside a running bot, Telegram's refusal falls under TGB-B34.
- The words of the TGB-B37 line, and how to reach an account behind 100 updates: the printed line says both (change 6). The setup guide's steps stay true, so it gets no further row.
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
| R16 | AC 12 | `--list-accounts` lists once each account with a message among the 100 oldest waiting, takes none away, says when its list may be cut short, needs only the token, says when nobody wrote or Telegram cannot be asked, and the setup guide gives the steps to create, fill in and start the bot | TGB-B15, TGB-B32, TGB-B33, TGB-B34, TGB-B35, TGB-B36, TGB-B37, TGB-B38, TGB-AC14, TGB-AC32, TGB-AC33, TGB-AC34, TGB-AC35, TGB-AC36, TGB-AC37, TGB-AC38, TGB-AC39, TGB-AC40 |
| R17 | AC 13 | While two runs replace the timetable in one data folder, every read sees a complete one | TRAM-B38, TRAM-AC47 |

## 2. Phases

### Phase 1: The journal

Goal: the journal is bounded in age across gaps, records the failure of every question whose model call failed, and is proven to hold no words, take two writers, stay within its size and harm no question (R10, R12, R13; code changes 1 and 2).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 1.1 | test | R13 | `tests/test_journal.py` | TGB-AC13 | New test with the comment `# TGB-AC13`: record one entry in January and one in May of 2026, then one on a day of December 2026 (the `journal(at)` helper); `files()` then holds only `2026-12`. The existing test of four following months stays | ✓ 2026-12-22 | |
| 1.2 | test | R10 | `tests/test_journal.py` | TGB-AC15 | New test with the comment `# TGB-AC15, JRN-B1`: a `FakeClaude` with the replies `words("Next.")` then `refused(...)` (from `tests/test_tracing.py`), whose `on_call` holds the first call on a `threading.Event`, as `held_claude` of `tests/test_gateway_ending.py` does (a reply is taken when its call returns, so the held first call gets the refusal). Ask, wait for the request, `barge_in`, ask again, wait for two ended turns, release, and wait until the journal holds two entries. Exactly one has `failed_stage` `agent` and the cause `the Claude API answered 500`, the other has no failure, and the file holds no word of the question | ✓ 2026-12-22 | |
| 1.3 | code | R13 | `src/homespeaker/journal.py` | | `_append` takes the date of the entry in the home's time zone once, names the file from it and passes it to `_remove_old`, which deletes every `????-??.jsonl` whose month is before the month `MONTHS_KEPT - 1` (two) months before that date's, across a year's end too, however many files are left. `MONTHS_KEPT` stays 3. The module docstring names `question-journal.spec.md` and `owner-alerts.spec.md` and cites JRN-B1 for the content rule. No test pins `_remove_old` | ✓ 2026-12-22 | |
| 1.4 | code | R10 | `src/homespeaker/gateway/turn.py` | | In `Turn.settle`, when `self.failure` is `None` and the agent's turn is a `FailedTurn`, pass `stages.AGENT` as `failed_stage` and the part of `failed_call.cause` before the first colon as `cause` to the journal. A failure already noted stays as it is, and nothing more is spoken (TURN-B15). No signature changes | ✓ 2026-12-22 | |
| 1.5 | test | R12 | `tests/test_journal.py` | JRN-AC6 | New test with the comment `# JRN-AC6`: a month's file of exactly `MAX_FILE_BYTES` bytes takes one more entry; a file over that size takes none, and one warning is logged for two tries | ✓ 2026-12-22 | The size bound of a month's journal |
| 1.6 | test | R12 | `tests/test_journal.py` | JRN-AC5 | Add the comment `# JRN-AC5` to the test of two processes writing at once, and assert that `Journal.read` gives all 400 entries | ✓ 2026-12-22 | Lines of two processes stay whole |
| 1.7 | test | R12 | `tests/test_journal.py` | JRN-AC1 | Add `JRN-AC1` to the comment of the spoken-turn test, which already reads that the file holds no word of the question or the answer and, for a failed turn, only the short cause | ✓ 2026-12-22 | No words and no provider's message in the journal |
| 1.8 | test | R12 | `tests/test_journal.py` | TGB-AC12 | In the test of a journal that cannot be written, also assert that both answers were sent to the device (`rig.device.sent_audio` holds the audio of `One.` and of `Two.`) | ✓ 2026-12-22 | A failed write changes no answer and warns once |
| 1.9 | test | R10 | `tests/test_journal.py` | JRN-AC2 | New test with the comment `# JRN-AC2`: a turn whose speech-to-text hears no words (a `FakeTranscriber` that gives an empty text) ends and the journal holds no entry | ✓ 2026-12-22 | A silent turn adds nothing |
| 1.10 | test | R10 | `tests/test_journal.py` | JRN-AC4 | New test with the comment `# JRN-AC4`: with `agent.make_client` replaced by a `FakeClaude`, `cli.main(["ask", "What day is it?"])` exits 0 and the data folder's journal holds no entry | ✓ 2026-12-22 | `ask` adds nothing to the journal |
| 1.11 | test | R10, R12 | `tests/test_telegram_bot.py` | JRN-AC3 | New test with the comment `# JRN-AC3`: two texts of an approved account (one whose model call fails, one answered), a command, a photo and a stranger's text give exactly two journal entries of the source `Telegram`, the failed one with its stage and kind, the answered one with its model call. Also an answer that the fake Telegram does not take still adds its entry | ✓ 2026-12-22 | One entry for each question of the bot |
| 1.12 | test | R12 | `tests/test_telegram_bot.py` | JRN-AC1 | Add `JRN-AC1` to the comment of the test of a failed and an answered question, which reads the journal for words, the account's number and the error's text | ✓ 2026-12-22 | No words or account numbers in the journal |

### Phase 2: The owner's alerts

Goal: a failing alert is tried at most a minute apart, the unpriced-model warning is accurate, and the speaker, summary and spending alerts and the gateway's status are proven, also across restarts (R8, R9, R10, R11; code changes 3 and 5).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 2.1 | test | R9 | `tests/test_telegram_watch.py` | TGB-AC10 | New test with the comment `# TGB-AC10, TGB-B11`: patch `watch.CHECK_SECONDS` to 0.4, give a `Watch` with a passed spending amount a `send` that notes the event loop's time, sleeps 0.3 s and raises, and drive `run` for about 1.5 s (`asyncio.wait_for`, cancelled by the time limit). At least three attempts, and the starts of two attempts in a row are less than 0.55 s apart | ✓ 2026-12-22 | |
| 2.2 | code | R9 | `src/homespeaker/telegram/watch.py` | | `CHECK_SECONDS` becomes 30.0. `run` notes the event loop's time before each `check` and sleeps what is left of `CHECK_SECONDS` since then, not at all when the check took longer. `check` does not change. The module docstring and the docstring of `run`, which say once a minute, say that a check starts every 30 seconds, or at once after a longer one. No test pins the number | ✓ 2026-12-22 | |
| 2.3 | test | R9 | `tests/test_telegram_watch.py` | TGB-AC10 | Widen the existing test of an alert that was not sent: a speaker outage that ends while Telegram does not work leaves nothing about it to send once Telegram works | ✓ 2026-12-22 | An alert no longer due is not sent |
| 2.4 | test | R8 | `tests/test_telegram_watch.py` | TGB-AC7 | Add to the outage tests: a gateway that does not run (the real `speaker_connected` with no control socket, under `gateway_env`) counts as not connected, and the owner is told after 3 minutes | ✓ 2026-12-22 | The outage alert, also without a gateway |
| 2.5 | test | R8 | `tests/test_telegram_watch.py` | ALR-AC6 | New test with the comment `# ALR-AC6`: after 2 minutes of an outage the bot is started again; nothing is sent for the next 3 checks and the alert comes at the check 3 minutes after the restart | ✓ 2026-12-22 | A restart starts the count over |
| 2.6 | test | R8 | `tests/test_telegram_watch.py` | ALR-AC5 | New test with the comment `# ALR-AC5`: a `send` that fails for the summary only, with a summary due and an amount passed: the amount is told in the same check and the summary at a later one. And with `journal.read` raising `OSError`, the speaker alert is still sent | ✓ 2026-12-22 | One failing alert holds up no other |
| 2.7 | test | R8, R11 | `tests/test_telegram_watch.py` | ALR-AC4 | New test with the comment `# ALR-AC4`: after a summary and a spending alert, `home.start()` and further checks on the same day send neither again, and a speaker reported as down is not reported again after a restart during the outage | ✓ 2026-12-22 | A restart tells nothing twice |
| 2.8 | test | R10 | `tests/test_telegram_watch.py` | TGB-AC8 | Extend the test of yesterday's errors: a start of the bot after 9:00 with yesterday's failures and no summary yet sends it once at its first check | ✓ 2026-12-22 | The summary by place, stage and kind |
| 2.9 | test | R11 | `tests/test_telegram_watch.py` | TGB-AC9 | Extend the test of the amounts: a cost equal to an amount is told, and after both amounts were passed at once the lower one is not told later in that month, also after a restart | ✓ 2026-12-22 | Each amount once, only the highest |
| 2.10 | test | R11 | `tests/test_telegram_watch.py` | ALR-AC1 | New test with the comment `# ALR-AC1`: with an amount told for January, a call recorded at 23:30 UTC on 31 January counts for February and is told for February when it passes the amount (`SPEAKER_TIMEZONE` Warsaw, the default) | ✓ 2026-12-22 | The month is the home's |
| 2.11 | test | R11 | `tests/test_telegram_watch.py` | ALR-AC2 | New test with the comment `# ALR-AC2`: `cost` of entries with a model that has no price and with a priced one equals the cost of the priced ones alone | ✓ 2026-12-22 | An unpriced model costs 0 |
| 2.12 | test | R11 | `tests/test_telegram_bot.py` | ALR-AC3 | New test with the comment `# ALR-AC3`: with `SPEAKER_LLM_MODEL=claude-test-model`, `homespeaker telegram` logs exactly one warning that names it; with the default model none that names a model | ✓ 2026-12-22 | One warning for an unpriced model |
| 2.13 | code | R11 | `src/homespeaker/telegram/bot.py` | | In `run`, the warning says that the price of the named model is not known and that its calls count as costing nothing, with no claim that there are no spending alerts. No test pins the words | ✓ 2026-12-22 | |

### Phase 3: The chat

Goal: who is answered, what the agent is given, what the chat and the log get, starting, stopping and concurrency of chats are proven against the fake Telegram (R1, R3, R4, R5, R7, R14).
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 3.1 | test | R1, R2 | `tests/test_telegram_bot.py` | TGB-AC2 | In the test of the whole answer, also assert that each question is asked once and that every part of the long answer is at most 4096 characters and not blank | ✓ 2026-12-22 | One question, the whole answer |
| 3.2 | test | R1 | `tests/test_telegram_bot.py` | TGB-AC23 | New test with the comment `# TGB-AC23`: with `bot.voice_agent` replaced by a brain that keeps each `Incoming`, two texts of one account and one of another give their texts, the source `telegram` and the conversations `telegram-1001` twice and `telegram-1002` | ✓ 2026-12-22 | What the agent is given |
| 3.3 | test | R1 | `tests/test_telegram_bot.py` | TGB-AC24 | New test with the comment `# TGB-AC24`: a brain whose `Reply` holds a text, a `Failure` and a model call: the chat gets exactly the text | ✓ 2026-12-22 | Only the reply's words reach the chat |
| 3.4 | test | R1 | `tests/test_telegram_bot.py` | TGB-AC25 | New test with the comment `# TGB-AC25`: with the real `voice_agent` and two texts of one chat, the second request's `messages` hold only the second text, neither the first nor its answer | ✓ 2026-12-22 | No memory of a chat |
| 3.5 | test | R1 | `tests/test_telegram_bot.py` | TGB-AC5 | New test with the comment `# TGB-AC5`: a failure that is not the model's reply (`homespeaker.voice.stages.default_tools` replaced by a function that raises `RuntimeError` with a private word) gives the chat `APOLOGY` alone, and neither the chat nor the log holds the word | ✓ 2026-12-22 | Any failure is apologised for |
| 3.6 | test | R3 | `tests/test_telegram_bot.py` | TGB-AC26 | New test with the comment `# TGB-AC26`: with `_TYPING_SECONDS` patched small and a brain that waits, `sendChatAction` is asked repeatedly until the answer is sent and not after it; a command and a photo ask none; a fake Telegram that refuses the sign still gets the answer. `FakeTelegram` gains a switch that fails `sendChatAction` | ✓ 2026-12-22 | The typing sign |
| 3.7 | test | R3 | `tests/test_telegram_bot.py` | TGB-AC6 | Extend the command and photo test: a sticker also gets `TEXT_ONLY`, and no journal entry or typing sign follows | ✓ 2026-12-22 | Fixed sentences without the agent |
| 3.8 | test | R3 | `tests/test_telegram_bot.py` | TGB-AC27 | New test with the comment `# TGB-AC27`: with both Langfuse keys and `tracing.make_exporter` replaced by an `InMemorySpanExporter`, one answered question, one failed one and `/start` give two traces, the failed one with the question and no answer | ✓ 2026-12-22 | Each question traced once |
| 3.9 | test | R3 | `tests/test_telegram_bot.py` | TGB-AC28 | New test with the comment `# TGB-AC28`: an exporter whose `export` waits on a `threading.Event` for up to 5 seconds: the answer is in `FakeTelegram.sent` while the exporter is still waiting; then set the event | ✓ 2026-12-22 | The answer does not wait for Langfuse |
| 3.10 | test | R3 | `tests/test_telegram_bot.py` | TGB-AC21 | New test with the comment `# TGB-AC21`: a text dated an hour before the start waits at the fake Telegram and is answered; no request of the bot carries `drop_pending_updates` as true | ✓ 2026-12-22 | Waiting texts are answered |
| 3.11 | test | R3 | `tests/test_telegram_bot.py` | TGB-AC29 | New test with the comment `# TGB-AC29`: the send of the first answer fails once (`send_failures`), then a second question arrives: only the second answer is ever sent | ✓ 2026-12-22 | A lost answer is not sent later |
| 3.12 | test | R4 | `tests/test_telegram_bot.py` | TGB-AC1 | Extend the missing-setting test: with all three unset the command exits 2, names each of them and makes no request | ✓ 2026-12-22 | Missing settings are named |
| 3.13 | test | R4 | `tests/test_telegram_bot.py` | TGB-AC3 | Extend the strangers test: nothing is journalled and no typing sign is asked | ✓ 2026-12-22 | Strangers and groups cost nothing |
| 3.14 | test | R4 | `tests/test_telegram_bot.py` | TGB-AC30 | New test with the comment `# TGB-AC30`: an `edited_message` update of an approved account sends nothing and calls no model, and the bot asks `getUpdates` for `message` only | ✓ 2026-12-22 | Edits are not answered |
| 3.15 | test | R5 | `tests/test_telegram_bot.py` | AC 3 | New test with the comment `# AC 3, TGB-B4`: a run of the bot asks no `setWebhook` (a `deleteWebhook` is allowed) and gets its messages by `getUpdates` | ✓ 2026-12-22 | The bot only makes requests |
| 3.16 | test | R5 | `tests/test_telegram_bot.py` | TGB-AC19 | Give the rejected-token test the comment `# TGB-AC19` and run it with and without `--list-accounts`: exit 1, `REJECTED` shown, the token nowhere in output or log | ✓ 2026-12-22 | A rejected token ends the program |
| 3.17 | test | R5 | `tests/test_telegram_bot.py` | TGB-AC20 | New test with the comment `# TGB-AC20`: `FakeTelegram` gains a number of first requests that raise `telegram.error.NetworkError`; the bot does not exit and answers the waiting text once they are used up. The library's first retry delay is about 1 second, so use few failures | ✓ 2026-12-22 | A start waits for Telegram |
| 3.18 | test | R7 | `tests/test_telegram_bot.py` | TGB-AC18 | Extend the test of the slow first chat: the first question of one account waits on an event that the other account's answer sets, so the order does not rest on a sleep; one account's answers keep their order | ✓ 2026-12-22 | A long answer holds up only its chat |
| 3.19 | test | R7 | `tests/test_telegram_bot.py` | JRN-AC7 | New test with the comment `# JRN-AC7, TGB-AC18`: `Journal.record` replaced by one that waits on a `threading.Event` for up to 10 seconds: a second account's answer is sent while the write is held; then set the event | ✓ 2026-12-22 | A slow write holds up no other chat |
| 3.20 | test | R14 | `tests/test_telegram_bot.py` | TGB-AC11 | New test with the comment `# TGB-AC11, TGB-B12`: with `SPEAKER_LOG_LEVEL=INFO` and `caplog` at INFO for every logger (the library's included), an answered and a failed question leave no record, message or formatted exception, with a word of the question or answer, the account's number or the token | ✓ 2026-12-22 | No words, numbers or token at INFO |
| 3.21 | test | R14 | `tests/test_telegram_bot.py` | TGB-AC31 | New test with the comment `# TGB-AC31`: a stranger's text, an outbox message for a chat that is not approved and one whose send fails leave no record at INFO or higher of any logger with their words or an account's number | ✓ 2026-12-22 | Dropped and unsent messages are not logged |

### Phase 4: The outbox and long messages

Goal: a long message never sends a blank piece, and the outbox contract that other programs depend on is proven (R2, R6; code change 4).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 4.1 | test | R2 | `tests/test_telegram_bot.py` | TGB-AC22 | New test with the comment `# TGB-AC22, TGB-B23`: an outbox message of 4096 characters followed by a line end, and a second message after it, against a `FakeTelegram` that answers 400 to a `sendMessage` whose text is blank: the long one arrives once, then the second, and the outbox is empty | ✓ 2026-12-22 | |
| 4.2 | code | R2 | `src/homespeaker/telegram/bot.py` | | `_parts` leaves out a piece that holds only white space; the other pieces and their order are unchanged. Its signature stays and no test pins it | ✓ 2026-12-22 | |
| 4.3 | test | R2 | `tests/test_telegram_bot.py` | TGB-AC22 | New test with the comment `# TGB-AC22`: an outbox message one character over 4096 arrives in two messages whose texts joined are the message | ✓ 2026-12-22 | A long outbox message arrives whole |
| 4.4 | test | R6 | `tests/test_telegram_bot.py` | TGB-AC16 | Add `OUT-AC8, OUT-AC9` to the comment of the test of outbox messages, and assert that one warning tells of the message for a chat that is not approved | ✓ 2026-12-22 | Arrival, order and dropping |
| 4.5 | test | R6 | `tests/test_telegram_bot.py` | TGB-AC17 | Extend the test of a failed send: the message is still in the outbox after the failed tries of a run that cannot send, and a later run of the bot sends it once | ✓ 2026-12-22 | A message survives failed sends and a stop |
| 4.6 | test | R6 | `tests/test_telegram_bot.py` | OUT-AC6 | New test with the comment `# OUT-AC6`: with two waiting messages and the first one's send failing, the second is not sent before the first; both arrive in order once sending works | ✓ 2026-12-22 | A stuck message holds back later ones |
| 4.7 | test | R6 | `tests/test_telegram_bot.py` | OUT-AC7 | New test with the comment `# OUT-AC7`: a message of two parts whose second send fails once: the next try sends the first part again and then the second. `FakeTelegram` gains a way to fail a chosen send | ✓ 2026-12-22 | A partly sent message is sent whole again |
| 4.8 | test | R6 | `tests/test_outbox.py` | OUT-AC1 | New test with the comment `# OUT-AC1`: a message left with no bot waits in the outbox, and `send` with the conversation passed by position raises `TypeError` and keeps nothing | ✓ 2026-12-22 | The function's shape |
| 4.9 | test | R6 | `tests/test_outbox.py` | OUT-AC2 | Give the empty-text test the comment `# OUT-AC2`, run it with an empty text and with white space only, and assert that nothing waits | ✓ 2026-12-22 | A text without words is refused |
| 4.10 | test | R6 | `tests/test_outbox.py` | OUT-AC3 | New test with the comment `# OUT-AC3`: with `SPEAKER_DATA_DIR` naming a file, `send` raises `OSError` | ✓ 2026-12-22 | A message that cannot be kept raises |
| 4.11 | test | R6 | `tests/test_outbox.py` | OUT-AC4 | New test with the comment `# OUT-AC4`: the mode of a waiting message's file is 600 | ✓ 2026-12-22 | Owner-only file |
| 4.12 | test | R6 | `tests/test_outbox.py` | OUT-AC5 | Give the damaged-message test the comment `# OUT-AC5` and assert that the damaged file is gone and one warning is logged | ✓ 2026-12-22 | A damaged file is dropped |

### Phase 5: Listing, setup and the shared timetable

Goal: listing accounts, the Compose service, the setup scripts, the list settings and the replaced timetable are proven, the setup guide says the bot needs `ANTHROPIC_API_KEY` in `.env`, and the research note names `_UPDATES` and `run` of `bot.py` where it cited line numbers (R4, R15, R16, R17).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 5.1 | test | R16 | `tests/test_telegram_bot.py` | TGB-AC14 | Extend the listing test: it exits 0, prints the number and first name, and sends nothing | ✓ 2026-12-22 | Listing a waiting account |
| 5.2 | test | R16 | `tests/test_telegram_bot.py` | TGB-AC32 | New test with the comment `# TGB-AC32`: two messages of an account that is not approved and one of an approved one list each account once | ✓ 2026-12-22 | Each account once |
| 5.3 | test | R16 | `tests/test_telegram_bot.py` | TGB-AC33 | Add `TGB-AC33` to the comment of the listing test, which runs with neither accounts nor a Claude key | ✓ 2026-12-22 | Listing needs only the token |
| 5.4 | test | R16 | `tests/test_telegram_bot.py` | TGB-AC34 | New test with the comment `# TGB-AC34`: with no message waiting the command prints that nobody wrote to the bot in the last day and exits 0 | ✓ 2026-12-22 | Nobody wrote |
| 5.5 | test | R16 | `tests/test_telegram_bot.py` | TGB-AC35 | New test with the comment `# TGB-AC35`: a fake Telegram whose requests raise `NetworkError`: exit 1 and a line `Telegram cannot be asked: NetworkError` | ✓ 2026-12-22 | Telegram cannot be asked |
| 5.6 | test | R16 | `tests/test_telegram_bot.py` | TGB-AC37 | New test with the comment `# TGB-AC37`: `--list-accounts` without the token exits 2, names `TELEGRAM_BOT_TOKEN` and makes no request | ✓ 2026-12-22 | Listing needs the token |
| 5.7 | test | R16 | `tests/test_gateway_compose.py` | TGB-AC36 | New test with the comment `# TGB-AC36`: the part `## The Telegram bot` of `docs/setup-guide.md` names @BotFather and `TELEGRAM_BOT_TOKEN`, `--list-accounts` with "not running", `TELEGRAM_ACCOUNTS` and `docker compose --profile telegram up -d telegram` | ✓ 2026-12-22 | The guide's steps |
| 5.8 | docs | R16 | `docs/setup-guide.md` | | In the Telegram part, say that the bot also needs `ANTHROPIC_API_KEY` in `.env`, before the step that starts it | ✓ 2026-12-22 | |
| 5.9 | test | R15 | `tests/test_gateway_compose.py` | SYS-AC8 | New test with the comment `# SYS-AC8`: with `ENABLE_TELEGRAM=true` and the gateway off in `.env`, `scripts/setup.sh volumes`, run with the recording `docker` as the gateway test does, creates `homelab_gateway_data` and the folder `.local/share/homespeaker/run` | ✓ 2026-12-22 | Storage of an enabled bot |
| 5.10 | test | R15 | `tests/test_gateway_compose.py` | SYS-AC9 | New test with the comment `# SYS-AC9`, parametrised over `true` and `false` for `ENABLE_TELEGRAM`: `scripts/setup.sh services` asks `compose up -d --force-recreate telegram` only for `true` | ✓ 2026-12-22 | Start of an enabled bot |
| 5.11 | test | R15 | `tests/test_gateway_compose.py` | SYS-AC10 | New test with the comment `# SYS-AC10`: with `ENABLE_TELEGRAM=true` and an `.env` that lacks two secret names and has no last line end, setup adds an empty line for each and leaves the other lines as they were | ✓ 2026-12-22 | Secret lines of an enabled bot |
| 5.12 | test | R15 | `tests/test_gateway_compose.py` | TGB-AC4 | Extend the test of the `telegram` service: its secrets are exactly the four of TGB-B16, and no other service's text names `TELEGRAM_BOT_TOKEN` | ✓ 2026-12-22 | The bot's service and its keys |
| 5.13 | test | R4 | `tests/test_settings.py` | CFG-AC10 | New test with the comment `# CFG-AC10`: `TELEGRAM_ACCOUNTS` and `SPEAKER_SPEND_ALERTS` with spaces and an empty part hold the items without them, and a value of commas only holds none | ✓ 2026-12-22 | Lists separated by commas |
| 5.14 | test | R4 | `tests/test_cli.py` | CFG-AC11 | New test with the comment `# CFG-AC11`: `homespeaker config` exits 2 and names the variable for `TELEGRAM_ACCOUNTS=abc` and for `SPEAKER_SPEND_ALERTS=0` | ✓ 2026-12-22 | Invalid list items |
| 5.15 | test | R17 | `tests/test_trams_timetable.py` | TRAM-AC47 | Add the comment `# TRAM-AC47, TRAM-B38` to the test of two refreshes at once, and have its reader assert on every read that both trips' four calls are there | ✓ 2026-12-22 | Every read sees a complete timetable |
| 5.16 | docs | R16 | `docs/research/telegram-polling-across-restarts.rsrch.md` | | The row of the bot's calls of the library under Sources consulted cites `_UPDATES`, `run` and `list_accounts` of `src/homespeaker/telegram/bot.py` by name, with no line number. The lines of the `list_accounts` request that F5 cites stay, since row 6.4 adds no line above them | ✓ 2026-12-22 | |

### Phase 6: Listing at Telegram's limit

Goal: `--list-accounts` says when its list may be cut short, and the limit of 100 and the waiting messages are proven against a fake Telegram that keeps them as Telegram does (R16; code change 6).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 6.1 | test | R16 | `tests/test_telegram_bot.py` | TGB-AC38 | Make `FakeTelegram`'s `getUpdates` keep updates as Telegram does: a positive `offset` drops those with a lower `update_id`, a negative one keeps only that many of the newest, and it gives the oldest `limit` (100 when none is asked) of those left, which stay until an `offset` drops them; `update` and the constructor are typed `dict[str, Any]`. Only this file uses them, and the tests of the bot keep passing, as the library confirms with `offset`. New test with the comment `# TGB-AC38`: 101 waiting messages, the 100th from an account of its own and the 101st from another: `--list-accounts` exits 0, lists the first of the two and not the second | ✓ 2026-12-22 | Only the accounts of the 100 oldest are listed |
| 6.2 | test | R16 | `tests/test_telegram_bot.py` | TGB-AC39 | One new test with the comment `# TGB-AC39`, running `--list-accounts` with 100 waiting messages and then with 99: both exit 0 and list the account, the output of the first holds `may miss accounts` and that of the second does not | ✓ 2026-12-22 | |
| 6.3 | test | R16 | `tests/test_telegram_bot.py` | TGB-AC40 | New test with the comment `# TGB-AC40`: after `--list-accounts` with 101 messages waiting, the fake Telegram still holds all 101 | ✓ 2026-12-22 | Listing takes no message away |
| 6.4 | code | R16 | `src/homespeaker/telegram/bot.py` | | In `list_accounts`, when `len(updates) == PollingLimit.MAX_LIMIT`, print to standard output, after the list: `The list may miss accounts that wrote later: Telegram gives at most 100 waiting messages. They leave it once the bot has fetched them, or after a day; then have the missing account write again and, with the bot stopped, list again.` Import `PollingLimit` on the line that imports from `telegram.constants`, and add no line above the `get_updates` call, whose line numbers the research note cites. The request, the exit code and the signature stay | ✓ 2026-12-22 | |

## 3. Verification

- `uv run pytest tests/test_telegram_bot.py`
- `uv run pytest tests/test_telegram_watch.py`
- `uv run pytest tests/test_journal.py`
- `uv run pytest tests/test_gateway_compose.py`
- `uv run pytest tests/test_trams_timetable.py`
- `uv run pytest tests/test_outbox.py tests/test_settings.py tests/test_cli.py`
- `uv run pytest tests/test_agent.py tests/test_agent_evaluation.py tests/test_audio.py tests/test_detector.py tests/test_logs.py tests/test_piper.py tests/test_readme.py tests/test_speech_to_text.py tests/test_stack.py tests/test_stages.py tests/test_text_to_speech.py tests/test_thermal_exporter.py tests/test_tracing.py tests/test_voice_check.py`
- `uv run pytest tests/test_gateway_ending.py tests/test_gateway_failures.py tests/test_gateway_pacing.py tests/test_gateway_privacy.py tests/test_gateway_tracing.py tests/test_gateway_turn.py`
- `uv run pytest tests/test_trams_board.py tests/test_trams_cli.py tests/test_trams_live.py tests/test_trams_speed.py tests/test_trams_stops.py tests/test_trams_web.py`
- `make check`

The `uv run pytest` commands run the test files that pin the specs of this run or name a file the plan changes. `make check` adds lint, format, types, shell syntax and the rest of the tests. The tests marked `real_models` (`tests/test_real_models.py`) are not run: they need fetched speech models, carry no id of a spec of this run and name no file the plan changes.

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_telegram_bot.py` | `uv run pytest tests/test_telegram_bot.py` |
| AC 2 | `tests/test_telegram_bot.py` | `uv run pytest tests/test_telegram_bot.py` |
| AC 3 | `tests/test_telegram_bot.py` | `uv run pytest tests/test_telegram_bot.py` |
| AC 4 | `tests/test_telegram_bot.py` | `uv run pytest tests/test_telegram_bot.py` |
| AC 5 | `tests/test_telegram_bot.py` | `uv run pytest tests/test_telegram_bot.py` |
| AC 6 | `tests/test_telegram_watch.py` | `uv run pytest tests/test_telegram_watch.py` |
| AC 7 | `tests/test_telegram_watch.py` | `uv run pytest tests/test_telegram_watch.py` |
| AC 8 | `tests/test_telegram_watch.py` | `uv run pytest tests/test_telegram_watch.py` |
| AC 9 | `tests/test_journal.py` | `uv run pytest tests/test_journal.py` |
| AC 10 | `tests/test_telegram_bot.py` | `uv run pytest tests/test_telegram_bot.py` |
| AC 11 | `tests/test_gateway_compose.py` | `uv run pytest tests/test_gateway_compose.py` |
| AC 12 | `tests/test_telegram_bot.py` | `uv run pytest tests/test_telegram_bot.py` |
| AC 13 | `tests/test_trams_timetable.py` | `uv run pytest tests/test_trams_timetable.py` |

## 4. Docs to update

- `docs/setup-guide.md`: the steps to start the bot do not say that it needs `ANTHROPIC_API_KEY` (TGB-B1, TGB-B35).
- `docs/research/telegram-polling-across-restarts.rsrch.md`: changes 4 and 5 move lines of `src/homespeaker/telegram/bot.py`, so its row of the bot's calls cites them by name.
