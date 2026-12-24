# What does Telegram do with a press of a button under a message?

## Problem statement

The bot is to show buttons under an answer and keep what a press says (gap G5 of `docs/tasks/telegram-thumbs.triage.md`). Whether a press made while the bot is stopped waits for it, what an earlier request's `allowed_updates` does to presses, how long a press can still be answered and whether the buttons of an old message can be changed are decided by Telegram and the library, not by this repository's code. The behaviours of `docs/specs/answer-buttons.spec.md` and of `--list-accounts` in `docs/specs/telegram-bot.spec.md` need these answers.

## Sources consulted

| Source | Type | Where |
|---|---|---|
| Telegram Bot API, `getUpdates` and "Getting updates" | docs | <https://core.telegram.org/bots/api#getupdates> |
| Telegram Bot API, `CallbackQuery`, `answerCallbackQuery`, `editMessageReplyMarkup`, `InlineKeyboardButton` | docs | <https://core.telegram.org/bots/api> |
| python-telegram-bot 22.8, `CallbackQuery` | code | <https://github.com/python-telegram-bot/python-telegram-bot/blob/v22.8/src/telegram/_callbackquery.py> |
| What Telegram answers to a late reply to a press | other | <https://gist.github.com/d-Rickyy-b/f789c75228bf00f572eec4450ed0d7c9>, <https://community.make.com/t/answercallbackquery-returns-400-query-is-too-old-immediately-after-button-press-telegram-inline-keyboard/111024> |
| The bot's calls of the library | code | `src/homespeaker/telegram/bot.py`, `_UPDATES`, `run` and `list_accounts` |
| Long polling across a stop and a start | note | `docs/research/telegram-polling-across-restarts.rsrch.md` |

## Key findings

### F1 A press is an update of its own kind, which the bot asks for beside messages `confirmed`

A press arrives as a `callback_query` update, apart from `message`, and `allowed_updates` chooses the kinds a bot receives. `run_polling` and `get_updates` are given `message` and `callback_query` (`src/homespeaker/telegram/bot.py`, `_UPDATES`, `run` and `list_accounts`).

### F2 The kinds asked for last stay in force and shape what is queued afterwards `supported`

The Bot API says of `allowed_updates` that without it "the previous setting will be used", and that it "doesn't affect updates created before the call to getUpdates". So a list asked for once applies to updates created after that call, until a later call names another.

### F3 A press made while the last request named no `callback_query` is not kept for the bot `inferred`

Reasoned from F2: the setting applies to updates as they are created, so a press made after a request that named `message` only is not queued. It follows that every request of the program, `--list-accounts` included, has to name `callback_query` beside `message`, or presses made after it are lost.

### F4 A press that is asked for waits like a message, for at most 24 hours `supported`

Telegram keeps an update until the bot receives it, but "they will not be kept longer than 24 hours". The Bot API names no other time for a press.

### F5 Waiting presses count among the 100 updates of one request `inferred`

A request without an `offset` gives the earliest unconfirmed updates of every kind that waits, at most 100 of them (`docs/research/telegram-polling-across-restarts.rsrch.md`, F5). Presses that are queued are among them, so a listing that asks for them receives them.

### F6 The person waits for a reply to the press, and the reply may be refused when it comes late `uncertain`

The Bot API and the library say that the client shows a progress bar until `answerCallbackQuery` is called, and that the reply's text is 0-200 characters, shown as a notification or as an alert. Neither states how long a press can be answered. Developers report the error "query is too old" for a reply that comes late, one of them after about 15 seconds. A press made while the bot is stopped can therefore be handled and not answered.

### F7 The buttons of the bot's own old message can be changed `supported`

`editMessageReplyMarkup` changes the buttons of a message only. The one limit of 48 hours that it names is for business messages that the bot did not send and that have no buttons. No limit is stated for a message of the bot's own.

### F8 The message of a press may be one that the bot cannot read `supported`

The library types the `message` of a `CallbackQuery` as `MaybeInaccessibleMessage`, "since Bot API 7.0".

### F9 A button carries 1 to 64 bytes `supported`

The Bot API says of `callback_data`: "Data to be sent in a callback query to the bot when the button is pressed, 1-64 bytes".

## Conclusions

1. The bot and `--list-accounts` receive presses only when they ask for `callback_query` beside `message`, and a request that leaves it out stops later presses from being kept for the bot (F1, F2, F3).
2. A press made while the bot is stopped waits for it up to 24 hours when presses were asked for last (F3, F4).
3. What a press asks for must be done whether or not Telegram still takes the reply to it (F6).
4. A listing that asks for presses receives them among the 100 updates it reads (F5).
5. Buttons of an answer can be changed or removed long after it was sent (F7).

## Open questions

- F3 is not stated by the Bot API in so many words. A press made after a request for `message` only has not been tried against Telegram.
- How long Telegram takes a reply to a press is not documented (F6).
