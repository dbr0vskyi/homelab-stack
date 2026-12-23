# Review: exact-home-position

## Findings

1. `scripts/lib/position.sh:197` blocking: loss of data. When the position's line opens a quote that was never closed, any later line with a quote of that kind preceded by a character other than a backslash is taken as its end, even mid-line, and every line up to it is replaced by the new entry. For `SPEAKER_HOME_POSITION="52.52,13.41`, then `ANTHROPIC_API_KEY=fake`, then `NOTE="x"`, the command reports success and all three lines are gone, with no backup. With a single quote, an apostrophe in a later comment is enough (in a file made from `.env.example`, the comment line after the position is deleted). A mistyped quote is a likely reason to run the command. This breaks "`.env` differs only in the lines of `SPEAKER_HOME_POSITION`" (criterion 6). The test "a quote that never closes" (`tests/test_setup_position.py:382`) covers only a file with no later quote.
2. `tests/test_weather_tool.py:549` not blocking: the test for the refused, unreachable and unreadable outcomes searches the log, the trace and the tool result, but not the model request bodies (`claude.bodies`), which criterion 2 names. Only the successful answer is checked for them (`tests/test_brain_agent.py:462`).
3. `tests/test_setup_position.py:530` not blocking: with `ulimit -f 0` the run already fails at `cp -p` (`scripts/lib/position.sh:212`), so the failure handling of the `printf` write and the `cmp` check after it are never exercised.

## Examined


1. `src/homespeaker/weather/forecast.py:150` the home's numbers are `Decimal`s of the setting's text, those of a named place `Decimal(repr(...))` of the search result (lines 141-142), both formatted with "f" in `open_meteo.py:81-82`; the test is `tests/test_weather_forecast.py:246`
2. `tests/test_weather_tool.py:512` the four outcomes are searched in log, trace, tool result, journal and files; `open_meteo.py:107-111` drops the errors of `fetch`, which hold the address; model requests are searched on success only (finding 2)
3. `docs/setup-guide.md:88` says Open-Meteo gets the exact position and may keep coordinates in its server logs for up to 90 days; `README.md:59` and the docstring at `open_meteo.py:75` say it is not rounded; a search of specs, sources and `.env.example` found no text saying it is; the test is `tests/test_readme.py:43`
4. `scripts/lib/position.sh:63` the pattern takes both forms and stores them without the space, within the limits `settings.py:109` accepts; the test with `homespeaker config` is `tests/test_setup_position.py:279`
5. `scripts/lib/position.sh:67` a refusal ends the script before any write, with a fixed message that does not hold the input; the test is `tests/test_setup_position.py:319`
6. `scripts/lib/position.sh:206` the new text goes to a copy made with `cp -p` and is renamed over the target, and an EXIT trap removes the copy; the entry detection at line 197 can remove other lines (finding 1); the tests are `tests/test_setup_position.py:403`, `:428`, `:478` and `:507`
7. `scripts/lib/position.sh:212` only paths and terminal settings reach external programs, the text is written with the builtin `printf`, and no Docker or service command is called; the tests are `tests/test_setup_position.py:576` and `:594`
