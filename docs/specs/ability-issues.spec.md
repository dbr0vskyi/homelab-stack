# Ability issues

## Purpose

The running Telegram bot turns cases into GitHub issues of the repository that holds this project, one for each missing ability and for each repeated technical failure, so that what to build next is chosen from real needs. The repository is public and a question can hold anything, so code builds an issue from closed lists and no word of anybody reaches it. A technical failure is the stage and kind of failure of cases that name no missing ability, each as the closed list of stages and of kinds names it, a value on no list being named `other`. The marker of an issue is what in its text names its ability or failure.

## Depends on

- `question-cases.spec.md`: what a case is, and the closed lists of causes and missing abilities
- `settings.spec.md`: `GITHUB_ISSUES_TOKEN`, `SPEAKER_CASE_DAYS` and the time zone
- Outside: GitHub's REST API
- Outside: the system clock

## Does not own

- What becomes a case: `question-cases.spec.md`
- Where cases are kept and for how long: `case-store.spec.md`
- What the owner is told about cases and their issues: `owner-alerts.spec.md`
- Which keys the bot's service is given: `telegram-bot.spec.md`

## Behaviours

### ISS-B1 One run each day

WHEN the bot, with `GITHUB_ISSUES_TOKEN` set and `SPEAKER_CASE_DAYS` (CFG-B14) above 0, is first running at 9:00 or later on a calendar day of `SPEAKER_TIMEZONE` THE bot SHALL make one run that opens and reopens the issues the kept cases call for.

- GIVEN a kept case that misses `weather` and no issue for it WHEN 9:00 comes and the day's run has ended THEN the repository holds an issue for `weather`, and nothing was asked of GitHub before 9:00
- GIVEN today's run made WHEN the bot is restarted and a case of another missing ability is kept THEN its issue is opened no earlier than the next day
- GIVEN `SPEAKER_CASE_DAYS=0` WHEN a day passes THEN no issue is opened or reopened

### ISS-B2 A missing ability gets one issue

WHEN a run finds a kept case of a missing ability (CASE-B12) other than `other` and the repository holds no issue of that ability THE bot SHALL open one for it.

- GIVEN two cases that miss `weather` and no issue for it WHEN the run ends THEN one issue for `weather` exists

### ISS-B3 An open issue gets no second one

WHEN a run finds a case of a missing ability or technical failure whose issue is open THE bot SHALL open no second issue for it.

- GIVEN an open issue for `weather` and a further case that misses `weather` WHEN the run ends THEN the repository holds that one issue for `weather`

### ISS-B4 A closed issue is reopened for a later case

WHEN a run finds a kept case of a missing ability that was noted after the ability's issue was closed THE bot SHALL reopen that issue.

- GIVEN an issue closed yesterday and a case noted today WHEN the run ends THEN the issue is open
- GIVEN an issue closed after the latest case of its ability was noted WHEN the run ends THEN it stays closed

### ISS-B5 `other` gets no issue

WHEN a run finds cases whose missing ability is `other` THE bot SHALL open and reopen no issue for them.

- GIVEN cases that miss `other` only WHEN the run ends THEN no issue is opened or reopened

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

WHEN the bot opens or reopens an issue THE bot SHALL send GitHub as its title and text only fixed words of the program and names from the closed lists of abilities (CASE-B12), causes (CASE-B11), stages and kinds of failure, with no word of a question, answer or explanation, no time and no count.

- GIVEN cases whose question, answer and explanation hold marker words WHEN the run opens their issues THEN no request to GitHub holds a marker word
- GIVEN a failure of a kind that is on no closed list WHEN its issue is opened THEN the issue names the kind as `other`
- GIVEN 3 cases of the stage `brain` and the kind `limit` WHEN their issue is opened THEN it names the stage and the kind as `other`

### ISS-B9 The bot finds the issue it opened

WHEN a run looks for the issue of a missing ability or technical failure THE bot SHALL find, by its marker (ISS-B14) and whatever its title, the issue it opened for it earlier, open or closed, also after the bot's data folder has been lost.

- GIVEN an open issue for `weather` and a bot whose data folder was emptied WHEN a case that misses `weather` is kept and the run ends THEN no second issue is opened
- GIVEN an open issue for `weather` whose title was changed WHEN a case that misses `weather` is kept and the run ends THEN no second issue is opened
- GIVEN a closed issue for `weather` whose title was changed WHEN the run ends after a later case THEN that issue is reopened

### ISS-B10 Another account's issue is not the bot's

WHEN an issue of the repository was opened by another GitHub account than the token's THE bot SHALL not take it for the issue of any ability or technical failure.

- GIVEN an issue that a stranger opened with the title and the marker of the `weather` issue WHEN a case that misses `weather` is kept and the run ends THEN the bot opens its own issue and leaves the stranger's as it was

### ISS-B11 A failed request waits for the next day

WHEN a request to GitHub fails THE bot SHALL do what was not done at the next day's run, without opening a second issue for the same ability or failure.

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

WHEN the bot opens an issue THE bot SHALL write in its text, as whole lines, `Ability: ` followed by the ability or, for a technical failure, `Stage: ` followed by the stage and `Kind of failure: ` followed by the kind.

- GIVEN a case that misses `weather` WHEN its issue is opened THEN the text holds the line `Ability: weather`
- GIVEN 3 cases of one technical failure WHEN its issue is opened THEN the text holds the line of its stage and the line of its kind
- GIVEN an issue of the token's account that holds the line `Ability: music` under any title WHEN a run looks for the issue of `music` THEN that issue is taken (ISS-B9)

## Acceptance criteria

- ISS-AC1 (ISS-B1, ISS-B2): With a case that misses an ability and no issue for it, the day's run opens one issue for that ability
- ISS-AC2 (ISS-B3): A case of an ability or failure with an open issue opens no second issue
- ISS-AC3 (ISS-B4): A case noted after the issue was closed reopens it, and an issue closed after the latest case stays closed
- ISS-AC4 (ISS-B5): Cases whose missing ability is `other` open and reopen no issue
- ISS-AC5 (ISS-B6): Cases of one technical failure open an issue at the third within 7 days, not at the second and not when the three are spread over more than 7 days
- ISS-AC6 (ISS-B7): A closed issue of a technical failure is reopened only after 3 cases noted since the closing, within 7 days
- ISS-AC7 (ISS-B8): With cases whose question, answer and explanation hold marker words, no request to GitHub holds one of them
- ISS-AC8 (ISS-B9, ISS-B10): With the bot's data lost and the title of an issue changed, the issue it opened earlier is found, and an issue of another account is not taken for it
- ISS-AC9 (ISS-B11): After a run that could not reach GitHub, the next day's run opens the issue, and no run opens a second issue for one ability
- ISS-AC10 (ISS-B12): Without the token nothing is asked of GitHub, cases are kept and the owner is told of them
- ISS-AC11 (ISS-B13): The setup guide says how to make the token for the issues of this one repository and where to set it
- ISS-AC12 (ISS-B1): With `SPEAKER_CASE_DAYS` 0, no issue is opened or reopened
- ISS-AC13 (ISS-B14): The text of an opened issue holds the marker of its ability, or of its stage and kind of failure, as whole lines made from the closed lists
- ISS-AC14 (ISS-B1): Nothing is asked of GitHub before 9:00 of `SPEAKER_TIMEZONE`, and from 9:00 one run is made that day, no second one also after a restart
