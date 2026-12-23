# Review: telegram-smart-agent-2

## Findings

1. `src/homespeaker/unanswered/cases.py:56` blocking: wrong result and break of earlier behaviour in the GitHub issues about unanswered questions (criterion 8). The bot now hands on the brain's failure as it is (`src/homespeaker/telegram/bot.py:137`), with the stage `brain` or `connection` and kinds such as `limit`, `ConnectionRefusedError` or an SDK error name like `InternalServerError`. Neither stage is in `STAGES`, and those kinds are not in `KINDS`, so `named_failure` turns them into `other`. Repeated failures of bot questions then open one issue `Technical failure: other, other` (or `other, FileNotFoundError`) that merges unrelated causes. Before the change the same failures had the stage `agent` and, for the listed kinds, an issue of their own. No test follows a failure of the brain to its issue title; the tests of the bot stop at the stored case.
2. `src/homespeaker/telegram/bot.py:107` not blocking: the 60 seconds are enforced by the brain alone, and `ask` sets no limit of its own. A brain that is alive but never writes a reply (a paused container, a stuck process) keeps the typing sign and the chat's lock for good, so later texts of that chat are not answered.
3. `docker-compose.yml:389` not blocking: 300 seconds cover the wait under way and three queued behind it in one chat, as the comment says. Each queued text can now take the full 60 seconds, because it waits behind the first run in the brain. With five or more texts of one chat in the bot when it is stopped, it is killed before the later ones are answered, and Telegram does not give them to it again.

## Examined


1. `src/homespeaker/telegram/bot.py:107` the bot calls `ask` with the text, `telegram-<account>`, `Source.TELEGRAM` and `wait_seconds=WAIT_SECONDS`; the old module is gone and `src` imports nothing of it; `tests/test_telegram_bot.py:779` checks what the brain is given
2. `src/homespeaker/brain/client.py:70` an absent brain or a closed connection becomes a reply with a sentence and a failure; `tests/test_telegram_bot.py:350` covers no brain, a connection closed during the question and a failed run, each followed by an answered question
3. `src/homespeaker/telegram/bot.py:123` the bot journals only a reply that is not pending; `src/homespeaker/brain/service.py:417` journals pending, lost, stopped and terminal runs, and a stopped run's caller gets no reply with calls (`service.py:196`)
4. `src/homespeaker/telegram/watch.py:153` the alert adds up with `entries_cost` and the bot's `cost` is gone; `tests/test_telegram_watch.py:334` has cache reads, both cache writes, a long prompt and searches, and its expected amount matches the held prices
5. `docker-compose.yml:382` the service has three secrets, no home position and no Phoenix key or address, and mounts the socket folder (line 396); `tests/test_gateway_compose.py:231` and `tests/test_telegram_bot.py:850` hold this
6. `src/homespeaker/telegram/bot.py:38` the wait is 60 seconds and a pending reply's text is sent as it is; `tests/test_telegram_bot.py:903` gets the late result through the outbox, also after a restart; the grace period is 300 seconds (see finding 3)
7. `docs/setup-guide.md:149` the guide says the smart agent has to run and leads to the steps that start it; its cost paragraphs no longer leave out searches or cached tokens; `README.md:82` and `docs/specs/overview.spec.md:5` say the bot asks the brain
8. `src/homespeaker/unanswered/notes.py:63` a pending question writes only its line; a failed reply is a case with its stage and kind (`tests/test_unanswered_telegram.py:127`); what the issues make of that stage and kind is finding 1
9. `tests/test_telegram_bot.py:867` the test asks that `src/homespeaker/telegram/brain.py` be absent or empty, and a file search finds no such file
