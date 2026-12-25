# Marked answers

## Purpose

A marked answer is an answer of the brain that a person marked as good or bad. The home keeps it on the home server, in the data folder, with the question and what the answer rests on, so that it can later serve as a test case or be compared with a judge's verdict. What a mark needs is kept when the answer is sent, so that a mark can come days later and after a restart, and is deleted after 2 days where nobody marks it and it holds no finding. A kept answer can also hold a finding, which is not a mark (`answer-findings.spec.md`). `homespeaker marked` reads and deletes the marked answers, and the setup guide tells what is kept. A *kept answer* is one that the store holds, marked or not. Its *details* are what it holds of the question and of the answer (MARK-B6 to MARK-B13 and MARK-B44 to MARK-B46), and its *mark* is what MARK-B14 to MARK-B16 say. The store knows nothing of Telegram.

## Depends on

- `answer-buttons.spec.md`: a press that waited while the bot was stopped, the notice for an answer that is not kept, and a send that may have arrived
- `settings.spec.md`: the data folder, `SPEAKER_CASE_DAYS` and the masking of secrets
- `case-store.spec.md`: how keys are masked in a case, and the listing of cases
- `conversation-memory.spec.md`: what an exchange holds
- `brain.spec.md`: the previous exchange of a chat and the earlier exchanges of a spoken question
- `voice-turn.spec.md`: the earlier exchanges that a spoken question came with, and an answer that a wake word cuts short
- `answer-findings.spec.md`: the finding that a kept answer can hold, and how long such an answer stays
- `outbox.spec.md`: the later tries of a message
- `brain-records.spec.md`: where a reply cuts a result and whether it holds every tool call
- `agent-traces.spec.md`: the versions of the prompts that a run's requests carried
- `evaluation-report.spec.md`: what a run in a report holds and under which names
- Outside: the system clock
- Outside: the file permissions of the operating system

## Does not own

- Which messages have buttons, what a press does and who may press: `answer-buttons.spec.md`
- With which late answer of a message the brain leaves its details: `brain-client.spec.md`
- With which answer of a background task the brain leaves its details: `brain-tasks.spec.md`
- How the details of a late answer travel to the bot: `outbox.spec.md`
- The cases of questions that got no useful answer: `case-store.spec.md`
- A finding, how long an answer that holds one stays and the command `homespeaker findings`: `answer-findings.spec.md`
- What is recorded of a mark on the answer's trace and in the history: `feedback-recording.spec.md`

## Behaviours

### MARK-B1 Kept answers are in the data folder

WHEN a program keeps an answer THE store SHALL write it into the data folder (CFG-B2) as one file for that answer, where every program that shares the folder finds it.

- GIVEN an answer kept by the bot and then marked WHEN `homespeaker marked` runs on the same data folder THEN it lists the answer
- GIVEN a marked answer WHEN `homespeaker unanswered` lists the cases (STORE-B6) THEN the answer is not among them

### MARK-B2 Only the writer's user reads a kept answer

WHEN the store writes a file that holds a kept answer THE store SHALL make it readable and writable by the user it runs as and by no other.

- GIVEN a kept answer WHEN the permissions of its file are read THEN only its owner may read or write it
- GIVEN a kept answer that was marked later WHEN the permissions of its file are read THEN only its owner may read or write it

### MARK-B3 A file is whole or as it was

WHEN the store writes the file of a kept answer THE store SHALL leave either the whole new file or what was there before, never a part of the new one.

- GIVEN a disk that takes a new file and none of its words WHEN a new answer is kept THEN no file of it is left
- GIVEN the same disk WHEN a mark is to be kept THEN the answer's file holds what it held before

### MARK-B4 Keys are masked in a kept answer

WHEN a kept answer would hold the value of a key or secret of a setting that the program keeping it has THE store SHALL hold `**********` in its place, as a case does (STORE-B3).

- GIVEN `ANTHROPIC_API_KEY` set and a question that quotes its value WHEN the answer is kept THEN `**********` stands where the key was

### MARK-B5 An account number only tells the chat

WHEN the store keeps an answer THE store SHALL hold no account number but the one that is part of what tells which chat the answer was sent to.

- GIVEN an answer sent to an approved account WHEN its file is read THEN the account's number stands in what names its chat and nowhere else

### MARK-B34 An answer is kept when it is sent

WHEN an answer has been sent to a chat, or a try to send it has ended with no word whether it arrived (BTN-B32), while `SPEAKER_CASE_DAYS` is above 0 THE store SHALL hold it, not marked until a person marks it, with its details and what tells its chat, unless it could not be written (MARK-B24).

- GIVEN an answer sent while `SPEAKER_CASE_DAYS` is 1 WHEN no button has been pressed THEN the store holds it
- GIVEN an answer sent to a chat WHEN the bot is restarted and a button is then pressed a day later THEN the store still holds the answer
- GIVEN an answer whose sending timed out WHEN nobody marks it THEN the store holds it and deletes it as any other that nobody marked (MARK-B18)

### MARK-B6 A kept answer holds what was asked and answered

WHEN the store keeps an answer THE store SHALL hold with it a new `id`, `asked_at` (when the brain or the text agent was asked, or for a background task when its run began, with its time zone), `way_in` (`speaker` or `Telegram`), `question` (what was asked) and `answer` (the whole text that was sent).

- GIVEN a written question whose long answer was sent in two messages WHEN it is kept THEN `way_in` is `Telegram` and `answer` holds the whole text
- GIVEN the late answer to a spoken question WHEN it is kept THEN `way_in` is `speaker`, `question` is what was heard and `answer` is the text that the owner got
- GIVEN the answer of a background task WHEN it is kept THEN `question` is the request the task was started for and `answer` is the whole message, the line with the request included

### MARK-B7 A kept answer holds earlier exchanges

WHEN the store keeps an answer THE store SHALL hold as `earlier` a list of exchanges (CONV-B1), empty where there is none: the previous exchange of the chat for a written question (BRAIN-B35), every exchange that a spoken question came with (TURN-B30, BRAIN-B18), the oldest first, and none for a background task.

- GIVEN a written question in a chat with two answered questions before it WHEN its answer is kept THEN `earlier` holds the later of those two only
- GIVEN a spoken question that brought two earlier exchanges WHEN its late answer is kept THEN `earlier` holds both, the older first
- GIVEN the answer of a background task asked for in a chat with answered questions before the request WHEN it is kept THEN `earlier` is empty

### MARK-B8 A kept answer holds what was read aloud

WHEN the store keeps an answer THE store SHALL hold as `spoken` the words of the answer that were read aloud, and null for an answer that was only written.

- GIVEN an answer sent to a chat WHEN it is kept THEN `spoken` is null
- GIVEN the late answer to a spoken question, of which nothing was read aloud, WHEN it is kept THEN `spoken` is null

### MARK-B44 An answer cut short holds the sentences sent whole

WHEN the store keeps an answer that a wake word cut short (TURN-B32) THE store SHALL hold as `spoken` only the sentences of it whose audio had been sent to the speaker whole.

- GIVEN an answer of two sentences that a wake word cut short in the second WHEN it is kept THEN `spoken` holds the first sentence and `answer` both
- GIVEN an answer that a wake word cut short in its first sentence WHEN it is kept THEN `spoken` is an empty text and not null
- GIVEN an answer that was sent to its end before the wake word WHEN it is kept THEN `spoken` holds all of it

### MARK-B9 A kept answer holds the run's tool calls

WHEN the store keeps an answer whose tool calls are all known THE store SHALL hold as `tool_calls` the list of them, empty where the run made none.

- GIVEN an answer whose run called no tool WHEN it is kept THEN `tool_calls` is an empty list
- GIVEN an answer whose run searched the web twice WHEN it is kept THEN `tool_calls` holds both searches

### MARK-B10 Tool calls that are not all known are null

WHEN the store keeps an answer whose tool calls are not all known THE store SHALL hold null as `tool_calls`.

- GIVEN a reply that does not say that it holds every tool call of its run (BREC-B37) WHEN its answer is kept THEN `tool_calls` is null

### MARK-B11 A tool call holds what came of it

WHEN the store keeps a tool call of an answer THE store SHALL hold its `name`, `arguments` and `result`, with `result_cut` true where the result was shortened.

- GIVEN a result longer than a reply holds (BREC-B35) WHEN the call is kept THEN `result` is the shortened text and `result_cut` is true
- GIVEN a result of 20 characters WHEN the call is kept THEN `result` holds it whole and `result_cut` is false

### MARK-B12 A kept answer holds the prompts

WHEN the store keeps an answer THE store SHALL hold as `prompts` each prompt that a known model request of its run carried, by name, with the version that was sent, as the run's trace gives it (TRACE-B19).

- GIVEN an answer whose run researched on the web WHEN it is kept THEN `prompts` holds the prompts of the answering model and of the researcher
- GIVEN an answer whose run's prompts are not known WHEN it is kept THEN `prompts` is empty

### MARK-B13 A kept answer holds the models

WHEN the store keeps an answer THE store SHALL hold as `models` the models that the known model requests of its run asked for, each once.

- GIVEN an answer whose run asked one model three times and another once WHEN it is kept THEN `models` holds the two
- GIVEN an answer whose run's requests are not known WHEN it is kept THEN `models` is empty

### MARK-B45 A kept answer holds its trace id

WHEN the store keeps an answer THE store SHALL hold as `trace_id` the id of the trace that holds the turn or run that gave the answer, and null where that was not traced.

- GIVEN `PHOENIX_API_KEY` set WHEN a task's answer is kept THEN `trace_id` is that of the task's run, not of the message that started it
- GIVEN a handed-over spoken question answered late WHEN its answer is kept THEN `trace_id` is that of the turn's trace
- GIVEN no `PHOENIX_API_KEY` WHEN an answer is kept THEN `trace_id` is null

### MARK-B46 A kept answer says that there were more earlier exchanges

WHEN the store keeps an answer THE store SHALL hold `earlier_cut` true where the assistant was given more earlier exchanges than `earlier` holds, and false otherwise.

- GIVEN a written question for which the assistant was given two earlier exchanges WHEN its answer is kept THEN `earlier` holds one and `earlier_cut` is true
- GIVEN a spoken question whose two earlier exchanges are both in `earlier` WHEN its answer is kept THEN `earlier_cut` is false

### MARK-B14 A mark says how an answer was marked

WHEN a person marks a kept answer THE store SHALL hold with it the `verdict` `good` or `bad`, the time of the mark with its time zone as `marked_at`, and as `signal` the kind of signal that made the mark, `button` for a press of a button.

- GIVEN an answer marked with a button WHEN it is read THEN `signal` is `button` and `marked_at` is the time of the press
- GIVEN an answer marked bad WHEN a reason is added a minute later THEN `marked_at` stays

### MARK-B15 Reasons are fixed words

WHEN a reason is added to a mark or taken from it THE store SHALL keep in `reasons` the chosen ones as the words `wrong_facts`, `not_helpful`, `wrong_tone` and `too_long`, as an empty list where none is chosen.

- GIVEN a bad mark with the reasons for wrong facts and for length chosen WHEN it is read THEN `reasons` holds `wrong_facts` and `too_long`
- GIVEN a new bad mark WHEN it is read THEN `reasons` is empty

### MARK-B16 A good mark has no reasons

WHEN an answer is marked good THE store SHALL hold no reason for it.

- GIVEN a bad mark with a reason WHEN the answer is marked good THEN `reasons` is empty

### MARK-B17 A kept answer takes its names from a report

WHEN a kept answer holds something that a run in a report holds too (EREP-B8, EREP-B9) THE store SHALL give it the report's name and kind of value, except that `tool_calls` can be null.

- GIVEN a file of a kept answer WHEN it is read THEN `question`, `earlier`, `asked_at`, `answer`, `spoken` and `tool_calls` are named and typed as in a run of a JSON report
- GIVEN the same file WHEN it is read THEN it holds no `passed`, `seconds`, `error` or `failures`

### MARK-B18 An answer nobody marked is deleted

WHEN more than 48 hours have passed since an answer that was never marked and holds no finding was kept THE running bot SHALL delete it within the following 24 hours, also when no question comes.

- GIVEN an answer never marked and kept 47 hours ago WHEN the bot runs THEN it stays
- GIVEN an answer never marked, kept 4 days ago, and no question since WHEN the bot has run for a day THEN it is gone
- GIVEN `SPEAKER_CASE_DAYS=1` and an answer never marked and kept 30 hours ago WHEN the bot runs THEN it stays

### MARK-B19 A mark taken back leaves time to mark anew

WHEN a mark is taken back from an answer without a finding while `SPEAKER_CASE_DAYS` is above 0 THE running bot SHALL keep the answer until 48 hours after it was kept and at least 24 hours after the take-back, and delete it within the 24 hours that follow.

- GIVEN a mark taken back 5 days after the answer was kept WHEN 23 hours have passed THEN the answer is still kept and can be marked
- GIVEN the same answer WHEN 2 days have passed since the take-back and the bot has run for them THEN it is gone
- GIVEN a mark taken back an hour after the answer was kept WHEN 47 hours have passed since it was kept THEN it is still kept

### MARK-B20 A marked answer stays

WHEN a kept answer is marked THE store SHALL not delete it for its age.

- GIVEN an answer marked a year ago WHEN the bot runs THEN it is still kept
- GIVEN `SPEAKER_CASE_DAYS=1` and an answer marked 30 days ago WHEN the bot starts THEN it is kept

### MARK-B21 With zero days unmarked answers go at the start

WHEN the bot starts while `SPEAKER_CASE_DAYS` is 0 THE bot SHALL delete every kept answer that is not marked and holds no finding.

- GIVEN a marked answer, an unmarked one without a finding and `SPEAKER_CASE_DAYS` set to 0 WHEN the bot starts THEN only the marked one is left
- GIVEN the same setting and a thumbs-up pressed under an unmarked answer without a finding while the bot was stopped WHEN the bot starts THEN the answer is deleted and the press is told that it is too old to mark (BTN-B20)

### MARK-B22 With zero days nothing new is kept

WHEN an answer is sent while `SPEAKER_CASE_DAYS` is 0 THE store SHALL keep nothing of it.

- GIVEN `SPEAKER_CASE_DAYS=0` WHEN the brain answers a question THEN no file of the answer is written
- GIVEN `SPEAKER_CASE_DAYS=1` WHEN the brain answers a question THEN the answer is kept

### MARK-B23 With zero days a take-back deletes

WHEN a mark is taken back from an answer without a finding while `SPEAKER_CASE_DAYS` is 0 THE store SHALL delete the answer.

- GIVEN `SPEAKER_CASE_DAYS=0` and a marked answer without a finding WHEN its mark is taken back THEN nothing of the answer is kept

### MARK-B24 A failed write warns by the type of its error

WHEN the store cannot write a kept answer or a change to it THE store SHALL log one warning that names the type of the error and holds nothing else of the error, the answer or the chat.

- GIVEN a folder that cannot be written WHEN an answer is to be kept THEN one warning names the error's type and holds no word of the answer
- GIVEN a full disk WHEN a mark cannot be kept THEN one warning names the type of the error only

### MARK-B25 A kept answer's words go nowhere else

WHEN an answer is kept or marked THE store SHALL put no word of it into a log line of any level, the journal, a trace, an issue or a message.

- GIVEN `SPEAKER_LOG_LEVEL=DEBUG` WHEN an answer is kept and then marked THEN no line that this writes holds a word of it
- GIVEN an answer marked bad with a reason WHEN the bot's alerts and issues of the next day are made THEN none is about the mark or holds a word of the answer

### MARK-B26 The command lists the marked answers

WHEN `homespeaker marked` runs THE command SHALL print each marked answer with its `id`, `asked_at`, `verdict` and `reasons`, and no word of its question, answer or earlier exchanges.

- GIVEN two marked answers WHEN `homespeaker marked` runs THEN both are printed with these facts and no word of a question or an answer
- GIVEN a bad mark with two reasons WHEN the answers are listed THEN both reasons are printed
- GIVEN a marked answer whose file holds no `finding` WHEN the answers are listed THEN it is printed with these facts

### MARK-B27 The command shows one marked answer in full

WHEN `homespeaker marked show` is given the id of a marked answer THE command SHALL print that answer's `id`, details and mark in full.

- GIVEN two marked answers WHEN one's id is given THEN its question, answer, tool calls, verdict and reasons are printed and nothing of the other

### MARK-B28 The command prints all marked answers as JSON

WHEN `homespeaker marked show --all --json` runs THE command SHALL print one JSON list with an object for each marked answer that holds its `id`, details and mark under their names (MARK-B6 to MARK-B15, MARK-B45, MARK-B46).

- GIVEN two marked answers WHEN the command runs THEN its output reads as a JSON list of two objects, each with its `id`, `question`, `tool_calls` and `verdict`

### MARK-B29 The command deletes one marked answer

WHEN `homespeaker marked delete` is given the id of a marked answer without a finding THE command SHALL delete that answer only, its details included.

- GIVEN three marked answers WHEN one is deleted THEN the listing holds the other two

### MARK-B30 The command deletes all marked answers

WHEN `homespeaker marked delete --all` runs THE command SHALL delete every marked answer without a finding, its details included.

- GIVEN two marked answers WHEN all are deleted THEN the listing holds none

### MARK-B42 Deleting a marked answer keeps its finding

WHEN `homespeaker marked delete`, with an id or with `--all`, reaches a marked answer that holds a finding THE command SHALL remove its mark only.

- GIVEN a marked answer with a finding WHEN `homespeaker marked delete --all` runs THEN `homespeaker marked` lists nothing and `homespeaker findings` lists that answer

### MARK-B43 The command prints no finding

WHEN `homespeaker marked`, in any of its forms, prints an answer that holds a finding THE command SHALL print nothing of the finding.

- GIVEN a marked answer with a finding WHEN `homespeaker marked show --all --json` runs THEN its object holds no `finding`

### MARK-B31 An unknown id is an error

WHEN `homespeaker marked show` or `homespeaker marked delete` is given an id that no marked answer has THE command SHALL print a message and exit with a code other than 0.

- GIVEN an id that nothing has WHEN `show` is given it THEN a message is printed and the exit code is not 0
- GIVEN the id of a kept answer that is not marked WHEN `delete` is given it THEN the same happens and the answer stays kept

### MARK-B32 An answer that is not marked is never shown

WHEN `homespeaker marked` lists or shows answers THE command SHALL leave out every kept answer that is not marked.

- GIVEN one marked and one unmarked answer WHEN `homespeaker marked show --all --json` runs THEN the list holds one object

### MARK-B33 The setup guide says what is kept

WHEN the setup guide is read THE repository SHALL say in it what the two buttons do, that sent answers with their questions are kept for 2 days, or, where they hold a finding, for 30 days from its reading (FIND-B8), and marked ones until deleted, where, how to list and delete them, and how to turn the buttons off.

- GIVEN `docs/setup-guide.md` WHEN its part on the buttons is read THEN it names the data folder, the 2 days, the 30 days, the forms of `homespeaker marked` that list, show and delete, and `SPEAKER_CASE_DAYS=0`

### MARK-B35 Old unmarked answers go after the waiting presses

WHEN the bot has fetched the presses that Telegram held for it at its start, none included, and done what they ask (BTN-B19) THE bot SHALL delete every unmarked answer without a finding kept more than 48 hours ago, save one whose mark was taken back in the last 24 hours.

- GIVEN an unmarked answer kept 3 days ago and no waiting press WHEN the bot starts and reaches Telegram THEN the answer is gone before the bot has run for an hour
- GIVEN a thumbs-up pressed while the bot was stopped, under an unmarked answer kept 3 days ago WHEN the bot starts THEN the answer is marked and stays (MARK-B20)
- GIVEN an unmarked answer kept 47 hours ago WHEN the bot starts THEN it stays

### MARK-B36 An hour after a start the deletion waits for no press

WHEN an hour has passed since a start of the bot THE bot SHALL delete every answer that MARK-B35 would delete at that time, also where it has not reached Telegram and a press on one of them still waits there.

- GIVEN Telegram out of reach for two hours after a start and a thumbs-up that waits there under an unmarked answer kept 3 days ago WHEN Telegram is reached THEN the answer is gone and the press is told that it is too old to mark (BTN-B20)
- GIVEN Telegram out of reach for 30 minutes after a start and the same press WHEN Telegram is reached THEN the answer is marked good

### MARK-B37 A file that does not hold an answer is listed by no command

WHEN a file among the kept answers does not hold a kept answer THE store SHALL leave it out of every command's listing of answers.

- GIVEN the file of a marked answer cut off in its middle WHEN `homespeaker marked` lists the answers THEN it lists the others and not this one

### MARK-B38 Such a file is not deleted for its age

WHEN a file among the kept answers does not hold a kept answer THE running bot SHALL not delete it for its age.

- GIVEN such a file written a week ago WHEN the bot runs THEN it is still there

### MARK-B39 What an unfinished write left is deleted

WHEN what an unfinished write of a kept answer left is more than 48 hours old, or is there while `SPEAKER_CASE_DAYS` is 0, THE running bot SHALL delete it within the following 24 hours.

- GIVEN what a write cut off 49 hours ago left WHEN the bot has run for a day THEN it is gone
- GIVEN `SPEAKER_CASE_DAYS=2` and what a write cut off 47 hours ago left WHEN the bot runs THEN it stays

### MARK-B40 Deleting all marked answers clears what unfinished writes left

WHEN `homespeaker marked delete --all` runs THE command SHALL delete what unfinished writes of kept answers left, however new.

- GIVEN what a write cut off a minute ago left WHEN the command runs THEN it is gone

### MARK-B41 A later try keeps the answer under its id

WHEN the bot tries a message of the outbox once more (OUT-B12) THE store SHALL keep its answer under the id that it has, counting its 48 hours from the latest try.

- GIVEN an unmarked answer whose message is tried once more a day after the first try WHEN 47 hours have passed since the later try THEN it is still kept
- GIVEN a marked answer whose message is tried once more WHEN the try is made THEN its mark and its words are unchanged

## Acceptance criteria

- MARK-AC1 (MARK-B1): An answer kept by the bot and marked is listed by `homespeaker marked` on the same data folder and by no form of `homespeaker unanswered`
- MARK-AC2 (MARK-B2, MARK-B3): Every file of a kept answer is readable and writable by its owner only, and a write that fails leaves no new file and the file that was there unchanged
- MARK-AC3 (MARK-B4, MARK-B5): A kept answer that quotes a set key holds `**********` in its place, and holds an account number only in what names its chat
- MARK-AC4 (MARK-B6, MARK-B8): Kept answers of a written question, a late spoken one and a background task each hold an id, `asked_at` with its zone, `way_in`, the question, the whole text sent and a `spoken` that is null
- MARK-AC5 (MARK-B7): For a written question in a chat with two answered ones before it, `earlier` holds the later of the two only; for a spoken question it holds every exchange that it brought, the oldest first; and for a background task's answer it is empty
- MARK-AC6 (MARK-B9, MARK-B10, MARK-B11): `tool_calls` is empty where no call was made and null where not all are known, and otherwise holds each call's name, arguments and result, with `result_cut` true for a shortened one
- MARK-AC7 (MARK-B12, MARK-B13): `prompts` names each carried prompt with the version sent and `models` each asked model once, and both are empty where the requests are not known
- MARK-AC8 (MARK-B14): A marked answer holds `good` or `bad`, a `marked_at` with its zone that a reason does not move, and `signal` `button` for a press
- MARK-AC9 (MARK-B15, MARK-B16): `reasons` holds the chosen fixed words, and is empty with none chosen and for a good mark
- MARK-AC10 (MARK-B17): In a file of a kept answer the fields that a run of a JSON report has too carry the report's names and kinds of value, and there is no `passed`, `seconds`, `error` or `failures`
- MARK-AC11 (MARK-B18): While the bot runs, an answer never marked and without a finding is gone within a day after its 48 hours, also with no question, and one 47 hours old stays, also with `SPEAKER_CASE_DAYS=1`
- MARK-AC12 (MARK-B19): After a take-back an answer without a finding can be marked for at least 24 hours and until 48 hours after it was kept, and is gone within a day after both
- MARK-AC13 (MARK-B20): A marked answer is still kept after a year and after a start of the bot with `SPEAKER_CASE_DAYS=1`
- MARK-AC14 (MARK-B21, MARK-B22, MARK-B23): With `SPEAKER_CASE_DAYS=0` a start of the bot deletes the unmarked answers without a finding, so that a press that waited on one is told that it is too old, and keeps the marked, no new answer is kept and a take-back deletes an answer without a finding
- MARK-AC22 (MARK-B35): After a start that reaches Telegram, an unmarked answer without a finding, older than 48 hours and with no take-back in the last 24, is gone before the bot has run for an hour, one that a waiting press marked is kept with its mark, and a younger one stays
- MARK-AC23 (MARK-B36): With Telegram out of reach for more than an hour after a start, unmarked answers without a finding older than 48 hours are deleted all the same, and a press that waited on one is told that it is too old to mark
- MARK-AC15 (MARK-B24, MARK-B25): A write that fails logs one warning with the type of the error and no word of the answer, and keeping or marking puts no word of the answer into a log line, the journal, a trace, an issue or a message
- MARK-AC16 (MARK-B26, MARK-B27): `homespeaker marked` prints each marked answer's id, time, verdict and reasons without its words, also for a file that holds no `finding`, and `show` with an id prints that answer in full and no other
- MARK-AC17 (MARK-B28, MARK-B32): `homespeaker marked show --all --json` prints a JSON list with every marked answer in full and none that is not marked
- MARK-AC18 (MARK-B29, MARK-B30): `delete` with an id removes that answer only and `delete --all` every marked one, where they hold no finding
- MARK-AC19 (MARK-B31): `show` and `delete` with an unknown id, or with that of an answer not marked, print a message, exit with a code other than 0 and change nothing
- MARK-AC20 (MARK-B33): The setup guide says what the buttons do, that sent answers with their questions are kept for 2 days, or for 30 days from a reading where they hold a finding, and marked ones until deleted, where, how to list and delete them and how to turn the buttons off
- MARK-AC21 (MARK-B34): With `SPEAKER_CASE_DAYS` above 0 every answer sent to a chat, and every one with a try to send it that ended with no word whether it arrived, is held with its details before any button is pressed, also after a restart of the bot
- MARK-AC24 (MARK-B37, MARK-B38): A file among the kept answers that does not hold one is listed by neither `homespeaker marked` nor `homespeaker findings` and is not deleted for its age
- MARK-AC25 (MARK-B39, MARK-B40): The running bot deletes what an unfinished write left once it is 48 hours old, or whatever its age with `SPEAKER_CASE_DAYS=0`, and `delete --all` deletes it however new
- MARK-AC26 (MARK-B41): A later try of an outbox message keeps its answer under the same id, its 48 hours counted from that try, and leaves a marked answer unchanged
- MARK-AC27 (MARK-B42, MARK-B43): No form of `homespeaker marked` prints a finding, and its `delete` removes only the mark of an answer that holds one
- MARK-AC28 (MARK-B8, MARK-B44): The kept answer of a spoken question holds as `spoken` the whole answer where it was sent to its end, and where a wake word cut it short only the sentences that had been sent whole, an empty text where there was none
- MARK-AC29 (MARK-B45): A kept answer holds as `trace_id` the trace of the turn or run that gave it, the turn's for a handed-over question, and null where nothing was traced
- MARK-AC30 (MARK-B46): `earlier_cut` is true where the assistant was given more earlier exchanges than the kept answer holds, and false otherwise
