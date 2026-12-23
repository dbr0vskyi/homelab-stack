# Hand-off: telegram-link-previews

## Problem

Telegram opens a link of a message by itself to show a preview, and the bot does not ask it to leave previews out. So words of a chat that a misled brain wrote into a link could reach a page's owner with nobody opening it. The bot's spec said nothing about previews and had no rule that a message's text is sent as it is.

## Gaps closed

- G1: `docs/specs/telegram-bot.spec.md` (TGB-B47, TGB-AC50)
- G2: `docs/specs/telegram-bot.spec.md` (TGB-B46, TGB-AC49, TGB-B23)

## Changed documents

- `docs/specs/telegram-bot.spec.md`: TGB-B46, TGB-B47, TGB-AC49 and TGB-AC50 are new; TGB-B23 covers every message the bot sends, alerts too, and states that a part of white space only is left out

## Decisions

- The reason for sending without previews is written inside TGB-B47, as criterion 3 asks (triage A1), and no decision record is written

## Inferred behaviours

- TGB-B46: read in `src/homespeaker/telegram/bot.py` (lines 89-101, 120-121, 218-219, 253-256, 269-270, 283): every send passes the text alone, with no parse mode, and no default is set. The unchanged text is tested for answers, the fixed sentences and outbox messages (`tests/test_telegram_bot.py`, lines 281-292, 333, 582); the plain text rests on the reading alone. Criterion 2 asks only for the case of a link
- TGB-B23, its two widenings: an alert is split like the other messages (read, `src/homespeaker/telegram/bot.py`, lines 168-175, 266-270); a part of white space only is left out (tested, `tests/test_telegram_bot.py`, lines 710-718)

## Open questions

- None

## Left to the plan

- U1, where the preview setting is made so that the tests see it: `tests/test_telegram_bot.py` (lines 216-219) replaces `bot._builder` with a builder of its own, so a default set inside `_builder` does not reach the replaced Telegram; `list_accounts` uses `_builder` too and sends no message. The library is locked at python-telegram-bot 22.8 (`uv.lock`). The task names `LinkPreviewOptions(is_disabled=True)` and the application's `Defaults`; neither was checked against the library
- A link that lies on the cut of a long message, every 4,096 characters, is sent in two messages; splitting stays as it is (triage A3)
- That Telegram opens no link of a message sent without a preview is taken from the task; a test on the replaced Telegram shows only what the request asks
- No setting turns previews on, and no criterion asks for one

## Reach

- `src/homespeaker/telegram/watch.py` (lines 100-192): makes the alerts and sends them through the function that `bot.build` gives it
- `src/homespeaker/cli.py` (lines 276-286): calls `bot.run` and `bot.list_accounts`
- `tests/test_telegram_bot.py` (lines 216-219): replaces `bot._builder`, which `bot.build` and `bot.list_accounts` call

## Reading list

- `docs/specs/telegram-bot.spec.md` (TGB-B23, TGB-B46, TGB-B47, TGB-AC49, TGB-AC50): the behaviours and criteria the plan implements and tests
- `src/homespeaker/telegram/bot.py` (lines 89-121, 168-175, 217-219, 253-285, 315-318): every place that sends (the hint from two of them, lines 94 and 99), the split, and where the application is built
- `tests/test_telegram_bot.py` (lines 53-164, 207-228, 281-337, 450-466, 571-582, 710-728): the replaced Telegram, which keeps each accepted send's parameters in `calls` (`sent` keeps chat and text only), and a test to build on for each kind of message, the alert included (lines 450-466)
