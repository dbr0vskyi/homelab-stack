# Owner alerts

## Purpose

The bot tells the owner on its own what needs attention: that the speaker is down and that it is back, which questions failed the day before, which questions got no useful answer, which feature requests were kept, and that the month's Claude cost passed an amount. The owner is the first approved account, and an approved account is one whose number is in `TELEGRAM_ACCOUNTS`. The message about cases and feature requests is the one message a day that tells of new ones of both. Something is told once the whole of the alert that holds it has been sent.

## Depends on

- `telegram-bot.spec.md`: the bot that sends the alerts, divides a long one and tries again what could not be sent
- `feature-requests.spec.md`: what a feature request holds
- `question-journal.spec.md`: the questions of a day, their failures and their model calls, those of checks, readings and judge calls too, and how the cost of those calls is added up at the held prices
- `question-cases.spec.md`: the cases, their causes and missing abilities and the explanations of the check
- `ability-issues.spec.md`: the issues that are opened or reopened
- `voice-gateway.spec.md`: whether the speaker is connected
- `settings.spec.md`: the speaker's address, the amounts, the time zone and `SPEAKER_CASE_DAYS`
- Outside: the system clock

## Does not own

- Trying again to send an alert that could not be sent: `telegram-bot.spec.md`
- Which questions the journal holds and what an entry says: `question-journal.spec.md`
- What becomes a case: `question-cases.spec.md`
- Keeping, listing and deleting feature requests: `feature-requests.spec.md`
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

WHEN it is 9:00 or later in the time zone of `SPEAKER_TIMEZONE` and the journal holds failed questions of the day before THE bot SHALL send the owner, once a day, how many of the questions of the day before failed, counted by where they were asked, stage and kind of failure, no entry of a check (JRN-B11), of a reading (JRN-B20) or of a judge call (JRN-B21) counting as a question.

- GIVEN 3 failed questions out of 20 yesterday WHEN it is 9:00 THEN one message says 3 of 20 and names where they were asked, the stages and the kinds
- GIVEN 20 questions of yesterday of which 3 failed, and 17 entries of checks, 4 of readings and 30 of judge calls WHEN it is 9:00 THEN the message says 3 of 20
- GIVEN no failed question yesterday WHEN it is 9:00 THEN nothing is sent

### TGB-B10 The owner is told that the cost passed an amount

WHEN the cost of the current calendar month by the time zone of `SPEAKER_TIMEZONE`, added up from the journal's model calls (JRN-B1, JRN-B11, JRN-B20, JRN-B21) as JRN-B9 and JRN-B16 do, cached tokens and web searches included, reaches one or more amounts of `SPEAKER_SPEND_ALERTS` (CFG-B2) that are above every amount already told for that month THE bot SHALL tell the owner in one message about the highest of them, leaving the lower ones untold for the rest of that month.

- GIVEN the amounts 5 and 10 WHEN the cost goes from 4 to 5 dollars, the last cents by web searches, the call of a check, that of a reading and that of a judge, and then to 6 THEN one message is sent, about 5
- GIVEN the amounts 5 and 10 WHEN the cost goes from 4 to 11 dollars while the bot is stopped THEN one message is sent when it starts, about 10, and none about 5 later
- GIVEN an amount told for January and `SPEAKER_TIMEZONE=Europe/Warsaw` WHEN a call at 23:30 UTC on 31 January takes the cost of February past that amount THEN it is told for February

### ALR-B1 Tokens of a model with no known price cost nothing

WHEN the cost of a month is worked out THE bot SHALL count nothing for the tokens of a model call whose model has no price in the repository.

- GIVEN calls of a model with no price and calls of a priced one, none of which ran a web search, WHEN the cost is worked out THEN it is the cost of the priced calls alone
- GIVEN a call of a model with no price that ran a web search WHEN the cost is worked out THEN it is the price of that search

### ALR-B2 A start with an unpriced model is warned about

WHEN `homespeaker telegram` starts without `--list-accounts` while the repository holds no price for the model of `SPEAKER_LLM_MODEL` THE bot SHALL log a warning that names that model.

- GIVEN `SPEAKER_LLM_MODEL` set to a model with no price WHEN the bot starts THEN one warning names it
- GIVEN the default model WHEN the bot starts THEN no such warning is logged

### ALR-B3 A restart tells nothing a second time

WHEN the bot is restarted on the same data folder THE bot SHALL send no second alert for an outage, a day's failures, an amount, a case or a feature request that it has already told the owner.

- GIVEN a summary and a message about cases and feature requests sent today WHEN the bot is restarted THEN neither is sent a second time
- GIVEN an amount told this month WHEN the bot is restarted THEN that amount is not told again in that month
- GIVEN a speaker reported as down WHEN the bot is restarted during the outage THEN no second message that it is down is sent

### ALR-B4 One alert that fails holds up no other

WHEN one kind of alert cannot be made or sent THE bot SHALL send the other kinds that are due all the same.

- GIVEN a summary that Telegram does not take and an amount just passed WHEN the bot checks THEN the owner is told the amount, and the summary is tried again (TGB-B11)
- GIVEN a journal that cannot be read WHEN the speaker has been away for 3 minutes THEN the owner is told that it is down

### ALR-B5 Cases are told once a day

WHEN the bot is first running at 9:00 or later on a calendar day of `SPEAKER_TIMEZONE`, and cases have been kept by then since the last message about cases and feature requests, with `SPEAKER_CASE_DAYS` above 0, THE bot SHALL send the owner one message that counts those of the cause `misunderstood` as misunderstood questions, those of `contradicted by a tool` as contradicted answers and the others by missing ability (CASE-B12) or, without one, by stage and kind of failure (CASE-B1).

- GIVEN two cases that miss `weather`, one `misunderstood` case that names `weather` and one that failed at the agent, all kept before 9:00 WHEN 9:00 comes THEN one message, none sent before, says `weather` 2, 1 misunderstood question and that stage and kind 1
- GIVEN a bot that ran at 9:00 with no case since the last message, or that has sent today's message about cases and feature requests, WHEN a case is kept later that day and the bot is restarted THEN no message counts it before the next day's
- GIVEN a bot that did not run from 9:00 to 14:00 and a case kept since the last message WHEN it is started at 14:00 THEN the message is sent

### ALR-B6 The message links the issues

WHEN the message about cases and feature requests is sent THE bot SHALL put in it the link of each issue opened or reopened since the last such message (ISS-B2, ISS-B4, ISS-B6, ISS-B7).

- GIVEN an issue for `weather` opened since the last message WHEN the message is sent THEN it holds that issue's link
- GIVEN an issue opened today and no case or feature request since the last message WHEN the day passes THEN no message is sent, and the next such message holds the link
- GIVEN an issue opened since the last message, a new feature request and no new case WHEN the message is sent THEN it holds that issue's link

### ALR-B7 The message explains what is missing for `other`

WHEN the message about cases and feature requests counts cases under the missing ability `other` THE bot SHALL put in it the check's explanation of each of them (CASE-B10).

- GIVEN two cases of `other` since the last message WHEN the message is sent THEN it holds both explanations
- GIVEN a `misunderstood` case that names `other` since the last message WHEN the message is sent THEN it holds no explanation of it

### ALR-B10 The setup guide says what the cost counts

WHEN the setup guide is read THE repository SHALL say in it that the cost of the spending alerts (TGB-B10) counts web searches, cached tokens at the prompt cache's prices and long prompts at their higher prices.

- GIVEN `docs/setup-guide.md` WHEN its parts on the spending alerts are read THEN they say that these count, and no sentence says that the cost leaves one of them out

### ALR-B11 A new feature request brings the message

WHEN the bot is first running at 9:00 or later on a calendar day of `SPEAKER_TIMEZONE` and a feature request has been kept by then that no message has listed THE bot SHALL send the owner that day's message about cases and feature requests, also when no case is new.

- GIVEN a new feature request and no new case WHEN 9:00 comes THEN one message, none sent before, lists it
- GIVEN `SPEAKER_CASE_DAYS=0` and a new feature request WHEN 9:00 comes THEN the message is sent
- GIVEN a bot that has sent today's message, or has run at 9:00 or later with nothing new, WHEN a feature request is kept later that day THEN no message lists it before the next day's

### ALR-B12 The message lists each new feature request once

WHEN the message about cases and feature requests is sent THE bot SHALL list in it, apart from the questions, each feature request that no earlier such message has listed, with its title and what it should do.

- GIVEN two new feature requests for `timers`, the second noted as `known` (FREQ-B4), WHEN the message is sent THEN both are listed, each with its title and what it should do
- GIVEN a new case and a new feature request WHEN the message is sent THEN the case is counted among the questions and the feature request stands apart from them
- GIVEN a feature request listed yesterday and a new one WHEN today's message is sent THEN it lists the new one alone

### ALR-B13 A partly sent alert is sent again whole

WHEN only the first parts of an alert that is sent in several messages (TGB-B23) have been sent THE bot SHALL send it again from its first part at its next try (TGB-B11).

- GIVEN an alert of two parts of which Telegram does not take the second WHEN Telegram takes messages again THEN both parts are sent, the first a second time
- GIVEN an alert of two parts of which one has been sent WHEN the bot is restarted while the alert is still due THEN both parts are sent

## Acceptance criteria

- TGB-AC7 (TGB-B7, TGB-B8): An outage of 3 minutes or more gives one message, also across a restart, and one when it ends, and a shorter one gives none
- TGB-AC8 (TGB-B9): From 9:00 one message says how many of yesterday's questions failed, by where they were asked, stage and kind of failure, the entries of checks, readings and judge calls not counted, and a day without any gives none
- TGB-AC9 (TGB-B10): Each amount is told at most once a month, and of several reached at once only the highest is told, the lower ones not later that month either
- ALR-AC1 (TGB-B10): A call made after midnight in the home's time zone counts in the new month
- ALR-AC2 (ALR-B1): Tokens of a model with no price add nothing to the month's cost
- ALR-AC3 (ALR-B2): A start with a model that has no price logs one warning that names it
- ALR-AC4 (ALR-B3): After a restart a summary already sent, an amount already told, cases already told and feature requests already listed are not sent again
- ALR-AC5 (ALR-B4): With one alert's sending failing, another that is due is sent in the same check
- ALR-AC6 (TGB-B7): A restart less than 3 minutes into an outage starts the count of 3 minutes over
- ALR-AC7 (TGB-B10): The cost of the model calls of checks, readings and judge calls counts towards the amounts
- ALR-AC8 (ALR-B5): When the bot is first running at 9:00 or later on a day, one message counts the cases kept since the last message, the misunderstood and contradicted ones as such and the others by missing ability and by stage and kind, and with no such case and no new feature request none is sent
- ALR-AC14 (ALR-B5): No message about cases and feature requests is sent before 9:00 of `SPEAKER_TIMEZONE`, and a case kept after that day's message, or after the bot has run at 9:00 or later with nothing new, is counted no earlier than the next day
- ALR-AC9 (ALR-B6): The message about cases and feature requests holds the link of each issue opened or reopened since the last one, on a day with feature requests alone too, and a link alone sends no message
- ALR-AC10 (ALR-B7): The message about cases and feature requests holds the explanation of each case that it counts under `other`, and of no case that is `misunderstood` or `contradicted by a tool`
- ALR-AC15 (ALR-B11): On a day with a new feature request and no new case one message is sent, with `SPEAKER_CASE_DAYS` 0 too and none before 9:00, and a feature request kept after that day's message, or after the bot has run at 9:00 or later with nothing new, is listed no earlier than the next day
- ALR-AC16 (ALR-B12): The message lists each new feature request once, `known` ones included, with its title and what it should do, apart from the questions, and no later message lists it
- ALR-AC17 (ALR-B13): After Telegram has taken only the first part of an alert sent in several, the next try, after a restart too, sends every part from the first
- ALR-AC12 (TGB-B10): A call with cache reads, cache writes of both lifetimes, more than 100,000 input tokens and web searches adds to the month's cost what JRN-B9 and JRN-B16 count for it, its searches included
- ALR-AC13 (ALR-B10): The setup guide says that the cost of the spending alerts counts web searches, cached tokens and the higher prices of long prompts, and nowhere that it leaves one of them out
