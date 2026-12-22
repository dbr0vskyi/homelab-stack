# Hand-off: telegram-bot-delivery

## Problem

One outbox message that Telegram refuses for good stays first and holds back every later one, and a stop of the `telegram` service kills an answer after Docker's default 10 seconds. The specs now have the outbox delete a refused message and hold back only the chat of a message that waits, and have the bot send an answer under way before it stops, with the service leaving time for that.

## Gaps closed

- G1: `docs/specs/outbox.spec.md` (OUT-B10, OUT-B12; OUT-AC10 to OUT-AC12, OUT-AC14) and `docs/specs/telegram-bot.spec.md` (TGB-B11, TGB-AC17); which answers refuse for good rests on `docs/research/telegram-send-refusals.rsrch.md`
- G2: `docs/specs/outbox.spec.md` (OUT-B6, OUT-B9, OUT-B13, OUT-B7; TGB-AC16, OUT-AC6, OUT-AC9, OUT-AC15)
- G3: `docs/specs/outbox.spec.md` (OUT-B11, OUT-AC13); that no log line holds the words or an account number is TGB-B12 and TGB-AC31, unchanged
- G4: `docs/specs/telegram-bot.spec.md` (TGB-B39, TGB-B40; TGB-AC41, TGB-AC43)
- G5: `docs/specs/telegram-bot.spec.md` (TGB-B39, TGB-B41; TGB-AC41, TGB-AC42) for answers and their journal entry, `docs/specs/outbox.spec.md` (OUT-B7) for a message being sent at a stop; rests on `docs/research/telegram-polling-across-restarts.rsrch.md` (F6)
- G6: `docs/specs/question-journal.spec.md` (JRN-AC8, proving JRN-B7, which is unchanged)
- G7: no document changed: covered by TGB-B15 and TGB-AC38 (`docs/specs/telegram-bot.spec.md`), which stop the listing at the 100 oldest waiting updates
- G8: no document changed: covered by TGB-B37 and TGB-AC39 (`docs/specs/telegram-bot.spec.md`), which have the listing say that accounts may be missing
- G9: no document changed: covered by TGB-B38 and TGB-AC40 (`docs/specs/telegram-bot.spec.md`), which leave every waiting message at Telegram

## Uncertainties closed

- U1: Assumed: default a). No time limit for a whole answer is added. The grace period covers the silence limits of every try of every model call of one turn, 180 seconds with the limits as they are, and the test works it out from them (TGB-B40, TGB-AC43). If wrong: a stop or update of the stack waits minutes for a slow answer, a rare answer is still cut off, and a shorter limit later changes the service, its test and maybe the agent
- U2: Answered: yes, unless killed first. The library's stop waits for the handlers before `post_stop` (`docs/research/telegram-polling-across-restarts.rsrch.md`, F6), and a handler sends the reply, then records the journal entry (`src/homespeaker/telegram/bot.py`, lines 77-96 and 186-194). So the service needs a longer grace period and the program no new stop code. Read, not run
- U3: Assumed: a refusal for good is Telegram's error code 400 or 403, and every other failure, a revoked token (401) and an unknown answer among them, keeps the message (OUT-B10, OUT-B12; what the codes mean is in `docs/research/telegram-send-refusals.rsrch.md`, F2 and F5). If wrong: a message that Telegram would take later is deleted and cannot be recovered (a 400 or 403 that passes), or one that can never be sent waits and holds back the later ones of its chat (another code)

## Changed documents

- `docs/specs/outbox.spec.md`: OUT-B6, OUT-B7, OUT-B9 rewritten; OUT-B10 to OUT-B13 new; TGB-AC16, OUT-AC6, OUT-AC7, OUT-AC9 rewritten; OUT-AC10 to OUT-AC15 new; one row under Depends on changed, one under Does not own new
- `docs/specs/telegram-bot.spec.md`: TGB-B11 and TGB-AC17 rewritten; TGB-B39 to TGB-B41, TGB-AC41 to TGB-AC43 new; rows under Depends on
- `docs/specs/question-journal.spec.md`: JRN-AC8 new
- `docs/research/telegram-send-refusals.rsrch.md`: new
- `docs/research/telegram-polling-across-restarts.rsrch.md`: F6 and conclusion 6 new, the open question on SIGTERM removed

## Decisions

- U1: default taken a

## Inferred behaviours

- OUT-B12 (a revoked token and an unknown answer keep the message): read `src/homespeaker/telegram/bot.py` (151-159); `docs/research/telegram-send-refusals.rsrch.md` (F5). The task names no network, a rate limit and a server error only
- OUT-B10 (a refused later part deletes the whole message): triage A4; read `src/homespeaker/telegram/bot.py` (143-148)
- OUT-B7 (a message whose sending a stop cuts short is sent whole again): read `src/homespeaker/telegram/bot.py` (135-148, 186-189), `src/homespeaker/outbox.py` (52-61)
- TGB-B39 (the exit code 0 in its scenario and TGB-AC41): read `src/homespeaker/telegram/bot.py` (186-213); tested `tests/test_telegram_bot.py` (122-127, 210)
- TGB-B41 (the journal entry of an answer under way is added before the bot ends): read `src/homespeaker/telegram/bot.py` (77-96, 186-194); `docs/research/telegram-polling-across-restarts.rsrch.md` (F6). Gap G5

## Open questions

- None

## Left to the plan

- Whether a wait that a rate limit names is honoured for that chat or for all chats, given TGB-B11's one minute (U4)
- Whether an outbox file that cannot be read or removed, an operating system error, still stops the whole delivery pass; a refused message that cannot be removed would be refused and warned about at every try (U5)
- The library's `BadRequest` is a kind of its `NetworkError`, so a catch of network errors has to take it first (`docs/research/telegram-send-refusals.rsrch.md`, F5)
- The delivery now sleeps 30 seconds after any failure, which holds up new messages of other chats (`src/homespeaker/telegram/bot.py`, 151-159); OUT-B13 asks that one for another chat arrives before the next try of the failed one
- The 180 seconds of TGB-B40 are a floor that counts the silence of the tries only: the client also waits between the two tries, as long as a `retry-after` header says (anthropic 2.24.0, `_base_client.py`, read through a summarizing web fetch), a round runs its tool calls one after another with no cap (a tram download has 30 seconds, TRAM-B34), and sending the reply takes time. The plan picks the margin
- A stop also waits for the questions queued behind one under way, in turn; the grace period does not cover them (triage A3, TGB-B30)
- A trace still being sent at a stop is not awaited by the library (`src/homespeaker/telegram/brain.py`, 59-64; triage A3)
- An alert whose sending a stop cuts short may be sent again, as its state is saved after the sending (`src/homespeaker/telegram/watch.py`, 96-140)
- A stop while the bot waits for Telegram at its start (TGB-B21), or during the wait before an outbox retry, was not read
- A message for an approved account that never wrote to the bot cannot be sent (`docs/research/telegram-send-refusals.rsrch.md`, F3). No source read names the answer's code; if it is 400 or 403, the message is deleted at the first try
- After the upgrade, a refused message that holds back the queue now is deleted at the first try, and those behind it are sent
- The tests' fake Telegram fails sends by count and not by chat, and answers no 403 (`tests/test_telegram_bot.py`, 128-136), so OUT-AC10 to OUT-AC15 need a fake that does both; the test of OUT-AC6 uses two messages of one chat (470-480)
- TGB-B38's first scenario, a listed text answered when the bot starts, has no test that lists and then starts the bot, and the cap of 100 in the tests is the fake's own (`tests/test_telegram_bot.py`, 114-121). Criterion 7 leaves the listing to the review
- `--list-accounts` names the sender of every waiting update of whatever kind; edits and other kinds can wait from before the first request for `message` only (`docs/research/telegram-polling-across-restarts.rsrch.md`, F5)

## Reach

- `src/homespeaker/outbox.py` (lines 35-61): leaves and lists the messages the delivery works on
- `src/homespeaker/telegram/watch.py` (lines 87-94, 96-140): the alerts send with the same bot; their retry is TGB-B11 and is unchanged
- `src/homespeaker/telegram/brain.py` (lines 52-71): the answer that a stop waits for, and its trace
- `src/homespeaker/agent.py` (lines 32-36, 52-62, 104-158): the limits that the grace period is worked out from
- `src/homespeaker/cli.py` (lines 215-229): starts the bot and the listing
- `src/homespeaker/gateway/service.py` (lines 196-200): closing waits for a held journal write, so a test releases it first
- `tests/fake_device.py` (lines 295-369): the gateway rig for the test of JRN-AC8

## Reading list

- `docs/specs/outbox.spec.md` (TGB-B18, OUT-B6 to OUT-B13, TGB-AC16, OUT-AC6 to OUT-AC15): the delivery rules the plan implements
- `docs/specs/telegram-bot.spec.md` (TGB-B11, TGB-B12, TGB-B39 to TGB-B41, TGB-AC17, TGB-AC31, TGB-AC41 to TGB-AC43, TGB-B15, TGB-B37, TGB-B38): retry, stop and listing
- `docs/specs/question-journal.spec.md` (JRN-B7, JRN-AC8): the criterion of the gateway's test
- `docs/research/telegram-send-refusals.rsrch.md` (F2, F5): what 400 and 403 mean and how the library raises them
- `docs/research/telegram-polling-across-restarts.rsrch.md` (F3, F6): what a stop waits for
- `docs/tasks/telegram-bot-delivery.triage.md` (acceptance criteria, A1 to A4): the criteria and assumptions
- `docs/tasks/telegram-bot.review.md` (findings 1 to 4): the open points behind criteria 4 to 7
- `src/homespeaker/telegram/bot.py` (lines 77-96, 135-159, 173-213, 216-246): answers, delivery, stop and listing
- `src/homespeaker/outbox.py` (lines 35-61): leaving and reading messages
- `src/homespeaker/agent.py` (lines 32-36): the limits
- `docker-compose.yml` (lines 269-270, 295-331): the gateway's grace period and the `telegram` service
- `tests/test_telegram_bot.py` (lines 64-141, 435-512, 741-768, 797-816): the fake Telegram and the outbox, journal and log tests
- `tests/test_gateway_compose.py` (lines 136-181): the service tests
- `tests/test_journal.py` (lines 1, 135-204): the docstring to correct and the spoken-turn tests
- `tests/test_outbox.py` (line 1): the docstring to correct
- `tests/test_telegram_watch.py` (line 1): the docstring to correct
- `tests/fake_device.py` (lines 240-369): the gateway rig
- `src/homespeaker/gateway/turn.py` (lines 187-215): the gateway's journal write
- `src/homespeaker/gateway/service.py` (lines 196-224): where a turn's write runs apart from the next turn
