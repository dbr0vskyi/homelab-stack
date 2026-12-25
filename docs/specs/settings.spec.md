# Settings

## Purpose

The settings are the values `homespeaker` needs from its environment: provider keys, the home speaker's address and key, the home's position, the Telegram bot's token and accounts, the token for the GitHub issues, for how many days unanswered questions are kept, the amounts for spending alerts, the language, how the speaker listens again after an answer, the address and key of the trace store and how it logs. They are read once at start from environment variables, the `.env` file and, in a container, secret files, checked, and never shown with their secret values. A secret setting is one that holds a key or a token, or `SPEAKER_HOME_POSITION`, which holds the home's position.

## Depends on

- `follow-up-turn.spec.md`: when a follow-up turn counts as meant for the speaker
- `feature-requests.spec.md`: the lines of the Telegram library that are not written, so that none quotes a feature request
- `answer-buttons.spec.md`: the lines of the Telegram library that are not written, so that none quotes a pressed message
- `answer-judging.spec.md`: the judging of real answers

## Behaviours

### CFG-B1 Settings come from the environment, then from `.env`, then from secret files

WHEN `homespeaker` reads its settings THE settings SHALL take each value from the environment variable of that name, else from the `.env` file in the working directory, else from the file of that name in `/run/secrets`, else from its default. An empty value counts as not given.

- GIVEN `SPEAKER_LOG_LEVEL=DEBUG` in the environment and `SPEAKER_LOG_LEVEL=WARNING` in `.env` WHEN the settings are read THEN the log level is `DEBUG`
- GIVEN `SPEAKER_LOG_LEVEL=WARNING` in `.env` only WHEN the settings are read THEN the log level is `WARNING`
- GIVEN neither WHEN the settings are read THEN the log level is `INFO`
- GIVEN a key in `/run/secrets/ANTHROPIC_API_KEY` only WHEN the settings are read THEN that key is set
- GIVEN an empty file `/run/secrets/PHOENIX_API_KEY` WHEN the settings are read THEN `PHOENIX_API_KEY` is not set

### CFG-B2 The settings and their defaults

WHEN a setting is not given THE settings SHALL use its default from this list, and none for any other setting: `PHOENIX_URL` `http://127.0.0.1:6006`, `SPEAKER_LLM_MODEL` `claude-haiku-5-5`, `SPEAKER_BRAIN_MODEL` `claude-sonnet-5-6`, `SPEAKER_RESEARCHER_MODEL` `claude-haiku-5-5`, `SPEAKER_JUDGE_MODEL` `claude-opus-5-6`, `SPEAKER_LOG_LEVEL` `INFO`, `SPEAKER_LANGUAGE` `en`, `SPEAKER_SPEND_ALERTS` `5,10,20`, `SPEAKER_TIMEZONE` `Europe/Warsaw`, `SPEAKER_DATA_DIR` `~/.local/share/homespeaker`.

- GIVEN an empty environment and no `.env` WHEN the settings are read THEN `PHOENIX_URL` is `http://127.0.0.1:6006`, `SPEAKER_BRAIN_MODEL` is `claude-sonnet-5-6`, `SPEAKER_RESEARCHER_MODEL` is `claude-haiku-5-5`, `SPEAKER_JUDGE_MODEL` is `claude-opus-5-6` and `ANTHROPIC_API_KEY` is not set
- GIVEN an empty environment and no `.env` WHEN the settings are read THEN `SPEAKER_DATA_DIR` is the folder `.local/share/homespeaker` in the user's home folder
- GIVEN an empty environment and no `.env` WHEN the settings are read THEN `SPEAKER_LANGUAGE` is `en`, and `SPEAKER_HOST` and `SPEAKER_API_KEY` are not set

### CFG-B3 Unknown variables are ignored

WHEN the environment or `.env` holds a variable that is not a setting THE settings SHALL ignore it.

- GIVEN `POSTGRES_PASSWORD` in `.env` WHEN the settings are read THEN reading succeeds and no setting holds that value

### CFG-B4 An invalid value stops the program and names the variable

WHEN a setting holds a value that is not valid for it THE `homespeaker` command that reads the settings SHALL exit with code 2 and print the name of each invalid variable.

- GIVEN `SPEAKER_LOG_LEVEL=LOUD` WHEN `homespeaker config` runs THEN it exits 2 and the output names `SPEAKER_LOG_LEVEL`
- GIVEN `SPEAKER_LOG_LEVEL=debug` WHEN `homespeaker config` runs THEN it exits 0 and the log level is `DEBUG`
- GIVEN `SPEAKER_TIMEZONE=Mars/Olympus` WHEN `homespeaker config` runs THEN it exits 2 and the output names `SPEAKER_TIMEZONE`

### CFG-B5 A secret's value is never written out

WHEN output, a log line, an error message, a trace or anything else that `homespeaker` stores in Phoenix would hold the value of a secret setting THE `homespeaker` program SHALL put `**********` in place of that value.

- GIVEN `ANTHROPIC_API_KEY` and `SPEAKER_HOME_POSITION` set WHEN the settings object is printed THEN the output holds `**********` for each and neither value
- GIVEN `PHOENIX_API_KEY` set and `SPEAKER_LOG_LEVEL` invalid WHEN `homespeaker config` runs THEN the output does not hold that key
- GIVEN a key set and a provider's error message that holds it WHEN that message is printed, traced or stored in Phoenix THEN `**********` stands where the key was

### CFG-B6 The config command shows every setting

WHEN `homespeaker config` runs with valid settings THE command SHALL print one line per setting with its variable name and its value, a secret setting shown as `**********` when set and as `not set` when not, and exit 0.

- GIVEN `ANTHROPIC_API_KEY` set and `PHOENIX_API_KEY` not set WHEN `homespeaker config` runs THEN the lines read `ANTHROPIC_API_KEY=**********` and `PHOENIX_API_KEY=not set`
- GIVEN `SPEAKER_HOME_POSITION` set WHEN `homespeaker config` runs THEN its line reads `SPEAKER_HOME_POSITION=**********`
- GIVEN `GITHUB_ISSUES_TOKEN` set WHEN `homespeaker config` runs THEN its line reads `GITHUB_ISSUES_TOKEN=**********`

### CFG-B7 English is the only language

WHEN `SPEAKER_LANGUAGE` holds a value other than `en` THE settings SHALL count the value as not valid (CFG-B4).

- GIVEN `SPEAKER_LANGUAGE=pl` WHEN `homespeaker config` runs THEN it exits 2 and the output names `SPEAKER_LANGUAGE`
- GIVEN `SPEAKER_LANGUAGE=en` WHEN `homespeaker config` runs THEN it exits 0

### CFG-B8 The log level picks the log lines

WHEN `homespeaker` or a library it uses logs lines THE program SHALL write exactly those whose level is `SPEAKER_LOG_LEVEL` or higher, save that a DEBUG line of the hearing or of the agent's turn in a follow-up turn, whatever it holds, is not written when that turn does not count as meant for the speaker (FUP-B13), and that no line the Telegram library logs about the requests that send an alert, or about a message that quotes or pins another, or that would quote a pressed or changed message (BTN-B24), is written at any level (FREQ-B19).

- GIVEN `SPEAKER_LOG_LEVEL=WARNING` WHEN the program logs an info line and a warning THEN only the warning is written
- GIVEN `SPEAKER_LOG_LEVEL=DEBUG` WHEN a follow-up question gets a finished answer in words THEN a debug line that a library logged in the agent's turn on it is written
- GIVEN the same level WHEN a follow-up question is answered with the word of silence THEN a debug line that quotes nothing, logged by a library in the hearing of it or in the agent's turn on it, is not written

### CFG-B9 Lists are separated by commas

WHEN the settings read `TELEGRAM_ACCOUNTS`, `SPEAKER_SPEND_ALERTS` or `SPEAKER_PLACE_NAMES` THE settings SHALL take as the items of the value the parts between its commas, without the spaces around a part and without empty parts.

- GIVEN `TELEGRAM_ACCOUNTS=100, 200,` WHEN the settings are read THEN the accounts are 100 and 200
- GIVEN `SPEAKER_SPEND_ALERTS=,` WHEN the settings are read THEN it holds no amount

### CFG-B10 A list item of the wrong kind is not valid

WHEN an item of `TELEGRAM_ACCOUNTS` is not a whole number, or an item of `SPEAKER_SPEND_ALERTS` is not a number above 0, THE settings SHALL count the value as not valid (CFG-B4).

- GIVEN `TELEGRAM_ACCOUNTS=100,abc` WHEN `homespeaker config` runs THEN it exits 2 and the output names `TELEGRAM_ACCOUNTS`
- GIVEN `SPEAKER_SPEND_ALERTS=5,0` WHEN `homespeaker config` runs THEN it exits 2 and the output names `SPEAKER_SPEND_ALERTS`

### CFG-B11 The home's position is a latitude and a longitude

WHEN `SPEAKER_HOME_POSITION` holds a value that is not a latitude from -90 to 90 and a longitude from -180 to 180, in decimal degrees with a comma between them, THE settings SHALL count the value as not valid (CFG-B4).

- GIVEN `SPEAKER_HOME_POSITION=52.52,13.41` WHEN `homespeaker config` runs THEN it exits 0
- GIVEN `SPEAKER_HOME_POSITION=91,13.41` WHEN `homespeaker config` runs THEN it exits 2 and the output names `SPEAKER_HOME_POSITION`
- GIVEN `SPEAKER_HOME_POSITION=52.52` WHEN `homespeaker config` runs THEN it exits 2 and the output names `SPEAKER_HOME_POSITION`

### CFG-B12 A refused position is not shown

WHEN the settings refuse the value of `SPEAKER_HOME_POSITION` (CFG-B11) THE `homespeaker` program SHALL show no part of that value in its output, a log line or an error.

- GIVEN `SPEAKER_HOME_POSITION=91,13.41` WHEN `homespeaker config` runs THEN what it prints holds neither `91` nor `13.41`
- GIVEN the same value WHEN a program reads the settings and prints the error that they raise THEN it holds neither number

### CFG-B13 The days cases are kept are a whole number

WHEN `SPEAKER_CASE_DAYS` holds a value that is not a whole number of 0 or more THE settings SHALL count the value as not valid (CFG-B4).

- GIVEN `SPEAKER_CASE_DAYS=-1` WHEN `homespeaker config` runs THEN it exits 2 and the output names `SPEAKER_CASE_DAYS`
- GIVEN `SPEAKER_CASE_DAYS=0` WHEN `homespeaker config` runs THEN it exits 0

### CFG-B14 The settings for unanswered questions and their defaults

WHEN a setting for unanswered questions is not given THE settings SHALL use its default: `GITHUB_ISSUES_TOKEN` not set, `SPEAKER_CASE_DAYS` `30`.

- GIVEN an empty environment and no `.env` WHEN the settings are read THEN `GITHUB_ISSUES_TOKEN` is not set and `SPEAKER_CASE_DAYS` is 30

### CFG-B15 The follow-up settings have defaults

WHEN a follow-up setting is not given THE settings SHALL use its default: `SPEAKER_FOLLOW_UP_SECONDS` `5`, `SPEAKER_FOLLOW_UP_PAUSE_MS` `300`, `SPEAKER_FOLLOW_UP_TURNS` `8`.

- GIVEN an empty environment and no `.env` WHEN the settings are read THEN the three are 5, 300 and 8

### CFG-B16 A follow-up setting has a range

WHEN `SPEAKER_FOLLOW_UP_SECONDS` is not a whole number from 0 to 15, `SPEAKER_FOLLOW_UP_PAUSE_MS` is not one from 0 to 5000, or `SPEAKER_FOLLOW_UP_TURNS` is not one from 0 to 20, THE settings SHALL count the value as not valid (CFG-B4).

- GIVEN `SPEAKER_FOLLOW_UP_SECONDS=16` WHEN `homespeaker config` runs THEN it exits 2 and the output names it, and with `15` it exits 0
- GIVEN `SPEAKER_FOLLOW_UP_PAUSE_MS=5001` WHEN `homespeaker config` runs THEN it exits 2 and the output names it
- GIVEN `SPEAKER_FOLLOW_UP_TURNS=2.5` WHEN `homespeaker config` runs THEN it exits 2 and the output names it

### CFG-B17 The documents say what the models of the smart agent and the judge do

WHEN `.env.example` or `docs/setup-guide.md` is read THE repository SHALL say in it which work the models of `SPEAKER_BRAIN_MODEL`, `SPEAKER_RESEARCHER_MODEL` and `SPEAKER_JUDGE_MODEL` do, with the default of each.

- GIVEN `.env.example` WHEN it is read THEN it has a line `SPEAKER_RESEARCHER_MODEL=claude-haiku-5-5` under a comment that says the smart agent's researcher uses that model
- GIVEN the setup guide WHEN its part on the smart agent is read THEN it says that the researcher uses the model of `SPEAKER_RESEARCHER_MODEL`, `claude-haiku-5-5` by default
- GIVEN `.env.example` and the setup guide WHEN they are read THEN each says that the model of `SPEAKER_JUDGE_MODEL`, `claude-opus-5-6` by default, is the judge that scores saved answers and real ones

### CFG-B18 The documents say how to turn the judging off

WHEN `.env.example` or `docs/setup-guide.md` is read THE repository SHALL say in it that `SPEAKER_CASE_DAYS=0` turns off the judging of real answers (AJUD-B18).

- GIVEN `.env.example` WHEN the comment on `SPEAKER_CASE_DAYS` is read THEN it says that 0 turns the judging of real answers off

## Acceptance criteria

- CFG-AC1 (CFG-B1): A value in the environment wins over the same variable in `.env`, and a value in `.env` wins over the default
- CFG-AC2 (CFG-B2, CFG-B14, CFG-B15): With an empty environment and no `.env`, every setting holds the default listed in CFG-B2, CFG-B14 or CFG-B15
- CFG-AC3 (CFG-B3): Reading the settings from a `.env` that holds variables of the Compose stack succeeds
- CFG-AC4 (CFG-B4): Every `homespeaker` command that reads the settings exits 2 and names the variable for an invalid log level and for an unknown time zone
- CFG-AC5 (CFG-B5): With the secret settings set, neither the printed settings object, the output of a failed command, a log line, an error message, a trace nor anything else that is stored in Phoenix holds one of their values, also when a provider's error message holds one
- CFG-AC6 (CFG-B6): `homespeaker config` exits 0 and prints `**********` for a set secret setting and `not set` for a missing one
- CFG-AC7 (CFG-B7): A `homespeaker` command that reads the settings exits 2 and names `SPEAKER_LANGUAGE` when it holds anything but `en`
- CFG-AC8 (CFG-B8): At each log level, a line of the program or of a library at that level or higher is written and a lower one is not, save that a DEBUG line of the hearing or of the agent's turn in a follow-up turn, one that quotes nothing included, is not written when the follow-up turn does not count as meant for the speaker (FUP-B13), and that no line the Telegram library logs about the requests that send an alert, about a message that quotes or pins another (FREQ-B19), or that would quote a pressed or changed message (BTN-B24), is written at any level
- CFG-AC9 (CFG-B1): A value in a secret file is used when neither the environment nor `.env` gives one, and an empty file counts as not set
- CFG-AC10 (CFG-B9): A list setting with spaces around its items and an empty part holds the items without them, and one of commas only holds none
- CFG-AC11 (CFG-B10): A `homespeaker` command that reads the settings exits 2 and names the variable for an account that is not a whole number and for an amount of 0
- CFG-AC12 (CFG-B11): `homespeaker config` exits 0 for a position, and exits 2 and names `SPEAKER_HOME_POSITION` for a value that is none
- CFG-AC13 (CFG-B12): For a refused `SPEAKER_HOME_POSITION`, neither the command's output nor the error that reading the settings raises holds any part of the value
- CFG-AC14 (CFG-B13): A `homespeaker` command that reads the settings exits 2 and names `SPEAKER_CASE_DAYS` for a negative number and for a number that is not whole, and accepts 0
- CFG-AC15 (CFG-B16): A `homespeaker` command that reads the settings exits 2 and names the variable for a follow-up setting outside its range or not a whole number, and takes each end of its range
- CFG-AC16 (CFG-B17): `.env.example` and the setup guide each say what the models of `SPEAKER_BRAIN_MODEL`, `SPEAKER_RESEARCHER_MODEL` and `SPEAKER_JUDGE_MODEL` are used for, with their defaults
- CFG-AC17 (CFG-B18): `.env.example` and the setup guide each say that `SPEAKER_CASE_DAYS=0` turns the judging of real answers off
