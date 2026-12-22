# Owner alerts

## Purpose

The bot tells the owner on its own what needs attention: that the speaker is down and that it is back, which questions failed the day before, and that the month's Claude cost passed an amount. The owner is the first approved account, and an approved account is one whose number is in `TELEGRAM_ACCOUNTS`.

## Depends on

- `telegram-bot.spec.md`: the bot that sends the alerts and tries again what could not be sent
- `question-journal.spec.md`: the questions of a day, their failures and their model calls
- `voice-gateway.spec.md`: whether the speaker is connected
- `settings.spec.md`: the speaker's address, the amounts and the time zone
- Outside: the system clock

## Does not own

- Trying again to send an alert that could not be sent: `telegram-bot.spec.md`
- Which questions the journal holds and what an entry says: `question-journal.spec.md`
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

WHEN it is 9:00 or later in the time zone of `SPEAKER_TIMEZONE` and the journal holds failed questions of the day before THE bot SHALL send the owner, once a day, how many of the questions of the day before failed, counted by where they were asked, stage and kind of failure.

- GIVEN 3 failed questions out of 20 yesterday WHEN it is 9:00 THEN one message says 3 of 20 and names where they were asked, the stages and the kinds
- GIVEN no failed question yesterday WHEN it is 9:00 THEN nothing is sent

### TGB-B10 The owner is told that the cost passed an amount

WHEN the cost of the current calendar month by the time zone of `SPEAKER_TIMEZONE`, worked out from the tokens of the journal's model calls (JRN-B1), reaches one or more amounts of `SPEAKER_SPEND_ALERTS` (CFG-B2) that are above every amount already told for that month THE bot SHALL tell the owner in one message about the highest of them, leaving the lower ones untold for the rest of that month.

- GIVEN the amounts 5 and 10 WHEN the cost goes from 4 to 5 dollars and then to 6 THEN one message is sent, about 5
- GIVEN the amounts 5 and 10 WHEN the cost goes from 4 to 11 dollars while the bot is stopped THEN one message is sent when it starts, about 10, and none about 5 later
- GIVEN an amount told for January and `SPEAKER_TIMEZONE=Europe/Warsaw` WHEN a call at 23:30 UTC on 31 January takes the cost of February past that amount THEN it is told for February

### ALR-B1 A model with no known price costs nothing

WHEN the cost of a month is worked out THE bot SHALL count as costing nothing each model call of a model for which the repository holds no price.

- GIVEN calls of a model with no price and calls of a priced one WHEN the cost is worked out THEN it is the cost of the priced calls alone

### ALR-B2 A start with an unpriced model is warned about

WHEN `homespeaker telegram` starts without `--list-accounts` while the repository holds no price for the model of `SPEAKER_LLM_MODEL` THE bot SHALL log a warning that names that model.

- GIVEN `SPEAKER_LLM_MODEL` set to a model with no price WHEN the bot starts THEN one warning names it
- GIVEN the default model WHEN the bot starts THEN no such warning is logged

### ALR-B3 A restart tells nothing a second time

WHEN the bot is restarted on the same data folder THE bot SHALL send no second alert for an outage, a day's failures or an amount that it has already told the owner.

- GIVEN a summary sent at 9:00 WHEN the bot is restarted at 10:00 THEN no second summary is sent
- GIVEN an amount told this month WHEN the bot is restarted THEN that amount is not told again in that month
- GIVEN a speaker reported as down WHEN the bot is restarted during the outage THEN no second message that it is down is sent

### ALR-B4 One alert that fails holds up no other

WHEN one kind of alert cannot be made or sent THE bot SHALL send the other kinds that are due all the same.

- GIVEN a summary that Telegram does not take and an amount just passed WHEN the bot checks THEN the owner is told the amount, and the summary is tried again (TGB-B11)
- GIVEN a journal that cannot be read WHEN the speaker has been away for 3 minutes THEN the owner is told that it is down

## Acceptance criteria

- TGB-AC7 (TGB-B7, TGB-B8): An outage of 3 minutes or more gives one message, also across a restart, and one when it ends, and a shorter one gives none
- TGB-AC8 (TGB-B9): From 9:00 one message says how many of yesterday's questions failed, by where they were asked, stage and kind of failure, and a day without any gives none
- TGB-AC9 (TGB-B10): Each amount is told at most once a month, and of several reached at once only the highest is told, the lower ones not later that month either
- ALR-AC1 (TGB-B10): A call made after midnight in the home's time zone counts in the new month
- ALR-AC2 (ALR-B1): Tokens of a model with no price add nothing to the month's cost
- ALR-AC3 (ALR-B2): A start with a model that has no price logs one warning that names it
- ALR-AC4 (ALR-B3): After a restart a summary already sent and an amount already told are not sent again
- ALR-AC5 (ALR-B4): With one alert's sending failing, another that is due is sent in the same check
- ALR-AC6 (TGB-B7): A restart less than 3 minutes into an outage starts the count of 3 minutes over
