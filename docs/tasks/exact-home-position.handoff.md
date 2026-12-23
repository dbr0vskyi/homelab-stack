# Hand-off: exact-home-position

## Problem

The forecast sends Open-Meteo the home's position rounded to one decimal. It is to send the position as `.env` has it, keep it and what a service returns for it out of everything the program writes, and say so in the setup guide. `./scripts/setup.sh position` is to store the position in `.env` unseen.

## Gaps closed

- G1: `docs/specs/weather-forecast.spec.md` (FCST-B1, FCST-B14, FCST-AC1, FCST-AC15)
- G2: `docs/specs/weather-forecast.spec.md` (FCST-B2, FCST-AC2, FCST-AC3); BRAIN-B26 and BRAIN-AC19 in `docs/specs/brain.spec.md` state the brain's part, agree and are not edited
- G3: `docs/specs/weather-forecast.spec.md` (FCST-B15, FCST-AC16)
- G4: `docs/specs/home-position-entry.spec.md` (POS-B1 to POS-B18), which rests on `docs/research/env-file-assignment-forms.rsrch.md`
- G5: `docs/specs/overview.spec.md` (SYS-B16, SYS-AC16) states the run without a command; that an unknown word does the same is a suspected bug, so no behaviour states it (Open questions)
- G6: `docs/specs/settings.spec.md` (CFG-B11, CFG-AC12) states it already; not edited

## Uncertainties closed

- U1: Assumed: default taken a, the same number in plain decimal notation, so a trailing zero or a `+` may differ from `.env` (FCST-B1, FCST-B14). If wrong: the text of the request differs from `.env` in ways the owner did not want, and FCST-B1 and its test are rewritten
- U2: Assumed: the numbers are written as the settings' reader takes them (`src/homespeaker/settings.py:102-116`: a whole number and a leading sign pass, `.5` and `52.` do not). The command takes spaces around each number and no other white space, so a tab or a carriage return is refused, although the reader passes them; it reads one line, with or without a line end, and nothing after it. If wrong: an input the owner expects to be taken is refused, or a stray second line of a pipe goes unnoticed (POS-B2 to POS-B4)
- U3: Answered: every assignment that Compose or the settings take as setting the name is an entry, in the forms of `docs/research/env-file-assignment-forms.rsrch.md` (conclusions 1 to 4), since the new value has to count and no older position may stay (`docs/tasks/exact-home-position.task.md:26`). The term is defined in the Purpose of `docs/specs/home-position-entry.spec.md`
- U4: Assumed: default taken a, comment lines stay byte for byte (POS-B9). If wrong: an older position stays in a comment of `.env` until it is removed by hand
- U5: Assumed: default taken a, the whole old or the whole new content after Ctrl-C, a termination signal or a closed terminal, and after a failed write, with no promise for a forced kill or a power cut (POS-B12, POS-B13). If wrong: `.env` with its keys can be left cut short, or the command is more work than needed

## Changed documents

- `docs/specs/home-position-entry.spec.md`: new, POS-B1 to POS-B18 and POS-AC1 to POS-AC18
- `docs/specs/weather-forecast.spec.md`: FCST-B1, FCST-B2 and FCST-AC1 to FCST-AC3 changed; FCST-B14, FCST-B15, FCST-AC15 and FCST-AC16 new
- `docs/specs/overview.spec.md`: the Purpose names the new spec; SYS-B16 and SYS-AC16 new
- `docs/research/env-file-assignment-forms.rsrch.md`: new

## Decisions

- U1: default taken a (the same number, in plain decimal notation); the run made no pause
- U4: default taken a (commented-out lines stay); the run made no pause
- U5: default taken a (`.env` whole after Ctrl-C, a termination signal or a closed terminal); the run made no pause

## Inferred behaviours

- FCST-B14: the task's text (`docs/tasks/exact-home-position.task.md:9`), in no criterion
- SYS-B16: read in `scripts/setup.sh` (lines 23-38, 92, 95-97), `scripts/lib/environment.sh` (lines 7-29), `scripts/lib/services.sh` (lines 135-221) and `scripts/lib/monitoring.sh` (lines 47-60)
- POS-B1: the task's text (line 23)
- POS-B2: the task's text (line 31); that only the first line is read is the assumption of U2
- POS-B11: the task's text (line 27)
- POS-B12: the default of U5
- POS-B14: the task's text (line 29)
- POS-B16: the task's text (line 30)
- POS-B17: the task's text (line 33)
- POS-B18: the task's text (line 33)

## Open questions

- Should `./scripts/setup.sh` with a word it does not know run the full setup, which recreates services, as it does (`scripts/setup.sh:95-97`)? `scripts/manage.sh:237-241` refuses an unknown command, the help speaks only of a run without arguments and no test pins it. Options: a) leave it; b) refuse an unknown word with the help and a status that is not 0. Until answered: a

## Left to the plan

- U6: which command the message gives to recreate the services (POS-B14); the guide recreates the gateway with its Compose profile (`docs/setup-guide.md:106`), and the bot and the smart agent have profiles of their own
- U7: an argument after `position`, a `.env` that cannot be read or written, a link to nothing, a replaced line that ends in CR LF, a run from another folder than the repository's (`ENV_FILE` is relative, `scripts/lib/common.sh:14`)
- U8: how a test sees that no rounded position is written, when a rounding to few digits also occurs in unrelated text
- A position with more than 15 significant digits: the number sent can differ from `.env` in the last of them (FCST-B1)
- A test of FCST-B14 needs a number nearer 0 than 0.0001, which is no position of Berlin, while the task allows no other position in examples and tests
- The range check has no decimal arithmetic in Bash: it must never take what the settings refuse, must not read `052.5163` as octal and must not hand a number to another program in its arguments (POS-B3, POS-B7)
- `set -e` (`scripts/setup.sh:6`) and `read`, which ends with a status that is not 0 on a last line with no line end (POS-B2)
- An entry interrupted while echo is off: the terminal has to show typing again afterwards
- A run with shell tracing (`bash -x`) would print the position (POS-B6)
- A temporary file left by a forced kill: `.gitignore:2-4` ignores only `.env`, `.env.local` and `.env.production`, and the repository is public
- Two runs at the same moment
- Removing the position: the command refuses an empty answer, so it is cleared by hand; whether the guide says so
- A `.env` owned by another account, as after a run with `sudo`: whether the owner is kept as the mode is
- A `.env` that a reader cannot parse, such as a quote that never closes: what an entry is then
- `scripts/lib/services.sh:76-78` adds an empty line for the name when no line starts with it, so beside a hand-written `export SPEAKER_HOME_POSITION=…` it adds one that Compose takes instead
- `position` has to be matched before the catch-all of `scripts/setup.sh:95`; the task puts its function in a module of `scripts/lib/`
- Texts that say one decimal (criterion 3): `README.md:59`, the docstring at `src/homespeaker/weather/open_meteo.py:72` and the names and comments of the tests under Reach
- Existing tests give a named place coordinates that are not Berlin's; what this change writes uses Berlin only
- Whether `CHANGELOG.md` gets a line under Unreleased

## Reach

- `src/homespeaker/weather/open_meteo.py` (lines 69-90): formats both numbers to one decimal before the request
- `src/homespeaker/weather/forecast.py` (lines 117-148): turns the home's position into numbers and passes them to the request
- `src/homespeaker/settings.py` (lines 102-125): reads a position; what the command stores has to pass it
- `src/homespeaker/redaction.py` (lines 20-26): masks the configured string as a whole only, so neither one number nor a rounded one
- `src/homespeaker/agent.py` (line 89): makes the text agent's weather source
- `scripts/lib/common.sh` (lines 12-14, 171-182): the relative `.env`; `update_env_value` gives a value to `sed` in its arguments
- `scripts/lib/backup.sh` (line 118): archives `.env`, which stays as it is (A1)
- `docker-compose.yml` (lines 468-469): the services' secret comes from `.env`
- `tests/test_weather_forecast.py` (lines 40-57, 237-308): the request helper's rounded defaults and the tests of one decimal
- `tests/test_weather_tool.py` (lines 494-538): rounded values listed as secrets
- `tests/test_brain_agent.py` (lines 419-464): uses the request helper for the home
- `tests/test_readme.py` (lines 26-39): reads the guide's row and the README paragraph on the position

## Reading list

- `docs/specs/home-position-entry.spec.md` (POS-B1 to POS-B18): the behaviours of the command
- `docs/specs/weather-forecast.spec.md` (FCST-B1, FCST-B2, FCST-B14, FCST-B15): what is sent, never written and said in the guide
- `docs/specs/overview.spec.md` (SYS-B16): the full setup, which `position` must not fall into
- `docs/research/env-file-assignment-forms.rsrch.md` (F1 to F10, conclusions): which lines of `.env` are entries
- `docs/research/open-meteo-and-geonames-facts.rsrch.md` (F8): the server logs the guide has to name
- `docs/tasks/exact-home-position.task.md` (lines 21-39): the command's wording and the limits of the task
- `scripts/setup.sh` (lines 6-19, 40-98): where the command and its help line go
- `scripts/lib/services.sh` (lines 68-133): the writers that exist and why `set_env_line` does not fit
- `scripts/lib/common.sh` (lines 12-37, 171-182): `ENV_FILE` and the logging functions
- `src/homespeaker/weather/open_meteo.py` (lines 69-90): the formatting to change
- `src/homespeaker/weather/forecast.py` (lines 139-146): where the home's position is read
- `src/homespeaker/settings.py` (lines 102-125): the pattern and ranges the command has to stay within
- `tests/test_weather_forecast.py` (lines 40-57, 237-308): tests to rewrite for FCST-B1 and FCST-B2
- `tests/test_weather_tool.py` (lines 494-538): the secrets list to change
- `tests/test_brain_agent.py` (lines 419-464): BRAIN-AC19's test
- `tests/test_setup.py` (lines 24-43): how `setup.sh` runs with stand-in programs
- `tests/test_readme.py` (lines 26-39): the tests of the guide and README texts
- `docs/setup-guide.md` (lines 27-37, 85-106): where the command and what Open-Meteo gets are written
- `README.md` (line 59): the sentence about one decimal
- `.env.example` (lines 98-101): the comment of the setting
- `.gitignore` (lines 2-4): the names a temporary file would not be covered by
- `CHANGELOG.md` (lines 8-30): the Unreleased section
