# Ability issues

## Purpose

The running Telegram bot turns cases and feature requests into GitHub issues of the repository that holds this project: one for each missing ability, one for each repeated technical failure, one for misunderstood questions and one for contradicted answers, so that what to build or mend next is chosen from real needs. The repository is public and a question or a feature request can hold anything, so code builds an issue from closed lists and no word of anybody reaches it. A technical failure is the stage and kind of failure of cases that name no missing ability, each as the closed list of stages and of kinds names it, a value on no list being named `other`. Each case has one subject: its cause where that is `misunderstood` or `contradicted by a tool`, else the missing ability that it names, else its technical failure. A feature request's subject is the missing ability that it names. A case or a feature request misses an ability when that ability is its subject. The marker of an issue is what in its text names its subject.

## Depends on

- `question-cases.spec.md`: what a case is, its way in, and the closed lists of causes and missing abilities
- `feature-requests.spec.md`: what a feature request holds and how long it is kept
- `settings.spec.md`: `GITHUB_ISSUES_TOKEN`, `SPEAKER_CASE_DAYS` and the time zone
- Outside: GitHub's REST API
- Outside: the system clock

## Does not own

- What becomes a case: `question-cases.spec.md`
- Keeping, listing and deleting feature requests: `feature-requests.spec.md`
- When a check is told to name `misunderstood` or `contradicted by a tool`: `case-check.spec.md`
- Where cases are kept and for how long: `case-store.spec.md`
- What the owner is told about cases and their issues: `owner-alerts.spec.md`
- Which keys the bot's service is given: `telegram-bot.spec.md`

## Behaviours

### ISS-B1 One run each day

WHEN the bot, with `GITHUB_ISSUES_TOKEN` set, is first running at 9:00 or later on a calendar day of `SPEAKER_TIMEZONE` THE bot SHALL make one run that opens and reopens the issues that the kept cases and feature requests (FREQ-B12) call for.

- GIVEN a kept case that misses `weather` and no issue for it WHEN 9:00 comes and the day's run has ended THEN the repository holds an issue for `weather`, and nothing was asked of GitHub before 9:00
- GIVEN today's run made WHEN the bot is restarted and a case of another missing ability is kept THEN its issue is opened no earlier than the next day
- GIVEN `SPEAKER_CASE_DAYS=0` (CFG-B14) and a kept feature request for `music` WHEN the day's run has ended THEN the repository holds an issue for `music`

### ISS-B2 A missing ability or a cause gets one issue

WHEN a run finds a kept case or feature request whose subject is a missing ability (CASE-B12) other than `other`, or the cause `misunderstood` or `contradicted by a tool` (CASE-B11), and the repository holds no issue of that subject THE bot SHALL open one for it.

- GIVEN a case and a feature request that both miss `weather` and no issue for it WHEN the run ends THEN one issue for `weather` exists
- GIVEN two `misunderstood` cases, one that names `weather` and one `other`, and no issue yet WHEN the run ends THEN one issue for `misunderstood` exists and none for `weather`
- GIVEN an issue for `weather` whose text mentions `misunderstood`, and no issue of that cause, WHEN a run finds a `misunderstood` case THEN the bot opens the issue of the cause beside it

### ISS-B3 An open issue gets no second one

WHEN a run finds a case or feature request whose subject has an open issue THE bot SHALL open no second issue for it.

- GIVEN an open issue for `weather` and a further case that misses `weather` WHEN the run ends THEN the repository holds that one issue for `weather`
- GIVEN an open issue for `contradicted by a tool` and a further case of that cause WHEN the run ends THEN the repository holds that one issue for it
- GIVEN an open issue for `weather` and a feature request for `weather` WHEN the run ends THEN the repository holds that one issue for `weather`

### ISS-B4 A closed issue is reopened for a later case or feature request

WHEN a run finds a kept case or feature request whose subject is a missing ability or a cause, noted or kept after the issue of that subject was closed, THE bot SHALL reopen that issue.

- GIVEN an issue for `music` closed yesterday and a feature request for `music` kept today WHEN the run ends THEN the issue is open
- GIVEN an issue closed after the latest case and feature request of its subject were kept WHEN the run ends THEN it stays closed
- GIVEN a closed issue for `misunderstood` and one `misunderstood` case noted since the closing WHEN the run ends THEN the issue is open

### ISS-B5 `other` gets no issue

WHEN a run finds cases or feature requests that miss `other` THE bot SHALL open and reopen no issue for them.

- GIVEN cases and feature requests that miss `other` only WHEN the run ends THEN no issue is opened or reopened

### ISS-B6 A technical failure gets an issue after three cases

WHEN a run finds 3 cases of one technical failure, noted within 7 days of one another, and the repository holds no issue of that failure THE bot SHALL open one for it.

- GIVEN 2 cases of one technical failure WHEN the run ends THEN no issue is opened for it
- GIVEN 3 cases of one technical failure noted within 7 days WHEN the run ends THEN one issue for it exists
- GIVEN 3 cases of one technical failure spread over 8 days WHEN the run ends THEN no issue is opened for it

### ISS-B7 A closed technical issue is reopened after three more cases

WHEN a run finds 3 cases of one technical failure, noted within 7 days of one another and all after its issue was closed, THE bot SHALL reopen that issue.

- GIVEN a closed issue of a technical failure and 2 cases of it noted since WHEN the run ends THEN it stays closed
- GIVEN 3 cases of it noted since the closing, within 7 days WHEN the run ends THEN the issue is open

### ISS-B8 An issue holds fixed words and closed lists only

WHEN the bot opens or reopens an issue THE bot SHALL send GitHub as its title and text only fixed words of the program and names from the closed lists of abilities (CASE-B12), causes (CASE-B11), ways in (`speaker`, `Telegram`), stages and kinds of failure, with no word of a question, answer, explanation or feature request, no time and no count.

- GIVEN cases and feature requests whose words hold marker words WHEN the run opens their issues THEN no request to GitHub holds a marker word
- GIVEN a failure of a kind that is on no closed list WHEN its issue is opened THEN the issue names the kind as `other`
- GIVEN 3 cases of the stage `brain` and the kind `limit` WHEN their issue is opened THEN it names the stage and the kind as `other`

### ISS-B9 The bot finds the issue it opened

WHEN a run looks for the issue of a subject THE bot SHALL find, by its marker (ISS-B14) and whatever its title, the issue it opened for it earlier, open or closed, also after the bot's data folder has been lost.

- GIVEN an open issue for `weather` and a bot whose data folder was emptied WHEN a case that misses `weather` is kept and the run ends THEN no second issue is opened
- GIVEN an open issue for `weather` whose title was changed WHEN a case that misses `weather` is kept and the run ends THEN no second issue is opened
- GIVEN a closed issue for `weather` whose title was changed WHEN the run ends after a later case THEN that issue is reopened

### ISS-B10 Another account's issue is not the bot's

WHEN an issue of the repository was opened by another GitHub account than the token's THE bot SHALL not take it for the issue of any subject.

- GIVEN an issue that a stranger opened with the title and the marker of the `weather` issue WHEN a case that misses `weather` is kept and the run ends THEN the bot opens its own issue and leaves the stranger's as it was

### ISS-B11 A failed request waits for the next day

WHEN a request to GitHub fails THE bot SHALL do what was not done at the next day's run, without opening a second issue for the same subject.

- GIVEN GitHub unreachable at today's run WHEN tomorrow's run reaches it THEN the issue is opened
- GIVEN an issue that GitHub opened though its reply was lost WHEN the next day's run finds the same cases THEN no second issue is opened
- GIVEN a request that GitHub answers with an error WHEN the day goes on THEN the bot does not send it a second time before the next day's run

### ISS-B12 Without the token nothing goes to GitHub

WHEN `GITHUB_ISSUES_TOKEN` is not set THE bot SHALL make no request to GitHub.

- GIVEN no token and kept cases WHEN a day passes THEN no request goes to GitHub, and the cases are kept and told to the owner as with a token

### ISS-B13 The setup guide explains the token

WHEN the setup guide is read THE repository SHALL give in it the steps to make the GitHub token with access to the issues of this one repository only and to set it as `GITHUB_ISSUES_TOKEN`.

- GIVEN `docs/setup-guide.md` WHEN its part on the token is read THEN it names a fine-grained token for this repository only, the permission to read and write issues and `GITHUB_ISSUES_TOKEN`

### ISS-B14 The marker of an issue

WHEN the bot opens an issue THE bot SHALL write in its text, as whole lines, for a missing ability `Ability: ` followed by the ability, for a technical failure `Stage: ` followed by the stage and `Kind of failure: ` followed by the kind, and for the cause `misunderstood` or `contradicted by a tool` `Cause: ` followed by the cause.

- GIVEN a case that misses `weather` and a `misunderstood` one that names `weather` WHEN their issues are opened THEN one text holds the line `Ability: weather`, and the other the line `Cause: misunderstood` and no `Ability:` line
- GIVEN 3 cases of one technical failure WHEN its issue is opened THEN the text holds the line of its stage and the line of its kind
- GIVEN an issue of the token's account that holds the line `Ability: music` under any title WHEN a run looks for the issue of `music` THEN that issue is taken (ISS-B9)

### ISS-B15 A misunderstood or contradicted case asks for no ability

WHEN a run finds a kept case whose cause is `misunderstood` or `contradicted by a tool` THE bot SHALL not open or reopen, for that case, the issue of the ability that it names.

- GIVEN a `misunderstood` case that names `weather` and no issue for `weather` WHEN the run ends THEN no issue for `weather` exists
- GIVEN a closed issue for `weather` and a later case that names `weather` and is `contradicted by a tool` WHEN the run ends THEN it stays closed

### ISS-B16 The issue of a cause names the ways in

WHEN the bot opens the issue of the cause `misunderstood` or `contradicted by a tool` THE bot SHALL name in its text, from the closed lists, only that cause and the ways in of its cases.

- GIVEN `misunderstood` cases said to the speaker that name `weather` and `timers` WHEN their issue is opened THEN its text names `speaker`, and neither `Telegram`, `weather` nor `timers`
- GIVEN two cases `contradicted by a tool`, one asked at the speaker and one on Telegram, WHEN their issue is opened THEN its text names `speaker` and `Telegram`

### ISS-B17 The titles of the issues for the two causes

WHEN the bot opens the issue of the cause `misunderstood` or `contradicted by a tool` THE bot SHALL title it `Questions are misunderstood` or `Answers are contradicted by a tool`.

- GIVEN a `misunderstood` case and no issue of that cause WHEN the run ends THEN the opened issue is titled `Questions are misunderstood`
- GIVEN a `contradicted by a tool` case and no issue of that cause WHEN the run ends THEN the opened issue is titled `Answers are contradicted by a tool`

### ISS-B18 An issue's title and text are written once

WHEN a run finds cases or feature requests of a subject that has an issue THE bot SHALL change neither the title nor the text of that issue.

- GIVEN an open issue for `weather` whose text names the cause `could not help` WHEN a case that lacked a tool for `weather` is kept and the run ends THEN its title and text are unchanged
- GIVEN an issue for `music` opened for a feature request WHEN a case that lacked a tool for `music` is kept and the run ends THEN its title and text are unchanged
- GIVEN a closed issue for `misunderstood` whose text names `speaker` WHEN a `misunderstood` question from Telegram reopens it THEN its text names `speaker` alone

### ISS-B19 The issue of an ability names the causes

WHEN the bot opens the issue of a missing ability THE bot SHALL name in its text the causes (CASE-B11) of the kept cases that miss it.

- GIVEN a case that could not help and one that lacked a tool, both missing `weather`, WHEN the issue for `weather` is opened THEN its text names both causes
- GIVEN a case that could not help and a `misunderstood` one, both naming `weather`, WHEN the issue for `weather` is opened THEN its text names `could not help` and not `misunderstood`
- GIVEN a feature request for `music` and no case that misses it WHEN the issue for `music` is opened THEN its text names no cause

## Acceptance criteria

- ISS-AC1 (ISS-B1, ISS-B2): With a case or a feature request that misses an ability other than `other` and no issue for it, the day's run opens one issue for that ability
- ISS-AC2 (ISS-B3): A case or a feature request whose subject has an open issue opens no second issue
- ISS-AC3 (ISS-B4): A case noted or a feature request kept after the issue was closed reopens it, and an issue closed after the latest of them stays closed
- ISS-AC4 (ISS-B5): Cases and feature requests that miss `other` open and reopen no issue
- ISS-AC23 (ISS-B2): A case and a feature request that miss the same ability get one issue between them
- ISS-AC5 (ISS-B6): Cases of one technical failure open an issue at the third within 7 days, not at the second and not when the three are spread over more than 7 days
- ISS-AC6 (ISS-B7): A closed issue of a technical failure is reopened only after 3 cases noted since the closing, within 7 days
- ISS-AC7 (ISS-B8): With cases whose question, answer and explanation, and feature requests whose title and what they should do, hold marker words, no request to GitHub holds one of them
- ISS-AC8 (ISS-B9, ISS-B10): With the bot's data lost and the title of an issue changed, the issue it opened earlier is found, and an issue of another account is not taken for it
- ISS-AC9 (ISS-B11): After a run that could not reach GitHub, the next day's run opens the issue, and no run opens a second issue for one subject
- ISS-AC10 (ISS-B12): Without the token nothing is asked of GitHub, cases are kept and the owner is told of them
- ISS-AC11 (ISS-B13): The setup guide says how to make the token for the issues of this one repository and where to set it
- ISS-AC12 (ISS-B1): With `SPEAKER_CASE_DAYS` 0, a kept feature request opens and reopens the issue of its ability, and without one no issue is opened or reopened
- ISS-AC13 (ISS-B14): The text of an opened issue holds the marker of its subject as whole lines made from fixed words and the closed lists
- ISS-AC14 (ISS-B1): Nothing is asked of GitHub before 9:00 of `SPEAKER_TIMEZONE`, and from 9:00 one run is made that day, no second one also after a restart
- ISS-AC15 (ISS-B15): A `misunderstood` or `contradicted by a tool` case neither opens nor reopens the issue of the ability it names
- ISS-AC16 (ISS-B2, ISS-B3): One case of `misunderstood` or of `contradicted by a tool`, one that names `other` included, opens one issue for its cause, and further cases of that cause open no other
- ISS-AC17 (ISS-B4): A closed issue of one of these two causes is reopened by one case of it noted after the closing
- ISS-AC18 (ISS-B16): Of the names on the closed lists, an opened issue of one of these two causes holds only its cause and the ways in of its cases
- ISS-AC19 (ISS-B17): The opened issue of `misunderstood` is titled `Questions are misunderstood`, and that of `contradicted by a tool` `Answers are contradicted by a tool`
- ISS-AC20 (ISS-B18): Further cases and feature requests of a subject, those that reopen its issue included, change neither the issue's title nor its text
- ISS-AC21 (ISS-B19): The text of an opened ability issue names the causes of the cases that miss the ability, and no cause where only feature requests miss it
- ISS-AC22 (ISS-B2, ISS-B14): The issue of a cause is opened although an issue of an ability mentions that cause
