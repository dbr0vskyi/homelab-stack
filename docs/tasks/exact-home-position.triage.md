# Triage: exact-home-position

## Task

`docs/tasks/exact-home-position.task.md`: send Open-Meteo the home's exact position instead of one rounded to one decimal, keep it private everywhere else, bring the texts in line and add `./scripts/setup.sh position` to store it in `.env`.

## Acceptance criteria

1. A request for the weather at home holds the position exactly as `SPEAKER_HOME_POSITION` has it, and a request for a named place holds the coordinates that the place search gave.
2. After a successful answer, a refused request, an unreachable service and an unreadable answer, at DEBUG level, no log line, error text, tool result, model request, trace, journal or file that the program writes holds the home's position, exact or rounded, or a coordinate or elevation the service returned for it.
3. No spec, guide, README, example file, comment or docstring says that the position is rounded, and the setup guide says that Open-Meteo gets the exact position and may keep coordinates in its server logs for up to 90 days.
4. `./scripts/setup.sh position` stores a position given as `52.5163,13.3777` or as `52.5163, 13.3777`, and `homespeaker config` then counts it as set and valid.
5. For anything that is no such position the command exits with a status that is not 0, says what is expected without repeating the input, and leaves `.env` byte for byte as it was.
6. After the command, `.env` differs only in the lines of `SPEAKER_HOME_POSITION`, of which one is left, and has the mode it had before. No other file that holds the position is left behind.
7. The position is neither in what the command prints nor in the arguments of any program it starts, and the command neither calls Docker nor starts, stops or restarts a service.

## Intent

- Goal: the weather at home is that of the exact spot, and the owner can enter the position on the server without it being shown, spread or committed
- In scope: sending the unrounded position and the unrounded coordinates of a named place; keeping the home's position and what is derived from it out of everything the program writes; correcting the texts that promise rounding or say what leaves the house; the `position` command of `setup.sh`, its help text, its module in `scripts/lib/` and its naming in the setup guide
- Out of scope: a new decision record (no record says that the position is rounded); changes to `evals/golden.yaml`, the tram code or `tests/test_trams_speed.py`; rewriting finished task notes, plans, reports and reviews; starting or recreating services; hiding the coordinates of a named place; changing what `scripts/lib/backup.sh` archives (it includes `.env`); new dependencies; Berlin aside, any example position
- Assumptions:
  - A1: "stored only there, in `.env`" speaks of where the owner enters and keeps the value; the configuration backup that already archives `.env`, and the Compose secret files made from it, do not break it. If wrong: the backup script and its documents have to change too
  - A2: "the new value has to be the one that counts" is about the lines of `.env`; a `SPEAKER_HOME_POSITION` exported in the shell or set in the environment, which wins over `.env` (CFG-B1), is left alone and not warned about. If wrong: the command needs a behaviour for that case
  - A3: "rounded" in criterion 3 means the home's or a sent position; other rounding the documents speak of (shares, temperatures, memory limits) stays. If wrong: unrelated texts are rewritten

## Existing documents

- `docs/specs/weather-forecast.spec.md`: FCST-B1 and FCST-AC1 require one decimal; FCST-B2, FCST-AC2 and FCST-AC3 keep the position (exact or rounded to one decimal) out of logs, errors, traces, tool answers and files; FCST-B12 the empty line of `.env.example`; FCST-B13 and FCST-AC14 say the setup guide and README state what the setting is for
- `docs/specs/settings.spec.md`: CFG-B1 where values come from, CFG-B5 and CFG-B6 secrets are masked, CFG-B11 what a position is, CFG-B12 a refused position is not shown
- `docs/specs/overview.spec.md`: what `scripts/setup.sh` does with `.env` (SYS-B10, SYS-B12 to SYS-B15); nothing about entering a position
- `docs/specs/brain.spec.md`: BRAIN-B26 keeps the home's position out of model requests, replies, traces and logs
- `docs/specs/voice-gateway.spec.md`, `docs/specs/brain-service.spec.md`, `docs/specs/telegram-bot.spec.md`: the services that get the position as a Compose secret; GATE-B23 adds an empty line for it
- `docs/specs/weather-forecast-tool.spec.md`: what the weather tool answers with and without a home position
- `docs/research/open-meteo-and-geonames-facts.rsrch.md`: F8, server logs may hold coordinates and are deleted after 90 days
- `docs/adr/`: searched for "open-meteo", "weather", "position": no record speaks of the position or its rounding

## Uncertainties

- U1 data: does "exactly as `SPEAKER_HOME_POSITION` has it" mean the same number or the same characters (a trailing zero, a leading `+` or leading zero, more digits than a floating-point number keeps)? The task also asks for plain decimal notation and one way for home and named place. Shapes what FCST-B1 and FCST-AC1 state and how criterion 1 is measured. Route: owner
- U2 data: which inputs are "two decimal numbers with a comma between them": whole numbers, a leading `+`, `.5` or `52.`, tabs or a carriage return around them, further lines on a pipe, a last line with no line end? CFG-B11 and its reader define what the settings accept. Shapes what the command accepts and refuses. Route: code
- U3 names: which lines of `.env` count as a line of `SPEAKER_HOME_POSITION`: also one with leading spaces, `export `, spaces around `=` or a quoted value over several lines, as Compose and the `.env` reader of the settings may accept them? Shapes what the command replaces and removes (criterion 6, "one is left"). Route: source
- U4 data: does a commented-out line such as `# SPEAKER_HOME_POSITION=…`, which may hold an older position, have to go? Shapes what the command removes. Route: owner
- U5 failures: when the command is interrupted or a write fails, must `.env` still be whole (the old content or the new), and against which interruptions? The task states only that no copy stays behind. Shapes the behaviour for failure and interruption. Route: owner
- U6 side effects: which command for recreating the services does the message give (`setup.sh services`, or `docker compose` with the profiles of the enabled ones or of all three)? Detail of the message. Route: plan
- U7 failures: what happens with an argument after `position`, with a `.env` that cannot be written, a link to nothing, a replaced line that ends in CR LF, or a run from another folder than the repository's? Detail of cases that the general rules of the command cover. Route: plan
- U8 limits: how does a test see that no position "rounded" to any number of decimals is written, when a rounding to few digits also occurs in unrelated text? Detail of how criterion 2 is tested. Route: plan

## Gaps

- G1 spec update: the precision with which a position is sent to the weather service, for the home and a named place. `docs/specs/weather-forecast.spec.md` states one decimal (FCST-B1, FCST-AC1); plain decimal notation is stated nowhere. Searched `docs/specs/` for "decimal", "round", "notation". Findable
- G2 spec update: nothing written says where the home is. `docs/specs/weather-forecast.spec.md` owns it (FCST-B2, FCST-AC2, FCST-AC3) and names only "exact or rounded to one decimal", not any rounding, and neither model requests nor the journal. BRAIN-B26 and BRAIN-AC19 in `docs/specs/brain.spec.md` state the brain's part. Findable
- G3 spec update: the documents say what leaves the house. `docs/specs/weather-forecast.spec.md` owns it (FCST-B13, FCST-AC14) and states only what the setting is for; the exact position and the 90-day server logs are stated nowhere. Searched `docs/specs/` for "90 days", "server log", "leaves". Findable
- G4 spec gap: entering the home's position on the server, into `.env`, unseen, checked, with nothing else changed or left behind. No spec covers it; the nearest owner of what `scripts/setup.sh` writes to `.env` is `docs/specs/overview.spec.md`. Searched `docs/specs/` for "setup.sh", "\.env", "position": nothing about a command that takes a value. Findable
- G5 existing behaviour: `scripts/setup.sh` runs the whole setup, which recreates services, for any command it does not know, so a mistyped `position` does that. No spec states it; owner `docs/specs/overview.spec.md`. Searched `docs/specs/` for "setup.sh". Findable
- G6 spec update: what counts as a position. `docs/specs/settings.spec.md` states it. Covered by CFG-B11 and CFG-AC12

## Owner decisions

- U1: Should the weather service get the same number as in `.env`, or the same characters?
  - Options: a) the same number, in plain decimal notation, so a trailing zero or a `+` sign may differ; b) the digits exactly as written in `.env`, and for a named place as the search's answer writes them
  - Default: a
  - If wrong: the request's text differs from `.env` in ways the owner did not want, and the sending behaviour and its test are rewritten
- U4: Should the command also remove commented-out lines that name `SPEAKER_HOME_POSITION`?
  - Options: a) no, comments stay byte for byte; b) yes, every comment line that sets the name is removed
  - Default: a
  - If wrong: an older position stays in a comment of `.env` until removed by hand
- U5: What must `.env` hold if the command is interrupted or a write fails?
  - Options: a) the whole old or the whole new content after Ctrl-C, a termination signal or a closed terminal, with no promise for a forced kill or a power cut; b) the same also after a forced kill or a power cut, accepting that a temporary copy may then stay; c) no promise about the content, only that no copy stays
  - Default: a
  - If wrong: with too weak a promise `.env` with its keys can be left cut short; with too strong a one the command is more work than needed

## Route

- Deliver: code
- Route: discovery
