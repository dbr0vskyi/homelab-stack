# Review: telegram-thumbs

## Findings

1. `src/homespeaker/marked/store.py:249` blocking: lost mark (criterion 5). `tidied` runs `tidy()` as the bot starts, before polling (`src/homespeaker/telegram/bot.py:386`), and `_is_due` deletes any unmarked answer older than 48 hours at once. A press made while the bot was stopped, on an answer still kept when pressed (say at hour 47, with the bot started again at hour 50), finds its answer deleted by this first tidy. The person is told it is too old, the buttons go and nothing is marked. Criterion 9 allows a day after the 2 days, so the waiting press could be done first. The test of a waiting press (`tests/test_answer_buttons.py:668`) uses an answer only 2 hours old.
2. `src/homespeaker/outbox.py:79` blocking: missing warning (criterion 10). When the disk takes a late answer's or a task's message only without its details, `send` writes it again without them and logs nothing. The bot then gets no details, never calls `keep`, and so never warns. The answer arrives without buttons on a full disk, and no warning names the error's type. The test (`tests/test_outbox.py:90`) checks no log line.
3. `src/homespeaker/telegram/buttons.py:240` not blocking: a `RetryAfter` from Telegram is retried after the fixed 1, 2 and 5 seconds, ignoring the wait it names. If quick taps ran into a flood limit longer than 8 seconds, the last change of buttons would be given up and the chat would show something other than what is kept.
4. `.env.example:109` not blocking: the comment on `SPEAKER_CASE_DAYS` speaks of unanswered questions only. `0` now also turns the answer buttons off and deletes unmarked answers, and nothing here says so.

## Examined


1. `src/homespeaker/telegram/bot.py:152` details are made only for a reply with no failure that is not pending; thumbs go under the last part (`buttons.py` `send_answer`); late and task answers get details in `brain/service.py`; notices, reminders and alerts get none
2. `src/homespeaker/telegram/buttons.py:166` a press applies the mark, ends the progress sign and redraws with take-back and, for bad, four reasons; no model is called
3. `src/homespeaker/marked/store.py:102` reasons toggle on a bad mark only, take-back clears verdict and reasons, and a lock for each chat keeps presses in order; see finding 3 for the redraw under a flood limit
4. `src/homespeaker/telegram/buttons.py:154` unapproved account, group, other chat and unknown data are refused with no request and a log line without words or numbers; the kept answer's chat is checked at line 171
5. `src/homespeaker/marked/store.py:249` a press after a restart works by the id in the button, but the tidy at the start can delete the answer of a waiting press (finding 1)
6. `src/homespeaker/telegram/buttons.py:195` an answer not held gets the too-old notice and its buttons are removed
7. `src/homespeaker/marked/answers.py:55` the fields, the fixed reason words, `result_cut` and null or empty `tool_calls` match the criterion, as fed by the bot and by `brain/service.py`
8. `src/homespeaker/marked/store.py:46` one file for each answer, written by `write_whole` (mode 0600, rename), keys of the keeping program's settings masked, account number only in `chat`
9. `src/homespeaker/marked/store.py:175` hourly tidy deletes unmarked answers after 48 hours and never marked ones; with 0 days nothing is kept and unmarked ones go at the start
10. `src/homespeaker/outbox.py:79` a failed `keep` warns once by type and a refused send discards the answer; a press that cannot be written is told; the outbox's fallback drops details without a warning (finding 2)
11. `src/homespeaker/telegram/buttons.py:145` presses have locks of their own, apart from the locks of the questions
12. `src/homespeaker/cli.py:697` list, show, show all as JSON and both deletes act on marked answers only, and an unknown id exits 2
13. `src/homespeaker/telegram/bot.py:71` the filter drops library lines with a `callback_query` field, and the change of buttons runs with the quoting loggers withheld (`buttons.py:232`)
14. `src/homespeaker/telegram/bot.py:417` only senders of messages are listed, and the one request passes no offset, so nothing is taken away
15. `docs/setup-guide.md:170` the section says what the buttons do, the 2 days, marked until deleted, where, how to list and delete and `SPEAKER_CASE_DAYS=0`
