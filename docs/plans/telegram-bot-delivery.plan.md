---
task: telegram-bot-delivery
complexity: simple
status: completed
specs: [docs/specs/outbox.spec.md, docs/specs/telegram-bot.spec.md, docs/specs/question-journal.spec.md, docs/specs/owner-alerts.spec.md, docs/specs/text-agent.spec.md]
---

# Plan: a refused message holds up no other, and the bot's open review points

## 0. Hand-off

- Triage note: `docs/tasks/telegram-bot-delivery.triage.md`; discovery hand-off: `docs/tasks/telegram-bot-delivery.handoff.md`
- Specs read: `docs/specs/outbox.spec.md`, `docs/specs/telegram-bot.spec.md`, `docs/specs/question-journal.spec.md`
- Why this design: the delivery handles each failed send where it happens, so a refusal deletes one message and any other failure puts only that chat on hold until its next try. A stop needs no new program code, as the library already waits for the answers under way, so the service gets a longer grace period.
- Opened beside the reading list: `src/homespeaker/telegram/brain.py` (a Reach item), `tempergraph.commands.json`, `Makefile` and `pyproject.toml` (commands), `docs/adr/telegram-bot-with-python-telegram-bot.adr.md` (linked decision), `docs/setup-guide.md` (it says nothing about a stop or the outbox, so it stays true), `tests/test_stack.py` (it reads `docker-compose.yml`, so the first verification command runs it).
- The grace period is `300s`. The 180 seconds of TGB-B40 are its floor; the 120 seconds above it leave room for a wait between two tries of a model call, a tool's download and the sending of the reply.

What the triage note and the hand-off leave to the plan:

- U4, a wait that a rate limit names: it is not read. A rate limit is a failure for the moment like any other, so the chat whose send it answered waits the fixed 30 seconds and the other chats go on. This keeps the tries at most one minute apart (R3).
- U5, an outbox file that cannot be read or removed: no change, so no requirement. No spec states a behaviour for it, and the chat of an unreadable file is unknown. An operating system error still ends the pass and the next one starts 30 seconds later, so such a file is not sent or warned about every second. The warning that a refused message is dropped is written only after its file is removed (row 1.2).
- `BadRequest` is a `NetworkError`: the refusals are caught first (row 1.2).
- The 30 second sleep after any failure that holds up other chats: replaced by a hold for the failed chat (R3, row 1.2).
- The margin above 180 seconds: R5, row 2.3.
- Questions queued behind one under way, and a trace still being sent at a stop: no requirement (triage A3, TGB-B30).
- An alert whose sending a stop cuts short: no requirement, as owner alerts are out of scope.
- A stop while the bot waits for Telegram at its start: no question is under way then, so no requirement. A stop during the wait before a retry: the bot cancels the delivery task as it does now, and the file stays.
- A message for an account that never wrote: OUT-B10 decides by the code Telegram answers with; no further row (R1, R3).
- A refused message that holds back the queue at the upgrade: deleted at its first try by R1; no further row.
- The fake Telegram fails sends by count only: row 1.1.
- TGB-B38's first scenario has no test: row 2.2. The cap of 100 in the tests stands for Telegram's own, so no row.
- `--list-accounts` names the sender of every waiting update: no change. TGB-B15 asks that each account that sent a message is listed, which holds (R8).

Reach: `src/homespeaker/outbox.py`, `src/homespeaker/telegram/watch.py`, `src/homespeaker/telegram/brain.py`, `src/homespeaker/agent.py` and `src/homespeaker/cli.py` stay as they are. Row 2.1 reads the agent's limits. Row 3.1 uses the rig of `tests/fake_device.py` and releases the held write before the gateway closes.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | A message of the outbox of which Telegram refuses any part for good, with the error code 400 or 403, is deleted whole with one warning, no later part of it is sent, and the messages left after it, for the same chat and for others, are sent | OUT-B10, OUT-AC10, OUT-AC11, OUT-AC12 |
| R2 | AC 3 | The warning for a refused message names the type of Telegram's error and holds no word of the message and no account number | OUT-B11, OUT-AC13, TGB-B12 |
| R3 | AC 2 | A message that cannot be sent for the moment stays, holds back the later ones of its chat only, and is tried again 30 seconds later; messages of other chats are sent meanwhile, also one left during that wait, and a partly sent message is sent whole again | OUT-B12, OUT-B6, OUT-B9, OUT-B13, OUT-B7, TGB-B11, OUT-AC6, OUT-AC7, OUT-AC9, OUT-AC14, OUT-AC15, TGB-AC16, TGB-AC17 |
| R4 | AC 4 | On SIGTERM while a question is being answered, the answer or the apology is sent and the journal entry is added before the bot ends with code 0 | TGB-B39, TGB-B41, TGB-AC41, TGB-AC42 |
| R5 | AC 4 | The `telegram` service has a stop grace period of 300 seconds, and a test holds it at or above the silence limit of a try times the tries of a call times the most model calls of a turn | TGB-B40, TGB-AC43 |
| R6 | AC 5 | The first lines of the tests of the journal, the outbox and the alerts name `question-journal.spec.md`, `outbox.spec.md` and `owner-alerts.spec.md` | JRN-B1, OUT-B1, TGB-B7 |
| R7 | AC 6 | A test shows that the next spoken turn is answered while the gateway's journal write is still held | JRN-B7, JRN-AC8 |
| R8 | AC 7 | `--list-accounts` reads at most the 100 oldest waiting messages, takes none away and says when its list may miss accounts | TGB-B15, TGB-B37, TGB-B38, TGB-AC38, TGB-AC39, TGB-AC40 |

## 2. Phases

### Phase 1: Delivery of the outbox

Goal: a refused message is dropped, and a waiting one holds up only its own chat.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 1.1 | test | R1, R2, R3 | `tests/test_telegram_bot.py` | OUT-AC10, OUT-AC11, OUT-AC12, OUT-AC13, OUT-AC14, OUT-AC15, OUT-AC6 | `FakeTelegram` gets `answer_for(chat, text)`, by default `None`, asked at each `sendMessage`, and `attempts`, the chat and text of each `sendMessage` whether taken or not (`sent` still holds the taken ones only). A code of 0 raises `NetworkError`; another code is returned as the status and as `error_code` with `ok` false, and 429 also holds `parameters` with `retry_after` 5. New tests, each comment naming its OUT ids and the task's `AC 1`, `AC 2` or `AC 3`: (a) for 400 and for 403, a refused message for the owner, then one for 1002 and one for the owner: the refused one is tried once and is gone, both others arrive, exactly one warning names `BadRequest` or `Forbidden`, and at INFO or higher no line holds a message's words or an account number; (b) a refusal of the second part of a two-part message: each part is tried once, the file is gone and a later message arrives; (c) for 0, 429, 500 and 401 on the owner's chat: the owner's message stays in the outbox and one for 1002 arrives; (d) with `_OUTBOX_SECONDS` at 0.01 and `_RETRY_SECONDS` unchanged, the failed send to the owner leaves a message for 1002: it arrives and the owner's was tried once. The test of OUT-AC6 uses a message with no conversation and one that names the owner's: with the first send failing once both arrive in order, and with the first always failing neither arrives and the second is never tried. Every test that sets `_RETRY_SECONDS` to 0.01 to see a second try also sets `_OUTBOX_SECONDS` to 0.01, as the loop now wakes at that pace | ✓ 2026-12-22 |
| 1.2 | code | R1, R2, R3 | `src/homespeaker/telegram/bot.py` | | `deliver(settings, bot, held)`, where `held: dict[int, float]` gives for a chat's account number the event loop's time of its next try. Take `began = loop.time()` once per pass. A message for no approved chat is warned about and deleted as now. A message whose account has `held.get(account, began) > began` is skipped, so the later ones of that chat are skipped too. Send all parts in a `try`: first `except (Forbidden, BadRequest, ChatMigrated)` (`ChatMigrated` is how the library raises a 400 that names a new chat) unlinks the file, then logs one warning that Telegram refused a message of the outbox, which is dropped, with `type(error).__name__`; then `except TelegramError` sets `held[account] = loop.time() + _RETRY_SECONDS` and logs `A message is not delivered yet:` with the type name; else unlink. The loop goes on to the next message in every case. `_deliver_always` owns `held`, sleeps `_OUTBOX_SECONDS` after each pass, and catches `OSError` only, after which it logs as now and sleeps `_RETRY_SECONDS`. Update the two docstrings. No test calls `deliver` or pins its signature | ✓ 2026-12-22 |
| 1.3 | docs | R1, R3 | `docs/research/telegram-send-refusals.rsrch.md` | | Rewrite F6 to say what the bot does: `deliver` deletes a message refused with `Forbidden`, `BadRequest` or `ChatMigrated` and keeps one that fails otherwise, holding its chat for 30 seconds. Name the functions in place of line numbers, for the code and for the test | ✓ 2026-12-22 |

### Phase 2: A stop of the bot

Goal: a stop leaves time for an answer under way, and the listing is pinned by a test that starts the bot after it.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 2.1 | test | R5 | `tests/test_gateway_compose.py` | TGB-AC43 | New test, commented `TGB-AC43, AC 4`: `stop_grace_period` of the `telegram` service is a number of seconds ending in `s`, at least `agent.TRY_TIMEOUT_SECONDS * (agent.MAX_RETRIES + 1) * (agent.MAX_TOOL_ROUNDS + 1)` | ✓ 2026-12-22 | |
| 2.2 | test | R4, R8 | `tests/test_telegram_bot.py` | TGB-AC41, TGB-AC42, TGB-AC40 | New tests. `TGB-AC41, AC 4`: a brain sends SIGTERM to its own process, waits 0.3 seconds and replies: the reply is sent and the run returns 0; a second case with the real agent and a refused model call, where `FakeClaude.on_call` sends the signal and waits, ends with the apology sent. `TGB-AC42, AC 4`: after such a run the journal holds that question's one entry. `TGB-AC40, AC 7`: `--list-accounts` with a text waiting, then a run of the bot on the same `FakeTelegram`: the text is answered. Add `AC 7` to the comments of the tests of TGB-AC38 and TGB-AC39 | ✓ 2026-12-22 | The stop waits for an answer under way (TGB-B39, TGB-B41) and the listing holds TGB-B15, TGB-B37 and TGB-B38; both hold at the base commit |
| 2.3 | code | R4, R5 | `docker-compose.yml` | | Add `stop_grace_period: 300s` to the `telegram` service, with a comment: time to send an answer under way and journal it, above the 180 seconds of silence that the model calls of one turn may take | ✓ 2026-12-22 | |
| 2.4 | docs | R4, R8 | `docs/research/telegram-polling-across-restarts.rsrch.md` | | In F5 and F6 name the functions of `bot.py` (`list_accounts`; `Chat.answer` and the `stop` function in `build`) in place of line numbers. In F6 replace the sentence that says it was read and not run: it was read in the library and run with the stand-in Telegram of the bot's tests | ✓ 2026-12-22 | |

### Phase 3: The tests named by the review

Goal: the three test files name their specs, and the gateway's journal write is held by a test.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 3.1 | test | R6, R7 | `tests/test_journal.py` | JRN-AC8 | The first line names `question-journal.spec.md`. New test, commented `JRN-AC8, AC 6`, with the `gateway` rig and two answers: `Journal.record` is replaced by one that sets a `writing` event and then waits up to 10 seconds on a `release` event, noting what the wait returned. Ask, wait for the turn to end and for `writing`, ask again, wait for the second turn to end: the second answer's audio was sent and no write has returned. Set `release` in a `finally` inside the rig's block; after it both writes returned `True` | ✓ 2026-12-22 | The gateway's journal write stays apart from the next turn (JRN-B7), which holds at the base commit |
| 3.2 | test | R6 | `tests/test_outbox.py` | AC 5 | The first line names `outbox.spec.md`. New test, commented `AC 5`: the first line of `test_journal.py`, of `test_outbox.py` and of `test_telegram_watch.py`, each read from the folder of this file, holds `question-journal.spec.md`, `outbox.spec.md` and `owner-alerts.spec.md` in turn | ✓ 2026-12-22 | |
| 3.3 | chore | R6 | `tests/test_telegram_watch.py` | | The first line names `owner-alerts.spec.md` in place of `telegram-bot.spec.md` | ✓ 2026-12-22 | |

## 3. Verification

- `uv run pytest tests/test_telegram_bot.py tests/test_gateway_compose.py tests/test_stack.py`
- `uv run pytest tests/test_journal.py tests/test_outbox.py tests/test_telegram_watch.py`
- `make check`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_telegram_bot.py` | `uv run pytest tests/test_telegram_bot.py tests/test_gateway_compose.py tests/test_stack.py` |
| AC 2 | `tests/test_telegram_bot.py` | `uv run pytest tests/test_telegram_bot.py tests/test_gateway_compose.py tests/test_stack.py` |
| AC 3 | `tests/test_telegram_bot.py` | `uv run pytest tests/test_telegram_bot.py tests/test_gateway_compose.py tests/test_stack.py` |
| AC 4 | `tests/test_gateway_compose.py` | `uv run pytest tests/test_telegram_bot.py tests/test_gateway_compose.py tests/test_stack.py` |
| AC 5 | `tests/test_outbox.py` | `uv run pytest tests/test_journal.py tests/test_outbox.py tests/test_telegram_watch.py` |
| AC 6 | `tests/test_journal.py` | `uv run pytest tests/test_journal.py tests/test_outbox.py tests/test_telegram_watch.py` |
| AC 7 | `tests/test_telegram_bot.py` | `uv run pytest tests/test_telegram_bot.py tests/test_gateway_compose.py tests/test_stack.py` |

## 4. Docs to update

- `docs/research/telegram-send-refusals.rsrch.md`: F6 says that the bot treats every failure alike
- `docs/research/telegram-polling-across-restarts.rsrch.md`: the line ranges of `bot.py` in F5 and F6 move, and F6 says that the stop was not run
