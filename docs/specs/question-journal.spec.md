# Question journal

## Purpose

The journal is the record of the questions asked of the voice gateway, of the Telegram bot and of the brain: when each was asked and where, what its model calls are billed for and, for a failed one, at which stage and in which way it failed. A background task of the brain counts as a question of its own (BREC-B4). Apart from those entries it keeps one for each model call that checks whether a question was answered, one for each that reads a finished conversation and one for each that judges a real answer. It lies in the data folder that these programs share. The kind of a failure is a short cause, such as an error's type name, with no message of a provider.

## Depends on

- `telegram-bot.spec.md`: the questions that the bot asks the brain
- `brain-client.spec.md`: the replies to the bot's questions, a pending one and that of a brain that cannot be reached included
- `voice-turn.spec.md`: the spoken turns and their failures
- `follow-up-turn.spec.md`: the follow-up turns that fail without a sound
- `voice-hand-over.spec.md`: handed-over turns and the brain's replies to them
- `text-agent.spec.md`: the answer that says the agent could not finish
- `settings.spec.md`: the data folder and the time zone
- `brain-records.spec.md`: which runs the brain adds, and as asked where
- `conversation-reading.spec.md`: the model call that reads a finished conversation
- `answer-judging.spec.md`: a real answer and the judge calls about it
- Outside: the system clock

## Does not own

- What is told from the entries of the journal: `owner-alerts.spec.md`
- Keeping message texts and account numbers out of the log: `telegram-bot.spec.md`
- When a question is checked and what a check finds: `question-cases.spec.md`
- When a conversation is read and what a reading finds: `conversation-reading.spec.md`
- Which answers are judged and the limits of judging: `answer-judging.spec.md`

## Behaviours

### JRN-B1 An entry holds no words

WHEN a question is added to the journal THE journal SHALL keep of it only the time of writing, where it was asked, the model of each model call and what it is billed for (JRN-B8), for a failed one the stage and the kind of the failure, and for a background task the time its turn came, as `task_began`.

- GIVEN a question that fails with a message of a provider WHEN its entry is read THEN it holds the stage and the kind, and nothing of that message
- GIVEN an answered question of an approved account WHEN its entry is read THEN it holds no word of the question or the answer and no account number
- GIVEN a question that is no background task WHEN its line is read THEN it has no `task_began`

### JRN-B19 A background task's entry is added once

WHEN the entry of a background task is to be added and its `task_began` tells that it is there already THE journal SHALL add nothing.

- GIVEN a task's entry written in the month after the task's turn came WHEN it is to be added again, also in a later month, THEN the kept months from that of `task_began` on hold its source and `task_began`, and nothing is added
- GIVEN only the entry of another task, with the same source and another `task_began`, WHEN a task's entry is to be added THEN it is written

### JRN-B2 A spoken turn adds one entry

WHEN a spoken turn that asked the agent, or that failed (TURN-B12, FUP-B11), has ended, unless JRN-B14 leaves it to the brain, THE gateway SHALL add one entry to the journal as a question asked of the speaker.

- GIVEN a turn that is answered WHEN it has ended THEN the journal holds one more entry of a question, with its model call
- GIVEN a speech-to-text that fails WHEN the turn has ended THEN one entry names that stage and holds no model call
- GIVEN a wake word followed by silence WHEN the turn has ended THEN no entry is added

### JRN-B14 A pending or cancelled question is left to the brain

WHEN a handed-over turn (`voice-hand-over.spec.md`) ends with a `pending` reply of the brain, or before a reply to its question has reached the gateway, THE gateway SHALL add no entry to the journal for that turn.

- GIVEN a pending reply WHEN the turn has ended THEN the gateway adds no entry, and the brain's own entry of that run is the only one (BREC-B4)
- GIVEN a wake word while the brain works on the question WHEN the turn has ended THEN the gateway adds no entry
- GIVEN a client that gave up (BASK-B23) before the turn ended WHEN the turn has ended THEN the gateway, which has the client's reply, adds its entry (JRN-B2)

### JRN-B15 The entry of a handed-over turn holds both agents' calls

WHEN the gateway adds the entry of a handed-over turn THE gateway SHALL give it the model calls of the text agent and those that the brain's reply holds.

- GIVEN a brain whose reply holds two model calls WHEN the turn's entry is read THEN it holds the text agent's call and those two
- GIVEN no brain running WHEN the turn's entry is read THEN it holds the text agent's calls of both times it was asked

### JRN-B13 A brain's failure is named in the entry

WHEN the reply to a handed-over question names a failure other than that the brain cannot be reached, and the turn does not fail (TURN-B12), THE gateway SHALL name that reply's stage and kind as the failure in the turn's entry.

- GIVEN a brain still busy with an earlier question by voice WHEN the turn's entry is read THEN it names the stage and kind of the reply
- GIVEN no brain running and a text agent that answers WHEN the turn's entry is read THEN it names no failure

### JRN-B3 A question asked of the bot adds one entry

WHEN the bot has a reply that is not pending (BASK-B3) to a question that it asked the brain (TGB-B24) THE bot SHALL add one entry to the journal as a question asked on Telegram, whether or not the reply can be sent.

- GIVEN a question of an approved account that the brain answers, or fails at, within the wait WHEN the bot has the reply THEN one entry holds the reply's model calls and, for a failure, its stage and kind
- GIVEN a run that a stop of the brain cuts short while the bot waits for it (BASK-B18) WHEN the bot has the reply THEN the bot's entry names that failure and holds the run's model calls, and the brain adds none (BREC-B4)
- GIVEN a command, a photo or a message of an account that is not approved WHEN it arrives THEN no entry is added

### JRN-B18 A pending question of the bot is left to the brain

WHEN a `pending` reply (BASK-B3) to a question that the bot asked the brain reaches the bot THE bot SHALL add no entry to the journal for that question.

- GIVEN a pending reply WHEN the bot has sent its text THEN the bot adds no entry, and the brain's entry of that run is the only one (BREC-B4)
- GIVEN a pending reply whose text Telegram does not take WHEN the bot has tried to send it THEN the bot adds no entry all the same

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

### JRN-B16 A long prompt is counted at its higher prices

WHEN the sum of JRN-B9 adds up a model call with more than 100,000 input tokens, cached ones included, whose model has held prices for a long prompt THE sum SHALL count every token of the call at those prices.

- GIVEN a `claude-haiku-5-5` call with 100,000 input tokens WHEN it is added up THEN it is counted at the prices for a shorter prompt
- GIVEN one with 100,001 input tokens, 60,000 of them read from the cache, WHEN it is added up THEN its uncached input, cache reads, cache writes and output are all counted at the prices for a long prompt
- GIVEN two such calls with 60,000 input tokens each WHEN they are added up together THEN both are counted at the prices for a shorter prompt

### JRN-B10 The default models have held prices

WHEN the prices that the repository holds are read THE repository SHALL hold a price for each model that is a default of the settings (CFG-B2).

- GIVEN the default of each setting that names a model (CFG-B2) WHEN the cost of a call of it is added up THEN it is above zero

### JRN-B17 Claude Haiku 5.5 has prices for a long prompt

WHEN the prices that the repository holds are read THE repository SHALL hold for `claude-haiku-5-5` a set of prices for a call with more than 100,000 input tokens besides the set for a shorter one.

- GIVEN the held prices of `claude-haiku-5-5` WHEN they are read THEN its input, output, cache read and both cache write prices for a long prompt are each above the price for a shorter one

### JRN-B11 A check adds an entry of its own

WHEN the model call that checks a question of the home gets a reply THE program SHALL add to the journal an entry marked as a check's, that holds only the time, where the question was asked, and the model of the call with what it is billed for (JRN-B8).

- GIVEN an answered spoken question WHEN its check has got its reply THEN the journal holds the question's entry and one marked as a check's, with the tokens of the check's call
- GIVEN a check whose call gets no reply WHEN it has failed THEN no entry is added
- GIVEN a check that finds a question not answered WHEN the journal is read THEN no entry holds a word of the question, of the answer or of the explanation

### JRN-B12 A question whose turn did not fail counts as no failure

WHEN a question's turn ends without a failure THE journal SHALL keep for it no stage and no kind of failure, also when its answer says that the agent could not finish (AGT-B13, AGT-B35) or Telegram does not take that answer.

- GIVEN a spoken question answered with the sentence that the agent could not finish WHEN its entry is read THEN it names no stage
- GIVEN an answer on Telegram that Telegram does not take WHEN its entry is read THEN it names no stage
- GIVEN a question of the bot whose reply names a failure and whose text Telegram does not take WHEN its entry is read THEN it names the stage and kind of that reply and no other

### JRN-B20 A reading adds an entry of its own

WHEN the model call of a reading (READ-B9) gets a reply THE program SHALL add to the journal an entry marked as a reading's, that holds only the time, where the conversation was held, and the model of the call with what it is billed for (JRN-B8).

- GIVEN a conversation of two spoken questions WHEN its reading has got its reply THEN the journal holds one entry more, marked as a reading's, with the tokens of the call and no word of anybody
- GIVEN a reading whose reply holds no result WHEN it has arrived THEN the same entry is added
- GIVEN a reading whose call gets no reply WHEN it has failed THEN no entry is added

### JRN-B21 A judge call on a real answer adds an entry of its own

WHEN a judge call about a real answer (`answer-judging.spec.md`) has ended THE program SHALL add to the journal an entry marked as a judge's, that holds only the time, the way in of the answer, and the model of the call with what it is billed for (JRN-B8), nothing where no reply came.

- GIVEN an answer judged on all three qualities WHEN the calls have ended THEN the journal holds three entries marked as a judge's, each with its tokens and no word of anybody
- GIVEN a judge call that gets no reply WHEN it has failed THEN one entry is added, with nothing billed

## Acceptance criteria

- TGB-AC12 (TGB-B13): With a journal that cannot be written, questions are answered and one warning is logged
- TGB-AC13 (TGB-B14): After the first entry of a new month the journal holds no entry older than the two months before it, also when months without entries lie between
- TGB-AC15 (JRN-B2): A spoken turn, answered or failed, adds one entry of a question to the journal, unless its handed-over question is left to the brain (JRN-B14)
- JRN-AC15 (JRN-B14): A handed-over turn with a pending reply, and one that ends before a reply has reached the gateway, add no entry of the gateway
- JRN-AC16 (JRN-B15): The entry of a handed-over turn holds the text agent's model calls and those of the brain's reply, also those of a reply that names a failure
- JRN-AC14 (JRN-B13): The turn's entry names the stage and the kind of the failure that a reply of the brain names, and none for a brain that cannot be reached
- JRN-AC1 (JRN-B1): After an answered and a failed question the journal holds no word of a question or an answer, no account number and no message of an error
- JRN-AC2 (JRN-B2): A turn that hears no speech adds no entry
- JRN-AC3 (JRN-B3): Each question of the bot whose reply is not pending adds one entry of a question as asked on Telegram, with the reply's model calls and any failure, and a command, a photo and a stranger's message add none
- JRN-AC20 (JRN-B18): A question of the bot whose reply is pending adds no entry of the bot
- JRN-AC21 (JRN-B3): With a run that a stop of the brain cuts short while the bot waits for it, the bot's entry names the failure and holds the run's model calls
- JRN-AC4 (JRN-B4): A run of `homespeaker ask` adds no entry
- JRN-AC5 (JRN-B5): Entries that two processes add at once are all readable
- JRN-AC6 (JRN-B6): A month's journal over 5,000,000 bytes takes no entry, and one of exactly that size takes one
- JRN-AC7 (JRN-B7): A journal write held for 10 seconds does not delay the answer to another chat
- JRN-AC8 (JRN-B7): A journal write of the voice gateway held for 10 seconds does not delay the next spoken turn, which is answered before the write ends
- JRN-AC9 (JRN-B8): A recorded call is read back from the journal with its input, output, cache read, cache write and search numbers
- JRN-AC10 (JRN-B9): The sum over calls with cached input, cache writes of both lifetimes and web searches counts each of them once, at its own price
- JRN-AC11 (JRN-B10): Every default model of the settings has a held price
- JRN-AC12 (JRN-B11): A check whose call gets a reply adds one entry marked as a check's, with the model and tokens and no word of anybody, and a call without a reply adds none
- JRN-AC13 (JRN-B12): An answer that says the agent could not finish and an answer that Telegram does not take add no stage and no kind of failure
- JRN-AC17 (JRN-B2): A follow-up turn that fails without a sound adds one entry that names its stage and kind
- JRN-AC18 (JRN-B2): A follow-up turn answered with the word of silence adds one entry with the tokens of its model calls
- JRN-AC19 (JRN-B16, JRN-B17): A `claude-haiku-5-5` call of 100,001 input tokens has every token counted at its prices for a long prompt, while one of 100,000, and two of 60,000 added up together, are counted at its other prices
- JRN-AC22 (JRN-B19, JRN-B1): A background task's entry that is to be added again, also in a later month than the one that holds it, adds nothing, and only the line of a background task's entry holds `task_began`
- JRN-AC23 (JRN-B20): A reading whose call gets a reply, also one without a result, adds one entry marked as a reading's, with the model and tokens and no word of anybody, and a call without a reply adds none
- JRN-AC24 (JRN-B21): Each judge call about a real answer adds one entry marked as a judge's, with the time, way in, model and what is billed, nothing for a call without a reply, and no word of anybody
