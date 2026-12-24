# Review: telegram-thumbs

## Findings

1. `src/homespeaker/marked/store.py:259` not blocking: the first hourly tidy counts from the start of the process, not from the first fetch of updates. `run_polling` retries without end while the network is away (`bootstrap_retries=-1`), so after more than an hour without Telegram at a start, an unmarked answer past its 48 hours is deleted before its waiting press is fetched, and that press is told "too old" instead of being kept (criterion 5, BTN-B19). It needs a long outage right at a start.
2. `src/homespeaker/telegram/buttons.py:118` not blocking: every failed send discards the kept answer, a time-out included, although Telegram may have taken the message before the reply timed out. The chat then shows a fresh answer with thumbs whose press says "This answer is too old to mark." Keeping it in that case has the opposite cost under criterion 10, so this is a trade-off to decide or to document.
3. `src/homespeaker/telegram/buttons.py:243` not blocking: a `RetryAfter` (flood limit after many quick taps) is retried after the fixed 1, 2 and 5 seconds and its `retry_after` is ignored. When Telegram asks for a longer wait, the buttons stay stale while the store holds the newer mark (criterion 3).
4. `src/homespeaker/telegram/bot.py:307` not blocking: the comment "`_UPDATES` asks for nothing else" is no longer true, as `_UPDATES` now asks for `callback_query` too.
5. `src/homespeaker/telegram/bot.py:427` not blocking: the printed line says Telegram gives "at most 100 waiting messages", but presses of buttons now count towards the 100 as well, so it can appear with fewer than 100 messages waiting and does not say why.
6. `tests/test_answer_buttons.py:165` not blocking: no test through the bot checks that `prompts` and `models` of a written answer come from the reply's model calls (criterion 7). The tests of these two fields call `details_of` directly, so a bot that passed no model calls would still pass them.
7. `docs/specs/settings.spec.md:72` not blocking: the CFG-B8 line is also reworded where its behaviour does not change ("whatever it holds" is gone, "exactly those whose level is" became "exactly those at"), while CFG-AC8 still says "one that quotes nothing included". This is a collateral spec edit.

## Examined


1. `src/homespeaker/telegram/bot.py:152` details are made only for a reply with no failure that is not pending; `send_answer` puts thumbs under the last part only; late and task answers get details in `brain/service.py` (`_finish`, `_task_details`); reminders, notices, greetings, hints and alerts are sent without them.
2. `src/homespeaker/telegram/buttons.py:79` `_keyboard` shows the mark and the take-back, with the four reasons after a thumbs-down; a press only edits the buttons and calls the store, with no model request and no new message.
3. `src/homespeaker/marked/store.py:102` a reason is toggled on a bad mark only, a good mark resets the reasons, a take-back clears them; presses of a chat run one at a time under an `asyncio.Lock` taken before any await.
4. `src/homespeaker/telegram/buttons.py:154` account, private chat, chat number and data are checked, then the answer's chat against the presser's; a refused press makes no request and logs a fixed line.
5. `src/homespeaker/telegram/bot.py:386` the bot polls for `message` and `callback_query`, the id in the button names a file, and with days above 0 nothing is tidied at the start; a refused reply to a press is suppressed (see finding 1).
6. `src/homespeaker/telegram/buttons.py:195` an answer that is not held gets the "too old" notice and its buttons are removed.
7. `src/homespeaker/marked/answers.py:89` `details_of` and `KeptAnswer` hold every field the criterion names; calls not all known give null, and `result_cut` covers results that a reply already cut to 2000 characters.
8. `src/homespeaker/marked/store.py:46` `keep` masks every text, the chat name is the only place with the account number, and `write_whole` writes through a `mkstemp` file (owner only) and a rename.
9. `src/homespeaker/marked/store.py:175` `_is_due` keeps marked answers, deletes unmarked ones after 48 hours (and 24 hours after a take-back), and with 0 days all unmarked ones at the start; `keep` returns early with 0 days.
10. `src/homespeaker/marked/store.py:65` a failed write warns with the error's type and gives no buttons; a press that cannot be written is told so and the buttons are redrawn from the store; a failed send discards the kept answer.
11. `src/homespeaker/telegram/buttons.py:145` presses have their own locks, apart from the questions' locks, and `concurrent_updates(True)` is set.
12. `src/homespeaker/cli.py:697` list, `show <id>`, `show --all --json`, `delete <id>` and `delete --all` act on marked answers only; an unknown or unmarked id prints a message and exits 2.
13. `src/homespeaker/telegram/bot.py:72` the filter now drops library lines with a `callback_query` field, and the change of buttons runs with the quoting loggers withheld; the bot's own new log lines hold no words or numbers.
14. `src/homespeaker/telegram/bot.py:417` the listing takes users from messages only, and asks for both kinds with no offset.
15. `docs/setup-guide.md:170` the part says what the buttons do, the 2 days, where the files are, the commands and `SPEAKER_CASE_DAYS=0`.

## Earlier review

1. `src/homespeaker/marked/store.py:249` blocking: a missing result (criterion 5). The bot tidies before it polls, so a press made while it was stopped, under an answer that was then younger than 48 hours, is lost if the answer is older than 48 hours at the start: the file is deleted first, the press is told "too old" and nothing is marked Visit: built
2. `src/homespeaker/outbox.py:79` blocking: a missing result (criterion 10). When the disk takes a late or task answer's message only without its details, it is written so and nothing is logged; the answer then arrives without buttons and no warning names the type of the error Visit: built
3. `src/homespeaker/telegram/buttons.py:240` not blocking: a rate-limit refusal is retried after 1, 2 and 5 seconds whatever wait Telegram asks for; if that wait is longer, for example after many quick taps, the buttons stay behind what is kept
4. `.env.example:109` not blocking: the comment on `SPEAKER_CASE_DAYS` speaks of unanswered questions only, and not that 0 also turns the buttons off and deletes unmarked answers at the bot's start
