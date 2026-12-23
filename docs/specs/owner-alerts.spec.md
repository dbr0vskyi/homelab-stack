# Owner alerts

## Purpose

The bot tells the owner on its own what needs attention: that the speaker is down and that it is back, which questions failed the day before, which questions got no useful answer, and that the month's Claude cost passed an amount. The owner is the first approved account, and an approved account is one whose number is in `TELEGRAM_ACCOUNTS`.

## Depends on

- `telegram-bot.spec.md`: the bot that sends the alerts and tries again what could not be sent
- `question-journal.spec.md`: the questions of a day, their failures and their model calls, those of checks too, and the held prices
- `question-cases.spec.md`: the cases, their missing abilities and the explanations of the check
- `ability-issues.spec.md`: the issues that are opened or reopened
- `voice-gateway.spec.md`: whether the speaker is connected
- `settings.spec.md`: the speaker's address, the amounts, the time zone and `SPEAKER_CASE_DAYS`
- Outside: the system clock

## Does not own

- Trying again to send an alert that could not be sent: `telegram-bot.spec.md`
- Which questions the journal holds and what an entry says: `question-journal.spec.md`
- What becomes a case: `question-cases.spec.md`
- How the list of amounts is read: `settings.spec.md`
- The alerts for the Pi's temperature and Wi-Fi: `overview.spec.md`

## Behaviours

### TGB-B7 The owner is told that the speaker is down

WHEN `SPEAKER_HOST` is set and the running bot has found the speaker not connected to a running gateway (GATE-B22) for 3 minutes without a break THE bot SHALL tell the owner once.

- GIVEN a speaker that is away for 2 minutes WHEN it is back THEN nothing is sent
- GIVEN a speaker that has been away for 2 minutes WHEN the bot is restarted and the speaker stays away THEN the owner is told 3 minutes after the restart
- GIVEN a gateway that does not run WHEN 3 minutes have passed THEN the owner is told

### TGB-B8 The owner is told that the speaker is back

WHEN the speaker is connected after the owner was told that it is down THE bot SHALL tell the owner once.

- GIVEN a speaker reported as down WHEN it is connected THEN the owner is told that it is back

### TGB-B9 The errors of a day are told the next morning

WHEN it is 9:00 or later in the time zone of `SPEAKER_TIMEZONE` and the journal holds failed questions of the day before THE bot SHALL send the owner, once a day, how many of the questions of the day before failed, counted by where they were asked, stage and kind of failure, no entry of a check (JRN-B11) counting as a question.

- GIVEN 3 failed questions out of 20 yesterday WHEN it is 9:00 THEN one message says 3 of 20 and names where they were asked, the stages and the kinds
- GIVEN 20 questions of yesterday of which 3 failed, and 17 entries of checks WHEN it is 9:00 THEN the message says 3 of 20
- GIVEN no failed question yesterday WHEN it is 9:00 THEN nothing is sent

### TGB-B10 The owner is told that the cost passed an amount

WHEN the cost of the current calendar month by the time zone of `SPEAKER_TIMEZONE`, worked out from the tokens of the journal's model calls (JRN-B1, JRN-B11), reaches one or more amounts of `SPEAKER_SPEND_ALERTS` (CFG-B2) that are above every amount already told for that month THE bot SHALL tell the owner in one message about the highest of them, leaving the lower ones untold for the rest of that month.

- GIVEN the amounts 5 and 10 WHEN the cost goes from 4 to 5 dollars, the last cents by the call of a check, and then to 6 THEN one message is sent, about 5
- GIVEN the amounts 5 and 10 WHEN the cost goes from 4 to 11 dollars while the bot is stopped THEN one message is sent when it starts, about 10, and none about 5 later
- GIVEN an amount told for January and `SPEAKER_TIMEZONE=Europe/Warsaw` WHEN a call at 23:30 UTC on 31 January takes the cost of February past that amount THEN it is told for February

### ALR-B1 A model with no known price costs nothing

WHEN the cost of a month is worked out THE bot SHALL count as costing nothing each model call of a model for which the repository holds no price.

- GIVEN calls of a model with no price and calls of a priced one WHEN the cost is worked out THEN it is the cost of the priced calls alone

### ALR-B8 The alert takes one input and one output price per model

WHEN the cost of a month is worked out THE bot SHALL count each call of a priced model as its input tokens, cached ones included, at the model's input price plus its output tokens at its output price, taking those for a shorter prompt where the model has prices for a long one (JRN-B17).

- GIVEN a `claude-haiku-5-5` call with 200,000 input tokens WHEN the cost is worked out THEN they are counted at its input price for a prompt of up to 100,000 tokens
- GIVEN a call of which 600,000 input tokens were read from the cache WHEN the cost is worked out THEN those are counted at the input price, as the others are

### ALR-B9 The alert counts no web search

WHEN the cost of a month is worked out THE bot SHALL count nothing for the web searches of a call.

- GIVEN two calls that differ only in how many web searches they ran WHEN the cost of each is worked out THEN it is the same

### ALR-B2 A start with an unpriced model is warned about

WHEN `homespeaker telegram` starts without `--list-accounts` while the repository holds no price for the model of `SPEAKER_LLM_MODEL` THE bot SHALL log a warning that names that model.

- GIVEN `SPEAKER_LLM_MODEL` set to a model with no price WHEN the bot starts THEN one warning names it
- GIVEN the default model WHEN the bot starts THEN no such warning is logged

### ALR-B3 A restart tells nothing a second time

WHEN the bot is restarted on the same data folder THE bot SHALL send no second alert for an outage, a day's failures, an amount or a case that it has already told the owner.

- GIVEN a summary and a message about cases sent today WHEN the bot is restarted THEN neither is sent a second time
- GIVEN an amount told this month WHEN the bot is restarted THEN that amount is not told again in that month
- GIVEN a speaker reported as down WHEN the bot is restarted during the outage THEN no second message that it is down is sent

### ALR-B4 One alert that fails holds up no other

WHEN one kind of alert cannot be made or sent THE bot SHALL send the other kinds that are due all the same.

- GIVEN a summary that Telegram does not take and an amount just passed WHEN the bot checks THEN the owner is told the amount, and the summary is tried again (TGB-B11)
- GIVEN a journal that cannot be read WHEN the speaker has been away for 3 minutes THEN the owner is told that it is down

### ALR-B5 Cases are told once a day

WHEN cases have been kept since the last message about cases, with `SPEAKER_CASE_DAYS` above 0, THE bot SHALL send the owner one message about them, at most one on each calendar day of `SPEAKER_TIMEZONE`, that says how many there are of each missing ability (CASE-B12) and, of those without one, of each stage and kind of failure (CASE-B1).

- GIVEN two cases that miss `weather` and one that failed at the agent since the last message WHEN the day's message is sent THEN it says `weather` 2 and that stage and kind 1
- GIVEN no case since the last message WHEN a day passes THEN no message about cases is sent
- GIVEN a case kept an hour after today's message WHEN the day goes on THEN no second message is sent today, and the next day's counts that case

### ALR-B6 The message links the issues

WHEN the message about cases is sent THE bot SHALL put in it the link of each issue opened or reopened since the last such message (ISS-B2, ISS-B4, ISS-B6, ISS-B7).

- GIVEN an issue for `weather` opened since the last message WHEN the message is sent THEN it holds that issue's link
- GIVEN an issue opened today and no case since the last message WHEN the day passes THEN no message is sent, and the next message about cases holds the link

### ALR-B7 The message explains what is missing for `other`

WHEN the message about cases counts cases whose missing ability is `other` THE bot SHALL put in it the check's explanation of each of them (CASE-B10).

- GIVEN two cases of `other` since the last message WHEN the message is sent THEN it holds both explanations

## Acceptance criteria

- TGB-AC7 (TGB-B7, TGB-B8): An outage of 3 minutes or more gives one message, also across a restart, and one when it ends, and a shorter one gives none
- TGB-AC8 (TGB-B9): From 9:00 one message says how many of yesterday's questions failed, by where they were asked, stage and kind of failure, the entries of checks not counted, and a day without any gives none
- TGB-AC9 (TGB-B10): Each amount is told at most once a month, and of several reached at once only the highest is told, the lower ones not later that month either
- ALR-AC1 (TGB-B10): A call made after midnight in the home's time zone counts in the new month
- ALR-AC2 (ALR-B1): Tokens of a model with no price add nothing to the month's cost
- ALR-AC3 (ALR-B2): A start with a model that has no price logs one warning that names it
- ALR-AC4 (ALR-B3): After a restart a summary already sent, an amount already told and cases already told are not sent again
- ALR-AC5 (ALR-B4): With one alert's sending failing, another that is due is sent in the same check
- ALR-AC6 (TGB-B7): A restart less than 3 minutes into an outage starts the count of 3 minutes over
- ALR-AC7 (TGB-B10): The cost of the checks' model calls counts towards the amounts
- ALR-AC8 (ALR-B5): A day with cases kept since the last message gives one message that counts them by missing ability and by stage and kind, and a day without gives none
- ALR-AC9 (ALR-B6): The message about cases holds the link of each issue opened or reopened since the last one, and a link alone sends no message
- ALR-AC10 (ALR-B7): The message about cases holds the explanation of each case of `other` that it counts
- ALR-AC11 (ALR-B8, ALR-B9): A call with cached input, more than 100,000 input tokens and web searches adds to the month's cost its input tokens at the input price and its output tokens at the output price, both those for a shorter prompt, and nothing for its searches
