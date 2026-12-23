# Which log lines can quote a message that the bot sends to Telegram?

## Problem statement

The words of a feature request must reach no log line, and the bot sends them to Telegram through a library (gap G1 and uncertainty U5 of `docs/tasks/keep-feature-requests.triage.md`). `SPEAKER_LOG_LEVEL=DEBUG` writes the debug lines of libraries too. Which lines of the Telegram library and of its HTTP client hold the text of a sent message was unknown. It decides what the plan has to keep out of the log.

## Sources consulted

| Source | Type | Where |
|---|---|---|
| python-telegram-bot 22.8, `Bot._do_post` | code | https://raw.githubusercontent.com/python-telegram-bot/python-telegram-bot/v22.8/src/telegram/_bot.py |
| python-telegram-bot 22.8, `ExtBot` | code | https://raw.githubusercontent.com/python-telegram-bot/python-telegram-bot/v22.8/src/telegram/ext/_extbot.py |
| python-telegram-bot 22.8, the builder's bot | code | https://raw.githubusercontent.com/python-telegram-bot/python-telegram-bot/v22.8/src/telegram/ext/_applicationbuilder.py |
| python-telegram-bot 22.8, logger names | code | https://raw.githubusercontent.com/python-telegram-bot/python-telegram-bot/v22.8/src/telegram/_utils/logging.py |
| python-telegram-bot 22.8, request classes | code | https://raw.githubusercontent.com/python-telegram-bot/python-telegram-bot/v22.8/src/telegram/request/_baserequest.py and `_httpxrequest.py` beside it |
| Telegram Bot API, `sendMessage` | docs | https://core.telegram.org/bots/api#sendmessage |
| httpx 0.28.1, client | code | https://raw.githubusercontent.com/encode/httpx/0.28.1/httpx/_client.py |
| httpcore 1.0.9, trace lines | code | https://raw.githubusercontent.com/encode/httpcore/1.0.9/httpcore/_trace.py |
| The program's logging and sending | code | `src/homespeaker/logs.py`, `src/homespeaker/redaction.py`, `src/homespeaker/telegram/bot.py` |

The versions are those of `uv.lock`.

## Key findings

### F1 The library writes the text of every message it sends at DEBUG `supported`

Before a call, `Bot._do_post` writes ``Calling Bot API endpoint `%s` with parameters `%s` `` with the call's parameters, which for `sendMessage` include `text`.

### F2 It writes Telegram's reply, which holds the sent message, at DEBUG too `confirmed`

After a call, `Bot._do_post` writes ``Call to Bot API endpoint `%s` finished with return value `%s` `` with what Telegram returned, and for `sendMessage` that is the sent message ("On success, the sent Message is returned", Bot API).

### F3 The running bot writes both lines under `telegram.ext.ExtBot` `supported`

The application builder makes an `ExtBot`. `ExtBot._do_post` calls `Bot._do_post`, which logs through `self._LOGGER`, and `ExtBot` sets its own, named `telegram.ext.ExtBot`. A plain `Bot` writes under `telegram.Bot`.

### F4 The HTTP client writes no body `supported`

httpx writes the method, the address and the status at INFO. The address holds the bot's token, which is a key and is masked (`src/homespeaker/redaction.py`, lines 20-26). The debug lines of httpcore hold the request's method and the reply's status and headers, and no body. The library's request classes write no line that holds what was sent, save F5.

### F5 A reply that cannot be read is written in full at ERROR `supported`

`BaseRequest.parse_json_payload` writes `Can not load invalid JSON data: "%s"` with the whole reply when the reply is not valid JSON.

### F6 The program sets no level for the library's loggers `supported`

`configure_logging` sets the level of the root logger only (`src/homespeaker/logs.py`, lines 151-167), so the library's debug lines are written at `SPEAKER_LOG_LEVEL=DEBUG`. The log redaction masks keys, not message texts. The bot sends through `app.bot.send_message` (`src/homespeaker/telegram/bot.py`, lines 276-280).

## Conclusions

1. At `SPEAKER_LOG_LEVEL=DEBUG`, one send of a message that holds a feature request writes its words into two log lines (F1, F2, F6).
2. At INFO and higher, no line of the library or of its HTTP client that was read holds them, except where Telegram's reply cannot be read (F4, F5).
3. A rule that no log line holds the words of a message needs the library's debug lines kept out of that send, or the logger of F3 kept above DEBUG (F1, F3).

## Open questions

- Not read: the lines the library writes about updates that arrive, which are not messages the bot sends.
