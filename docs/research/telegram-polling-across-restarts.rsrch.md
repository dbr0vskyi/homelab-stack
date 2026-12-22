# What does long polling with python-telegram-bot do across a stop and a start?

## Problem statement

The bot asks Telegram for its messages with python-telegram-bot, version 22.8 (`uv.lock`), as `docs/adr/telegram-bot-with-python-telegram-bot.adr.md` decides. What happens to messages written while the bot is stopped, to a start while Telegram cannot be reached and to a question that is under way when the bot stops is decided by the library and by Telegram, not by the repository's code. The behaviours of `docs/specs/telegram-bot.spec.md` about starting and stopping need these answers.

## Sources consulted

| Source | Type | Where |
|---|---|---|
| Telegram Bot API, "Getting updates" | docs | <https://core.telegram.org/bots/api#getting-updates> |
| python-telegram-bot 22.8, `Application` | code | <https://github.com/python-telegram-bot/python-telegram-bot/blob/v22.8/src/telegram/ext/_application.py> |
| python-telegram-bot 22.8, `Updater` | code | <https://github.com/python-telegram-bot/python-telegram-bot/blob/v22.8/src/telegram/ext/_updater.py> |
| python-telegram-bot 22.8, retry loop | code | <https://github.com/python-telegram-bot/python-telegram-bot/blob/v22.8/src/telegram/ext/_utils/networkloop.py> |
| The bot's call of the library | code | `src/homespeaker/telegram/bot.py`, lines 38 and 193-207 |

## Key findings

### F1 A start fetches the messages that wait at Telegram `confirmed`

The bot passes no `drop_pending_updates` to `run_polling`, and the library's default drops nothing: its docstring says "Default is :obj:`False`", and the call that prepares polling drops waiting updates only for a truthy value. Telegram keeps an update until the bot receives it, but "they will not be kept longer than 24 hours".

### F2 A start while Telegram cannot be reached keeps trying `supported`

The bot passes `bootstrap_retries=-1`. The library puts its first contact with Telegram (`initialize`) in its retry loop with that number, and a negative number means "retry indefinitely". An error of Telegram or the network is retried after a delay that starts at 1 second and grows 1.5 times up to 30 seconds, a time-out at once, and a rejected token (`InvalidToken`) not at all. The work that the bot starts after that first contact (`post_init`: the alerts and the outbox) begins only when it has succeeded.

### F3 A message is confirmed when it is fetched, not when it is answered `confirmed`

The library moves its offset past the updates it has put in its queue, without waiting for their handlers, and makes one more request with that offset when polling stops. For Telegram "an update is considered confirmed as soon as getUpdates is called with an offset higher than its update_id". A confirmed update is not handed out a second time.

### F4 An edit is another kind of update `confirmed`

The Bot API gives an edit as `edited_message`, apart from `message`, and `allowed_updates` chooses the kinds a bot receives. The bot asks for `message` only, when it polls and when it lists accounts.

## Conclusions

1. A bot that starts answers the messages written while it was stopped, as far as Telegram still holds them, at most 24 hours (F1).
2. A bot that starts while Telegram cannot be reached does not exit and begins its work once Telegram answers; a rejected token still ends it (F2).
3. A question whose message was fetched before the bot stopped is not handed to the bot after the next start, so an answer that was not sent is not made a second time (F3). The exception is a bot that dies between a fetch and the request after it.
4. The bot is not given the edits of messages (F4).

## Open questions

- Whether a stop by SIGTERM waits for an answer that is under way was not read.
- What a running bot does when its token is revoked was not read.
