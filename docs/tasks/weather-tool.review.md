# Review: weather-tool

## Findings

1. `src/homespeaker/weather/tool.py:76` not blocking: `When` offers no single day after tomorrow, so a question about one weekday gets all 7 days and the model has to pick. This agrees with WTOOL-B11 ("week"), but "It gives only the time that was asked for" (criterion 1) holds for such a question only in the model's words, not in the tool's result.
2. `src/homespeaker/weather/tool.py:215` not blocking: a date on which every hour has a likely chance of rain is said as "00:00 to 00:00", which reads as an empty span. The fixed Saturday of the evaluation is such a date. On the night the clocks go back, a lone likely hour that starts at the first 02:00 is said as "02:00 to 02:00".
3. `src/homespeaker/instructions.md:10` not blocking: no behaviour of `text-agent.spec.md` covers this instruction ("say only what was asked, with units in words"). AGT-B43 and AGT-B44 state the other two new lines only.
4. `tests/test_stack.py:94` not blocking: for `.env.example` the test checks only the empty setting line. No test shows that the file names Open-Meteo and GeoNames with CC BY 4.0, which criterion 10 asks for, although the file does name them.
5. `src/homespeaker/weather/forecast.py:120` not blocking: the import sits inside the function to break a cycle between `forecast.py` and `open_meteo.py`. Keeping the shared classes in a module of their own would remove the cycle and be easier to read.
6. `src/homespeaker/fixed_weather.py:57` not blocking: the fixed weather places its rainy afternoon and snowy day by Warsaw dates, while the tool cuts its dates by `SPEAKER_TIMEZONE`. With another zone they can spill into neighbouring dates, so what an evaluation reads depends on that setting.
7. `tests/test_weather_forecast.py:381` not blocking: the test relies on a fixed 1 second sleep for the late thread to reach this test's fake web (the name lookup takes 3.5 seconds). On a heavily loaded machine the order is not guaranteed.

## Examined


1. `src/homespeaker/weather/tool.py:76` the tool's signature, `weather(when: When, place: str | None = None)`, where `When` is now, today, tonight, tomorrow or week. `tests/test_weather_tool.py` tests each window and the summed values. See finding 1 for single weekdays.
2. `src/homespeaker/weather/tool.py:174` `_at` turns a date and clock time of the set zone into a moment in UTC, which bounds the windows across a clock change. Rain is taken from the next hourly entry in `open_meteo.py`; `tests/test_weather_forecast.py` tests both clock changes and the rain hour.
3. `src/homespeaker/weather/forecast.py:142` `NoHomePositionError` is raised when the home position is not set, before any request for the home. `tests/test_weather_tool.py` checks the message and that no request is made, and `tests/test_settings.py` that a refused value is not shown.
4. `src/homespeaker/weather/tool.py:103` the result gets a `place` entry when the answer is for a named place. The no-place message is returned a few lines above; `tests/test_weather_tool.py` tests both.
5. `src/homespeaker/weather/open_meteo.py:75` the latitude is sent formatted with one decimal. `tests/test_weather_forecast.py` checks the requested address, and failures, logs, traces and results are searched for the position in both weather test files.
6. `src/homespeaker/weather/open_meteo.py:34` `QUESTION_SECONDS = 2.8`, the shared limit for search and forecast. `tests/test_weather_forecast.py` and `tests/test_weather_tool.py` test silent and failing services.
7. `src/homespeaker/weather/forecast.py:127` the kept answer for the place is looked up before any request. `tests/test_weather_forecast.py` tests reuse just under 10 minutes and a new request at 10. The answers are kept per running program, as FCST-B10 says.
8. `src/homespeaker/instructions.md:9` says to call the weather tool for every weather question and never to repeat an earlier answer; the line on several days is line 11. `tests/test_agent.py` asserts the sentences.
9. `src/homespeaker/agent_evaluation.py:37` the evaluation passes `weather=fixed_weather` to `default_tools`. `tests/test_agent_evaluation.py` checks that no web request is made and that the weather is the same with and without a home position.
10. `README.md:61` names and links Open-Meteo and names GeoNames, each with CC BY 4.0. `.env.example`, `docker-compose.yml` and `docs/setup-guide.md` also name both and cover the setting; see finding 4 for the test.
11. `evals/golden.yaml:9` the line is `cases:`, which starts the list of golden cases. Separately, the file is not in the file list of the change. `tests/test_golden_cases.py` checks that it holds 20 cases.

## Earlier review

1. `src/homespeaker/weather/tool.py:26` not blocking: no single day after tomorrow can be asked for, so a question about one weekday, the weekend or the next few days gets all 7 days. This agrees with WTOOL-B11 and fits criterion 1 if "each of the next 7 days" means the week day by day. If it means that one of those days can be asked for alone, "only the time that was asked for" is not met for it
2. `src/homespeaker/weather/tool.py:215` not blocking: a stretch of likely rain that fills a whole date reads "00:00 to 00:00", which the model can take for an empty range. When the clocks go back, a single rainy hour in Europe/Warsaw reads "02:00 to 02:00"
3. `src/homespeaker/instructions.md:10` not blocking: "say only what was asked, with units in words" for the weather is a new instruction that no spec line states (AGT-B43 and AGT-B44 do not cover it), although `tests/test_agent.py` asserts it
4. `docs/setup-guide.md:54` not blocking: the `ask` section still says "Two more things are optional" and leaves out `SPEAKER_HOME_POSITION`, which `ask` now reads. The setting appears only in the voice gateway's table
5. `src/homespeaker/fixed_weather.py:45` not blocking: the fixed weather matches the bare name only, so "Paris, France" gives "no place found" in an evaluation, while the research note (F7) says the real search accepts a country after a comma
6. `tests/test_weather_forecast.py:381` not blocking: the "name lookup" case relies on the late thread sending its request within the 1 second sleep (about 0.3 seconds to spare). On a loaded machine the request can reach the next test's fake web
