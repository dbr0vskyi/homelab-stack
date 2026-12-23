---
task: telegram-smart-agent-2
complexity: complex
status: planned
specs: [docs/specs/telegram-bot.spec.md, docs/specs/brain-client.spec.md, docs/specs/question-journal.spec.md, docs/specs/owner-alerts.spec.md, docs/specs/question-cases.spec.md, docs/specs/voice-hand-over.spec.md, docs/specs/trace-store.spec.md, docs/specs/agent-traces.spec.md, docs/specs/overview.spec.md, docs/specs/brain-records.spec.md, docs/specs/brain-service.spec.md]
---

# Plan: the Telegram bot asks the smart agent

## 0. Hand-off

- Triage note: `docs/tasks/telegram-smart-agent-2.triage.md`; discovery hand-off: `docs/tasks/telegram-smart-agent-2.handoff.md`
- Why this design: the bot calls `homespeaker.brain.client.ask` itself, so it needs no interface of its own, and tests replace the brain where the task says, at its socket. The brain's reply already holds the sentence to show, its model calls and `pending`, so the bot only sends, journals and notes it.
- Files opened beyond the reading list: `tests/test_unanswered_telegram.py` and `tests/conftest.py` (who uses the bot tests' `run`, and where `HOME` points), `tests/test_brain_client.py`, `tests/test_brain_service.py` and `tests/test_brain_records.py` (the socket helper, where BASK-AC14 is proved, what proves TRACE-AC1), `config/gateway/Dockerfile` and `src/homespeaker/brain/server.py` (who may open the socket), `docs/specs/agent-traces.spec.md`, `docs/specs/ability-issues.spec.md` (ISS-B8) and `docs/adr/journal-as-files-in-the-shared-data-folder.adr.md`.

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
- U6: the closed lists are not changed. ISS-B8 already names such a stage or kind `other`, the case and the owner's message about cases hold the real words, and no criterion asks for more.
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

## 2. Phases

### Phase 1: The bot asks the brain

Goal: a text of an approved account is answered, journalled and noted from the brain's reply, pending, failed and absent ones included, with the text agent path removed (R1, R2, R3, R6, R8).
Weight: heavy (many-tests)

### Phase 2: The alert counts the full cost

Goal: the spending alert and the start warning count and say what `homespeaker.costs` counts (R4).
Weight: light

### Phase 3: The service and the texts

Goal: the `telegram` service has only what the bot uses, and the guide, README and file comments are true (R5, R6, R7).
Weight: light

## 3. Verification

- `make check`

## 4. Docs to update

- `docs/setup-guide.md`: the bot's agent, its need for the smart agent, what the alerts count, the smart agent part and the services that get the Phoenix key
- `README.md`: what the bot answers with and that it needs the `brain` service
