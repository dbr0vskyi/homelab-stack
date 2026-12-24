# Triage: telegram-thumbs

## Task

`docs/tasks/telegram-thumbs.task.md`: under each answer of the smart agent the Telegram bot shows a thumbs-up and a thumbs-down button, and the marked answer is kept on the Pi.

The task file also has the sections `Builds on` (the code it starts from) and `Decided` (choices already made: a store of its own beside `unanswered/`, 2 days for unmarked answers, the words travel with a late answer in its outbox message, the four reasons, a store that knows nothing of Telegram, and more). The later steps read them there; they bind like the criteria.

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

## Intent

- Goal: the owner learns which real answers of the smart agent were good or bad, and keeps those answers with what they rest on, so they can later become test cases or be compared with the model judge
- In scope: the two buttons, the take-back and the four reasons; keeping what a mark needs at sending time, also for late answers and background task results; a store of marked answers that knows nothing of Telegram; the `homespeaker marked` commands; the setup guide; the specs first
- Out of scope: notes in the person's own words; reading feedback from the course of a conversation; turning marked answers into test cases or rated answers; any issue, daily message, journal entry or trace from a mark; buttons on answers of the speaker that never reach Telegram; a new field in the socket's messages
- Assumptions:
  - A1: "the smart agent" is the brain of `docs/specs/brain.spec.md`. If wrong: other answers get buttons and the specs name the wrong source
  - A2: the late result of a voice question, which goes to the owner's chat, is a late answer and gets buttons. If wrong: the outbox part is added for `telegram` messages only
  - A3: `spoken` is null for that late voice result, because nothing of it was read aloud. If wrong: the outbox message also carries the spoken part and one field rule changes
  - A4: an answer that a limit cut short, with the sentence that says so, and a question the brain asks back are answers and get buttons. If wrong: the rule of which messages have buttons is narrowed
  - A5: the 2 days of an unmarked answer hold whatever `SPEAKER_CASE_DAYS` above 0 says, also 1. If wrong: the age is the smaller of the two
  - A6: `homespeaker marked delete` removes the answer's words entirely, so a later press under it gets the notice of criterion 6. If wrong: deleting leaves an unmarked record for the rest of its 2 days

## Existing documents

- `docs/specs/telegram-bot.spec.md`: sending answers, long messages (TGB-B23), who is served (TGB-B3), log rules (TGB-B12), waiting texts after a stop (TGB-B22), `--list-accounts` (TGB-B15, B37, B38). Nothing on buttons or presses
- `docs/specs/outbox.spec.md`: messages left by programs, their sending, retries and drops. A message is a text and a conversation
- `docs/specs/brain-client.spec.md`: pending reply and the late result through the outbox (BASK-B4)
- `docs/specs/brain-tasks.spec.md`: what is sent at the end of a task and its first line (BTASK-B15, B16), resending after a restart
- `docs/specs/reminders.spec.md`: a due reminder goes to its chat (no buttons)
- `docs/specs/brain-records.spec.md`: what a reply holds: model calls, tool calls, texts cut at a fixed number (BREC-B35), whether every call is there (BREC-B37), none when pending (BREC-B2)
- `docs/specs/case-store.spec.md`: the store of cases: permissions, masked keys, age, `SPEAKER_CASE_DAYS=0`, the command and the setup guide. The closest model for the new store
- `docs/specs/feature-requests.spec.md`: a store that only the owner empties; FREQ-B19 on log lines of the libraries
- `docs/specs/judge-check.spec.md`, `docs/specs/evaluation-report.spec.md`: the rated answers and the shape of a run in a report
- `docs/specs/settings.spec.md`: `SPEAKER_CASE_DAYS` and the data folder
- `docs/adr/telegram-bot-with-python-telegram-bot.adr.md`: the library; names buttons as a later step. No criterion contradicts it
- `docs/research/telegram-polling-across-restarts.rsrch.md`: the bot and `--list-accounts` ask for `message` updates only; nothing on button presses
- `docs/research/telegram-library-log-lines-that-quote-a-message.rsrch.md`: library log lines that quote messages

## Uncertainties

- U1 data: the task says the file has the shape of a run in a report (`RunResult`, `src/homespeaker/evaluation/report.py`), but criterion 7 lists other fields; `RunResult` requires `passed`, `seconds`, `error` and `failures` and takes no null `tool_calls`. Must a kept file load as a `RunResult`? Shapes the format of the kept file. Route: owner
- U2 life cycle: after a mark is taken back, how long are the answer's words kept, above all when it was sent more than 2 days ago? Shapes whether a corrected tap can always be made (criterion 3) and when the file goes (criterion 9). Route: owner
- U3 life cycle: with `SPEAKER_CASE_DAYS=0`, do the buttons still under an already marked answer work? Shapes the rule for switching off. Route: owner
- U4 data: what are `question` and `asked_at` of a background task's result: the request the task was started for and its start, or the chat message that led to it? And does `answer` keep the request line of BTASK-B16, which "as it was sent" suggests? Shapes the field rules for late answers. Route: code
- U5 existing behaviour: what of the tool calls, the earlier exchange and the model calls does the brain still hold when it sends a late answer or a task's end, also a task's end sent after a restart (BTASK section on kept ends, CASE-B35)? Shapes when `tool_calls` is null and whether `prompts` and `models` can be empty. Route: code
- U6 limits: a reply cuts a result at 2000 characters and does not say so (`src/homespeaker/brain/reply_parts.py`), and no new socket field is wanted, so how is `result_cut` told for a result of exactly that length? Detail of one field. Route: plan
- U7 failures: in what form is the person told that a press, or a take-back, cannot be kept? Detail of the notice. Route: plan
- U8 life cycle: what does an older bot do with an outbox message that has the new optional part? Detail of the upgrade. Route: plan
- U9 names: what form does the `id` of a marked answer have? Detail. Route: plan

## Gaps

- G1 spec gap: buttons under an answer and marking it (which messages have them, mark, take back, reasons, quick taps, notice for an old answer, no wait for an answer being made). No spec yet; the chat side belongs to `docs/specs/telegram-bot.spec.md` or a capability of its own. Searched `docs/specs/` for "thumb", "button", "callback", "marked", "feedback": no behaviour on it. Findable
- G2 spec gap: keeping answers and their marks (what is kept at sending, fields, kind of signal, permissions, masking, 2 days, `SPEAKER_CASE_DAYS=0`, write failures, setup guide). A new spec, as the task asks; none covers it (`case-store.spec.md` and `feature-requests.spec.md` hold other records). Findable
- G3 spec gap: the commands `homespeaker marked`, `show` and `delete`. Owner: the new spec of G2. Searched `docs/specs/` for "marked": nothing on such a command. Findable
- G4 spec update: who may press, and what a refused press does and logs. `docs/specs/telegram-bot.spec.md` states TGB-B3 and TGB-B12 for messages only. Findable
- G5 research needed: button presses at Telegram: whether presses made while the bot is stopped wait for it, how `allowed_updates` of an earlier request (also that of `--list-accounts`) affects them, how long a press can still be answered, and whether old messages' buttons can be changed. Owner of the rule: `docs/specs/telegram-bot.spec.md` (TGB-B22 is about texts). Searched `docs/research/` for "callback", "allowed_updates": only the note on messages. Findable
- G6 spec update: `--list-accounts` with presses waiting (they are not listed, not taken away, and may count among the 100). `docs/specs/telegram-bot.spec.md`: TGB-B15, TGB-B37, TGB-B38 speak of messages. Findable
- G7 spec update: an outbox message can carry the words for the buttons; one without them is sent as before. `docs/specs/outbox.spec.md`; searched for "button", nothing. Findable
- G8 spec update: the brain leaves those words with a late answer and a task's result, and not with a reminder or an apology. `docs/specs/brain-client.spec.md` (BASK-B4 leaves the `text`) and `docs/specs/brain-tasks.spec.md` (BTASK-B15). Findable
- G9 spec update: the library's log lines that would quote the message above the buttons, and no words of a press above DEBUG. `docs/specs/telegram-bot.spec.md` (TGB-B12); FREQ-B19 covers feature requests only, and the filter in `src/homespeaker/telegram/bot.py` matches quoted and pinned messages only. Findable

## Owner decisions

- U1: Must the file of a marked answer load as a run of a report (`RunResult`) as it is?
  - Options: a) no, it holds the fields of criterion 7, with `RunResult`'s names and types where both have the field; b) yes, it also holds the fields `RunResult` requires, filled with fixed values
  - Default: a
  - If wrong: the work that later rates marked answers must convert them, or the files get extra fields and old ones lack them
- U2: After a mark is taken back, how long are the answer's words kept?
  - Options: a) until 2 days after the answer was sent, like any unmarked one, but never less than a day after the take-back; b) 2 days from the take-back; c) 2 days from the sending only, so an older one goes at the next clean-up
  - Default: a
  - If wrong: a correction of a wrong tap finds the answer gone, or unmarked words stay longer than wanted
- U3: With `SPEAKER_CASE_DAYS=0`, can an already marked answer still be changed by its buttons?
  - Options: a) yes, reasons and take-back work, and an answer taken back is deleted and its buttons go away; b) no, a press gets a notice and only the command deletes it
  - Default: a
  - If wrong: the buttons still change what is kept in a home that turned them off, or a wrong mark can only be removed by the command

## Route

- Deliver: code
- Route: discovery
