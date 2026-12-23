# Question journal

## Purpose

The journal is the record of the questions asked of the voice gateway, of the Telegram bot and of the brain: when each was asked and where, what its model calls are billed for and, for a failed one, at which stage and in which way it failed. A background task of the brain counts as a question of its own (BREC-B4). Apart from those entries it keeps one for each model call that checks whether a question was answered. It lies in the data folder that these programs share. The kind of a failure is a short cause, such as an error's type name, with no message of a provider.

## Depends on

- `telegram-bot.spec.md`: the questions that the bot asks the agent
- `voice-turn.spec.md`: the spoken turns and their failures
- `text-agent.spec.md`: the answer that says the agent could not finish
- `settings.spec.md`: the data folder and the time zone
- `brain-records.spec.md`: which runs the brain adds, and as asked where
- Outside: the system clock

## Does not own

- What is told from the entries of the journal: `owner-alerts.spec.md`
- Keeping message texts and account numbers out of the log: `telegram-bot.spec.md`
- When a question is checked and what a check finds: `question-cases.spec.md`

## Behaviours

### JRN-B1 An entry holds no words

WHEN a question is added to the journal THE journal SHALL keep of it only the time, where it was asked, the model of each model call and what it is billed for (JRN-B8) and, for a failed one, the stage and the kind of the failure.

- GIVEN a question that fails with a message of a provider WHEN its entry is read THEN it holds the stage and the kind, and nothing of that message
- GIVEN an answered question of an approved account WHEN its entry is read THEN it holds no word of the question or the answer and no account number

### JRN-B2 A spoken turn adds one entry

WHEN a spoken turn that asked the agent, or that failed (TURN-B12), has ended THE gateway SHALL add one entry to the journal as a question asked of the speaker.

- GIVEN a turn that is answered WHEN it has ended THEN the journal holds one more entry of a question, with its model call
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

### JRN-B8 An entry holds what a call is billed for

WHEN a program records a model call in the journal THE journal SHALL hold its model and every number it is billed for: input tokens, cached ones included, output tokens, cache reads, cache writes by lifetime and web searches.

- GIVEN a call that wrote to the cache for 5 minutes and for 1 hour WHEN it is read from the journal THEN the two numbers are held apart
- GIVEN an entry written without cache and search numbers WHEN it is read THEN they are zero

### JRN-B9 The full cost counts everything that is billed

WHEN `homespeaker.costs` adds up the cost of model calls THE sum SHALL count the input outside the prompt cache, the output, the cache reads and the cache writes of each lifetime at the model's own prices, and each web search at the price of a search.

- GIVEN prices of 2 dollars per million input tokens and 0.10 per million read from the cache WHEN a call has 1,000,000 input tokens, 600,000 of them read from the cache, THEN its input costs 0.86 dollars
- GIVEN a price of 10 dollars per 1,000 searches WHEN a call ran 2 searches THEN they add 0.02 dollars

### JRN-B10 The default models have held prices

WHEN the prices that the repository holds are read THE repository SHALL hold a price for each model that is a default of the settings (CFG-B2).

- GIVEN the defaults of `SPEAKER_LLM_MODEL` and `SPEAKER_BRAIN_MODEL` WHEN the cost of a call of either is added up THEN it is above zero

### JRN-B11 A check adds an entry of its own

WHEN the model call that checks a question of the home gets a reply THE program SHALL add to the journal an entry marked as a check's, that holds only the time, where the question was asked, and the model of the call with what it is billed for (JRN-B8).

- GIVEN an answered spoken question WHEN its check has got its reply THEN the journal holds the question's entry and one marked as a check's, with the tokens of the check's call
- GIVEN a check whose call gets no reply WHEN it has failed THEN no entry is added
- GIVEN a check that finds a question not answered WHEN the journal is read THEN no entry holds a word of the question, of the answer or of the explanation

### JRN-B12 A question whose turn did not fail counts as no failure

WHEN a question's turn ends without a failure THE journal SHALL keep for it no stage and no kind of failure, also when its answer says that the agent could not finish (AGT-B13, AGT-B35) or Telegram does not take that answer.

- GIVEN a spoken question answered with the sentence that the agent could not finish WHEN its entry is read THEN it names no stage
- GIVEN an answer on Telegram that Telegram does not take WHEN its entry is read THEN it names no stage
- GIVEN a question whose model call failed and whose apology Telegram does not take WHEN its entry is read THEN it names the stage `agent` and no other

## Acceptance criteria

- TGB-AC12 (TGB-B13): With a journal that cannot be written, questions are answered and one warning is logged
- TGB-AC13 (TGB-B14): After the first entry of a new month the journal holds no entry older than the two months before it, also when months without entries lie between
- TGB-AC15 (JRN-B2): A spoken turn, answered or failed, adds one entry of a question to the journal
- JRN-AC1 (JRN-B1): After an answered and a failed question the journal holds no word of a question or an answer, no account number and no message of an error
- JRN-AC2 (JRN-B2): A turn that hears no speech adds no entry
- JRN-AC3 (JRN-B3): Each question the bot asks the agent adds one entry of a question as asked on Telegram, and a command, a photo and a stranger's message add none
- JRN-AC4 (JRN-B4): A run of `homespeaker ask` adds no entry
- JRN-AC5 (JRN-B5): Entries that two processes add at once are all readable
- JRN-AC6 (JRN-B6): A month's journal over 5,000,000 bytes takes no entry, and one of exactly that size takes one
- JRN-AC7 (JRN-B7): A journal write held for 10 seconds does not delay the answer to another chat
- JRN-AC8 (JRN-B7): A journal write of the voice gateway held for 10 seconds does not delay the next spoken turn, which is answered before the write ends
- JRN-AC9 (JRN-B8): A recorded call is read back from the journal with its input, output, cache read, cache write and search numbers
- JRN-AC10 (JRN-B9): The sum over calls with cached input, cache writes of both lifetimes and web searches counts each of them once, at its own price
- JRN-AC11 (JRN-B10): Both default models of the settings have a held price
- JRN-AC12 (JRN-B11): A check whose call gets a reply adds one entry marked as a check's, with the model and tokens and no word of anybody, and a call without a reply adds none
- JRN-AC13 (JRN-B12): An answer that says the agent could not finish and an answer that Telegram does not take add no stage and no kind of failure
