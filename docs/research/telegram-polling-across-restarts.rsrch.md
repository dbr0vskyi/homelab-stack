# What does long polling with python-telegram-bot do across a stop and a start?

## Problem statement

The bot asks Telegram for its messages with python-telegram-bot, version 22.8 (`uv.lock`), as `docs/adr/telegram-bot-with-python-telegram-bot.adr.md` decides. What happens to messages written while the bot is stopped, to a start while Telegram cannot be reached and to a question that is under way when the bot stops is decided by the library and by Telegram, not by the repository's code. So is how many waiting messages `--list-accounts` can read without taking them from the bot, and whether anything says that the updates which waited for a start have been handled. The behaviours of `docs/specs/telegram-bot.spec.md` about starting, stopping and listing need these answers, and so does the deletion of old answers that follows the waiting presses (`docs/specs/marked-answers.spec.md`).

## Sources consulted

| Source | Type | Where |
|---|---|---|
| Telegram Bot API, "Getting updates", `Update`, `getWebhookInfo` | docs | <https://core.telegram.org/bots/api#getting-updates> |
| python-telegram-bot 22.8, `Application` | code | <https://github.com/python-telegram-bot/python-telegram-bot/blob/v22.8/src/telegram/ext/_application.py> |
| python-telegram-bot 22.8, `Updater` | code | <https://github.com/python-telegram-bot/python-telegram-bot/blob/v22.8/src/telegram/ext/_updater.py> |
| python-telegram-bot 22.8, retry loop | code | <https://github.com/python-telegram-bot/python-telegram-bot/blob/v22.8/src/telegram/ext/_utils/networkloop.py> |
| The bot's calls of the library | code | `src/homespeaker/telegram/bot.py`, `_UPDATES`, `run` and `list_accounts` |

## Key findings

### F1 A start fetches the messages that wait at Telegram `confirmed`

The bot passes no `drop_pending_updates` to `run_polling`, and the library's default drops nothing: its docstring says "Default is :obj:`False`", and the call that prepares polling drops waiting updates only for a truthy value. Telegram keeps an update until the bot receives it, but "they will not be kept longer than 24 hours".

### F2 A start while Telegram cannot be reached keeps trying `supported`

The bot passes `bootstrap_retries=-1`. The library puts its first contact with Telegram (`initialize`) in its retry loop with that number, and a negative number means "retry indefinitely". An error of Telegram or the network is retried after a delay that starts at 1 second and grows 1.5 times up to 30 seconds, a time-out at once, and a rejected token (`InvalidToken`) not at all. The work that the bot starts after that first contact (`post_init`: the alerts and the outbox) begins only when it has succeeded.

### F3 A running bot confirms a message once it has fetched it, not once it has answered it `confirmed`

The library moves its offset past the updates it has put in its queue, without waiting for their handlers, and makes one more request with that offset when polling stops. For Telegram "an update is considered confirmed as soon as getUpdates is called with an offset higher than its update_id". A confirmed update is not handed out a second time.

### F4 An edit is another kind of update `confirmed`

The Bot API gives an edit as `edited_message`, apart from `message`, and `allowed_updates` chooses the kinds a bot receives. The bot asks for `message` and `callback_query`, neither of which is an edit, when it polls and when it lists accounts.

### F5 One request gives at most 100 waiting updates, and reading further takes them away `supported`

The Bot API says of the `limit` of `getUpdates`: "Values between 1-100 are accepted. Defaults to 100." Without an `offset` the updates start with the earliest unconfirmed one. A higher `offset` reaches later ones and confirms those below it (F3). A negative `offset` counts from the newest end, and then "All previous updates will be forgotten". The limit counts updates of every kind that waits: `allowed_updates` "doesn't affect updates created before the call to getUpdates", so edits and other kinds can be among them until the bot has first named the kinds it asks for. `list_accounts` makes one request with neither `offset` nor `limit` (`src/homespeaker/telegram/bot.py`, `list_accounts`).

### F6 A stop by SIGTERM waits for the answers under way `supported`

On `SIGINT`, `SIGTERM` or `SIGABRT` the library ends `run_polling` and then, in this order, stops the updater, stops the application, runs `post_stop` and shuts the bot down (`Application`, `__run`). Stopping the application handles the updates still in its queue and then waits for the tasks of the concurrent updates (`await asyncio.gather(*self.__create_task_tasks, return_exceptions=True)`), with no time limit of its own. A handler that works on an answer therefore sends it and adds its journal entry before `post_stop` cancels the bot's background tasks, those of the alerts and the outbox (`src/homespeaker/telegram/bot.py`, `Chat.answer` and the `stop` function in `build`). This was read in the library and run with the stand-in Telegram of the bot's tests.

### F7 A request that gives fewer than 100 updates leaves none older waiting `inferred`

Reasoned from the Bot API: without an `offset` "updates starting with the earliest unconfirmed update are returned", identifiers "increase sequentially", and of `limit` it says "Values between 1-100 are accepted. Defaults to 100." The library asks with `offset` one above the last update it queued (`Updater`, `polling_action_cb`), which confirms those below (F3). So once one of these requests gives fewer updates than its limit, none included, every update that waited when polling began is in that answer or in an earlier one. The Bot API does not say this in so many words.

### F8 Nothing says that the updates which waited have been fetched or handled `supported`

`start_polling` returns once its polling task exists: the event it waits for is set before the first request, and no event, callback or return value reports a first answer (`Updater`, `_start_polling`). `post_init` runs before `start_polling` is awaited (`Application`, `__run`: `initialize`, `post_init`, `start_polling`, `start`). Of the Bot API's numbers, `getWebhookInfo` gives `pending_update_count`, "Number of updates awaiting delivery", which says nothing about handling.

### F9 The library marks an update as done when its handlers have ended `supported`

The wrapper of an update calls `update_queue.task_done()` in a `finally`, after the handlers of that update (`Application`, `__process_update_wrapper`); with concurrent updates each update runs as a task of its own. A join of the queue therefore also waits for every question that is being answered, which the bot can take a minute or more over (TGB-B2).

### F10 A long poll with nothing waiting is answered late `inferred`

The Bot API describes `timeout` as "Timeout in seconds for long polling", and the bot passes 50 (`src/homespeaker/telegram/bot.py`, `_POLL_SECONDS`). Long polling holds a request open while there is nothing to give, so the first answer of a start with nothing waiting can come 50 seconds after the request.

## Conclusions

1. A bot that starts answers the messages written while it was stopped, as far as Telegram still holds them, at most 24 hours (F1).
2. A bot that starts while Telegram cannot be reached does not exit and begins its work once Telegram answers; a rejected token still ends it (F2).
3. A question whose message was fetched before the bot stopped is not handed to the bot after the next start, so an answer that was not sent is not made a second time (F3). The exception is a bot that dies between a fetch and the request after it.
4. The bot is not given the edits of messages (F4).
5. A program that leaves every waiting message for the bot can read the 100 oldest waiting updates and no more; an account that wrote only after them is not among what it reads (F3, F5).
6. A bot that is told to stop by SIGTERM finishes the answers under way, and the questions queued behind them, before it ends, unless it is killed first (F6).
7. Neither Telegram nor the library reports that the presses which waited have been fetched and handled (F8). A program can derive it: once a request has given fewer than 100 updates, every press that waited is in that answer or an earlier one (F7), and it is handled when the handlers of those updates have ended (F9). Updates that arrive later do not move that point, so it is reached also while new ones keep coming. A wait for the whole queue would include the questions under way (F9).
8. A start with nothing waiting may learn so only after the 50 seconds of its first request (F10).

## Open questions

- What a running bot does when its token is revoked was not read.
- Whether Telegram can give fewer updates than the limit while more wait is not documented (F7).
