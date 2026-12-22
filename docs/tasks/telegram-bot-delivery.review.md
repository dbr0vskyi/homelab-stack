# Review: telegram-bot-delivery

## Findings

1. `src/homespeaker/outbox.py:5` not blocking: the module docstring says a message is removed once Telegram has taken it, but the bot now also deletes one that Telegram refuses for good
2. `docker-compose.yml:325` not blocking: 300s does not bound every answer. The 15 seconds of the agent is a limit on silence, not on a whole try, the Claude SDK waits as long as a `retry-after` header asks before its retry, tool time comes on top, and the stop also waits for the questions queued behind the one under way. In such a case the container is killed before the answer is sent
3. `docs/specs/outbox.spec.md:113` not blocking: no test restarts the bot after one part of a long message was sent, which is the second example of OUT-B7. The test of OUT-AC7 retries within one run only
4. `src/homespeaker/telegram/bot.py:162` not blocking: no test makes Telegram answer with `migrate_to_chat_id`, so dropping a message on `ChatMigrated` is not shown by any test

## Examined


1. `src/homespeaker/telegram/bot.py:162` `Forbidden`, `BadRequest` and `ChatMigrated` delete the file with one warning and the loop goes on to the later messages; the tests are at `tests/test_telegram_bot.py:524` (codes 400 and 403) and `tests/test_telegram_bot.py:548` (a refused part)
2. `src/homespeaker/telegram/bot.py:168` any other `TelegramError` keeps the file and holds its chat, and `src/homespeaker/telegram/bot.py:155` skips that chat only, so its order is kept and other chats are served; the tests are at `tests/test_telegram_bot.py:569` (no connection, 429, 500, 401), `tests/test_telegram_bot.py:584` (a message left while another chat waits) and `tests/test_telegram_bot.py:502` (order within one chat)
3. `src/homespeaker/telegram/bot.py:164` the warning for a refusal holds only the name of the error's type; the assertions on the kind, the words and the account numbers are at `tests/test_telegram_bot.py:540`
4. `docker-compose.yml:325` `stop_grace_period: 300s` on the `telegram` service; `tests/test_gateway_compose.py:185` holds it to at least the silence limit times the tries times the model calls, as `src/homespeaker/agent.py` sets them; the SIGTERM tests are at `tests/test_telegram_bot.py:900` and `tests/test_telegram_bot.py:918`
5. `tests/test_outbox.py:1` the first line names `outbox.spec.md`; `tests/test_journal.py:1` names `question-journal.spec.md` and `tests/test_telegram_watch.py:1` names `owner-alerts.spec.md`; the test of this is at `tests/test_outbox.py:18`
6. `tests/test_journal.py:136` the journal write is held, the second spoken turn's audio is asserted while no write has returned; the write runs in a thread at `src/homespeaker/gateway/turn.py:198`
7. `src/homespeaker/telegram/bot.py:251` one `get_updates` call with no offset and no limit, so nothing is confirmed, and `src/homespeaker/telegram/bot.py:264` says the list may miss accounts when 100 updates came; the tests are at `tests/test_telegram_bot.py:389`, `tests/test_telegram_bot.py:404`, `tests/test_telegram_bot.py:420` and `tests/test_telegram_bot.py:428`
