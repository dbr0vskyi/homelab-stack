# Telegram bot: a refused message holds up no other, and small points of the review

The Telegram bot (`docs/specs/telegram-bot.spec.md`, `docs/specs/outbox.spec.md`) is built and works. Today one message of the outbox that Telegram refuses for good stays first and holds back every later one (OUT-B6). The review of the bot (`docs/tasks/telegram-bot.review.md`) also left a few points open. This task changes the first and settles the others. Where behaviour changes, change the spec first.

The names and shapes that other programs use stay: `homespeaker.outbox.send`, `Incoming` and `Reply`. Smart-agent features, buttons and reminders are not part of this task.

The repository is public: no real token, account number, name, place or message text in any file or commit. Tests never touch the network; Telegram is replaced at its boundary.

Acceptance criteria:

1. A message of the outbox that Telegram refuses for good, for example because the person blocked the bot or because the text is not accepted, is removed from the outbox with one warning, and the messages left after it are sent.
2. A message that cannot be sent for the moment (no network, a rate limit, a server error) stays in the outbox and is tried again as before, and messages for other chats are sent meanwhile. The order within one chat is kept.
3. The warning of criterion 1 names the kind of the refusal and holds no word of the message and no account number.
4. The Compose service `telegram` has a stop grace period long enough for an answer in progress to finish, matched to the time limit that the bot's agent has for an answer, and a test holds the two together.
5. The first lines of `tests/test_journal.py`, `tests/test_outbox.py` and `tests/test_telegram_watch.py` name the specs that now own their behaviours: `question-journal.spec.md`, `outbox.spec.md` and `owner-alerts.spec.md`.
6. A test shows that a slow write of the journal in the voice gateway delays no answer: the next spoken turn is answered before the held write ends (JRN-B7).
7. `homespeaker telegram --list-accounts` still does what TGB-B15, TGB-B37 and TGB-B38 state: it reads at most the 100 oldest waiting messages, takes none away, and says when its list may miss accounts. No reviewer has checked this code yet, so the independent review covers it; correct it only where it does not hold.
