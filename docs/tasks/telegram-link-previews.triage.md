# Triage: telegram-link-previews

## Task

`docs/tasks/telegram-link-previews.task.md`: the Telegram bot sends every message with link previews off, so that a link written by a misled agent hands no words of the chat to a page's owner without anybody opening it.

## Acceptance criteria

1. Every message that the bot sends asks Telegram for no link preview: the answer to a question, each part of a long one, the greeting, the hint about messages that are not text, a message of the outbox and an alert to the owner. A test proves it for each of them on the request that reaches the replaced Telegram.
2. The text of a message with a link is sent unchanged.
3. The bot's spec states the behaviour and its reason in one behaviour of its own.

## Intent

- Goal: words of a chat cannot reach a web page's owner merely because the bot sent a message that holds a link
- In scope: link previews off on every message the bot sends; a test for each kind of message named in criterion 1; one behaviour with its reason in `docs/specs/telegram-bot.spec.md`
- Out of scope: removing, rewriting or checking links; warning a person before they open a link; changes to the agent's instructions or its web tools; any change to what the bot says; other ways a hostile page could get words out (for example through the pages the agent reads)
- Assumptions:
  - A1: the reason is written inside the new behaviour, as criterion 3 says, although `.claude/rules/temperspec/spec.rule.md` puts reasons in decision records (acceptance criteria rank above that rule). If wrong: the reason moves to a decision record and criterion 3 is not met as written
  - A2: "message" means a text message the bot sends; the typing sign and the requests of `--list-accounts` send none. If wrong: more requests need the setting and tests
  - A3: "unchanged" means that the text in the request is the text the bot was given, and a long one is split into parts as it is today (TGB-B23). If wrong: the splitting has to treat links specially, which is a new behaviour
  - A4: the rule holds for every message the bot sends, including kinds added later, not only the kinds criterion 1 lists. If wrong: the behaviour is worded too widely

## Existing documents

- `docs/specs/telegram-bot.spec.md`: what the bot sends: replies (TGB-B2), long messages in parts (TGB-B23), the greeting and the hint (TGB-B6), sending alerts and outbox messages again (TGB-B11). Says nothing about link previews
- `docs/specs/outbox.spec.md`: a message's way from a program to its chat (TGB-B18, OUT-B*); leaves sending in parts to the bot's spec
- `docs/specs/owner-alerts.spec.md`: what the bot tells the owner on its own, including a message that links issues (ALR-B6)
- `docs/adr/telegram-bot-with-python-telegram-bot.adr.md`: the library and long polling; no criterion contradicts it

## Uncertainties

- U1 dependencies: where is the setting made so that the tests see it? `tests/test_telegram_bot.py` replaces `bot._builder` (lines 214-219), so application defaults set inside `_builder` would not reach the replaced Telegram; the locked library is python-telegram-bot 22.8 (`uv.lock`). Detail of the construction and of the tests. Route: plan

## Gaps

- G1 spec gap: the bot asks Telegram for no link preview on any message it sends, and why. Owner: the Telegram bot (`docs/specs/telegram-bot.spec.md`). Searched `docs/specs/` for "preview", "link preview", "LinkPreview": nothing about messages' previews. Findable
- G2 existing behaviour: a message's text, links included, is sent as it is. Owner: the Telegram bot (`docs/specs/telegram-bot.spec.md`). The code sends the reply's, the outbox message's and the alert's text without change apart from splitting (`src/homespeaker/telegram/bot.py`, lines 120-121, 218-219, 269-270). TGB-B2, TGB-B23 and TGB-B25 state it for replies and long messages; read in the spec, none states it for every message the bot sends. Findable

## Owner decisions

None

## Route

- Deliver: code
- Route: discovery
