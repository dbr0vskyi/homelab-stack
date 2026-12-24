# Review: voice-manners

## Findings

None

## Examined


1. `src/homespeaker/instructions.md:9` the five paragraphs (lines 9, 10, 17, 20, 21) match the wording and places of `docs/tasks/voice-manners.task.md` section 1, the diff only adds lines to the prompt, and `tests/test_agent.py:417` compares the whole prompt of two model calls of one turn
2. `src/homespeaker/weather/open_meteo.py:83` `apparent_temperature` is asked for under `current` here and under `hourly` on line 85, and `tests/test_weather_forecast.py:250` checks the request address
3. `src/homespeaker/weather/tool.py:209` the rounded value is compared with the rounded temperature by absolute difference against 3, and `tests/test_weather_tool.py:310` covers above, below, a difference of 2 and halves
4. `src/homespeaker/weather/tool.py:193` the lowest and highest feels-like values of a stretch are compared separately with the rounded lowest and highest temperatures, and `tests/test_weather_tool.py:335` covers blocks and `tests/test_weather_tool.py:365` a day of the week
5. `src/homespeaker/weather/tool.py:193` a stretch with any hour lacking a value gets no feels-like key, `src/homespeaker/weather/open_meteo.py:155` and line 171 accept a value or column left out or null, and `tests/test_weather_tool.py:375` shows the rest of the result
6. `src/homespeaker/weather/tool.py:88` the description holds the task's sentence after "name it in the answer.", and `tests/test_weather_tool.py:578` checks it in the offered tool
7. `src/homespeaker/fixed_weather.py:49` now is 6 and feels like 2, the snowy day is 6 below and other hours 2 below (lines 62 to 74), and `tests/test_agent_evaluation.py:564` covers now, the week and today
