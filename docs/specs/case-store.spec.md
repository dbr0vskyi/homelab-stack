# Case store

## Purpose

The case store keeps the cases of questions that got no useful answer (`question-cases.spec.md`) on the home server, in the data folder, so that somebody can look at the real questions while an ability is being built. It keeps them for `SPEAKER_CASE_DAYS` days, `homespeaker unanswered` reads and deletes them, and the setup guide tells what is kept.

## Depends on

- `question-cases.spec.md`: what a case holds, and its cause and missing ability
- `settings.spec.md`: the data folder, `SPEAKER_CASE_DAYS` and the masking of secrets
- Outside: the system clock
- Outside: the file permissions of the operating system

## Does not own

- What becomes a case and when: `question-cases.spec.md`
- The GitHub issues made from cases: `ability-issues.spec.md`
- What the owner is told about cases: `owner-alerts.spec.md`

## Behaviours

### STORE-B1 Cases are kept in the data folder

WHEN a program keeps a case (CASE-B1) THE program SHALL write it into the data folder (CFG-B2), where every program that shares that folder finds it.

- GIVEN a spoken question kept by the gateway WHEN `homespeaker unanswered` runs on the same data folder THEN it lists the case

### STORE-B2 Only the writer's user reads a case

WHEN a program keeps a case THE program SHALL make every file that holds it readable and writable by the user it runs as and by no other.

- GIVEN a kept case WHEN the permissions of its file are read THEN only its owner may read or write it

### STORE-B3 Keys are masked in a case

WHEN a case would hold the value of a key or secret of a setting that the program keeping it has THE program SHALL hold `**********` in its place (CFG-B5).

- GIVEN `ANTHROPIC_API_KEY` set and a question that quotes its value WHEN the case is kept THEN `**********` stands where the key was

### STORE-B4 A case is deleted after the kept days

WHEN more than `SPEAKER_CASE_DAYS` times 24 hours have passed since the time of a case THE running gateway or bot SHALL delete it within the following 24 hours, also when no further question comes.

- GIVEN `SPEAKER_CASE_DAYS=30` and a case 29 days old WHEN the programs run THEN the case stays
- GIVEN 30 days, a case 31 days old and no question since WHEN the bot has run for a day THEN the case is gone
- GIVEN 30 days, a case 31 days old and only a gateway that runs WHEN it has run for a day THEN the case is gone

### STORE-B5 Zero days deletes every case

WHEN the gateway, the bot or `homespeaker unanswered` starts while `SPEAKER_CASE_DAYS` is 0 THE program SHALL delete every kept case.

- GIVEN kept cases and `SPEAKER_CASE_DAYS` set to 0 WHEN the bot starts THEN no case is left
- GIVEN kept cases and `SPEAKER_CASE_DAYS=1` WHEN the bot starts THEN no case younger than a day is deleted

### STORE-B6 The command lists the cases by group

WHEN `homespeaker unanswered` lists the cases THE command SHALL print each case of the kept days under the group of its missing ability or, for a case without one, of its stage and kind of failure, with the number of cases of each group.

- GIVEN two cases that miss `weather` and one that failed at the agent WHEN the cases are listed THEN the output holds the group `weather` with 2 and the group of that stage and kind with 1
- GIVEN a case older than the kept days that is not yet deleted WHEN the cases are listed THEN it is not in the output

### STORE-B7 The command shows one group in full

WHEN `homespeaker unanswered` is asked for one group THE command SHALL print in full the cases of that group only.

- GIVEN a group `weather` of two cases and one case of another group WHEN `weather` is asked for THEN the output holds both questions with their answers and explanations, and nothing of the third

### STORE-B8 The command deletes one case

WHEN `homespeaker unanswered` is asked to delete one case THE command SHALL delete that case only.

- GIVEN three cases WHEN one is deleted THEN the listing holds the other two

### STORE-B9 The command deletes all cases

WHEN `homespeaker unanswered` is asked to delete all cases THE command SHALL delete every kept case.

- GIVEN cases of the speaker and of Telegram WHEN all are deleted THEN the listing holds none

### STORE-B10 The setup guide says what is kept

WHEN the setup guide is read THE repository SHALL say in it that the words of unanswered questions, those of guests too, are kept, where, for how long, how to delete them and how to turn the keeping off.

- GIVEN `docs/setup-guide.md` WHEN its part on kept questions is read THEN it names the data folder, `SPEAKER_CASE_DAYS` with its default of 30, `homespeaker unanswered` and that 0 turns the keeping off

### STORE-B11 The setup guide serves a home without the bot

WHEN the setup guide is read THE repository SHALL give in it the commands that list, show and delete cases where the voice gateway runs without the Telegram bot.

- GIVEN `docs/setup-guide.md` WHEN its part on kept questions is read THEN it has commands run in the `gateway` service that list the cases, show one group, delete one case and delete all
- GIVEN an installation with the gateway and no bot WHEN those commands are run THEN they need no `telegram` service

## Acceptance criteria

- STORE-AC1 (STORE-B1): A case kept by one program is listed by `homespeaker unanswered` on the same data folder
- STORE-AC2 (STORE-B2): A file that holds a case is readable and writable by its owner only
- STORE-AC3 (STORE-B3): A case of a question that quotes a set key holds `**********` in its place
- STORE-AC4 (STORE-B4): While the gateway or the bot runs, a case older than the kept days is gone within a day, also when no question comes, and a younger one stays
- STORE-AC5 (STORE-B5): After a start with `SPEAKER_CASE_DAYS` 0 no case is left
- STORE-AC6 (STORE-B6): `homespeaker unanswered` lists the cases of the kept days grouped by missing ability, and failures by stage and kind, with the number of each group
- STORE-AC7 (STORE-B7): One group is shown with everything its cases hold, and no case of another group
- STORE-AC8 (STORE-B8): Deleting one case leaves the others
- STORE-AC9 (STORE-B9): Deleting all cases leaves none
- STORE-AC10 (STORE-B10): The setup guide says that the words of unanswered questions are kept, guests' too, where, for how long, how to delete them and how to turn it off
- STORE-AC11 (STORE-B11): The setup guide gives commands through the `gateway` service that list the cases, show a group, delete one case and delete all
