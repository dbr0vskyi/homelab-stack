# Telegram bot: fixes to the thumbs under an answer

The thumbs-up and thumbs-down buttons (`docs/tasks/telegram-thumbs.task.md`) are built, and their reviews left a few faults (`docs/tasks/telegram-thumbs.review.md`). This task puts them right. It adds nothing to what the buttons do. The specs that own the behaviours are `docs/specs/answer-buttons.spec.md`, `docs/specs/marked-answers.spec.md` and `docs/specs/outbox.spec.md`; change them first.

## Where the faults are

- `tidied` in `src/homespeaker/marked/store.py` deletes old answers for the first time an hour after the program starts. A bot that restarts more often never deletes them.
- `_redraw` in `src/homespeaker/telegram/buttons.py` tries again after 1, 2 and 5 seconds, also when Telegram's `RetryAfter` names a longer wait, and then gives up. It runs under the lock of the chat's presses, so a long wait there would hold up every later press.
- `send_answer` in the same file discards the kept answer after every failed send, also after a time-out, when the message may have arrived.

## Decided

- **A waiting press comes before the deletion at the start.** A press made while the bot was stopped still marks its answer, also one that is older than its 2 days by then (BTN-B19, criterion 5 of the first task). So the deletion that belongs to the start runs soon after it, once the presses that Telegram held have been fetched and handled, and not before.
- **The limit without Telegram stays.** When Telegram cannot be reached for more than an hour after a start, the hourly deletion can come before a waiting press, which is then told that the answer is too old. That is accepted, and the spec states it.
- **A time-out is not a refusal.** This changes BTN-B5 of the first task ("An answer that is not taken keeps nothing") and its criterion BTN-AC4: they hold for an answer that Telegram refused, and no longer for one of which nobody knows whether it arrived. In criterion 10 of the first task, "When Telegram does not take an answer" is read so too. The spec's own text says what holds now, without a note about the change.
- A late answer that is sent again after a time-out may arrive twice, as before. Each message has buttons that work.

The repository is public: no real token, account number, name, place or message text in any file or commit; tests and examples use made-up words. Tests never touch the network; Telegram and the agent's socket are replaced at their boundary. A test does not depend on luck: it forces the order or the wait that it asserts, and it does not really wait for long. English only. The owner is learning Python, so keep the code plain and explain what is unusual. `make check` has to pass at the end.

## Acceptance criteria

1. An unmarked answer older than its 2 days is deleted at a start of the bot, soon after the presses that waited at Telegram are handled, and then regularly, so that a bot that restarts more often than once an hour deletes it too. A press that waited marks its answer all the same, and a marked answer stays.
2. When Telegram asks the bot to wait before it changes the buttons under an answer, the bot waits as long as Telegram says and then shows the state that is kept, once, as the last tap left it. During the wait further presses are kept, and no answer, no other chat and no stop of the bot is held up beyond the bot's stop grace period. When the bot stops in between, the kept mark is right.
3. When the sending of an answer times out, what its buttons need stays kept, because the message may have arrived, and is deleted after 2 days like that of any answer nobody marked. When Telegram refuses the answer, nothing of it stays kept for the buttons.
4. A test through the bot proves that a kept answer holds the prompts with their versions and the models of the reply's model calls, and it fails when the bot hands on none.
5. These texts are true: the comment at `_message` and the line about at most 100 waiting messages in `src/homespeaker/telegram/bot.py`, since presses now come and count too; and the heading of F1 in `docs/research/telegram-button-presses.rsrch.md`, since the bot now asks for presses.
6. CFG-B8 in `docs/specs/settings.spec.md` has the wording it had before the first task, with nothing added but the lines that would quote a pressed or changed message (BTN-B24).
7. The spec of the outbox has a behaviour for the warning that is logged when a message is kept without its details: one line that names the type of the error and holds no word of the message.
