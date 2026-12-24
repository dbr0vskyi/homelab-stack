# Answer buttons

## Purpose

The Telegram bot shows a thumbs-up and a thumbs-down button under each answer of the brain, so that a person says with one press whether the answer was good, and after a thumbs-down why. An *answer* here is the text of the brain's reply to a question that the bot asked it, where that reply names no failure and is not pending, or the text of a message of the outbox that holds the details of an answer. The two buttons are the *thumbs*, and a *press* is a tap on any button under an answer. What a mark keeps, for how long, and the command that reads the marked answers are in `marked-answers.spec.md`.

## Depends on

- `telegram-bot.spec.md`: the approved accounts, a long message's parts, the typing sign and the requests that the bot sends to the Claude API
- `marked-answers.spec.md`: what is kept of an answer and of its mark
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

### BTN-B5 An answer that is not taken keeps nothing

WHEN Telegram does not take an answer, or a part of it, THE bot SHALL keep nothing of it for the buttons.

- GIVEN an answer in two messages whose second Telegram refuses WHEN the bot has tried THEN no kept answer holds it
- GIVEN a late answer that Telegram does not take for the moment (OUT-B12) WHEN a later try succeeds THEN it has both thumbs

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

- GIVEN `SPEAKER_CASE_DAYS=0` and a marked answer WHEN the mark is taken back THEN the answer has no button and nothing of it is kept (MARK-B23)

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

WHEN the bot starts while Telegram still holds a press of an approved account under a kept answer of its chat THE bot SHALL do what the press asks, also where Telegram takes no reply to that press.

- GIVEN a thumbs-down pressed an hour before the start of a stopped bot WHEN the bot starts THEN the answer is marked bad and shows the reasons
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

## Acceptance criteria

- BTN-AC1 (BTN-B1): An answer that the bot sends, a long one, a late one, a background task's and one at a limit included, has a thumbs-up and a thumbs-down button under its last part only
- BTN-AC2 (BTN-B2): The greeting, a hint, the sentence of a failed question, the sentence that an answer will follow, a reminder and an alert have no button
- BTN-AC3 (BTN-B3, BTN-B4): Where the answer cannot be kept, or `SPEAKER_CASE_DAYS` is 0, the whole answer arrives without buttons
- BTN-AC4 (BTN-B5): After Telegram did not take an answer or a part of it, no kept answer holds it
- BTN-AC5 (BTN-B6, BTN-B7, BTN-B8): A press of a thumb marks the answer good or bad and shows the mark and the button that takes it back, after a thumbs-down with the four reasons too
- BTN-AC6 (BTN-B9): A tap on a reason adds it to the kept mark and a second tap takes it away, also with `SPEAKER_CASE_DAYS=0`
- BTN-AC7 (BTN-B10, BTN-B11): Taking a mark back removes it with its reasons and shows both thumbs, and with `SPEAKER_CASE_DAYS=0` removes the buttons
- BTN-AC8 (BTN-B12, BTN-B13): Marking, choosing a reason and taking a mark back send no new message to a chat, and no press sends a request to a model
- BTN-AC9 (BTN-B14): After several presses made before the buttons change, what is kept and what the chat shows agree with the last
- BTN-AC10 (BTN-B15): A press while an answer is being made in the chat is shown before that answer arrives
- BTN-AC11 (BTN-B16, BTN-B17): A press of an account that is not approved, from a group, on another chat's answer or with unknown data changes nothing, sends nothing and is logged without words or numbers
- BTN-AC12 (BTN-B18, BTN-B19): A button under an answer sent ahead of a restart of the bot marks that answer, and a press made while the bot was stopped is done once it runs, also where Telegram takes no reply to it
- BTN-AC13 (BTN-B20, BTN-B21): A press under an answer that is not kept gets the notice that it is too old to mark, and its buttons go away
- BTN-AC14 (BTN-B22, BTN-B23): With a store that cannot be written a press is told that it was not kept, and the buttons show what is kept
- BTN-AC15 (BTN-B24): With `SPEAKER_LOG_LEVEL=DEBUG`, presses and the changes of buttons leave no log line that holds a word of the question or of the answer
