# Review: telegram-link-previews

## Findings

1. `tests/test_telegram_bot.py:1123` not blocking: `test_the_spec_says_why_no_link_preview_is_asked_for` tests the wording of the spec, not the bot; it fails when the reason in TGB-B47 is reworded without the words "words of a chat", or when a second behaviour says "no link preview", although nothing the bot does has changed

## Examined


1. `src/homespeaker/telegram/bot.py:292` the default that switches previews off is handed to the builder (lines 294-301), and no send (lines 97, 101, 106, 128, 226, 277) passes preview options of its own; `test_every_message_asks_for_no_link_preview` (`tests/test_telegram_bot.py`, lines 1066-1095) checks the request of an answer, both parts of a long one, the greeting, both ways to the hint, both parts of an outbox message and an alert
2. `src/homespeaker/telegram/bot.py:128` an answer's parts are passed to Telegram as they are, as are those of an outbox message (line 226) and of an alert (line 277), with no parse mode set; `test_a_message_is_sent_as_it_is_written` (`tests/test_telegram_bot.py`, lines 1098-1115) compares the sent texts of all three, each with a link
3. `docs/specs/telegram-bot.spec.md:81` TGB-B47 is a behaviour of its own, and line 83 states both that no link preview is asked for and why
