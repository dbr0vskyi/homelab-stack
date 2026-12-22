# Which failures to send a message mean that Telegram will not take it?

## Problem statement

The outbox sends a message with Telegram's Bot API through python-telegram-bot, version 22.8 (`uv.lock`). The bot has to tell a refusal for good, on which the message is deleted and cannot be recovered, from a failure for the moment, on which it is kept and tried again. Without this `docs/specs/outbox.spec.md` cannot say which messages are deleted.

## Sources consulted

| Source | Type | Where |
|---|---|---|
| Telegram Bot API, "Making requests" | docs | <https://core.telegram.org/bots/api#making-requests> |
| Telegram API, "Error handling" | docs | <https://core.telegram.org/api/errors> |
| Telegram, "Bots: An introduction for developers" | docs | <https://core.telegram.org/bots> |
| Telegram Bots FAQ | docs | <https://core.telegram.org/bots/faq> |
| python-telegram-bot 22.8, errors | code | <https://github.com/python-telegram-bot/python-telegram-bot/blob/v22.8/src/telegram/error.py> |
| python-telegram-bot 22.8, request handling | code | <https://github.com/python-telegram-bot/python-telegram-bot/blob/v22.8/src/telegram/request/_baserequest.py> |
| The bot's delivery of the outbox | code | `src/homespeaker/telegram/bot.py`, `deliver` and `_deliver_always` |

## Key findings

### F1 A refused request carries an error code whose contents may change `supported`

"In case of an unsuccessful request, 'ok' equals False and the error is explained in the 'description'." The answer also holds an `error_code`, "but its contents are subject to change in the future", and may hold `parameters`.

### F2 400 says that the request is wrong, 403 that it is not allowed `supported`

Telegram's guide to the errors of its API, written for the Telegram API and not for the Bot API, says of 400 "The query contains errors", and of data from a user that it "must be corrected before the query is repeated". It says of 403 "Privacy violation. For example, an attempt to write a message to someone who has blacklisted the current user." 401 is an unauthorized attempt, 420 a flood and 500 an internal server error.

### F3 A bot cannot write first `supported`

"Bots can't start conversations with users. A user must either add them to a group or send them a message first."

### F4 Too many requests are answered with 429 `supported`

The FAQ says that a bot that sends too fast will "start getting 429 errors".

### F5 The library names the answers by their code `supported`

In version 22.8, 403 raises `Forbidden`, 400 raises `BadRequest`, 401 and 404 raise `InvalidToken`, 409 raises `Conflict`, and 502 and every other code raise `NetworkError`. An answer whose `parameters` hold `retry_after` raises `RetryAfter`, and one that holds `migrate_to_chat_id` raises `ChatMigrated`. `BadRequest` is a subclass of `NetworkError`, and so is `TimedOut`.

### F6 The bot drops a refused message and keeps one that fails otherwise `confirmed`

`deliver` deletes a message refused with `Forbidden`, `BadRequest` or `ChatMigrated`. It keeps one that fails with any other `TelegramError` and holds its chat for 30 seconds, while the messages for other chats are sent; `_deliver_always` keeps the held chats from one pass to the next (`src/homespeaker/telegram/bot.py`; in `tests/test_telegram_bot.py`, `test_a_refused_message_is_dropped_and_the_later_ones_are_sent` and `test_a_message_that_cannot_be_sent_for_the_moment_stays`).

## Conclusions

1. The codes 400 and 403 say that Telegram will not take the request as it is: its data is wrong, or the chat does not allow it (F2). They are the refusals for good.
2. Every other answer, among them 429, 500 and 502, and a request that got no answer, says nothing against the message, so keeping the message then loses nothing that could still arrive (F2, F4, F5).
3. 401 and 404 are about the token or the address of the request and not about the message (F5).
4. A program that keeps messages on a `NetworkError` has to pick out `BadRequest` first, which is one (F5).

## Open questions

- No official text of the Bot API names the code or the words of the answer for a blocked bot, a deleted account or a chat that was never started.
- Whether a 400 can describe a state that later passes, such as a chat that does not exist yet, was not read.
