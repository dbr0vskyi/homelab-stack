# Review: exact-home-position

## Findings

1. `scripts/lib/position.sh:217` not blocking: in a malformed `.env` the command can report success while the settings do not read the new position. Take `NOTE="x`, then `SPEAKER_HOME_POSITION=52.52,13.41`, then `Z="q"`. The script sees text after the closing quote on the third line, so it treats the second line as an entry and replaces it in place. python-dotenv matches the quoted value from line 1 up to the quote on line 3, fails on `q"` and drops all three lines, so `homespeaker config` does not count the position as set. The old entry was not read either, so this needs a file that is already broken. The test of "another name's mistyped quote hides no entry" covers only the case with no later quote.
2. `tests/test_setup_position.py:692` not blocking: the test is marked `# SYS-AC16`, but no spec defines that id (`docs/specs/overview.spec.md` ends at SYS-AC15). The project instructions ask a test to carry the criterion id it proves.

## Examined


1. `src/homespeaker/weather/forecast.py:150` the home's two numbers are made with `Decimal` from the setting's text, a named place's with `Decimal(repr(...))` from the search result, and `open_meteo.py` sends both with format "f"; `tests/test_weather_forecast.py:246` asserts the request addresses
2. `tests/test_weather_tool.py:512` success, refused, unreachable and unreadable are run at DEBUG, and logs, spans, model requests and the files left (journal included) are searched for exact and rounded numbers; `open_meteo.py` passes on no address, error text or body and does not read the answer's coordinates
3. `docs/setup-guide.md:88` the guide says that Open-Meteo gets the exact position and may keep coordinates in its server logs for up to 90 days; a search of specs, guides, README, `.env.example`, source and script comments found no text saying that the position is rounded
4. `scripts/lib/position.sh:69` the pattern takes both forms and stores them without the space; `tests/test_setup_position.py:279` runs the script and then `homespeaker config`
5. `scripts/lib/position.sh:74` a refusal ends through `die` with a fixed message before any file is made or written; `tests/test_setup_position.py:319` checks the status, the message and the bytes of `.env`
6. `scripts/lib/position.sh:226` the new text goes to a copy made with `cp -p` beside the target and is renamed over it, and the exit trap removes the copy; the line handling was compared with python-dotenv's parser (finding 1); `tests/test_setup_position.py:430` and `:455` cover entries and mode
7. `scripts/lib/position.sh:11` the values are handled with builtins only, no program gets one as an argument, and the `position` branch of `scripts/setup.sh` calls no Docker or service function; `tests/test_setup_position.py:621` and `:648` check the arguments, the output and the calls

## Earlier review

1. `scripts/lib/position.sh:204` blocking: wrong result (criterion 6) in a valid `.env`, though an unusual one. Any quote after a backslash counts as escaped, also after an escaped backslash, while python-dotenv 1.2.4 closes the value there. With the lines `A='x\\'`, `SPEAKER_HOME_POSITION=52.52,13.41` and `# the owners'`, the script takes all three as the value of `A`, does not see the old entry and appends a new one, so two entries are left and the old position stays in `.env`. A quote closes the value when an even number of backslashes stands before it. No test has an escaped backslash before a quote. Visit: built
2. `scripts/lib/position.sh:205` not blocking: in a `.env` that already has a mistyped quote, the command can say that the position is stored while the settings do not read it. With `NOTE="x`, `SPEAKER_HOME_POSITION=52.52,13.41` and `OTHER="y"`, the entry is replaced where it stands, but python-dotenv reads from the quote after `NOTE=` to the quote after `OTHER=` as one broken statement, which holds the new entry. `homespeaker config` then does not count the position as set. It was not read before the command either.
3. `tests/test_setup_position.py:548` not blocking: with `ulimit -f 0` the run on Linux already ends at `cp -p`, which cannot copy the old content. The write of the new content and its check with `cmp` (`scripts/lib/position.sh:229` and `:231`) are then never reached by this test or another, so the test could say more about a failed write.
4. `docs/specs/overview.spec.md:118` not blocking: SYS-B16 and SYS-AC16 describe the full setup without a command, which this change does not alter. By the documents rule this is a collateral spec edit.
