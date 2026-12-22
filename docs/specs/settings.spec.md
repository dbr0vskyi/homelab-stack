# Settings

## Purpose

The settings are the values `homespeaker` needs from its environment: provider keys, the home speaker's address and key, the home's position, the language, the tracing account and how it logs. They are read once at start from environment variables, the `.env` file and, in a container, secret files, checked, and never shown with their secret values. A secret setting is one that holds a key, or `SPEAKER_HOME_POSITION`, which holds the home's position.

## Behaviours

### CFG-B1 Settings come from the environment, then from `.env`, then from secret files

WHEN `homespeaker` reads its settings THE settings SHALL take each value from the environment variable of that name, else from the `.env` file in the working directory, else from the file of that name in `/run/secrets`, else from its default. An empty value counts as not given.

- GIVEN `SPEAKER_LOG_LEVEL=DEBUG` in the environment and `SPEAKER_LOG_LEVEL=WARNING` in `.env` WHEN the settings are read THEN the log level is `DEBUG`
- GIVEN `SPEAKER_LOG_LEVEL=WARNING` in `.env` only WHEN the settings are read THEN the log level is `WARNING`
- GIVEN neither WHEN the settings are read THEN the log level is `INFO`
- GIVEN a key in `/run/secrets/ANTHROPIC_API_KEY` only WHEN the settings are read THEN that key is set
- GIVEN an empty file `/run/secrets/LANGFUSE_SECRET_KEY` WHEN the settings are read THEN `LANGFUSE_SECRET_KEY` is not set

### CFG-B2 The settings and their defaults

WHEN a setting is not given THE settings SHALL use its default: `ANTHROPIC_API_KEY`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `SPEAKER_HOST`, `SPEAKER_API_KEY`, `SPEAKER_PLACE_NAMES` and `SPEAKER_HOME_POSITION` not set, `LANGFUSE_HOST` `https://cloud.langfuse.com`, `SPEAKER_LLM_MODEL` `claude-haiku-5-5`, `SPEAKER_LOG_LEVEL` `INFO`, `SPEAKER_LANGUAGE` `en`, `SPEAKER_TIMEZONE` `Europe/Warsaw`, `SPEAKER_DATA_DIR` `~/.local/share/homespeaker`.

- GIVEN an empty environment and no `.env` WHEN the settings are read THEN `LANGFUSE_HOST` is `https://cloud.langfuse.com` and `ANTHROPIC_API_KEY` is not set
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

WHEN output, a log line, an error message or a trace of `homespeaker` would hold the value of a secret setting THE `homespeaker` program SHALL put `**********` in place of that value.

- GIVEN `ANTHROPIC_API_KEY` and `SPEAKER_HOME_POSITION` set WHEN the settings object is printed THEN the output holds `**********` for each and neither value
- GIVEN `LANGFUSE_SECRET_KEY` set and `SPEAKER_LOG_LEVEL` invalid WHEN `homespeaker config` runs THEN the output does not hold the secret key
- GIVEN a key set and a provider's error message that holds it WHEN that message is printed or traced THEN `**********` stands where the key was

### CFG-B6 The config command shows every setting

WHEN `homespeaker config` runs with valid settings THE command SHALL print one line per setting with its variable name and its value, a secret setting shown as `**********` when set and as `not set` when not, and exit 0.

- GIVEN `ANTHROPIC_API_KEY` set and `LANGFUSE_SECRET_KEY` not set WHEN `homespeaker config` runs THEN the lines read `ANTHROPIC_API_KEY=**********` and `LANGFUSE_SECRET_KEY=not set`
- GIVEN `SPEAKER_HOME_POSITION` set WHEN `homespeaker config` runs THEN its line reads `SPEAKER_HOME_POSITION=**********`

### CFG-B7 English is the only language

WHEN `SPEAKER_LANGUAGE` holds a value other than `en` THE settings SHALL count the value as not valid (CFG-B4).

- GIVEN `SPEAKER_LANGUAGE=pl` WHEN `homespeaker config` runs THEN it exits 2 and the output names `SPEAKER_LANGUAGE`
- GIVEN `SPEAKER_LANGUAGE=en` WHEN `homespeaker config` runs THEN it exits 0

### CFG-B8 The log level picks the log lines

WHEN `homespeaker` or a library it uses logs lines THE program SHALL write exactly those whose level is `SPEAKER_LOG_LEVEL` or higher.

- GIVEN `SPEAKER_LOG_LEVEL=DEBUG` WHEN a library logs a debug line THEN the line is written
- GIVEN `SPEAKER_LOG_LEVEL=WARNING` WHEN the program logs an info line THEN the line is not written
- GIVEN `SPEAKER_LOG_LEVEL=WARNING` WHEN the program logs a warning THEN the line is written

### CFG-B9 The home's position is a latitude and a longitude

WHEN `SPEAKER_HOME_POSITION` holds a value that is not a latitude from -90 to 90 and a longitude from -180 to 180, in decimal degrees with a comma between them, THE settings SHALL count the value as not valid (CFG-B4).

- GIVEN `SPEAKER_HOME_POSITION=52.52,13.41` WHEN `homespeaker config` runs THEN it exits 0
- GIVEN `SPEAKER_HOME_POSITION=91,13.41` WHEN `homespeaker config` runs THEN it exits 2 and the output names `SPEAKER_HOME_POSITION`
- GIVEN `SPEAKER_HOME_POSITION=52.52` WHEN `homespeaker config` runs THEN it exits 2 and the output names `SPEAKER_HOME_POSITION`

### CFG-B10 A refused position is not shown

WHEN the settings refuse the value of `SPEAKER_HOME_POSITION` (CFG-B9) THE `homespeaker` program SHALL show no part of that value in its output, a log line or an error.

- GIVEN `SPEAKER_HOME_POSITION=91,13.41` WHEN `homespeaker config` runs THEN what it prints holds neither `91` nor `13.41`
- GIVEN the same value WHEN a program reads the settings and prints the error that they raise THEN it holds neither number

## Acceptance criteria

- CFG-AC1 (CFG-B1): A value in the environment wins over the same variable in `.env`, and a value in `.env` wins over the default
- CFG-AC2 (CFG-B2): With an empty environment and no `.env`, every setting holds the default listed in CFG-B2
- CFG-AC3 (CFG-B3): Reading the settings from a `.env` that holds variables of the Compose stack succeeds
- CFG-AC4 (CFG-B4): Every `homespeaker` command that reads the settings exits 2 and names the variable for an invalid log level and for an unknown time zone
- CFG-AC5 (CFG-B5): With the secret settings set, neither the printed settings object, the output of a failed command, a log line, an error message nor a trace holds one of their values, also when a provider's error message holds one
- CFG-AC6 (CFG-B6): `homespeaker config` exits 0 and prints `**********` for a set secret setting and `not set` for a missing one
- CFG-AC7 (CFG-B7): A `homespeaker` command that reads the settings exits 2 and names `SPEAKER_LANGUAGE` when it holds anything but `en`
- CFG-AC8 (CFG-B8): At each log level, a line of the program or of a library at that level or higher is written and a lower one is not
- CFG-AC9 (CFG-B1): A value in a secret file is used when neither the environment nor `.env` gives one, and an empty file counts as not set
- CFG-AC10 (CFG-B9): `homespeaker config` exits 0 for a position, and exits 2 and names `SPEAKER_HOME_POSITION` for a value that is none
- CFG-AC11 (CFG-B10): For a refused `SPEAKER_HOME_POSITION`, neither the command's output nor the error that reading the settings raises holds any part of the value
