# Answer buttons

## Purpose

The Telegram bot shows a thumbs-up and a thumbs-down button under each answer of the brain, so that a person says with one press whether the answer was good, and after a thumbs-down why. An *answer* here is the text of the brain's reply to a question that the bot asked it, where that reply names no failure and is not pending, or the text of a message of the outbox that holds the details of an answer. The two buttons are the *thumbs*, and a *press* is a tap on any button under an answer. What a mark keeps, for how long, and the command that reads the marked answers are in `marked-answers.spec.md`.

## Depends on

- `telegram-bot.spec.md`: the approved accounts, a long message's parts, the typing sign, the requests that the bot sends to the Claude API and the stop grace period of its service
- `marked-answers.spec.md`: what is kept of an answer and of its mark, and when one that is not marked is deleted
- `answer-findings.spec.md`: when an answer that holds a finding is deleted
- `outbox.spec.md`: a late answer that cannot be sent for the moment
- `brain-client.spec.md`: a reply that is pending or names a failure
- `brain-limits.spec.md`: the sentence of an answer at a limit
- Outside: Telegram's Bot API

## Does not own

- What is kept of an answer and of its mark, for how long, and the command `homespeaker marked`: `marked-answers.spec.md`
- With which late answer of a message the brain leaves its details: `brain-client.spec.md`
- With which answer of a background task the brain leaves its details: `brain-tasks.spec.md`
- How a message of the outbox reaches a chat: `outbox.spec.md`
- Who may write to the bot, and what its log holds above DEBUG: `telegram-bot.spec.md`

## Behaviours

### BTN-B1 An answer has the two thumbs

WHEN the bot sends a chat an answer THE bot SHALL show a thumbs-up button and a thumbs-down button under the last part of it (TGB-B23), except where BTN-B3 and BTN-B4 say otherwise.

- GIVEN an answer longer than one message WHEN it is sent THEN only its last part has the buttons
- GIVEN the late answer to a question, or the answer of a background task, WHEN it arrives through the outbox THEN it has both thumbs
- GIVEN an answer that says that a limit was reached (BLIM-B25), or one that asks the person back, WHEN it is sent THEN it has both thumbs

### BTN-B2 Other messages have no buttons

WHEN the bot sends a message that is not an answer THE bot SHALL send it without buttons.

- GIVEN the greeting, a hint or the sentence of a failed question (BASK-B9) WHEN it is sent THEN it has no button
- GIVEN the sentence that the answer will follow (BASK-B3), a reminder or an alert WHEN it is sent THEN it has no button

### BTN-B3 An answer that cannot be kept has no buttons

WHEN the store cannot keep an answer (MARK-B24) THE bot SHALL send the whole of the answer without buttons.

- GIVEN a full disk WHEN the brain answers a question THEN the answer arrives whole with no button
- GIVEN a data folder that takes no new file of the store WHEN a late answer is sent THEN it arrives whole with no button

### BTN-B4 With zero days no answer has buttons

WHEN `SPEAKER_CASE_DAYS` is 0 THE bot SHALL send every answer without buttons.

- GIVEN `SPEAKER_CASE_DAYS=0` WHEN the brain answers a question THEN the answer has no button
- GIVEN the same setting WHEN a late answer that holds its details arrives from the outbox THEN it has no button

### BTN-B5 An answer that Telegram refuses keeps nothing

WHEN Telegram refuses an answer, or a part of it, with the code 400, 401, 403, 404, 409 or 429, after refusing every earlier try to send it, if there was one, THE bot SHALL keep nothing of it for the buttons.

- GIVEN an answer in two messages whose second Telegram refuses as a bad request WHEN the bot has tried THEN no kept answer holds it
- GIVEN a late answer that Telegram answers with a rate limit WHEN a later try succeeds (OUT-B12) THEN it has both thumbs and one answer is kept
- GIVEN a late answer whose first try times out WHEN Telegram refuses the next try as a bad request THEN the answer is still kept

### BTN-B32 An answer that may have arrived stays kept

WHEN a try to send an answer, or a part of it, ends in any other way than with Telegram taking it or refusing it with a code of BTN-B5 THE bot SHALL keep the answer for the buttons as one that was sent, also where Telegram refuses a later try to send it.

- GIVEN an answer whose sending times out although it arrived WHEN its thumbs-up is pressed THEN it is marked good
- GIVEN a late answer whose sending times out WHEN a later try succeeds (OUT-B12) THEN the thumbs of each of its messages that arrived mark it
- GIVEN an answer in two messages whose first meets a server error WHEN the bot has tried THEN the answer is kept although no button of it was sent, and is deleted as any answer nobody marked (MARK-B18)

### BTN-B6 A thumb marks the answer

WHEN an approved account presses a thumb under a kept answer sent to its chat THE bot SHALL mark the answer as good for the thumbs-up and as bad for the thumbs-down (MARK-B14).

- GIVEN an answer with both thumbs WHEN the thumbs-up is pressed THEN `homespeaker marked` lists it as `good`
- GIVEN an answer with both thumbs WHEN the thumbs-down is pressed THEN `homespeaker marked` lists it as `bad`

### BTN-B7 The chat shows the mark

WHEN an answer has been marked by a press THE bot SHALL show under it, in place of the two thumbs, how it is marked and a button that takes the mark back.

- GIVEN an answer WHEN the thumbs-up is pressed THEN the buttons show that it is marked good, with the button that takes it back and no reason
- GIVEN an answer WHEN the thumbs-down is pressed THEN the buttons show that it is marked bad, with the button that takes it back

### BTN-B8 A bad mark offers four reasons

WHEN an answer is marked bad THE bot SHALL show under it, as buttons, the reasons `Wrong facts`, `Didn't help`, `Wrong tone` and `Too long`, each showing whether it is chosen.

- GIVEN an answer WHEN the thumbs-down is pressed THEN the four reasons show, none of them chosen
- GIVEN an answer marked good WHEN its buttons are read THEN they hold no reason

### BTN-B9 A tap adds a reason or takes it away

WHEN an approved account taps a reason under an answer in its chat that is marked bad THE bot SHALL add that reason to the mark where the mark lacks it and take it away where the mark has it.

- GIVEN a bad mark WHEN `Didn't help` and `Too long` are tapped THEN `reasons` holds `not_helpful` and `too_long` and both show as chosen
- GIVEN a chosen reason WHEN it is tapped a second time THEN the mark lacks it and it shows as not chosen
- GIVEN `SPEAKER_CASE_DAYS=0` and an answer marked bad before WHEN a reason is tapped THEN the mark holds it

### BTN-B10 A take-back shows the thumbs

WHEN an approved account takes back the mark of an answer in its chat while `SPEAKER_CASE_DAYS` is above 0 THE bot SHALL remove the kept mark with its reasons and show the two thumbs under the answer.

- GIVEN a bad mark with a reason WHEN it is taken back THEN `homespeaker marked` does not list the answer and both thumbs show
- GIVEN that answer WHEN the thumbs-up is pressed THEN it is marked good with no reason

### BTN-B11 A take-back with zero days removes the buttons

WHEN an approved account takes back the mark of an answer in its chat while `SPEAKER_CASE_DAYS` is 0 THE bot SHALL remove the buttons under the answer.

- GIVEN `SPEAKER_CASE_DAYS=0` and a marked answer without a finding WHEN the mark is taken back THEN the answer has no button and nothing of it is kept (MARK-B23)

### BTN-B12 Marking sends no new message

WHEN a press marks an answer, adds or takes away a reason or takes a mark back THE bot SHALL send no new message to any chat.

- GIVEN an answer WHEN its thumbs, its reasons and the take-back are pressed THEN no message arrives in the chat

### BTN-B13 A press asks no model

WHEN the bot handles a press THE bot SHALL send no request to a model.

- GIVEN an answer WHEN its thumbs, its reasons and the take-back are pressed THEN the bot sends the Claude API nothing (TGB-B43)

### BTN-B14 Presses count in their order

WHEN several presses on one answer have been handled THE bot SHALL keep and show what they ask when applied in the order in which they were made.

- GIVEN an answer with both thumbs WHEN the thumbs-up and then the thumbs-down are tapped before the buttons change THEN it is marked bad, with the reasons shown and none chosen
- GIVEN a bad mark WHEN `Wrong facts` is tapped twice before the buttons change THEN the mark lacks it and it shows as not chosen

### BTN-B15 A press waits for no answer

WHEN a press arrives while the brain works on a question of the same chat THE bot SHALL handle it without waiting for that answer.

- GIVEN a question whose run takes 50 seconds WHEN a thumb of an earlier answer is pressed 5 seconds after it THEN the mark shows while the typing sign is still shown (TGB-B27)

### BTN-B16 A press that is not allowed changes nothing

WHEN a press comes from an account that is not approved, from a group, under an answer sent to another chat or with data that no button of the bot holds THE bot SHALL leave what is kept and what every chat shows as it was.

- GIVEN an account that is not approved WHEN its press arrives THEN nothing is marked and nothing is sent to a chat
- GIVEN an approved account WHEN a press with the data of no button of the bot arrives THEN nothing changes
- GIVEN a kept answer of one account WHEN a press of another approved account names it THEN nothing changes

### BTN-B17 A refused press is logged without words or numbers

WHEN the bot gets a press that BTN-B16 names THE bot SHALL log a line about it that holds no word of a question or of an answer and no account number.

- GIVEN a press of an account that is not approved WHEN it is logged THEN the line holds neither a word of the answer nor the account's number

### BTN-B18 Buttons work after a restart

WHEN a button under an answer sent before the bot last started is pressed THE bot SHALL handle the press as one under an answer sent since.

- GIVEN an answer with both thumbs and a bot that was restarted after it was sent WHEN the thumbs-up is pressed THEN the answer is marked good

### BTN-B19 A press made while the bot was stopped is done

WHEN the bot starts while Telegram still holds a press of an approved account under a kept answer of its chat THE bot SHALL do what the press asks, also where the answer is more than 48 hours old by then and where Telegram takes no reply to that press, unless MARK-B21, MARK-B36, FIND-B8 or FIND-B10 has deleted the answer first.

- GIVEN a thumbs-down pressed while the bot was stopped, under an unmarked answer kept 3 days before the start WHEN the bot starts and reaches Telegram THEN the answer is marked bad and shows the reasons
- GIVEN a press so old that Telegram takes no reply to it WHEN the bot starts THEN the mark is kept all the same
- GIVEN a press made two days before the start, which Telegram has dropped WHEN the bot starts THEN nothing changes

### BTN-B20 A press on an answer that is not kept is told it is too old

WHEN an approved account presses a button under an answer in its chat that the store does not hold THE bot SHALL tell the account that the answer is too old to mark.

- GIVEN an answer never marked and deleted after its 2 days (MARK-B18) WHEN its thumbs-up is pressed THEN the account is told that it is too old to mark

### BTN-B21 The buttons of an answer that is not kept go away

WHEN an approved account presses a button under an answer in its chat that the store does not hold THE bot SHALL remove the buttons under that answer.

- GIVEN an answer deleted after its 2 days WHEN its thumbs-down is pressed THEN it has no button
- GIVEN a marked answer that `homespeaker marked delete` removed WHEN its take-back is pressed THEN it has no button

### BTN-B22 A press that cannot be kept is said

WHEN what a press asks for cannot be kept THE bot SHALL tell the person that it was not kept.

- GIVEN a data folder that cannot be written WHEN a thumb is pressed THEN the person is told so

### BTN-B23 The buttons show what is kept

WHEN what a press asks for cannot be kept THE bot SHALL show under the answer the buttons for what is kept.

- GIVEN a data folder that cannot be written WHEN a thumb is pressed THEN both thumbs still show
- GIVEN a bad mark and a full disk WHEN a reason is tapped THEN the reason does not show as chosen

### BTN-B24 No line of the library quotes a pressed message

WHEN the Telegram library logs a line that would quote the message of a press, or a message whose buttons the bot changes, THE bot SHALL write that line at no log level.

- GIVEN `SPEAKER_LOG_LEVEL=DEBUG` WHEN an answer is pressed and its buttons change THEN no log line holds a word of the answer or of its question
- GIVEN a press that the library cannot read WHEN it would log that press above DEBUG THEN that line too is not written

### BTN-B25 A failed change of buttons is retried

WHEN a change of the buttons under an answer fails, other than as a bad request (BTN-B27) or with a time that Telegram asks the bot to wait (BTN-B28), THE bot SHALL try it at most 3 more times, after waits of 1, 2 and 5 seconds.

- GIVEN a Telegram that answers the first two tries with a server error WHEN a thumb is pressed THEN the third try shows the mark
- GIVEN a Telegram that cannot be reached WHEN a thumb is pressed THEN the bot tries the change 4 times in all

### BTN-B26 A change of buttons that keeps failing is warned about

WHEN the last of the tries of BTN-B25 fails THE bot SHALL give the change up with one warning that names the type of the error and holds nothing else of the error, the message or the chat.

- GIVEN a server error at every try WHEN a thumb is pressed THEN the mark stays kept, the buttons stay as they were and one warning names the type of the error

### BTN-B27 A change of buttons that is a bad request is let be

WHEN Telegram refuses a change of the buttons under an answer as a bad request (code 400) THE bot SHALL try it no further and log no warning.

- GIVEN buttons that are already as asked WHEN Telegram refuses the change of them THEN the bot tries once and logs no warning

### BTN-B28 A change of buttons waits as long as Telegram asks

WHEN Telegram answers a change of the buttons under an answer with a time to wait, as it does at a rate limit, THE bot SHALL make its next try to change those buttons once the time has passed and not sooner, as often as Telegram names such a time.

- GIVEN a Telegram that asks for a wait of 30 seconds WHEN a thumb is pressed THEN the buttons of that answer are not changed for 30 seconds and then show the mark
- GIVEN a Telegram that asks for a wait and at the next try for another WHEN both times have passed THEN the buttons show the mark
- GIVEN a press under an answer that is not kept (BTN-B21) WHEN Telegram asks for a wait before its buttons are removed THEN they are removed once that time has passed

### BTN-B29 One change follows a wait and shows what is kept

WHEN a time that Telegram asked the bot to wait before a change of buttons has passed THE bot SHALL change them once, to the buttons for what is then kept of the answer, however many presses on it were made meanwhile.

- GIVEN a wait of 30 seconds during which the thumbs-down, `Wrong tone` and `Too long` are tapped WHEN it has passed THEN one change shows the bad mark with both reasons chosen
- GIVEN a wait during which the mark is taken back while `SPEAKER_CASE_DAYS` is above 0 WHEN it has passed THEN that change shows the two thumbs
- GIVEN a wait during which the mark is taken back while `SPEAKER_CASE_DAYS` is 0 WHEN it has passed THEN that change removes the buttons

### BTN-B30 A wait holds up nothing else

WHEN the bot waits, as Telegram asked, before a change of the buttons under an answer THE bot SHALL let no press, no question and no message, of that chat or of another, wait for that time.

- GIVEN a wait of 60 seconds WHEN a reason under the same answer is tapped 5 seconds into it THEN `homespeaker marked` shows the reason at once
- GIVEN a wait under an answer of one account WHEN another account presses a thumb THEN its mark is kept at once
- GIVEN a wait of 60 seconds WHEN the account asks a question that the brain answers in 10 seconds THEN the answer arrives before the wait is over

### BTN-B31 A stop gives up a waiting change

WHEN the bot gets SIGTERM while a change of buttons waits for a time that Telegram named THE bot SHALL end without waiting for that time and without making the change.

- GIVEN a wait of 10 minutes WHEN the bot gets SIGTERM THEN it ends within the stop grace period of its service (TGB-B40) and `homespeaker marked` shows the mark as the presses left it
- GIVEN a bot that ended during a wait WHEN it is started and a button under that answer is pressed THEN the buttons show what is then kept

## Acceptance criteria

- BTN-AC1 (BTN-B1): An answer that the bot sends, a long one, a late one, a background task's and one at a limit included, has a thumbs-up and a thumbs-down button under its last part only
- BTN-AC2 (BTN-B2): The greeting, a hint, the sentence of a failed question, the sentence that an answer will follow, a reminder and an alert have no button
- BTN-AC3 (BTN-B3, BTN-B4): Where the answer cannot be kept, or `SPEAKER_CASE_DAYS` is 0, the whole answer arrives without buttons
- BTN-AC4 (BTN-B5): After every try to send an answer was refused with one of the codes of BTN-B5, no kept answer holds it
- BTN-AC16 (BTN-B5, BTN-B32): After a try to send an answer timed out, was cancelled, lost its connection or met a server error, the answer is kept, also where a later try was refused, and a press on a thumb under a message of it that arrived marks it
- BTN-AC5 (BTN-B6, BTN-B7, BTN-B8): A press of a thumb marks the answer good or bad and shows the mark and the button that takes it back, after a thumbs-down with the four reasons too
- BTN-AC6 (BTN-B9): A tap on a reason adds it to the kept mark and a second tap takes it away, also with `SPEAKER_CASE_DAYS=0`
- BTN-AC7 (BTN-B10, BTN-B11): Taking a mark back removes it with its reasons and shows both thumbs, and with `SPEAKER_CASE_DAYS=0` removes the buttons
- BTN-AC8 (BTN-B12, BTN-B13): Marking, choosing a reason and taking a mark back send no new message to a chat, and no press sends a request to a model
- BTN-AC9 (BTN-B14): After several presses made before the buttons change, what is kept and what the chat shows agree with the last
- BTN-AC10 (BTN-B15): A press while an answer is being made in the chat is shown before that answer arrives
- BTN-AC11 (BTN-B16, BTN-B17): A press of an account that is not approved, from a group, on another chat's answer or with unknown data changes nothing, sends nothing and is logged without words or numbers
- BTN-AC12 (BTN-B18, BTN-B19): A button under an answer sent ahead of a restart of the bot marks that answer, and with `SPEAKER_CASE_DAYS` above 0 a press made while the bot was stopped is done once it runs, also under an unmarked answer without a finding more than 48 hours old by then and where Telegram takes no reply to it, as long as the bot reaches Telegram within an hour of its start
- BTN-AC13 (BTN-B20, BTN-B21): A press under an answer that is not kept gets the notice that it is too old to mark, and its buttons go away
- BTN-AC14 (BTN-B22, BTN-B23): With a store that cannot be written a press is told that it was not kept, and the buttons show what is kept
- BTN-AC15 (BTN-B24): With `SPEAKER_LOG_LEVEL=DEBUG`, presses and the changes of buttons leave no log line that holds a word of the question or of the answer
- BTN-AC17 (BTN-B25, BTN-B26): A change of buttons that keeps failing is tried 4 times, 1, 2 and 5 seconds apart, and then given up with one warning that names the type of the error only, while the mark stays kept
- BTN-AC18 (BTN-B27): A change of buttons that Telegram refuses as a bad request is tried once and brings no warning
- BTN-AC19 (BTN-B28, BTN-B29): After Telegram asked the bot to wait, the buttons are not changed before the time it named, and one change then shows what is kept, as the last of the presses made during the wait left it
- BTN-AC20 (BTN-B30): While the bot waits to change buttons, a further press is kept at once, and a press of another account, a question and a message of the outbox are handled without the wait
- BTN-AC21 (BTN-B31): With SIGTERM sent during such a wait, the bot ends within the stop grace period of its service and the mark that was asked for is kept
