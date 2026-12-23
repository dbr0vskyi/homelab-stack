# Question journal

## Purpose

The journal is the record of the questions asked of the voice gateway and of the Telegram bot: when each was asked and where, what tokens its model calls used and, for a failed one, at which stage and in which way it failed. It lies in the data folder that both programs share. The kind of a failure is a short cause, such as an error's type name, with no message of a provider.

## Depends on

- `telegram-bot.spec.md`: the questions that the bot asks the agent
- `voice-turn.spec.md`: the spoken turns and their failures
- `follow-up-turn.spec.md`: the follow-up turns that fail without a sound
- `settings.spec.md`: the data folder and the time zone
- Outside: the system clock

## Does not own

- What is told from the entries of the journal: `owner-alerts.spec.md`
- Keeping message texts and account numbers out of the log: `telegram-bot.spec.md`

## Behaviours

### JRN-B1 An entry holds no words

WHEN a question is added to the journal THE journal SHALL keep of it only the time, where it was asked, the model and tokens of each model call and, for a failed one, the stage and the kind of the failure.

- GIVEN a question that fails with a message of a provider WHEN its entry is read THEN it holds the stage and the kind, and nothing of that message
- GIVEN an answered question of an approved account WHEN its entry is read THEN it holds no word of the question or the answer and no account number

### JRN-B2 A spoken turn adds one entry

WHEN a spoken turn that asked the agent, or that failed (TURN-B12, FUP-B11), has ended THE gateway SHALL add one entry to the journal as a question asked of the speaker.

- GIVEN a turn that is answered WHEN it has ended THEN the journal holds one more entry, with its model call
- GIVEN a speech-to-text that fails WHEN the turn has ended THEN one entry names that stage and holds no model call
- GIVEN a wake word followed by silence WHEN the turn has ended THEN no entry is added

### JRN-B3 A question asked of the bot adds one entry

WHEN the agent has replied to a question that the bot asked it (TGB-B24) THE bot SHALL add one entry to the journal as a question asked on Telegram, whether or not the reply can be sent.

- GIVEN an answered question of an approved account WHEN the answer is sent THEN one entry holds the model calls of the reply
- GIVEN a reply that names a failure WHEN the bot has answered THEN the entry holds its stage and kind
- GIVEN a command, a photo or a message of an account that is not approved WHEN it arrives THEN no entry is added

### JRN-B4 Other commands add no entry

WHEN `homespeaker ask`, `homespeaker eval` or `homespeaker voice-check` asks the agent THE command SHALL add nothing to the journal.

- GIVEN a journal WHEN `homespeaker ask "What day is it?"` has run THEN the journal holds what it held before

### TGB-B13 The journal never harms a question

WHEN the journal cannot be written THE program SHALL log one warning about it and handle questions as it otherwise does.

- GIVEN a data folder that takes no file WHEN two questions are asked THEN both are answered and one warning is logged

### TGB-B14 The journal is bounded in age

WHEN the first entry of a calendar month, by the time zone of `SPEAKER_TIMEZONE` (CFG-B2), is added THE journal SHALL keep no entry of any month before the two that precede it.

- GIVEN entries of September, October and November WHEN the first entry of December is added THEN those of September are gone and those of October remain
- GIVEN entries of January and May only WHEN the first entry of December is added THEN both are gone

### JRN-B5 Two writers do not mix

WHEN two programs add entries to one journal at the same time THE journal SHALL keep every entry whole and apart from the others.

- GIVEN two processes that each add 200 entries at the same moment WHEN both are done THEN the journal holds 400 entries that can be read

### JRN-B6 The journal of a month is bounded in size

WHEN the journal of a month is over 5,000,000 bytes THE journal SHALL take no further entry for that month.

- GIVEN a month's journal of 5,000,000 bytes WHEN a question is added THEN its entry is written
- GIVEN a month's journal over 5,000,000 bytes WHEN a question is asked THEN it is answered, no entry is written and one warning is logged (TGB-B13)

### JRN-B7 Writing an entry holds up nothing else

WHEN an entry is being written to the journal THE program SHALL go on handling other chats and spoken turns without waiting for the write.

- GIVEN a disk that needs 10 seconds to take an entry WHEN a second account asks a question during that time THEN it is answered before the write ends
- GIVEN the same disk WHEN the next spoken turn begins during that time THEN it is recorded and answered before the write ends

## Acceptance criteria

- TGB-AC12 (TGB-B13): With a journal that cannot be written, questions are answered and one warning is logged
- TGB-AC13 (TGB-B14): After the first entry of a new month the journal holds no entry older than the two months before it, also when months without entries lie between
- TGB-AC15 (JRN-B2): A spoken turn, answered or failed, adds one entry to the journal
- JRN-AC1 (JRN-B1): After an answered and a failed question the journal holds no word of a question or an answer, no account number and no message of an error
- JRN-AC2 (JRN-B2): A turn that hears no speech adds no entry
- JRN-AC3 (JRN-B3): Each question the bot asks the agent adds one entry as asked on Telegram, and a command, a photo and a stranger's message add none
- JRN-AC4 (JRN-B4): A run of `homespeaker ask` adds no entry
- JRN-AC5 (JRN-B5): Entries that two processes add at once are all readable
- JRN-AC6 (JRN-B6): A month's journal over 5,000,000 bytes takes no entry, and one of exactly that size takes one
- JRN-AC7 (JRN-B7): A journal write held for 10 seconds does not delay the answer to another chat
- JRN-AC8 (JRN-B7): A journal write of the voice gateway held for 10 seconds does not delay the next spoken turn, which is answered before the write ends
- JRN-AC17 (JRN-B2): A follow-up turn that fails without a sound adds one entry that names its stage and kind
- JRN-AC18 (JRN-B2): A follow-up turn answered with the word of silence adds one entry with the tokens of its model calls
