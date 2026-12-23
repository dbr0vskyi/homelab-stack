---
task: exact-home-position
complexity: complex
status: in-progress
specs: [docs/specs/weather-forecast.spec.md, docs/specs/home-position-entry.spec.md, docs/specs/overview.spec.md, docs/specs/settings.spec.md, docs/specs/brain.spec.md]
---

# Plan: exact home position and a command to enter it

## 0. Hand-off

- Triage note: `docs/tasks/exact-home-position.triage.md`; hand-off: `docs/tasks/exact-home-position.handoff.md`
- Specs read: `docs/specs/weather-forecast.spec.md`, `docs/specs/home-position-entry.spec.md`, `docs/specs/overview.spec.md`; research: `docs/research/env-file-assignment-forms.rsrch.md`
- Why this design: the home's numbers go to the request as `Decimal` made from the setting's text, so no digit is lost on the way through a `float`. The command is a Bash module that reads `.env` line by line, builds the new content in memory and renames a temporary file over the target, so that the position reaches no program's arguments and `.env` is always whole.
- Complexity: `complex`, because phase 2 is heavy (many tests) and the change names more than 10 files.
- Opened beyond the reading list: `src/homespeaker/journal.py`, `src/homespeaker/brain/service.py` (lines 385-440) and `src/homespeaker/records.py` (`TurnResult`), for how a test can prove the journal; `tests/conftest.py`, `tests/test_stack.py`, `tests/test_trace_store.py`, `Makefile`, `scripts/check-shell-syntax.sh` and `tempergraph.commands.json`, for the tests that pin edited files and the commands.
- Tests that pin edited files (`tests/test_setup.py`, `tests/test_gateway_compose.py`, `tests/test_brain_compose.py`, `tests/test_trace_store.py`, `tests/test_settings.py`, `tests/test_unanswered_issues.py`, `tests/test_unanswered_store.py`, `tests/test_stack.py`) all run in `make check`, which runs the whole suite.

**The request (R1, R2)**

- `src/homespeaker/weather/open_meteo.py`: `forecast()` takes `latitude: Decimal` and `longitude: Decimal` and sends `format(value, "f")`, which never writes an exponent (`str()` does for small numbers). Its docstring says that the position is sent unrounded (FCST-B1, FCST-B14). `FoundPlace` keeps its `float` fields.
- `src/homespeaker/weather/forecast.py`: for the home, split the setting's text at the comma and give each part to `Decimal`, which takes the spaces and the sign; the settings have already validated it, so the call of `parse_position` and its import go. For a named place pass `Decimal(repr(found.latitude))` and `Decimal(repr(found.longitude))`.

**The command (R5 to R11)**

- New module `scripts/lib/position.sh`, which sources `common.sh`, with the function `store_home_position`. `scripts/setup.sh` sources it, matches `position` before the catch-all, calls the function without the script's arguments and exits 0, and lists `position` in the help as "Store the home's position in .env".
- Bash 3.2: indexed arrays and `[[ =~ ]]` with the pattern in a variable; no `mapfile`, no `${var,,}`, no `readlink -f`. No here-string and no here-document, which 3.2 writes to a temporary file. Write with builtins only (`printf`), so that no process gets the position in its arguments.
- Order: turn tracing off (`{ set +x; } 2>/dev/null`); set `LC_ALL=C`; without a regular file at `$ENV_FILE` (relative, as for every command) exit non-zero and name `./scripts/setup.sh env`; an unreadable file exits non-zero; set `trap _position_cleanup EXIT`; ask; validate; write; report.
- Ask: when stdin is a terminal, save `stty -g` and run `stty -echo` before the prompt `latitude, longitude: ` is printed, so that nothing typed early is shown; then `IFS= read -r answer || true` (a last line with no line end ends `read` with a status that is not 0); then restore the terminal and print a line end.
- Cleanup: one `EXIT` trap, which Bash also runs when Ctrl-C, a termination signal or a closed terminal ends it; set no `INT`, `TERM` or `HUP` trap, which Bash 3.2 would hold back while `read` waits. It removes the temporary file, then restores the saved terminal settings; each step ends in `|| true`, and the two values are global variables.
- Validate with `^ *([+-]?[0-9]+(\.[0-9]+)?) *, *([+-]?[0-9]+(\.[0-9]+)?) *$` (spaces only). Check each range as text: drop the sign and leading zeros of the whole part, refuse more than 3 digits, compare `10#$whole` with 90 or 180, and at the limit refuse a fraction with a digit other than 0. Store the two matched numbers as typed, joined by a comma.
- Refusal: status 1, `Expected a latitude from -90 to 90 and a longitude from -180 to 180 with a comma between them. .env is unchanged.` It quotes nothing of the answer.
- Target: while `$target` (at first `$ENV_FILE`) is a link, follow `readlink`, taking a relative link from the link's folder. Refuse, non-zero, a file that holds a NUL byte (`tr -d '\000' < "$target"` piped to `cmp -s - "$target"` differs), which Bash cannot keep.
- Read the lines into an array, keeping each CR and whether the last line has a line end. Keep a UTF-8 byte order mark aside and write it back in front.
- A line starts an assignment when, after white space and an optional `export` with white space after it, it holds a name (`'…'` or a run without `=`, `:`, `#` and white space), then white space, then nothing, a `#` comment, `=` or `:`. A value that opens with `"` or `'` runs to the first such quote with no backslash before it, on this line or a later one; if the quote never closes, the assignment is its first line only. Every such assignment is stepped over as a whole, whatever its name, so a line inside another name's quoted value is never an entry. It is an entry when the name, without its single quotes, is `SPEAKER_HOME_POSITION` in any letter case (match with bracket pairs, `[Ss][Pp]…`).
- New content: `SPEAKER_HOME_POSITION=<position>` takes the place of the last entry, with the line end (CR LF, LF or none) of that entry's last line; all lines of the other entries are dropped; all other lines are copied. With no entry, give a last line without a line end one, then add the new line with LF.
- Write: `mktemp` `.env.position.XXXXXX` in the target's folder; `cp -p` the target onto it, which keeps the mode (and the owner where the account may set it); if the copy is not writable, `chmod u+w` it and `chmod u-w` it after writing; `printf '%s' "$content" > "$tmp"`; check it with `printf '%s' "$content"` piped to `cmp -s - "$tmp"`; `mv -f` it over the target. Any failure exits non-zero with a message that holds no value, and `.env` stays as it was.
- Success: say that the position is stored in `.env`, and that the services that give the weather (gateway, telegram, brain) use it once they are recreated, with `./scripts/setup.sh services`.
- `.gitignore` gets `.env.position.*`, so that a temporary file left by a forced kill cannot be committed.

**The tests**

- `tests/test_weather_forecast.py`: `forecast_url` defaults to `52.52` and `13.41` (the file's `HOME`); `found()` defaults to Berlin's `52.52437` and `13.41053`; every `forecast_url` of a named place takes the exact coordinates of its search answer, and the Tokyo and Paris answers get Berlin points. The one-decimal test becomes the FCST-AC1 test (`52.5163,13.3777`; `+52.516300,13.3777`, sent as `52.516300`; a home value with more than 17 digits, sent whole; a named place). A new FCST-AC15 test has a search answer with longitude `0.00001`. `SECRETS` gets `13.37` and `13.38`; the coordinates of the answer test are `52.5`, `13.4`, `13.38`, `38.25`, `38.2`, `38.3`.
- `tests/test_weather_tool.py`: answer the home at `forecast_url("52.5163", "13.3777")`; named places use the new URL; `SECRETS` gets `13.37`, `13.38`, `38.2`, `38.3`; after `Journal(Settings()).record("speaker", ran.model_calls)`, no file under `clean_env` holds a secret, matched as in `tests/test_brain_agent.py` (not behind a digit or a colon), and a journal file is among them.
- `tests/test_brain_agent.py`: the same home URL; after the run, no file under `HOME` holds a secret, and at least one file was read.
- `tests/test_setup_position.py` (new): run `bash scripts/setup.sh position` in a temporary folder with `TMPDIR` inside it, `.env` compared as bytes. For POS-AC7 and POS-AC15, `PATH` holds only wrappers that log their arguments and run the real program, plus `docker` and `systemctl` that only log. Terminal cases use `pty.openpty()`: read until the prompt, then type. Signal cases start a new session, give `SIGINT`, `SIGTERM` and `SIGHUP` a Python handler in the parent (so that the child has the default), wait for the prompt or let a stand-in `cp` or `mv` run `kill -TERM $PPID`, and check `.env`, leftover files and the terminal's echo flag. A failed write: `bash -c 'trap "" XFSZ; ulimit -f 0; exec bash "$0" position'`, and a `mv` that exits 1. POS-AC3 ends with `main(["config"])`. Every wait has a timeout with a clear message and no test relies on a sleep; run the file 10 times before reporting it as passing.

**Detail rows and lines left to the plan**

- U6, the command to recreate: `./scripts/setup.sh services`, which recreates whichever services are enabled (R10).
- U7: arguments after `position` are ignored, as by the other commands (R10); another folder, a link to nothing and a missing `.env` are the POS-B16 path (R11); an unreadable or unwritable file exits non-zero and unchanged (R8); CR LF is kept on the replaced line (R7).
- U8: search for each coordinate rounded to one or more decimals (`52.5`, `13.4`, `13.37`, `13.38`). Rounding to none (`53`, `13`) is not searched as text, since those digits occur in times and values; the code rounds nowhere and the request's address is searched for (R3).
- More than 15 significant digits: the home is sent from its text, so no digit is lost (R1). A named place's numbers are those of the search's answer as read (R1).
- The test of FCST-B14 uses `0.00001` only as a made-up longitude of a place search, and the range tests use only the limits of the rule; neither is anyone's position (R2, R6).
- Range check in Bash, `set -e` with `read`, echo after an interrupt, `bash -x`, matching `position` before the catch-all: covered by the design above (R5, R6, R8, R9, R10).
- Temporary file after a forced kill: `.gitignore` (R8). An owner other than the account: `cp -p` (R7). A quote that never closes: the parser rule (R7).
- Two runs at once: no lock; each renames a whole file and the last one wins (R8).
- Removing the position: the setup guide says to empty the line by hand (R4).
- `scripts/lib/services.sh` adding an empty line beside a hand-written `export` form: needs none, since after the command the entry starts its line with the name.
- Texts that say one decimal: `README.md`, the docstring in `open_meteo.py`, the test names and comments (R4). `.env.example` says neither that the position is rounded nor what leaves the house, so it needs no change.
- Berlin only: what this change writes uses Berlin, as in the tests above (R1).
- `CHANGELOG.md`: a line under Unreleased, Changed (the forecast sends the home's position exactly as set) and Added (the command), without the word rounded (R4).
- Reach: `backup.sh`, `docker-compose.yml`, `redaction.py`, `agent.py`, `settings.py` and `common.sh` need no change.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | A request for the home holds the numbers of `SPEAKER_HOME_POSITION` without rounding, and one for a named place those the search gave | FCST-B1, FCST-AC1 |
| R2 | AC 1 | A sent latitude or longitude is in plain decimal notation, without an exponent | FCST-B14, FCST-AC15 |
| R3 | AC 2 | After a successful answer, a refusal, an unreachable service and an unreadable answer, at DEBUG level, nothing the program writes holds the home's position, exact or rounded, or a coordinate or elevation returned for it | FCST-B2, FCST-AC2, FCST-AC3, BRAIN-B26, BRAIN-AC19 |
| R4 | AC 3 | The setup guide says that Open-Meteo gets the exact position and may keep coordinates in its server logs for up to 90 days, the guide and README say what the setting is for, and no text says that the position is rounded | FCST-B13, FCST-B15, FCST-AC14, FCST-AC16 |
| R5 | AC 4 | The command asks for `latitude, longitude`, takes the first line and stores a position without spaces, which the settings count as set | POS-B1, POS-B2, POS-B3, POS-AC1, POS-AC2, POS-AC3 |
| R6 | AC 5 | Anything else is refused with what is expected, a status that is not 0 and `.env` unchanged | POS-B4, POS-B5, POS-AC4, POS-AC5 |
| R7 | AC 6 | One entry is left, nothing else in `.env` changes, and it keeps its mode and stays a link | POS-B8, POS-B9, POS-B10, POS-B11, POS-AC8, POS-AC9, POS-AC10, POS-AC11 |
| R8 | AC 6 | An ended run or a failed write leaves `.env` whole, and no file holding a position or a copy stays | POS-B12, POS-B13, POS-AC12, POS-AC13 |
| R9 | AC 7 | No position is shown or put into the arguments of a program | POS-B6, POS-B7, POS-AC6, POS-AC7 |
| R10 | AC 7 | The command reports the stored position and the command that recreates the services, calls no Docker and touches no service, while `setup.sh` without a command still runs the full setup | POS-B14, POS-B15, POS-AC14, POS-AC15, SYS-B16, SYS-AC16 |
| R11 | AC 4 | Without `.env` the command says how to make one; the help and the setup guide name the command | POS-B16, POS-B17, POS-B18, POS-AC16, POS-AC17, POS-AC18 |

## 2. Phases

### Phase 1: The position is sent unrounded

Goal: the forecast sends the home's and a named place's numbers unrounded in plain decimal notation, and tests show that nothing written holds the home's (R1, R2, R3).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 1.1 | test | R1 | `tests/test_weather_forecast.py` | FCST-AC1 | `forecast_url` defaults to `52.52` and `13.41`, and `found()` to `52.52437` and `13.41053`; every `forecast_url` of a named place takes the exact coordinates of its search answer, and the Tokyo and Paris answers get Berlin points. The one-decimal test becomes the FCST-AC1 test, with `AC 1` in its name's comment: the home `52.5163,13.3777`; `+52.516300,13.3777` sent as `52.516300`; a home value with more than 17 digits sent whole; a named place sent as the search gave it. No test pins the signature of `forecast()` | ✓ 2026-12-23 |
| 1.2 | test | R2 | `tests/test_weather_forecast.py` | FCST-AC15 | New test: a search answer with longitude `0.00001` gives a request that holds `0.00001` and no `1e-05` | ✓ 2026-12-23 |
| 1.3 | test | R3 | `tests/test_weather_forecast.py` | FCST-AC2, FCST-AC3 | `SECRETS` gets `13.37` and `13.38`; the failure test answers at `forecast_url("52.5163", "13.3777")`; the answer test looks for `52.5`, `13.4`, `13.38`, `38.25`, `38.2` and `38.3` | ✓ 2026-12-23 |
| 1.4 | test | R1, R3 | `tests/test_weather_tool.py` | FCST-AC2, FCST-AC3 | The home is answered at `forecast_url("52.5163", "13.3777")` and named places at the URL of the exact search coordinates; `SECRETS` gets `13.37`, `13.38`, `38.2` and `38.3`; after `Journal(Settings()).record("speaker", ran.model_calls)`, no file under `clean_env` holds a secret (not behind a digit or a colon, as in `tests/test_brain_agent.py`), and a journal file is among the files read. The test's comment carries `AC 2` | ✓ 2026-12-23 |
| 1.5 | test | R3 | `tests/test_brain_agent.py` | BRAIN-AC19 | The weather test answers the home at `forecast_url("52.5163", "13.3777")`; after the run no file under `HOME` holds a secret, matched as for the other written text, and at least one file was read | ✓ 2026-12-23 |
| 1.6 | code | R1, R2, R4 | `src/homespeaker/weather/open_meteo.py` | | `forecast()` takes `latitude: Decimal` and `longitude: Decimal` and sends `format(value, "f")`; its docstring says that the position is sent unrounded and without an exponent (FCST-B1, FCST-B14). `FoundPlace` keeps its `float` fields | ✓ 2026-12-23 |
| 1.7 | code | R1, R2 | `src/homespeaker/weather/forecast.py` | | For the home, split the setting's text at the comma and give each part to `Decimal`, and remove the call and the import of `parse_position`; for a named place pass `Decimal(repr(found.latitude))` and `Decimal(repr(found.longitude))` | ✓ 2026-12-23 |

### Phase 2: The position command

Goal: `./scripts/setup.sh position` stores the position in `.env` as the home position entry spec states, and the full setup still runs without a command (R5 to R11, the help included).
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 2.1 | test | R5 | `tests/test_setup_position.py` | POS-AC1, POS-AC2, POS-AC3 | New file with a helper that runs `bash scripts/setup.sh position` in a temporary folder with `TMPDIR` inside it, stand-ins for `docker` and `systemctl` that only log, `.env` compared as bytes and a timeout on every wait with a clear message, no sleep. Tests: at a `pty.openpty()` terminal `latitude, longitude: ` appears before anything is typed; terminal and pipe, with and without a line end, and a second line that changes nothing; `52.5163,13.3777`, `52.5163, 13.3777` and `+52.5163,13.37770` with spaces around it are stored without spaces, then `main(["config"])` counts the position as set. The comment carries `AC 4` | ✓ 2026-12-23 | |
| 2.2 | test | R6 | `tests/test_setup_position.py` | POS-AC4, POS-AC5 | Refusals: empty answer, no input at all, no comma, `52.,13.3777`, `.5,13.3777`, a tab, a CR, and values just above 90 or 180 and just below -90 or -180 give a status that is not 0, the expected-input message without the answer, and `.env` byte for byte; 90 and -180 (and -90, 180) and a whole part with leading zeros are taken. The comment carries `AC 5` | ✓ 2026-12-23 | |
| 2.3 | test | R7 | `tests/test_setup_position.py` | POS-AC8, POS-AC9, POS-AC10, POS-AC11 | Exact bytes of `.env` after storing: two entries of different forms (`export`, quoted name, spaces around `=`, `:`, name alone, other letter case, leading spaces, quoted value over several lines) become one in the place of the last; a comment and a line inside another name's quoted value stay; a quote that never closes ends the assignment at its first line; no entry and no final line end; CR LF kept; a byte order mark kept; an entry without a line end. A `.env` with a NUL byte is refused unchanged. Modes `0644`, `0600` and `0400` are kept; a link to a file in another folder stays a link and its target holds the position; a link to nothing is refused. The comment carries `AC 6` | ✓ 2026-12-23 | |
| 2.4 | test | R8 | `tests/test_setup_position.py` | POS-AC12, POS-AC13 | Signal cases in a new session, with a Python handler for `SIGINT`, `SIGTERM` and `SIGHUP` in the parent: at the prompt, and from a stand-in `cp` or `mv` that runs `kill -TERM $PPID`; failed writes with `bash -c 'trap "" XFSZ; ulimit -f 0; exec bash "$0" position'` and with a `mv` that exits 1; an unreadable `.env` exits non-zero. Each leaves `.env` whole, no other file that holds a position or a copy (beside `.env`, beside a link's target and in `TMPDIR`) and the terminal's echo flag on. The comment carries `AC 6` | ✓ 2026-12-23 | |
| 2.5 | test | R9, R10 | `tests/test_setup_position.py` | POS-AC6, POS-AC7, POS-AC14, POS-AC15 | Over an older position: typed characters are not shown at a terminal, and the output holds neither position, also under `bash -x`; with a `PATH` of logging wrappers that run the real programs, no logged argument holds a number of either position; `docker` and `systemctl` are never called and the command succeeds without them; the message says stored, names `./scripts/setup.sh services` and holds no value; arguments after `position` are ignored. The comment carries `AC 7` | ✓ 2026-12-23 | |
| 2.6 | test | R11 | `tests/test_setup_position.py` | POS-AC16, POS-AC17 | Without `.env` the status is not 0, the output names `./scripts/setup.sh env` and no `.env` is made; `setup.sh help` lists `position` with "Store the home's position in .env" | ✓ 2026-12-23 | |
| 2.7 | test | R10 | `tests/test_setup_position.py` | SYS-AC16 | `setup.sh` without a command, in a temporary folder with a copy of `.env.example`, a `docker-compose.yml` and recording stand-ins for the programs that the setup starts, makes `.env`, creates the volumes and starts `postgres` and the monitoring services with `--force-recreate`; a second run keeps `.env` | ✓ 2026-12-23 | The full setup that runs without a command (SYS-B16) stays as it is |
| 2.8 | code | R5, R6, R9, R11 | `scripts/lib/position.sh` | | New module that sources `common.sh`, with `store_home_position`, Bash 3.2 and builtins only for anything that holds the position, no here-string or here-document. Turn tracing off with `{ set +x; } 2>/dev/null`, set `LC_ALL=C`; without a regular file at `$ENV_FILE` exit non-zero naming `./scripts/setup.sh env`; an unreadable file exits non-zero. At a terminal save `stty -g` and run `stty -echo` before the prompt `latitude, longitude: `, read with `IFS= read -r answer \|\| true`, restore and print a line end. Validate with `^ *([+-]?[0-9]+(\.[0-9]+)?) *, *([+-]?[0-9]+(\.[0-9]+)?) *$` and the range check as text (drop sign and leading zeros of the whole part, refuse more than 3 digits, compare `10#$whole` with 90 or 180, at the limit refuse a fraction with a digit other than 0); refuse with status 1 and `Expected a latitude from -90 to 90 and a longitude from -180 to 180 with a comma between them. .env is unchanged.`; keep the two numbers as typed, joined by a comma | ✓ 2026-12-23 | |
| 2.9 | code | R7, R8, R9, R10 | `scripts/lib/position.sh` | | Write and report: follow links with `readlink` (a relative one from its folder); refuse a file with a NUL byte (`tr -d '\000'` piped to `cmp -s`); read lines into an array keeping CR, the last line end and a byte order mark; step over every assignment whole, by the rules of the hand-off section, and take as entries the name `SPEAKER_HOME_POSITION` in any letter case; put `SPEAKER_HOME_POSITION=<position>` in place of the last entry with its line end, drop the others, or add it at the end with LF. Set `trap _position_cleanup EXIT` only (no `INT`, `TERM` or `HUP` trap), which removes the temporary file and restores the terminal, each step ending in `\|\| true`. `mktemp` `.env.position.XXXXXX` beside the target, `cp -p` the target onto it, `chmod u+w` and `u-w` when it is not writable, `printf '%s'`, check with `cmp -s`, `mv -f`; any failure exits non-zero with a message without a value. On success say that the position is stored in `.env` and that gateway, telegram and brain use it once recreated with `./scripts/setup.sh services` | ✓ 2026-12-23 | |
| 2.10 | code | R10, R11 | `scripts/setup.sh` | | Source `lib/position.sh`; add a `position` case before the catch-all that calls `store_home_position` without the script's arguments and exits 0; list `position` in the help as "Store the home's position in .env" | ✓ 2026-12-23 | |
| 2.11 | chore | R8 | `.gitignore` | | Ignore `.env.position.*`, a temporary file that a forced kill can leave | ✓ 2026-12-23 | |

### Phase 3: The texts

Goal: the setup guide, the README and the changelog say what is true, and the guide names the command (R4, R11).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 3.1 | test | R4 | `tests/test_readme.py` | FCST-AC16 | New test, with `AC 3` in its comment: the paragraphs of the setup guide on the position say that Open-Meteo gets the exact position with each request for the weather at home and may keep coordinates in its server logs for up to 90 days; neither the guide nor the README holds `one decimal`, and no paragraph of either that names the position holds `rounded` other than `unrounded` | ✓ 2026-12-23 |
| 3.2 | test | R11 | `tests/test_readme.py` | POS-AC18 | New test: the setup guide names `./scripts/setup.sh position` in the text on setting `SPEAKER_HOME_POSITION` | ✓ 2026-12-23 |
| 3.3 | docs | R4, R11 | `docs/setup-guide.md` | | In the settings row of `SPEAKER_HOME_POSITION`, keeping its words and one row, name `./scripts/setup.sh position`. In a paragraph under the table: `./scripts/setup.sh position` is the way to set the home's position; Open-Meteo gets the exact position, unrounded, with each request for the weather at home and may keep coordinates in its server logs, which are deleted after 90 days (up to 90 days); recreate the services that are running with `./scripts/setup.sh services`; remove the position by emptying its line by hand. Add `./scripts/setup.sh position` to the Infrastructure block | ✓ 2026-12-23 |
| 3.4 | docs | R4 | `README.md` | | In the Weather section replace the statement that one decimal of each number is sent: it is a secret, and the weather service gets it exactly as set; keep what the setting is for | ✓ 2026-12-23 |
| 3.5 | docs | R4 | `CHANGELOG.md` | | Under Unreleased add under Changed that the forecast sends the home's position exactly as set, and under Added the command `./scripts/setup.sh position`, without the word rounded | ✓ 2026-12-23 |

## 3. Verification

- `uv run pytest tests/test_weather_forecast.py tests/test_weather_tool.py tests/test_brain_agent.py`
- `uv run pytest tests/test_setup_position.py tests/test_setup.py tests/test_readme.py`
- `uv run pytest tests/test_stack.py tests/test_thermal_exporter.py tests/test_gateway_compose.py tests/test_brain_compose.py tests/test_settings.py tests/test_trace_store.py tests/test_unanswered_issues.py tests/test_unanswered_store.py tests/test_eval_sample.py`
- `make check`

`make check` covers the lint, the format, the types, the shell syntax of the new module and the whole test suite.

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_weather_forecast.py` | `uv run pytest tests/test_weather_forecast.py tests/test_weather_tool.py tests/test_brain_agent.py` |
| AC 2 | `tests/test_weather_tool.py` | `uv run pytest tests/test_weather_forecast.py tests/test_weather_tool.py tests/test_brain_agent.py` |
| AC 3 | `tests/test_readme.py` | `uv run pytest tests/test_setup_position.py tests/test_setup.py tests/test_readme.py` |
| AC 4 | `tests/test_setup_position.py` | `uv run pytest tests/test_setup_position.py tests/test_setup.py tests/test_readme.py` |
| AC 5 | `tests/test_setup_position.py` | `uv run pytest tests/test_setup_position.py tests/test_setup.py tests/test_readme.py` |
| AC 6 | `tests/test_setup_position.py` | `uv run pytest tests/test_setup_position.py tests/test_setup.py tests/test_readme.py` |
| AC 7 | `tests/test_setup_position.py` | `uv run pytest tests/test_setup_position.py tests/test_setup.py tests/test_readme.py` |

## 4. Docs to update

- `docs/setup-guide.md`: it does not say what Open-Meteo gets or name `./scripts/setup.sh position`; add both at the settings row and in a paragraph under the table (with how to recreate the services and how to remove the position), and the command to the Infrastructure block
- `README.md`: it says that only one decimal is sent to the weather service
- `CHANGELOG.md`: its Unreleased section names neither the exact position nor the new command
