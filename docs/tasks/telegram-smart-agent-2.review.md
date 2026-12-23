# Review: telegram-smart-agent-2

## Findings

1. `src/homespeaker/telegram/bot.py:107` not blocking: the 60 seconds are enforced only by the brain (`ask` reads the reply with no time limit of its own, `brain/client.py:67`), so a brain that takes the connection and then never writes, such as a frozen process, would keep that chat's lock and typing sign for good and its later messages unanswered; no test covers a silent brain
2. `docs/adr/journal-as-files-in-the-shared-data-folder.adr.md:46` not blocking: it says that a model without a price in the code is not counted, but the alert now uses `entries_cost`, which still counts that model's web searches
3. `docs/setup-guide.md:157` not blocking: the commands named as not counted are `ask`, `eval` and `case-eval`, and `voice-check`, which also asks a model and adds no entry (JRN-B4), is left out; the same list is repeated in the smart agent's part at line 222

## Examined


1. `src/homespeaker/telegram/bot.py:107` the bot calls `ask` with `Incoming(text, telegram-<account>, Source.TELEGRAM)` and `wait_seconds=WAIT_SECONDS` (60.0); `telegram/brain.py` with `voice_agent`, `Incoming` and `Reply` is gone and a search of `src` finds no reference to them
2. `tests/test_telegram_bot.py:350` covers no brain, a connection closed during the question and a failed run, each followed by a second question that is answered; `brain/client.py:70` turns socket and parse errors into a reply, and `tests/test_brain_service.py:656` shows a real stop of the service reaching the caller that way
3. `src/homespeaker/telegram/bot.py:123` the bot records every reply that is not pending and none that is; `brain/service.py:417` journals only pending, lost, stopped or terminal runs, and a stopped run gives the waiting caller no reply, so no model call is in both entries
4. `src/homespeaker/telegram/watch.py:153` the alert uses `entries_cost` and the bot's `cost` is removed; TGB-B10 says so, and `tests/test_telegram_watch.py:334` has cache reads, both cache writes, a long prompt and web searches (the expected $10.07 follows from the held prices)
5. `docker-compose.yml:382` the `telegram` service has three secrets, no `PHOENIX_URL` and the run folder mounted; `tests/test_gateway_compose.py:213` checks the secrets and environment, and `tests/test_telegram_bot.py:850` that the only Claude request is the check
6. `src/homespeaker/telegram/bot.py:38` the wait is 60 seconds and a pending reply's text is sent as it is; `tests/test_telegram_bot.py:903` covers the late result through the outbox, also after a restart, and `docker-compose.yml:389` keeps a grace period of 300 seconds
7. `docs/setup-guide.md:149` says that the smart agent has to run and leads to its start steps; the sentences that the bot does not ask it and that alerts leave out searches and cached tokens are gone; the README and the overview spec's purpose name the smart agent for the bot
8. `tests/test_unanswered_telegram.py:127` a failed run and an absent brain are each one case with stage and kind and no check, and `bot.py:131` hands a pending question on as pending; `unanswered/cases.py:65` adds the new stages to the closed list
9. `tests/test_telegram_bot.py:867` holds that `src/homespeaker/telegram/brain.py` is absent or empty; a file search finds no such file

## Earlier review

1. `src/homespeaker/unanswered/cases.py:56` blocking: wrong result and break of earlier behaviour in the GitHub issues about unanswered questions (criterion 8). The bot now hands on the brain's failure as it is (`src/homespeaker/telegram/bot.py:137`), with the stage `brain` or `connection` and kinds such as `limit`, `ConnectionRefusedError` or an SDK error name like `InternalServerError`. Neither stage is in `STAGES`, and those kinds are not in `KINDS`, so `named_failure` turns them into `other`. Repeated failures of bot questions then open one issue `Technical failure: other, other` (or `other, FileNotFoundError`) that merges unrelated causes. Before the change the same failures had the stage `agent` and, for the listed kinds, an issue of their own. No test follows a failure of the brain to its issue title; the tests of the bot stop at the stored case. Visit: built
2. `src/homespeaker/telegram/bot.py:107` not blocking: the 60 seconds are enforced by the brain alone, and `ask` sets no limit of its own. A brain that is alive but never writes a reply (a paused container, a stuck process) keeps the typing sign and the chat's lock for good, so later texts of that chat are not answered.
3. `docker-compose.yml:389` not blocking: 300 seconds cover the wait under way and three queued behind it in one chat, as the comment says. Each queued text can now take the full 60 seconds, because it waits behind the first run in the brain. With five or more texts of one chat in the bot when it is stopped, it is killed before the later ones are answered, and Telegram does not give them to it again.
