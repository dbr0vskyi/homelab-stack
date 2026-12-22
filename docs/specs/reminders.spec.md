# Reminders

## Purpose

A conversation with the brain sets reminders in words, sees and cancels them there, and gets each one back in that conversation at its time.

## Depends on

- `telegram-bot.spec.md`: the outbox that carries a message the home writes first
- `settings.spec.md`: the time zone
- Outside: the system clock

## Does not own

- How an outbox message reaches a chat: `telegram-bot.spec.md`
- Which conversations there are and what they remember: `brain.spec.md`
- Which tools a voice question gets: `brain.spec.md`

## Behaviours

### REM-B1 A reminder is set for its conversation

WHEN the model answering a text message sets a reminder for a time to come THE brain SHALL keep it for that message's conversation.

- GIVEN a message that asks to be reminded on Friday at 18:30 WHEN the model sets the reminder THEN it is kept for that conversation with that time

### REM-B2 No reminder for a past time

WHEN the model sets a reminder for a time that has passed THE brain SHALL refuse it, saying to the model that the time has passed.

- GIVEN a time one minute ago WHEN the model sets a reminder for it THEN no reminder is kept

### REM-B3 A time without a zone is the home's

WHEN a reminder's time is given without a time zone THE brain SHALL read it in the time zone that `SPEAKER_TIMEZONE` names (CFG-B2).

- GIVEN `SPEAKER_TIMEZONE=Europe/Warsaw` WHEN a reminder is set for 08:00 on a day in June THEN it is due at 06:00 UTC

### REM-B4 A conversation sees its own reminders

WHEN the model asks for the reminders THE brain SHALL give it the reminders still to come of that conversation and no other, each with its number, its words and its local time.

- GIVEN two conversations with a reminder each WHEN one asks THEN it gets its own only

### REM-B5 A cancelled reminder is never sent

WHEN the model cancels a reminder of its conversation by its number THE brain SHALL never send that reminder.

- GIVEN a reminder that is cancelled WHEN its time comes THEN nothing is sent

### REM-B6 Another conversation's reminder is not cancelled

WHEN the model cancels a number that names no reminder of its conversation THE brain SHALL refuse it, saying to the model that there is no such reminder.

- GIVEN a reminder of one conversation WHEN another cancels its number THEN it stays

### REM-B7 A due reminder goes to its conversation

WHEN a reminder's time has come and the brain runs, also after it was not running at that time, THE brain SHALL leave it in the outbox for its conversation within 10 seconds (TGB-B18).

- GIVEN a running service WHEN a reminder's time comes THEN it is in the outbox within 10 seconds
- GIVEN a service that was stopped when the time passed WHEN it starts THEN the reminder is in the outbox within 10 seconds

### REM-B8 A reminder is never lost

WHEN a due reminder cannot be left in the outbox, or the service stops or is killed before it is left there, THE brain SHALL keep it until it is in the outbox.

- GIVEN an outbox that cannot be written WHEN a reminder is due THEN it stays, and is left there once the outbox can be written
- GIVEN a service killed while sending a reminder WHEN it next starts THEN the reminder reaches the outbox

### REM-B9 A sent reminder is remembered

WHEN a reminder is left in the outbox THE brain SHALL add it to its conversation's memory, as a message that the brain sent.

- GIVEN a reminder that has been sent WHEN the conversation answers "move that to the evening" THEN the model is sent the reminder's words with that message

### REM-B10 The terminal has no reminders

WHEN the brain works on a question of `homespeaker think` THE brain SHALL offer the model no reminder tool.

- GIVEN a question of `homespeaker think` asking for a reminder WHEN the model is asked THEN it is offered no tool to set one

### REM-B11 A time from now is counted by the brain

WHEN the model sets a reminder for a number of minutes from now THE brain SHALL make it due that many minutes after the moment it is set, to the second.

- GIVEN a clock at 12:00:59 WHEN the model sets a reminder in 2 minutes THEN it is due at 12:02:59

## Acceptance criteria

- REM-AC1 (REM-B1, REM-B4): A message that asks to be reminded sets a reminder that a later message of the same conversation can list and that no other conversation's list holds
- REM-AC2 (REM-B5, REM-B6): A cancelled reminder is never sent, and a number of another conversation's reminder removes nothing
- REM-AC3 (REM-B2, REM-B3): A past time sets no reminder, and a time without a zone is due at that time in `SPEAKER_TIMEZONE`
- REM-AC4 (REM-B7): A due reminder is in the outbox, addressed to its conversation, within 10 seconds, also for a time passed while the service was stopped
- REM-AC5 (REM-B8): A reminder whose sending fails, or whose service is killed before it is in the outbox, is in the outbox later
- REM-AC6 (REM-B9): The message after a sent reminder is sent to the model with that reminder's words before it
- REM-AC7 (REM-B10): A `think` question is offered no reminder tool
- REM-AC8 (REM-B11): A reminder set for 2 minutes from now at 59 seconds past a minute is due 120 seconds later and is not in the outbox before that
