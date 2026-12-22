# Review: telegram-bot-delivery

## Findings

1. `src/homespeaker/outbox.py:5` not blocking: the module's docstring says a message "is removed once Telegram has taken it", and `waiting` (line 53) says "Delete a file once it is sent". The bot now also deletes a message that Telegram refuses for good (OUT-B10), so the text is incomplete.
2. `docker-compose.yml:325` not blocking: 300s covers the 180 seconds of silence of one turn, but it is not a limit on an answer. The installed Claude SDK waits as long as a `retry-after` header asks between the two tries, tool runs add their own time, and the stop also waits for the questions queued behind the one under way. In those cases the container can be killed before the answer is sent and journalled, although TGB-B39 and TGB-B41 state both without a limit.
3. `docs/specs/outbox.spec.md:113` not blocking: no test shows the second scenario of OUT-B7 (the bot is restarted after one part was sent). The test of OUT-AC7 covers only the next try within one run.

## Examined


1. `src/homespeaker/telegram/bot.py:162` `Forbidden`, `BadRequest` and `ChatMigrated` delete the file with one warning and the loop goes on to the later messages; `tests/test_telegram_bot.py:591` and `:616` show this for 400, 403 and a refused middle part.
2. `src/homespeaker/telegram/bot.py:155` any other `TelegramError` keeps the file and holds only that account for 30 seconds, so later messages of the chat are skipped and other chats are sent; the installed library maps 401, 429, 500 and no connection to errors outside the three refusals; `tests/test_telegram_bot.py:637`, `:652` and `:502` show it.
3. `src/homespeaker/telegram/bot.py:164` the warning holds only the fixed sentence and the error's type name; `tests/test_telegram_bot.py:608` checks for one warning, the kind, and no message word or account number.
4. `docker-compose.yml:325` the `telegram` service has `stop_grace_period: 300s`; `tests/test_gateway_compose.py:188` requires at least the product of the agent's silence limit, tries and model calls (180s); the installed library's `Application.stop` waits for the handlers' tasks, and `tests/test_telegram_bot.py:696` and `:714` show an answer and an apology sent and journalled after SIGTERM. Finding 2 names what the period does not cover.
5. `tests/test_journal.py:1` the three first lines name `question-journal.spec.md`, `outbox.spec.md` (`tests/test_outbox.py:1`) and `owner-alerts.spec.md` (`tests/test_telegram_watch.py:1`).
6. `tests/test_journal.py:136` the journal write is held in its thread, the second spoken turn must end and send its answer while no write has returned; `src/homespeaker/gateway/turn.py:198` runs the write with `asyncio.to_thread`.
7. `src/homespeaker/telegram/bot.py:251` one `get_updates` with no offset and no limit reads at most the 100 oldest and confirms none; line 264 prints the warning when 100 came back; `tests/test_telegram_bot.py:389`, `:404`, `:420` and `:428` show the limit, the warning, that all 101 stay and that a listed text is still answered.
