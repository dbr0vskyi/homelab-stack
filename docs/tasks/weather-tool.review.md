# Review: weather-tool

## Findings

1. `src/homespeaker/weather/tool.py:26` not blocking: no single day after tomorrow can be asked for, so a question about one weekday, the weekend or the next few days gets all 7 days. This agrees with WTOOL-B11 and fits criterion 1 if "each of the next 7 days" means the week day by day. If it means that one of those days can be asked for alone, "only the time that was asked for" is not met for it
2. `src/homespeaker/weather/tool.py:215` not blocking: a stretch of likely rain that fills a whole date reads "00:00 to 00:00", which the model can take for an empty range. When the clocks go back, a single rainy hour in Europe/Warsaw reads "02:00 to 02:00"
3. `src/homespeaker/instructions.md:10` not blocking: "say only what was asked, with units in words" for the weather is a new instruction that no spec line states (AGT-B43 and AGT-B44 do not cover it), although `tests/test_agent.py` asserts it
4. `docs/setup-guide.md:54` not blocking: the `ask` section still says "Two more things are optional" and leaves out `SPEAKER_HOME_POSITION`, which `ask` now reads. The setting appears only in the voice gateway's table
5. `src/homespeaker/fixed_weather.py:45` not blocking: the fixed weather matches the bare name only, so "Paris, France" gives "no place found" in an evaluation, while the research note (F7) says the real search accepts a country after a comma
6. `tests/test_weather_forecast.py:381` not blocking: the "name lookup" case relies on the late thread sending its request within the 1 second sleep (about 0.3 seconds to spare). On a loaded machine the request can reach the next test's fake web

## Examined


1. `src/homespeaker/weather/tool.py:76` the tool takes now, today, tonight, tomorrow or week and an optional place, and sums up only the hours of that window, with temperature, rain chance, likely rain hours, wind and conditions (finding 1 on single days). `tests/test_weather_tool.py:469` checks that it is offered
2. `src/homespeaker/weather/tool.py:119` dates and window edges are built in the set zone and compared in UTC, and rain is taken from the entry that ends the hour (`open_meteo.py`). `tests/test_weather_forecast.py:131` covers both clock changes
3. `src/homespeaker/weather/forecast.py:142` with no home position the source raises before any request and the tool words it. `src/homespeaker/settings.py` refuses a non-position with one fixed message and hides the input. `tests/test_settings.py:334` and `tests/test_weather_tool.py:431` cover these
4. `src/homespeaker/weather/tool.py:103` the result carries the name, region and country that the search gave, and a name with no place is said so. `tests/test_weather_tool.py:375` covers the naming
5. `src/homespeaker/weather/open_meteo.py:75` the position is formatted to one decimal, request errors are replaced without the address, the weather classes hold no coordinate and the setting is a `SecretStr`. `tests/test_weather_tool.py:491` checks logs, trace and result
6. `src/homespeaker/weather/open_meteo.py:34` search and forecast share a 2.8 second deadline that also covers the name lookup (`trams/web.py`), and failures and unreadable bodies become "not available". `tests/test_weather_forecast.py:367` and `:426` cover these
7. `src/homespeaker/weather/forecast.py:127` an answer is reused for 600 seconds by name, letter case aside, from memory shared by all sources of one process, so the gateway makes no second request. Two separate `ask` runs both request, as FCST-B10 says. `tests/test_weather_forecast.py:468` covers the 10 minutes
8. `src/homespeaker/instructions.md:9` the instructions say to call the tool for every weather question and never repeat an earlier answer, and line 11 asks for the overall picture and the one day that differs. `tests/test_agent.py:210` asserts both
9. `src/homespeaker/agent_evaluation.py:37` the evaluation passes `fixed_weather`, which requests nothing and reads no position. `tests/test_agent_evaluation.py:293` covers it
10. `README.md:61` names Open-Meteo and GeoNames with CC BY 4.0, and the setting is covered in `.env.example`, `docker-compose.yml`, the setup guide and the README. `tests/test_readme.py:17` and `:27` check the two documents
11. `evals/golden.yaml:9` the file is not in the file list of the change

## Earlier review

1. `src/homespeaker/weather/open_meteo.py:36` blocking: missing result, narrow case. With `SPEAKER_TIMEZONE` at UTC offset 0 (`UTC`, or `Europe/London` in winter), an answer fetched at 23:55 and reused at 00:03 (kept for 10 minutes) lacks the last hour of the 7th day of the week. The 9 days asked for start at 00:00 of the date of the fetch and `_read_hours` drops the last entry, so the last hour starts at 22:00 of the new 7th date. `_summary` sums that day over 23 hours without saying so (lowest, highest, rain chance, amount and wind leave out 23:00 to 00:00). The default zone is not affected. Visit: built
2. `CHANGELOG.md:19` not blocking: the entry does not say that an older `.env` needs a `SPEAKER_HOME_POSITION` line (`./scripts/setup.sh volumes`). Without it Compose does not start the gateway, so the usual update (`build`, then `up -d gateway`) fails. Only `docs/setup-guide.md` says so.
3. `src/homespeaker/weather/tool.py:192` not blocking: the tool result holds `rain_mm`, and the tool's description tells the model about it, but no behaviour or criterion of `weather-forecast-tool.spec.md` says the tool gives an amount of rain (WTOOL-B14 lists what a stretch holds without it).
4. `src/homespeaker/instructions.md:10` not blocking: the new instruction "say only what was asked, with units in words" has no behaviour or criterion in `text-agent.spec.md`. AGT-B43 and AGT-B44 cover only the two other weather instructions, although `tests/test_agent.py` asserts this line too.
5. `src/homespeaker/weather/tool.py:215` not blocking: in the night the clocks go back in `Europe/Warsaw`, rain likely only in the first 02:00 hour is said as "02:00 to 02:00", which can be read as no time or as a whole day.
