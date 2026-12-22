# Review: telegram-bot

## Findings

1. `src/homespeaker/telegram/bot.py:225` blocking: missing result (criterion 12, TGB-B15). `--list-accounts` makes one `get_updates` call with no `limit` and no `offset`, and Telegram returns at most 100 waiting updates, the oldest first. With more than 100 messages waiting, an account whose messages all come after the first 100 is not printed, and nothing says the list is cut short. No test has more than three waiting messages. Reading further with `offset` would confirm the earlier messages, so the bot would no longer answer them (TGB-B22). The fix has to choose between that and saying that only the first 100 were read, with the spec saying the same.
2. `docker-compose.yml:295` not blocking: the `telegram` service has no `stop_grace_period`, while the gateway has 45s. An answer that needs more than Docker's default 10 seconds at a restart or a recreate is killed. The question is already confirmed at Telegram, so it is never answered, and its tokens never reach the journal or the month's cost. TGB-B30 allows the lost answer.
3. `tests/test_journal.py:1` not blocking: the docstring still says the journal is as `telegram-bot.spec.md` states it, but its behaviours are now in `question-journal.spec.md`. `tests/test_outbox.py:1` (now `outbox.spec.md`) and `tests/test_telegram_watch.py:1` (now `owner-alerts.spec.md`) are stale the same way.
4. `src/homespeaker/gateway/turn.py:174` not blocking: no test holds the gateway's journal write, so the tests would still pass if this write moved onto the event loop's thread. The second scenario of JRN-B7 (the next spoken turn is answered before a slow write ends) is untested; only the bot's write is held, in `tests/test_telegram_bot.py`.

## Examined


1. `src/homespeaker/telegram/bot.py:86` the reply is sent in pieces of at most Telegram's limit, leaving out blank pieces; `tests/test_telegram_bot.py` joins the pieces back to the long answer.
2. `src/homespeaker/telegram/bot.py:60` only private chats of the listed accounts reach the greeting, answer and refusal handlers, everything else is only logged; `src/homespeaker/cli.py:221` requires `TELEGRAM_ACCOUNTS` to run the bot.
3. `src/homespeaker/telegram/bot.py:207` the bot uses `run_polling` with no webhook, and the `telegram` service in `docker-compose.yml` publishes no port.
4. `src/homespeaker/telegram/bot.py:135` delivery goes to the named approved chat or the first account, drops others, and unlinks a file only after all its parts are sent; `src/homespeaker/outbox.py:43` names files by time, so they sort in the order left.
5. `src/homespeaker/telegram/bot.py:80` one lock for each account keeps a chat's order, and `concurrent_updates(True)` at line 192 lets chats run side by side.
6. `src/homespeaker/telegram/watch.py:96` the 3 minutes are counted in memory and the told state is persisted; `src/homespeaker/gateway/service.py:266` answers `status`; `tests/test_journal.py:234` asks it while a turn is listening.
7. `src/homespeaker/telegram/watch.py:115` from 9:00 the previous day's entries are read and failures counted by source, stage and kind; a day without failures sends nothing.
8. `src/homespeaker/telegram/watch.py:126` the month's cost is summed from journal tokens, and the highest passed mark is told and persisted with its month.
9. `src/homespeaker/journal.py:117` one `O_APPEND` write for each line, a size cap and removal of old months by date; both callers run `record` through `asyncio.to_thread`, and `OSError` is warned about once.
10. `src/homespeaker/telegram/bot.py:100` log lines name only the error type, and `src/homespeaker/cli.py:228` runs both bot paths under `redacted_logs`.
11. `docker-compose.yml:318` the `telegram` service lists exactly the four secrets, has its own profile and a memory limit, and only it names the Telegram token.
12. `src/homespeaker/telegram/bot.py:216` accounts that wrote are printed once each (see finding 1 for the limit); `docs/setup-guide.md:127` explains the step.
13. `src/homespeaker/trams/timetable.py:269` the database is built in a temporary folder and moved over the old file with `replace`.
