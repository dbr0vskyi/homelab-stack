---
task: telegram-smart-agent-2
complexity: complex
status: in-progress
specs: [docs/specs/telegram-bot.spec.md, docs/specs/brain-client.spec.md, docs/specs/question-journal.spec.md, docs/specs/owner-alerts.spec.md, docs/specs/question-cases.spec.md, docs/specs/voice-hand-over.spec.md, docs/specs/trace-store.spec.md, docs/specs/agent-traces.spec.md, docs/specs/overview.spec.md, docs/specs/brain-records.spec.md, docs/specs/brain-service.spec.md, docs/specs/ability-issues.spec.md]
---

# Plan: the Telegram bot asks the smart agent

## 0. Hand-off

- Triage note: `docs/tasks/telegram-smart-agent-2.triage.md`; discovery hand-off: `docs/tasks/telegram-smart-agent-2.handoff.md`
- Why this design: the bot calls `homespeaker.brain.client.ask` itself, so it needs no interface of its own, and tests replace the brain where the task says, at its socket. The brain's reply already holds the sentence to show, its model calls and `pending`, so the bot only sends, journals and notes it.
- Files opened beyond the reading list: `tests/test_unanswered_telegram.py` and `tests/conftest.py` (who uses the bot tests' `run`, and where `HOME` points), `tests/test_brain_client.py`, `tests/test_brain_service.py` and `tests/test_brain_records.py` (the socket helper, where BASK-AC14 is proved, what proves TRACE-AC1), `config/gateway/Dockerfile` and `src/homespeaker/brain/server.py` (who may open the socket), `docs/specs/agent-traces.spec.md`, `docs/specs/ability-issues.spec.md` (ISS-B6, ISS-B8) and `docs/adr/journal-as-files-in-the-shared-data-folder.adr.md`.
- For the issues of failures: `docs/tasks/telegram-smart-agent-2.review.md` (finding 1), `src/homespeaker/unanswered/cases.py` and `issues.py`, `src/homespeaker/brain/service.py`, `client.py`, `messages.py` and `assistant.py` (the stages and kinds a reply can name), `tests/test_unanswered_issues.py`, and the exception names of the installed `anthropic` and `langgraph` packages.

### Rows that are built and have no mark

- The changes of rows 1.1 to 1.7, 1.11, 1.12 and 2.2 to 3.10 are in their files. Check each against its Change cell and mark it; change a file only where it differs. Rows 4.1 and 4.2 are still to build.

### Design of the closed lists (`src/homespeaker/unanswered/cases.py`)

- A reply of the brain names the stage `brain`, or `connection` when the brain is not reached, and a kind that is mostly an exception's type name. With these names on neither list, `named_failure` merges unrelated failures into `Technical failure: other, other`. Both lists gain them, so that each repeated failure keeps an issue of its own (ISS-B6).
- Every added word is a fixed name from the program or a library, so an issue still holds nothing anyone said (ISS-B8). Nothing is removed: `agent` stays the speaker's stage, and a value on neither list is still `other`. No spec states the lists' words, so none changes.
- The speaker's handed-over questions use the same lists, so a failure of the brain gets the same title from either way in.
- Findings 2 and 3 of the review are not blocking and get no row: a limit of the bot's own on a brain that never replies, and more than three texts queued in one chat at a stop, are behaviour that no spec or criterion asks for.

### Design of the bot (`src/homespeaker/telegram/bot.py`)

- Import `Incoming`, `Source` and `ask` from `homespeaker.brain.client`, and nothing else of the brain (BSVC-B9). Add `WAIT_SECONDS = 60.0`. `Chat.__init__(settings, journal, notes)` takes no brain. `answer` awaits `ask(Incoming(message.text or "", _conversation(message.chat_id), Source.TELEGRAM), wait_seconds=WAIT_SECONDS)` inside the same chat lock and typing sign.
- Every reply's `text` is sent as it is, pending and failed ones too. The bot has no sentence of its own for a failure (U3): `APOLOGY` goes. It sets no time limit of its own (hand-off, U1).
- `reply.failure` is an object with `.stage` and `.kind`, not a pair: turn it into `(stage, kind)` or `None` for both the journal and the `Question`.
- The journal gets one entry unless `reply.pending`, also when sending failed.
- The `Question` gets `pending=reply.pending`, `answer=None` for a failed or pending reply, and no `tool_calls` (the reply holds none).
- The wording of the start warning becomes "the tokens of its calls count as costing nothing", since searches of an unpriced model now count (ALR-B1). It still names `SPEAKER_LLM_MODEL` only (ALR-B2).
- `src/homespeaker/telegram/brain.py` goes (a `remove` row; a step that cannot delete it leaves it empty). `voice_agent` alone used nothing else: `stages.answer`, `send_trace` and `AskedFrom.TELEGRAM` have other users.
- `src/homespeaker/telegram/watch.py`: `_check_spending` calls `homespeaker.costs.entries_cost`; `cost` and its `PRICES` import go.

### Design of the service (`docker-compose.yml`, service `telegram`)

- Remove the `PHOENIX_URL` environment line and the `PHOENIX_API_KEY` and `SPEAKER_HOME_POSITION` secrets.
- The mounts do not change. The service already mounts the brain's socket folder, read-only, and a Unix socket can be connected to through a read-only mount (the bot reaches the gateway's control socket that way today). Both images run as user 1000, so mode 0600 lets the bot in. A test of TGB-AC46 is therefore a guard.
- `stop_grace_period` stays `300s` (U4): the wait under way and three queued behind it in one chat are 240 seconds, which leaves 60 to send and journal. Only its comment changes. No `depends_on` on `brain` (triage A3), and no script changes (A2).
- Make the comments true: the service's heading (the smart agent), the home position comment (goes), the grace period, and the two volume comments of `telegram` and `brain` (the bot shares the journal, the outbox and the cases, not the timetable; it uses the brain's socket).
- `.env.example`: the comment on `PHOENIX_URL` no longer names the bot.

### Texts

- `docs/setup-guide.md`, part "The Telegram bot": the bot answers with the smart agent, which remembers the chat, sets reminders and researches; it has to run, with a link to "The smart agent" and `ENABLE_BRAIN=true` beside `ENABLE_TELEGRAM=true`; an answer longer than 60 seconds is announced and sent later. Drop the sentence about `SPEAKER_HOME_POSITION` for the bot; `ANTHROPIC_API_KEY` is for the check of unanswered questions. Keep every command that `tests/test_gateway_compose.py` asserts.
- Same file, both cost paragraphs: the alerts count every model call in the journal, those of the speaker, the bot, the smart agent and the checks, with web searches, cached tokens at the prompt cache's prices and long prompts at their higher prices. No sentence says that one is left out. `ask`, `eval` and `case-eval` stay uncounted.
- Same file, part "The smart agent": the Telegram bot asks it (drop "does not ask it yet").
- Same file, part "Traces": the bot gets no key, so remove its recreate command and name only the gateway and the smart agent where the three are named.
- `README.md`: the description of `homespeaker telegram`, the "Smart agent" section and the `telegram` row of the table say that the bot answers with the smart agent and needs the `brain` profile.
- The overview spec already says what the bot is for (discovery). Its count of "eleven" services beside twelve names in SYS-B1 and SYS-AC1 predates this task, so no row touches it.
- The journal's decision record says what followed when it was decided (the shared timetable, unpriced models): a record is not rewritten for later changes, so it is not listed under Docs to update.

### How the tests replace the brain

- `tests/test_telegram_bot.py` gets a fake brain: a socket handler (`async (Request) -> Reply`) that keeps the requests and gives set replies, served with `serving` of `tests/test_brain_client.py`. `run(..., brain=handler)` serves it for the command; without `brain` no socket exists. `tests/test_unanswered_telegram.py` uses the same, and `FakeClaude` then answers checks only.
- Every test that runs the bot sets `HOME` to a short folder under `/tmp`, for the socket's path length and so that no test reaches a brain running on the machine.
- The handler runs in another thread's event loop: signal between it and `FakeTelegram` with `threading.Event`, awaited by `asyncio.to_thread`, never `asyncio.Event`. `os.kill` for SIGTERM works from the handler.
- A stop of the brain is a handler that raises `asyncio.CancelledError`; an absent brain is no handler; a failed run is `failed(text, "brain", kind)` of `homespeaker.brain.messages`; a late result is a pending reply plus `outbox.send` to the request's conversation.

### Tests the change breaks or retires

- `tests/test_telegram_bot.py`: all that answer through `FakeClaude` or patch `bot.voice_agent`; the import of `telegram.brain`; TGB-AC5 (patches `stages.default_tools`), TGB-AC25; the tests of the removed TGB-AC27, TGB-AC28 and TGB-AC44 go, with `HeldExporter`; the spending test needs a reply with a model call.
- `tests/test_unanswered_telegram.py`: all that have an answer; the check now gets no tool call (CASE-AC7); a failure's stage is `brain`, not `agent`; SIGTERM comes from the handler, not `claude.on_call`.
- `tests/test_stages.py`: HAND-AC3 is about `ask` and `voice-check` only, so the bot leaves that test (two model requests).
- `tests/test_tracing.py`: the `voice_agent` part of the TRACE-AC1 test goes with its import. The bot's trace is the brain's, which `tests/test_brain_records.py` already proves says `telegram`.
- `tests/test_telegram_watch.py`: imports `cost`; the ALR-AC11 test goes (its behaviours are removed). `Home.spend` and the check's call use `claude-haiku-5-5` with far over 100,000 tokens, which `entries_cost` prices as a long prompt: give them a model and counts without one (`claude-sonnet-5-6`, 500,000 input tokens a dollar), and likewise the ALR-AC2 test.
- `tests/test_gateway_compose.py`: the secrets of `telegram` (two tests) become the three of TGB-B16; TGB-AC43 compares the grace period with `bot.WAIT_SECONDS`, not with the text agent's limits.
- `tests/test_trace_store.py`: TRC-AC11 expects no `PHOENIX_URL` for `telegram`; the TRC-AC19 test expects the recreate command of `brain` in place of `telegram`'s.

### New criteria to prove

TGB-AC45, AC46, AC47, AC48; JRN-AC20, AC21; CASE-AC24; ALR-AC12, AC13; BASK-AC14 (a guard in `tests/test_brain_service.py`: `BrainService.handle` served on the socket, then closed while a caller waits). ALR-AC12 sends the alert over one call with cache reads, both cache writes, more than 100,000 input tokens and web searches, and compares the amount.

### Left to the plan, settled

- U3, U4: R2 and R6, above. U5: R5; TGB-AC45 counts the fake Claude's requests, which are one check with cases kept and none with `SPEAKER_CASE_DAYS=0`.
- U6: the stages `brain` and `connection` and the kinds they come with are added to the closed lists: R9, above.
- The bot's `pending`, failure pair and tool calls: R8. Loading no agent library: R1, held by BSVC-AC6's test. No Compose dependency: R5.
- A reply the bot cannot read leaves that run's calls in no entry: no requirement, as no spec states one and a reply is far under the 4 MB of a line.
- A late result lost by a crash or a full disk: BASK-B13 and BASK-B16 state it; none needed.
- A second journal line for a stopped question: allowed by R3. A task or reminder answer found unanswered by a check: the reply's tool calls are out of scope (criterion 8). The key needed with `SPEAKER_CASE_DAYS=0`: TGB-B1 stands. The warning's words: R4.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1, AC 9 | The bot asks the brain with the text, `telegram-<account>`, the source `telegram` and a wait of 60 seconds, gives it nothing earlier and sends only the reply's text; the text agent path and `telegram/brain.py` are gone | TGB-B2, TGB-B24, TGB-B25, TGB-B26, TGB-B27, TGB-AC2, TGB-AC23, TGB-AC24, TGB-AC25, TGB-AC26, HAND-B6, HAND-AC3, TRACE-AC1 |
| R2 | AC 2 | With the brain absent, stopped during a question or failing, the account gets the reply's sentence and later messages are answered | TGB-B5, TGB-AC5, BASK-B8, BASK-B9, BASK-B17, BASK-AC14 |
| R3 | AC 3 | The bot adds one journal entry for each reply that is not pending, with its model calls and failure, and none for a pending one | JRN-B3, JRN-B18, JRN-AC3, JRN-AC20, JRN-AC21, TGB-B41, TGB-AC42 |
| R4 | AC 4 | The spending alert takes the cost from `entries_cost`, the bot's own `cost` is removed, and the start warning is true | TGB-B10, TGB-AC9, ALR-B1, ALR-B2, ALR-AC2, ALR-AC3, ALR-AC7, ALR-AC12 |
| R5 | AC 5 | The `telegram` service has its three secrets, the brain's socket folder, no home position and no Phoenix key or address, and the bot's only Claude request is the check | TGB-B16, TGB-B43, TGB-B44, TGB-AC4, TGB-AC45, TGB-AC46, TRC-B12, TRC-AC11 |
| R6 | AC 6 | A pending reply's text is sent and its result arrives through the outbox, also after a restart; a stop finishes the wait under way within the grace period | TGB-B2, TGB-B19, TGB-B30, TGB-B39, TGB-B40, TGB-AC18, TGB-AC29, TGB-AC41, TGB-AC43, TGB-AC48 |
| R7 | AC 7 | The setup guide, the README and the comments of the settings' files say what the bot and the alerts now do | TGB-B35, TGB-B45, TGB-AC36, TGB-AC47, ALR-B10, ALR-AC13, TRC-B20, TRC-AC19 |
| R8 | AC 8 | Each question of the bot is noted at most once: a failure as a case with its stage and kind, a pending one as pending, a check with no tool calls | CASE-B1, CASE-B3, CASE-B19, CASE-B23, CASE-AC7, CASE-AC17, CASE-AC19, CASE-AC20, CASE-AC24 |
| R9 | AC 8 | A repeated failure that a reply of the smart agent names, or that of not reaching it, gets an issue that names its stage and kind, one for each such failure | ISS-B6, ISS-B8, ISS-AC5, CASE-B1, CASE-AC24 |

## 2. Phases

### Phase 1: The bot asks the brain

Goal: a text of an approved account is answered, journalled and noted from the brain's reply, pending, failed and absent ones included, with the text agent path removed (R1, R2, R3, R6, R8).
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 1.1 | test | R1 | `tests/test_telegram_bot.py` | TGB-AC2, TGB-AC23, TGB-AC24, TGB-AC25, TGB-AC26, AC 1 | Add a fake brain (a `server.Handler` that keeps the requests and gives set replies) served with `serving` of `tests/test_brain_client.py`; `run` takes `brain: server.Handler \| None = None` and serves it for the command; the autouse fixture sets `HOME` to a short folder under `/tmp`. Every test that answered through `FakeClaude` or patched `bot.voice_agent` answers through the fake brain (`answering` and the `telegram.brain` import go); handlers signal with `threading.Event` awaited by `asyncio.to_thread`. The brain is given the text, `telegram-<account>`, `Source.TELEGRAM`, `wait_seconds` 60 and nothing earlier; a reply with a failure and model calls sends its text only; the typing sign shows while it waits. Remove the tests of TGB-AC27, TGB-AC28 and TGB-AC44 with `HeldExporter` and the imports only they used; `test_any_failure_is_apologised_for` goes, row 1.2 covers TGB-AC5. The spending test's first reply holds a model call whose cost passes the amount. Tests carry `AC 1` beside the spec ids | ✓ 2026-12-23 | |
| 1.2 | test | R2 | `tests/test_telegram_bot.py` | TGB-AC5, TGB-AC11, AC 2 | With no brain served, with a handler that raises `asyncio.CancelledError` and with a reply of `failed(text, "brain", kind)`, the account gets the reply's sentence and no cause, and the next question is answered; the log tests use a failed reply of the brain instead of `refused` and `APOLOGY`. Tests carry `AC 2` | ✓ 2026-12-23 | |
| 1.3 | test | R3 | `tests/test_telegram_bot.py` | JRN-AC3, JRN-AC20, JRN-AC21, TGB-AC42, AC 3 | One entry for each reply that is not pending, sent or not, with its model calls and its failure as stage `brain` and kind; none for a command, a photo or a stranger; none for a pending reply, sent or not; a handler that raises `asyncio.CancelledError` gives an entry that names the failure with no model call; a SIGTERM sent by the handler leaves the entry in the journal, and none for a pending reply. Tests carry `AC 3` | ✓ 2026-12-23 | |
| 1.4 | test | R6 | `tests/test_telegram_bot.py` | TGB-AC48, TGB-AC41, TGB-AC29, TGB-AC18, AC 6 | A pending reply's text reaches its chat and the result left with `outbox.send` to the request's conversation arrives, also in a second run of the bot; the result arrives although Telegram did not take the pending text; a SIGTERM sent by the handler lets the reply, pending or not or a failure's sentence, be sent before exit code 0; a second question of a chat is asked while the first's late result is still out. Tests carry `AC 6` | ✓ 2026-12-23 | |
| 1.5 | test | R1, R5 | `tests/test_telegram_bot.py` | TGB-AC45, AC 5 | With cases kept the fake Claude gets one request for an answered question, the check, and with `SPEAKER_CASE_DAYS=0` none. The test carries `AC 5` | ✓ 2026-12-23 | |
| 1.6 | test | R1 | `tests/test_telegram_bot.py` | AC 9 | `src/homespeaker/telegram/brain.py` under `REPO_ROOT` is absent or holds only white space. The test carries `AC 9` | ✓ 2026-12-23 | |
| 1.7 | test | R8 | `tests/test_unanswered_telegram.py` | CASE-AC24, CASE-AC7, CASE-AC17, CASE-AC19, CASE-AC20, AC 8 | The autouse fixture sets `HOME` to a short folder under `/tmp`; every test with an answer runs with the fake brain of `tests/test_telegram_bot.py`, and `SortingClaude` answers checks only. A failed reply of the brain, the reply for a brain that is not running included, is one case with its stage (`brain`, or the one for not reached) and kind and no check; the check of an answered question gets no tool and no earlier exchange; the line of an answered question says `tools: none`; a pending reply is no case, makes no check and leaves one line that says `pending`; the stop test sends SIGTERM from the handler, not from `claude.on_call`. Tests carry `AC 8` | ✓ 2026-12-23 | |
| 1.8 | test | R2 | `tests/test_brain_service.py` | BASK-AC14 | Serve `BrainService.handle` on `socket_path()` with `server.serve`, close the service while a caller of `ask` waits for a held run: the caller gets the reply of a brain that cannot be reached with a failure, and the outbox holds nothing of the run | ✓ 2026-12-23 | A stop of the brain that cuts short a waited-for run gives the caller the cannot-be-reached reply |
| 1.9 | test | R1 | `tests/test_stages.py` | HAND-AC3 | The hand-over test runs `voice-check` and `ask` only: two model requests, no brain request; remove the bot run, its settings and the imports of `tests.test_telegram_bot`, and rename the test | ✓ 2026-12-23 | `homespeaker ask` and `voice-check` offer no hand-over and ask no brain |
| 1.10 | test | R1 | `tests/test_tracing.py` | TRACE-AC1 | Remove the `voice_agent` part of `test_a_trace_says_where_its_question_came_from` and the import of `homespeaker.telegram.brain`; `tests/test_brain_records.py` proves that the bot's run says `telegram` | ✓ 2026-12-23 | The traces of `ask` and of an evaluation say where their question came from |
| 1.11 | code | R1, R2, R6 | `src/homespeaker/telegram/bot.py` | | Import `Incoming`, `Source` and `ask` from `homespeaker.brain.client` only; add `WAIT_SECONDS = 60.0`; `Chat.__init__(settings, journal, notes)` takes no brain; `answer` awaits `ask(Incoming(message.text or "", _conversation(message.chat_id), Source.TELEGRAM), wait_seconds=WAIT_SECONDS)` inside the chat lock and typing sign and sends `reply.text` as it is; `build` no longer calls `voice_agent`; no time limit and no failure sentence of its own | ✓ 2026-12-23 | |
| 1.12 | code | R3, R8 | `src/homespeaker/telegram/bot.py` | | Turn `reply.failure` (`.stage`, `.kind`) into `(stage, kind)` or `None`; record one journal entry unless `reply.pending`, also when sending failed; note the `Question` with `pending=reply.pending`, `answer=None` for a failed or pending reply, the failure pair and no `tool_calls` | ✓ 2026-12-23 | |
| 1.13 | remove | R1 | `src/homespeaker/telegram/brain.py` | | Delete the file (the bot's `Incoming`, `Reply`, `APOLOGY` and `voice_agent`); a step that cannot delete it leaves it empty | ✓ 2026-12-23 | |

### Phase 2: The alert counts the full cost

Goal: the spending alert and the start warning count and say what `homespeaker.costs` counts (R4).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 2.1 | test | R4 | `tests/test_telegram_watch.py` | ALR-AC12, TGB-AC9, ALR-AC2, ALR-AC7, AC 4 | Remove the import of `cost` and the ALR-AC11 test. `Home.spend` records `claude-sonnet-5-6` input tokens, 500,000 a dollar; the check's call of the ALR-AC7 test is 50,000 such tokens; the ALR-AC2 test uses that model and count and `homespeaker.costs.entries_cost`. New ALR-AC12 test: one `claude-haiku-5-5` call of 150,000 input tokens (90,000 cache reads, 20,000 five-minute and 10,000 one-hour cache writes), 10,000 output tokens and 1,000 web searches makes the alert `Claude has cost about $10.07 this month. That is past your $10 mark.` It carries `AC 4` | ✓ 2026-12-23 | |
| 2.2 | test | R4 | `tests/test_telegram_bot.py` | ALR-AC3 | The start warning of an unpriced model names it and says that the tokens of its calls count as costing nothing | ✓ 2026-12-23 | |
| 2.3 | code | R4 | `src/homespeaker/telegram/watch.py` | | `_check_spending` takes the month's cost from `homespeaker.costs.entries_cost`; remove `cost` and the import of `PRICES` | ✓ 2026-12-23 | |
| 2.4 | code | R4 | `src/homespeaker/telegram/bot.py` | | The start warning says that the tokens of its calls count as costing nothing; it still names `SPEAKER_LLM_MODEL` only | ✓ 2026-12-23 | |

### Phase 3: The service and the texts

Goal: the `telegram` service has only what the bot uses, and the guide, README and file comments are true (R5, R6, R7).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 3.1 | test | R5 | `tests/test_gateway_compose.py` | TGB-AC4, AC 5 | In both secrets tests `telegram` has exactly `TELEGRAM_BOT_TOKEN`, `ANTHROPIC_API_KEY` and `GITHUB_ISSUES_TOKEN`; its environment names no `SPEAKER_HOME_POSITION`, `PHOENIX_API_KEY` or `PHOENIX_URL`. Tests carry `AC 5` | ✓ 2026-12-23 | |
| 3.2 | test | R5 | `tests/test_gateway_compose.py` | TGB-AC46 | `telegram` and `brain` mount the same host folder under `${HOME}/` at `/home/gateway` joined with the parent of `client.SOCKET_PATH` | ✓ 2026-12-23 | The `telegram` service reaches the folder of the brain's socket |
| 3.3 | test | R6 | `tests/test_gateway_compose.py` | TGB-AC43 | The stop grace period of `telegram` is longer than `bot.WAIT_SECONDS`; the import of `agent` goes | ✓ 2026-12-23 | |
| 3.4 | test | R7 | `tests/test_gateway_compose.py` | TGB-AC47, ALR-AC13, AC 7 | The guide's part on the bot says that the smart agent has to run, links to `#the-smart-agent` and names `ENABLE_BRAIN=true`; no part says that the bot does not ask it; the bot's and the smart agent's cost paragraphs name web searches, cached tokens and long prompts as counted and say of none that it is left out. Tests carry `AC 7` | ✓ 2026-12-23 | |
| 3.5 | test | R5, R7 | `tests/test_trace_store.py` | TRC-AC11, TRC-AC19 | `telegram` has no `PHOENIX_URL` in its environment, and `brain` alone of the two is expected to have the `phoenix` address; the guide's Traces part gives the recreate commands of `gateway` and `brain` after the start command and none for `telegram` | ✓ 2026-12-23 | |
| 3.6 | code | R5 | `docker-compose.yml` | | In `telegram` remove the `PHOENIX_URL` line and the `PHOENIX_API_KEY` and `SPEAKER_HOME_POSITION` secrets, with the home position's comment; the mounts, profile, memory limit and no `depends_on` stay | ✓ 2026-12-23 | |
| 3.7 | chore | R6, R7 | `docker-compose.yml` | | Make the comments true: the `telegram` heading names the smart agent; `stop_grace_period` stays `300s` and its comment counts the 60-second wait under way and three queued behind it in one chat (240 seconds), leaving 60 to send and journal; the volume comments of `telegram` and `brain` say that the bot shares the journal, the outbox and the cases, not the timetable, and uses the brain's socket | ✓ 2026-12-23 | |
| 3.8 | chore | R7 | `.env.example` | | The comment on `PHOENIX_URL` names the host, the gateway and the smart agent, not the bot | ✓ 2026-12-23 | |
| 3.9 | docs | R7 | `docs/setup-guide.md` | | Part "The Telegram bot": the bot answers with the smart agent, which remembers the chat, sets reminders and researches; it has to run, with a link to "The smart agent" and `ENABLE_BRAIN=true` beside `ENABLE_TELEGRAM=true`; an answer longer than 60 seconds is announced and sent later; drop the sentence on `SPEAKER_HOME_POSITION` for the bot; `ANTHROPIC_API_KEY` is for the check of unanswered questions; keep the commands and words the tests assert. Both cost paragraphs (the bot's and the smart agent's): the alerts count every model call in the journal (speaker, bot, smart agent, checks), web searches, cached tokens at the prompt cache's prices and long prompts at their higher prices; `ask`, `eval` and `case-eval` stay uncounted; the voice gateway's paragraph on the sum stays. Part "The smart agent": the Telegram bot asks it. Part "Traces": remove the bot's recreate command and name only the gateway and the smart agent where the three are named | ✓ 2026-12-23 | |
| 3.10 | docs | R7 | `README.md` | | The description of `homespeaker telegram`, the "Smart agent" section and the `telegram` row of the table say that the bot answers with the smart agent and needs the `brain` profile | ✓ 2026-12-23 | |

### Phase 4: Issues name the smart agent's failures

Goal: three cases of one failure of the smart agent, or of not reaching it, open an issue that names that stage and kind (R9).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 4.1 | test | R9 | `tests/test_unanswered_issues.py` | ISS-AC5, AC 8 | New parametrized test: three cases of one stage and kind open one issue `Technical failure: <stage>, <kind>` whose text names both. Pairs: stage `brain` with `limit`, `NoAnswerError`, `NoPrice`, `anthropic.RateLimitError.__name__`, `anthropic.InternalServerError.__name__` and `anthropic.AuthenticationError.__name__`; stage `connection` with `FileNotFoundError`, `ConnectionRefusedError` and `ValidationError` (a brain that closes the connection with no reply). A second new test: three cases of `brain, limit` and three of `connection, ConnectionRefusedError` in one run open two issues, none of them `other`. Tests carry `AC 8` | ✓ 2026-12-23 | |
| 4.2 | code | R9 | `src/homespeaker/unanswered/cases.py` | | Add `brain` and `connection` to `STAGES`. Add to `KINDS`, in commented groups: of the smart agent `limit`, `busy`, `NoPrice`, `NoAnswerError`, `CancelledError`, `GraphRecursionError`, `OperationalError`; of its socket `ConnectionRefusedError`, `ConnectionResetError`, `PermissionError`, `ValidationError`; of the Claude SDK `AuthenticationError`, `PaymentRequiredError`, `PermissionDeniedError`, `NotFoundError`, `BadRequestError`, `ContentTooLargeError`, `RateLimitError`, `APITimeoutError`, `APIStatusError`, `InternalServerError`, `ServiceUnavailableError`, `GatewayTimeoutError`, `OverloadedError`. Keep every name already there (`BadRequest` is Telegram's, beside the SDK's `BadRequestError`). No test pins the lists' members: the made-up names of `tests/test_unanswered_issues.py` stay on neither | ✓ 2026-12-23 | |

## 3. Verification

- `make check`
- `uv run pytest tests/test_agent_evaluation.py tests/test_brain_client.py tests/test_brain_compose.py tests/test_brain_records.py tests/test_brain_service.py tests/test_costs.py tests/test_eval_sample.py tests/test_gateway_compose.py tests/test_gateway_follow_up.py tests/test_gateway_hand_over.py tests/test_gateway_tracing.py tests/test_gateway_turn.py tests/test_journal.py tests/test_readme.py tests/test_settings.py tests/test_setup.py tests/test_stack.py tests/test_stages.py tests/test_telegram_bot.py tests/test_telegram_watch.py tests/test_thermal_exporter.py tests/test_trace_store.py tests/test_tracing.py tests/test_unanswered_gateway.py tests/test_unanswered_hand_over.py tests/test_unanswered_issues.py tests/test_unanswered_notes.py tests/test_unanswered_store.py tests/test_unanswered_telegram.py tests/test_voice_check.py`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_telegram_bot.py` | `uv run pytest tests/test_agent_evaluation.py tests/test_brain_client.py tests/test_brain_compose.py tests/test_brain_records.py tests/test_brain_service.py tests/test_costs.py tests/test_eval_sample.py tests/test_gateway_compose.py tests/test_gateway_follow_up.py tests/test_gateway_hand_over.py tests/test_gateway_tracing.py tests/test_gateway_turn.py tests/test_journal.py tests/test_readme.py tests/test_settings.py tests/test_setup.py tests/test_stack.py tests/test_stages.py tests/test_telegram_bot.py tests/test_telegram_watch.py tests/test_thermal_exporter.py tests/test_trace_store.py tests/test_tracing.py tests/test_unanswered_gateway.py tests/test_unanswered_hand_over.py tests/test_unanswered_issues.py tests/test_unanswered_notes.py tests/test_unanswered_store.py tests/test_unanswered_telegram.py tests/test_voice_check.py` |
| AC 2 | `tests/test_telegram_bot.py` | `uv run pytest tests/test_agent_evaluation.py tests/test_brain_client.py tests/test_brain_compose.py tests/test_brain_records.py tests/test_brain_service.py tests/test_costs.py tests/test_eval_sample.py tests/test_gateway_compose.py tests/test_gateway_follow_up.py tests/test_gateway_hand_over.py tests/test_gateway_tracing.py tests/test_gateway_turn.py tests/test_journal.py tests/test_readme.py tests/test_settings.py tests/test_setup.py tests/test_stack.py tests/test_stages.py tests/test_telegram_bot.py tests/test_telegram_watch.py tests/test_thermal_exporter.py tests/test_trace_store.py tests/test_tracing.py tests/test_unanswered_gateway.py tests/test_unanswered_hand_over.py tests/test_unanswered_issues.py tests/test_unanswered_notes.py tests/test_unanswered_store.py tests/test_unanswered_telegram.py tests/test_voice_check.py` |
| AC 3 | `tests/test_telegram_bot.py` | `uv run pytest tests/test_agent_evaluation.py tests/test_brain_client.py tests/test_brain_compose.py tests/test_brain_records.py tests/test_brain_service.py tests/test_costs.py tests/test_eval_sample.py tests/test_gateway_compose.py tests/test_gateway_follow_up.py tests/test_gateway_hand_over.py tests/test_gateway_tracing.py tests/test_gateway_turn.py tests/test_journal.py tests/test_readme.py tests/test_settings.py tests/test_setup.py tests/test_stack.py tests/test_stages.py tests/test_telegram_bot.py tests/test_telegram_watch.py tests/test_thermal_exporter.py tests/test_trace_store.py tests/test_tracing.py tests/test_unanswered_gateway.py tests/test_unanswered_hand_over.py tests/test_unanswered_issues.py tests/test_unanswered_notes.py tests/test_unanswered_store.py tests/test_unanswered_telegram.py tests/test_voice_check.py` |
| AC 4 | `tests/test_telegram_watch.py` | `uv run pytest tests/test_agent_evaluation.py tests/test_brain_client.py tests/test_brain_compose.py tests/test_brain_records.py tests/test_brain_service.py tests/test_costs.py tests/test_eval_sample.py tests/test_gateway_compose.py tests/test_gateway_follow_up.py tests/test_gateway_hand_over.py tests/test_gateway_tracing.py tests/test_gateway_turn.py tests/test_journal.py tests/test_readme.py tests/test_settings.py tests/test_setup.py tests/test_stack.py tests/test_stages.py tests/test_telegram_bot.py tests/test_telegram_watch.py tests/test_thermal_exporter.py tests/test_trace_store.py tests/test_tracing.py tests/test_unanswered_gateway.py tests/test_unanswered_hand_over.py tests/test_unanswered_issues.py tests/test_unanswered_notes.py tests/test_unanswered_store.py tests/test_unanswered_telegram.py tests/test_voice_check.py` |
| AC 5 | `tests/test_gateway_compose.py` | `uv run pytest tests/test_agent_evaluation.py tests/test_brain_client.py tests/test_brain_compose.py tests/test_brain_records.py tests/test_brain_service.py tests/test_costs.py tests/test_eval_sample.py tests/test_gateway_compose.py tests/test_gateway_follow_up.py tests/test_gateway_hand_over.py tests/test_gateway_tracing.py tests/test_gateway_turn.py tests/test_journal.py tests/test_readme.py tests/test_settings.py tests/test_setup.py tests/test_stack.py tests/test_stages.py tests/test_telegram_bot.py tests/test_telegram_watch.py tests/test_thermal_exporter.py tests/test_trace_store.py tests/test_tracing.py tests/test_unanswered_gateway.py tests/test_unanswered_hand_over.py tests/test_unanswered_issues.py tests/test_unanswered_notes.py tests/test_unanswered_store.py tests/test_unanswered_telegram.py tests/test_voice_check.py` |
| AC 6 | `tests/test_telegram_bot.py` | `uv run pytest tests/test_agent_evaluation.py tests/test_brain_client.py tests/test_brain_compose.py tests/test_brain_records.py tests/test_brain_service.py tests/test_costs.py tests/test_eval_sample.py tests/test_gateway_compose.py tests/test_gateway_follow_up.py tests/test_gateway_hand_over.py tests/test_gateway_tracing.py tests/test_gateway_turn.py tests/test_journal.py tests/test_readme.py tests/test_settings.py tests/test_setup.py tests/test_stack.py tests/test_stages.py tests/test_telegram_bot.py tests/test_telegram_watch.py tests/test_thermal_exporter.py tests/test_trace_store.py tests/test_tracing.py tests/test_unanswered_gateway.py tests/test_unanswered_hand_over.py tests/test_unanswered_issues.py tests/test_unanswered_notes.py tests/test_unanswered_store.py tests/test_unanswered_telegram.py tests/test_voice_check.py` |
| AC 7 | `tests/test_gateway_compose.py` | `uv run pytest tests/test_agent_evaluation.py tests/test_brain_client.py tests/test_brain_compose.py tests/test_brain_records.py tests/test_brain_service.py tests/test_costs.py tests/test_eval_sample.py tests/test_gateway_compose.py tests/test_gateway_follow_up.py tests/test_gateway_hand_over.py tests/test_gateway_tracing.py tests/test_gateway_turn.py tests/test_journal.py tests/test_readme.py tests/test_settings.py tests/test_setup.py tests/test_stack.py tests/test_stages.py tests/test_telegram_bot.py tests/test_telegram_watch.py tests/test_thermal_exporter.py tests/test_trace_store.py tests/test_tracing.py tests/test_unanswered_gateway.py tests/test_unanswered_hand_over.py tests/test_unanswered_issues.py tests/test_unanswered_notes.py tests/test_unanswered_store.py tests/test_unanswered_telegram.py tests/test_voice_check.py` |
| AC 8 | `tests/test_unanswered_telegram.py` | `uv run pytest tests/test_agent_evaluation.py tests/test_brain_client.py tests/test_brain_compose.py tests/test_brain_records.py tests/test_brain_service.py tests/test_costs.py tests/test_eval_sample.py tests/test_gateway_compose.py tests/test_gateway_follow_up.py tests/test_gateway_hand_over.py tests/test_gateway_tracing.py tests/test_gateway_turn.py tests/test_journal.py tests/test_readme.py tests/test_settings.py tests/test_setup.py tests/test_stack.py tests/test_stages.py tests/test_telegram_bot.py tests/test_telegram_watch.py tests/test_thermal_exporter.py tests/test_trace_store.py tests/test_tracing.py tests/test_unanswered_gateway.py tests/test_unanswered_hand_over.py tests/test_unanswered_issues.py tests/test_unanswered_notes.py tests/test_unanswered_store.py tests/test_unanswered_telegram.py tests/test_voice_check.py` |
| AC 9 | `tests/test_telegram_bot.py` | `uv run pytest tests/test_agent_evaluation.py tests/test_brain_client.py tests/test_brain_compose.py tests/test_brain_records.py tests/test_brain_service.py tests/test_costs.py tests/test_eval_sample.py tests/test_gateway_compose.py tests/test_gateway_follow_up.py tests/test_gateway_hand_over.py tests/test_gateway_tracing.py tests/test_gateway_turn.py tests/test_journal.py tests/test_readme.py tests/test_settings.py tests/test_setup.py tests/test_stack.py tests/test_stages.py tests/test_telegram_bot.py tests/test_telegram_watch.py tests/test_thermal_exporter.py tests/test_trace_store.py tests/test_tracing.py tests/test_unanswered_gateway.py tests/test_unanswered_hand_over.py tests/test_unanswered_issues.py tests/test_unanswered_notes.py tests/test_unanswered_store.py tests/test_unanswered_telegram.py tests/test_voice_check.py` |

## 4. Docs to update

- `docs/setup-guide.md`: the bot's agent, its need for the smart agent, what the alerts count, the smart agent part and the services that get the Phoenix key
- `README.md`: what the bot answers with and that it needs the `brain` service
