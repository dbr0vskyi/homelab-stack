# Feature requests

## Purpose

A feature request is something that a person asked the home to learn to do and agreed to have noted. The home keeps each one on the home server, in the data folder, with a title and what it should do, so that the owner can read what was asked while the public repository learns only which ability is missing. A Python function keeps a feature request and says what became of it, `homespeaker unanswered requests` lists and deletes them, and the setup guide tells what is kept.

## Depends on

- `question-cases.spec.md`: the closed list of missing abilities (CASE-B12) and the ways in, `speaker` and `Telegram`
- `case-store.spec.md`: who may read a kept file (STORE-B2) and the masking of keys (STORE-B3)
- `settings.spec.md`: the data folder, the masking of secrets and `SPEAKER_CASE_DAYS`
- Outside: the file permissions of the operating system
- Outside: the system clock

## Does not own

- The GitHub issues that feature requests open and reopen: `ability-issues.spec.md`
- What the owner is told about new feature requests: `owner-alerts.spec.md`
- How an offer to note a feature request, and the reply to it, are judged: `case-check.spec.md`
- What becomes of a question that got no useful answer: `question-cases.spec.md`
- What the brain writes of a run, its tool calls included: `brain-records.spec.md`

## Behaviours

### FREQ-B1 A feature request is kept with what was asked

WHEN a program keeps a feature request THE program SHALL write its title, what it should do, its missing ability (CASE-B12), its way in and the time into the data folder (CFG-B2), where every program that shares that folder finds it.

- GIVEN a feature request with the ability `timers` kept from the speaker WHEN `homespeaker unanswered requests` runs on the same data folder THEN it lists its title, what it should do, `timers`, `speaker` and the time it was kept

### FREQ-B2 Keeping needs no network

WHEN a program calls the Python function that keeps a feature request THE function SHALL return its result without making a network request.

- GIVEN a home server with no network WHEN a feature request is kept THEN the call returns `noted`

### FREQ-B3 A kept feature request is noted

WHEN the function keeps a feature request whose ability is `other`, or whose ability no other kept feature request names, THE function SHALL return a result whose `state` is `noted`.

- GIVEN no kept feature request for `timers` WHEN one for `timers` is kept THEN the state is `noted`
- GIVEN a kept feature request with `other` WHEN another with `other` is kept THEN the state is `noted`
- GIVEN `SPEAKER_CASE_DAYS=0` WHEN a feature request is kept THEN it is kept and the state is `noted`

### FREQ-B4 A further one for an ability is known

WHEN the function keeps a feature request whose ability, other than `other`, another kept feature request names THE function SHALL return a result whose `state` is `known`.

- GIVEN a kept feature request for `music` WHEN another for `music` is kept THEN the state is `known` and both are kept
- GIVEN a case that misses `music` and no feature request for it WHEN one for `music` is kept THEN the state is `noted`

### FREQ-B5 What cannot be written is failed

WHEN a feature request cannot be written into the data folder THE function SHALL return a result whose `state` is `failed`, without raising an error.

- GIVEN a full disk WHEN a feature request is kept THEN the call returns `failed` and raises nothing
- GIVEN a file where the data folder should be WHEN a feature request is kept THEN the call returns `failed` and raises nothing

### FREQ-B6 Blank and unknown values are refused

WHEN the function is given a title or a text of what it should do that is empty or white space only, or an ability or a way in that is on no closed list, THE function SHALL keep nothing and return a result whose `state` is `failed`.

- GIVEN a title of spaces only WHEN the function is called THEN the state is `failed` and nothing is listed
- GIVEN the ability `gardening` WHEN the function is called THEN the state is `failed` and nothing is listed

### FREQ-B7 A failure is logged by its type

WHEN the function returns `failed` THE program SHALL log one warning that names the type of the failure and holds no error message, no path and no word of the feature request.

- GIVEN a data folder that takes no file WHEN a feature request is kept THEN one warning names the type of the error and no path
- GIVEN a blank title WHEN the function is called THEN one warning names the type of the failure and holds no word of what it should do

### FREQ-B8 A long title or text is cut

WHEN a feature request is kept THE program SHALL remove the white space around its title and around what it should do, and then keep at most the first 100 characters of the title and the first 1000 characters of what it should do.

- GIVEN a title of 101 characters WHEN it is kept THEN its first 100 characters are kept
- GIVEN a text of 1001 characters of what it should do WHEN it is kept THEN its first 1000 characters are kept
- GIVEN a title of 100 characters and a text of 1000 WHEN they are kept THEN both are whole

### FREQ-B9 Keys are masked

WHEN a program keeps a feature request THE program SHALL mask the keys and secrets in its title and in what it should do as STORE-B3 masks them in a case.

- GIVEN `ANTHROPIC_API_KEY` set and a title that quotes its value WHEN the feature request is kept THEN `**********` stands where the key was

### FREQ-B10 Only the writer's user reads a feature request

WHEN a program keeps a feature request THE program SHALL give every file that holds it the permissions that STORE-B2 gives the file of a case.

- GIVEN a kept feature request WHEN the permissions of its file are read THEN only its owner may read or write it

### FREQ-B11 No half a feature request is read

WHEN a program is stopped while it writes a feature request THE programs that read the data folder SHALL find that feature request whole or not at all.

- GIVEN a write that is cut before its end WHEN `homespeaker unanswered requests` runs THEN that feature request is not listed in part, and the others are listed

### FREQ-B12 A feature request stays until the owner deletes it

WHEN a feature request has been kept THE programs SHALL keep it until the owner deletes it with `homespeaker unanswered requests`, whatever `SPEAKER_CASE_DAYS` says.

- GIVEN `SPEAKER_CASE_DAYS=30` and a feature request kept 31 days ago WHEN the bot has run for a day THEN it is still listed
- GIVEN a kept feature request and `SPEAKER_CASE_DAYS` set to 0 WHEN the bot starts THEN it is still listed
- GIVEN kept cases and feature requests WHEN `homespeaker unanswered delete --all` runs THEN the feature requests are still listed

### FREQ-B13 The command lists the feature requests

WHEN `homespeaker unanswered requests` lists the feature requests THE command SHALL print every kept feature request with its id, title, what it should do, missing ability, way in and time.

- GIVEN two feature requests, one for `timers` and one for `other`, and a case WHEN they are listed THEN both are printed with these facts, and nothing of the case

### FREQ-B14 The command deletes one feature request

WHEN `homespeaker unanswered requests` is asked to delete one feature request THE command SHALL delete that feature request only.

- GIVEN three feature requests WHEN one is deleted THEN the listing holds the other two

### FREQ-B15 The command deletes all feature requests

WHEN `homespeaker unanswered requests` is asked to delete all feature requests THE command SHALL delete every kept feature request.

- GIVEN feature requests and cases, and `SPEAKER_CASE_DAYS` above 0, WHEN all feature requests are deleted THEN none is listed and the cases are kept

### FREQ-B16 The setup guide says how long a feature request stays

WHEN the setup guide is read THE repository SHALL say in it that feature requests are kept in the data folder until the owner deletes them, whatever `SPEAKER_CASE_DAYS` says.

- GIVEN `docs/setup-guide.md` WHEN its part on feature requests is read THEN it names the data folder and says that no number of days deletes them
- GIVEN the same part WHEN it is read THEN it says that with `SPEAKER_CASE_DAYS=0` they are still kept, told to the owner and given issues

### FREQ-B17 The setup guide gives the commands for feature requests

WHEN the setup guide is read THE repository SHALL give in it the commands that list feature requests and delete one or all of them, through the `telegram` service and, for a home without the bot, through the `gateway` service.

- GIVEN `docs/setup-guide.md` WHEN its part on feature requests is read THEN it has commands run in the `telegram` service and in the `gateway` service that list them, delete one and delete all

### FREQ-B18 Keeping writes no word of a feature request elsewhere

WHEN the function keeps a feature request, or fails to, THE function SHALL put no word of its title or of what it should do into a log line of any level, the journal or a trace.

- GIVEN `SPEAKER_LOG_LEVEL=DEBUG` WHEN a feature request is kept THEN no log line holds a word of its title or of what it should do
- GIVEN `PHOENIX_API_KEY` set WHEN a feature request is kept THEN nothing of it is sent to Phoenix

### FREQ-B19 Telling and listing write no word of a feature request elsewhere

WHEN the bot tells of feature requests or makes their issues, or `homespeaker unanswered requests` runs, THE program SHALL put no word of their titles or of what they should do into a log line of any level, the journal or a trace.

- GIVEN `SPEAKER_LOG_LEVEL=DEBUG` WHEN the bot sends the message that lists a feature request THEN no log line holds a word of it, the lines of the libraries that send it included
- GIVEN a send that fails WHEN the failure is logged THEN the line holds no word of the feature request

## Acceptance criteria

- FREQ-AC1 (FREQ-B1): A kept feature request is listed, from the same data folder, with its title, what it should do, ability, way in and time
- FREQ-AC2 (FREQ-B2): Keeping a feature request makes no network request
- FREQ-AC3 (FREQ-B3): The first feature request of an ability and every one with `other` are `noted`, with `SPEAKER_CASE_DAYS` 0 too
- FREQ-AC4 (FREQ-B4): A further feature request for one ability other than `other` is `known` and is kept too, and a case of that ability does not make one `known`
- FREQ-AC5 (FREQ-B5): With a full disk or a data folder that takes no file the call returns `failed` and raises no error
- FREQ-AC6 (FREQ-B6): A blank title or text, or an ability or way in on no closed list, gives `failed` and keeps nothing
- FREQ-AC7 (FREQ-B7): A failed call logs one warning that holds the type of the failure and no error message, path or word of the feature request
- FREQ-AC8 (FREQ-B8): A title of 101 characters and a text of 1001 are kept as their first 100 and 1000, those of 100 and 1000 whole, and white space in front takes none of these places
- FREQ-AC9 (FREQ-B9): A feature request that quotes a set key holds `**********` in its place
- FREQ-AC10 (FREQ-B10): A file that holds a feature request is readable and writable by its owner only
- FREQ-AC11 (FREQ-B11): A write that stops before its end leaves no feature request that is read in part
- FREQ-AC12 (FREQ-B12): Feature requests older than the kept days, kept with 0 days, or beside a delete of all cases are still listed
- FREQ-AC13 (FREQ-B13): `homespeaker unanswered requests` prints every kept feature request with its id, title, what it should do, ability, way in and time, and no case
- FREQ-AC14 (FREQ-B14): Deleting one feature request leaves the others
- FREQ-AC15 (FREQ-B15): Deleting all feature requests leaves none, and the cases stay
- FREQ-AC16 (FREQ-B16): The setup guide says that feature requests are kept in the data folder until the owner deletes them, and that with `SPEAKER_CASE_DAYS` 0 they are still kept, told and given issues
- FREQ-AC17 (FREQ-B17): The setup guide gives commands through the `telegram` and the `gateway` service that list feature requests, delete one and delete all
- FREQ-AC18 (FREQ-B18): With `SPEAKER_LOG_LEVEL` at `DEBUG`, keeping a feature request, a failed call too, puts no word of it into a log line, and nothing of it is sent to Phoenix
- FREQ-AC19 (FREQ-B19): With `SPEAKER_LOG_LEVEL` at `DEBUG`, sending the message that lists a feature request, its failure included, the run for its issue and the listing put no word of it into a log line
