# Telegram bot: a thumbs-up and a thumbs-down button under an answer

The owner wants more ways to tell the home whether an answer was good or bad. Under each answer of the smart agent the Telegram bot (`docs/specs/telegram-bot.spec.md`) shows a thumbs-up and a thumbs-down button. A press marks the answer as good or bad, and the marked answer is kept on the Raspberry Pi, where it can later serve as a test case or be compared with the model judge (`docs/specs/judge-check.spec.md`). Change the specs first; what is kept gets a spec of its own.

## Builds on

- `src/homespeaker/telegram/bot.py` sends an answer in `Chat.answer` and a late one in `deliver`, from the outbox. The bot asks Telegram for new messages only (`_UPDATES`), so it does not get presses yet.
- `src/homespeaker/outbox.py` and the three places in `src/homespeaker/brain/service.py` that leave a message there: a late result, the end of a background task and a reminder.
- `src/homespeaker/unanswered/store.py` has `write_whole`, and `src/homespeaker/unanswered/requests.py` shows a store that only the owner empties.
- `Reply` in `src/homespeaker/brain/messages.py` already holds the tool calls, the earlier exchange and the model calls, whose `carried` names each prompt with its version. The socket's messages need no new field.

## Decided

- **A store of its own**, beside `unanswered/` and read by nothing there. Cases lead to public issues and are deleted after some days. A marked answer does neither: no issue, no daily message, no journal, no trace, no log line holds a word of it.
- **What is needed to mark an answer is kept when it is sent**, because a press can come days later and after a restart. An answer that nobody marks is deleted after 2 days, so that little is kept that nobody asked for. A marked one stays until the owner deletes it, or the mark is taken back.
- **The words for the buttons travel with a late answer** in its outbox message, as an optional part. A message without it, also one that an older program left, is sent as before and without buttons.
- **`SPEAKER_CASE_DAYS=0` turns the buttons off**: that setting says that no words of a question are to be kept. Answers already marked stay, as feature requests do.
- **The file has the shape of a run in a report** (`RunResult` in `src/homespeaker/evaluation/report.py`), because the judge reads that shape. Turning marked answers into rated ones is done elsewhere.
- **Reasons are taps, not text.** After a thumbs-down the buttons' place shows how to take the mark back and four reasons, of which none, one or more can be chosen: `Wrong facts`, `Didn't help`, `Wrong tone`, `Too long`. A text written to the bot stays a question to the agent.
- **An answer is never lost or late because of the buttons.** Where the words cannot be kept, the answer is sent without buttons.
- **The store is open for other signals.** Later, feedback will also be read from the course of a conversation, which is a task of its own. So a marked answer says what kind of signal marked it, `button` for all of this task, and the module that keeps marked answers knows nothing of Telegram.
- Notes in the person's own words, reading feedback from a conversation, and the way from a marked answer to a test case are not part of this task.

The repository is public: no real token, account number, name, place or message text in any file or commit; tests and examples use made-up words. Tests never touch the network; Telegram and the agent's socket are replaced at their boundary. English only. The owner is learning Python, so keep the code plain and explain what is unusual. `make check` has to pass at the end.

## Acceptance criteria

1. An answer of the smart agent has a thumbs-up and a thumbs-down button, under its last part when it is long. A late answer and the result of a background task have them too. A greeting, a hint, an apology for a failure, the sentence that an answer will follow, a reminder and an alert have none.
2. A press marks the answer as good or as bad. The chat shows at once how it is marked, with a way to take the mark back, and after a thumbs-down also with the four reasons. No new message is sent and no model is called.
3. A tap on a reason adds it to the mark, and a second tap takes it away. Taking the mark back removes the kept mark with its reasons and shows both thumbs again, so that a wrong tap can be corrected. A good mark has no reasons. When a person taps quickly several times, what is kept and what the chat shows agree with the last tap.
4. Only an approved account can mark, and only an answer that was sent to its own chat. A press by anybody else, one with unknown data and one from a group change nothing, send nothing to a chat, and are logged without words or numbers.
5. A press works after a restart of the bot, and for a press while the bot was stopped the mark is kept once it runs again, also where Telegram no longer takes the reply to that press.
6. A press on an answer whose words are no longer kept gets a short notice that it is too old to mark, and its buttons go away.
7. A marked answer holds `id`, `asked_at` and `marked_at` with their time zone, `way_in`, `question`, `answer` as it was sent, `earlier` (a list of question and answer, empty when there was none), `spoken` (the words read aloud, null for an answer that was only written), `tool_calls`, `prompts` (name to version), `models`, `verdict` (`good` or `bad`), `signal` and `reasons`. A tool call has `name`, `arguments`, `result` and says with `result_cut` when its result was shortened. `tool_calls` is null when the calls are not all known and an empty list when none was made. The reasons are kept as the fixed words `wrong_facts`, `not_helpful`, `wrong_tone` and `too_long`; no reason means that none was given.
8. The files are in the data folder, one per answer, readable and writable by their user only, written whole or not at all, with keys and secrets masked as in a case. They hold no account number except as far as it is needed for criterion 4.
9. While the bot runs, an answer that nobody marked is deleted within a day after its 2 days, also when no question comes. A marked one is never deleted by age. With `SPEAKER_CASE_DAYS=0` no answer gets buttons, nothing new is kept, and the unmarked ones are deleted when the bot starts.
10. When the disk is full, or the folder cannot be written, the answer arrives without buttons and one warning names the type of the error only. When a press cannot be kept, the person is told so, and the chat does not show the answer as marked. When Telegram does not take an answer, nothing of it stays kept for the buttons.
11. A press never waits for an answer that is being made in the same chat.
12. `homespeaker marked` lists the marked answers with id, time, verdict and reasons and without their words. `homespeaker marked show <id>` prints one in full, `homespeaker marked show --all --json` prints all as JSON, and `homespeaker marked delete <id>` or `--all` deletes them. An unknown id gives a message and an exit code other than 0. An answer that is not marked is never listed or shown.
13. No question, answer or account number of a press is in a log line above DEBUG, and the library's lines that would quote the message above the buttons are kept out of the log at every level, as for a reply that quotes a message (FREQ-B19).
14. `homespeaker telegram --list-accounts` still lists only accounts that sent a message, and takes nothing away that waits at Telegram.
15. The setup guide says what the buttons do, that sent answers with their questions are kept for 2 days and marked ones until they are deleted, where, how to list and delete them, and how to turn the buttons off.
