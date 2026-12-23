# Telegram bot: no link previews

Telegram opens the first link of a message by itself to show a preview of the page. The smart agent reads web pages, and a hostile page could try to make it write a link that holds words of the chat. With previews on, those words would reach the page's owner without anybody opening the link. So the bot (`docs/specs/telegram-bot.spec.md`) sends every message with previews off.

This is a small change of `src/homespeaker/telegram/bot.py` alone; python-telegram-bot has `LinkPreviewOptions(is_disabled=True)`, which the application's `Defaults` can set once for all messages. What the bot says, links included, stays the same.

The repository is public: no real token, account number, name, place or message text in any file or commit. Tests never touch the network; Telegram is replaced at its boundary.

Acceptance criteria:

1. Every message that the bot sends asks Telegram for no link preview: the answer to a question, each part of a long one, the greeting, the hint about messages that are not text, a message of the outbox and an alert to the owner. A test proves it for each of them on the request that reaches the replaced Telegram.
2. The text of a message with a link is sent unchanged.
3. The bot's spec states the behaviour and its reason in one behaviour of its own.
