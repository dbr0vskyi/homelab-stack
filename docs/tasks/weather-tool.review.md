# Review: weather-tool

## Findings

1. `src/homespeaker/weather/open_meteo.py:36` blocking: missing result, narrow case. With `SPEAKER_TIMEZONE` at UTC offset 0 (`UTC`, or `Europe/London` in winter), an answer fetched at 23:55 and reused at 00:03 (kept for 10 minutes) lacks the last hour of the 7th day of the week. The 9 days asked for start at 00:00 of the date of the fetch and `_read_hours` drops the last entry, so the last hour starts at 22:00 of the new 7th date. `_summary` sums that day over 23 hours without saying so (lowest, highest, rain chance, amount and wind leave out 23:00 to 00:00). The default zone is not affected.
2. `CHANGELOG.md:19` not blocking: the entry does not say that an older `.env` needs a `SPEAKER_HOME_POSITION` line (`./scripts/setup.sh volumes`). Without it Compose does not start the gateway, so the usual update (`build`, then `up -d gateway`) fails. Only `docs/setup-guide.md` says so.
3. `src/homespeaker/weather/tool.py:192` not blocking: the tool result holds `rain_mm`, and the tool's description tells the model about it, but no behaviour or criterion of `weather-forecast-tool.spec.md` says the tool gives an amount of rain (WTOOL-B14 lists what a stretch holds without it).
4. `src/homespeaker/instructions.md:10` not blocking: the new instruction "say only what was asked, with units in words" has no behaviour or criterion in `text-agent.spec.md`. AGT-B43 and AGT-B44 cover only the two other weather instructions, although `tests/test_agent.py` asserts this line too.
5. `src/homespeaker/weather/tool.py:215` not blocking: in the night the clocks go back in `Europe/Warsaw`, rain likely only in the first 02:00 hour is said as "02:00 to 02:00", which can be read as no time or as a whole day.

## Examined


1. `src/homespeaker/weather/tool.py:117` read the five times (week, now, today, tomorrow, tonight), the hours each picks and the fields each gives (temperatures, rain chance, likely hours, wind, conditions in words); `tests/test_weather_tool.py:105` and the tests after it cover the windows, the summing and the 50 percent limit. See findings 1, 3 and 5.
2. `src/homespeaker/weather/tool.py:168` window borders are made in the set zone and compared in UTC; `_read_hours` in `open_meteo.py` takes rain from the entry that ends the hour; `tests/test_weather_forecast.py:131` and `:180` show the clock change and the rain hour. See finding 5.
3. `src/homespeaker/weather/forecast.py:141` with no home position the source raises before any request; `parse_position` refuses with one fixed message and the settings hide the input in errors; `tests/test_weather_tool.py:431` and `tests/test_settings.py:334`. See finding 2 for an older `.env` under Compose.
4. `src/homespeaker/weather/tool.py:227` the place is given with region and country where the search gives them, and an unknown name has its own message; `tests/test_weather_tool.py:375` and `:409`.
5. `src/homespeaker/weather/open_meteo.py:66` the position is formatted to one decimal; request errors are re-raised without address or cause text; the answer's coordinates are not read; the setting is a `SecretStr`; `tests/test_weather_forecast.py:243` and `tests/test_weather_tool.py:491`.
6. `src/homespeaker/weather/open_meteo.py:34` search and forecast share a 2.8 second deadline, and `fetch` limits the name lookup and the whole download; failures become the "not available" message; `tests/test_weather_forecast.py:343` and `tests/test_weather_tool.py:449`.
7. `src/homespeaker/weather/forecast.py:127` answers are kept by case-folded name in a store shared by all sources, for 600 seconds; `tests/test_weather_forecast.py:444`. See finding 1.
8. `src/homespeaker/instructions.md:9` lines 9 to 11 hold the three instructions of the criterion; `tests/test_agent.py:211` asserts them. See finding 4.
9. `src/homespeaker/agent_evaluation.py:36` the evaluation passes `fixed_weather`, which reads no home position and requests nothing; `tests/test_agent_evaluation.py:292`.
10. `.env.example:73` the setting with Open-Meteo, GeoNames and CC BY 4.0 above it; also read the gateway secret and its comment in `docker-compose.yml`, the rows of `docs/setup-guide.md` and the Weather section at `README.md:61`. See finding 2.
11. `evals/golden.yaml:1` the change's file list holds no row for this file; a search of it for weather, rain and umbrella found no case.
