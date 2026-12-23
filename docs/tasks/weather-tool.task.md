# The agent answers questions about the weather

The agent has tools for the time and for trams only, so a question about the weather gets no useful answer. This task gives it a weather tool (issue 27).

## What to build

A package of its own, `src/homespeaker/weather/`, with a tool that `agent.default_tools` offers. Every program that uses these tools gets it. An evaluation passes its own fixed weather, as it does with the clock and the departures.

People ask about now, later today, tonight, tomorrow and the days up to a week from now, also as "do I need an umbrella", "will it be cold", "when will the rain start". So the tool gives the temperature, the chance of rain and when it is likely, the wind, and the conditions in words.

### The source

Open-Meteo, https://api.open-meteo.com/v1/forecast (documentation: https://open-meteo.com/en/docs). It needs no key and no account. Its terms (https://open-meteo.com/en/terms, read on 22 December 2026) allow home automation that is not commercial, with under 10,000 calls a day, 5,000 an hour and 600 a minute, and the data is under CC BY 4.0, so the README names the source, as it does for the trams.

What was found when trying it, with a public city as the position: an answer with the current weather, 7 days of hours and 7 days took 0.16 to 0.17 seconds and 10 kB, five times out of five. Things to know:

- `timezone` must be sent when days are asked for. The offset of its local times is fixed for the whole answer, also when the clocks change within the week, so times as `timeformat=unixtime`, turned into local time by the program, are safer.
- `precipitation` and `precipitation_probability` of an hour are about the hour before it; temperature and wind are the values at that moment, gusts the highest of the hour before.
- `weather_code` is a WMO code from 0 to 99; the documentation lists the words for each.
- A wrong request gets HTTP 400 with `{"error": true, "reason": "…"}`, and the reason repeats the position.

### The home's position is private

This repository is public. The home's position comes from the setting `SPEAKER_HOME_POSITION`, latitude and longitude with a comma between them, such as `52.52,13.41`. It stays in `.env`: it never stands in a log line at any level, in an error text, in a trace, in what the model is sent, in a file, in a test or in this repository. Printing the settings masks it like a key. In Docker Compose it reaches the gateway as a secret, as the keys do.

Open-Meteo keeps the coordinates of requests in its server logs for up to 90 days. So the program rounds them to one decimal, about 10 kilometres, before it sends them. The rounded position is private too. The errors of the HTTP library and those of `homespeaker/trams/web.py` hold the URL, so their texts are neither logged nor passed on.

Examples and tests use made-up positions or those of a public city far from the project's own.

### Another place

The tool takes a place name when the person names one, such as "in Gdańsk tomorrow". Open-Meteo's geocoding finds it: https://geocoding-api.open-meteo.com/v1/search with `name`, `count` and `language` (documentation: https://open-meteo.com/en/docs/geocoding-api). It took 0.17 seconds. It compares the beginning of names without regard to case or diacritics and finds no misspelled names; it leaves out `results` when nothing is found. The first result for "Paris" and "Warsaw" was the large city. The tool's result names the place that was found, with its region and country, so that the answer can say which one it is. Its data comes from GeoNames, which the README names as well.

### Quick and small

The user waits for the answer, so the tool gives up after 3 seconds in all, the search for a place included. The same place is not asked for again for 10 minutes; that memory is in the program only. When the service cannot be reached the tool says so in words and the turn goes on.

The result is as small as possible: the model reads all of it before it answers, and another agent with a much more expensive model will use the same tool. So the model says with one argument what it needs, and gets only that.

### What a try with the real model showed

A tool with invented weather, `weather(when, place=None)`, where `when` is `now`, `today`, `tonight`, `tomorrow` or `week`, and 15 questions, 5 runs of each. 12 of the questions were about the weather, 3 were not:

- In all 75 runs the model chose the right tool, and in the 60 about the weather it chose `when` and `place` as meant: "Do I need an umbrella today?" and "When will the rain start?" gave `today`, "Will it rain on Saturday?" gave `week`, "What's the weather in Gdańsk tomorrow?" gave `tomorrow` with the place.
- Results had 331 characters for `now`, 468 for `today`, 440 for `tonight`, 701 for `tomorrow` and 923 for `week`. They held blocks of 3 hours with the lowest and highest temperature, the highest chance of rain, the conditions, the wind and the rain in millimetres when there is any; `week` held one line for each day, with the hours in which rain is likely.
- With an earlier answer about the weather in the conversation, the model called the tool again in all 10 runs, with this line in the instructions: "The weather changes too: call the weather tool for every question about the weather, also for a coat or an umbrella, and never repeat an earlier answer. Say the one or two facts that answer the question, in words, such as "minus three degrees"."
- The median time was 1.7 seconds. The longest answers to "How is the weather this week?" had 28 words and one to "What's the weather like now?" had 26, over the limit of 25: they went through the days one by one, or added a wind and a chance of rain that nobody had asked for. 

A second try had 6 questions, 10 runs of each, and other instructions: "Say only what was asked, in words, such as "minus three degrees". For several days give the overall picture in one sentence, not day by day." The model called the weather tool in all 60 runs; in 3 of the 10 about the weekend it asked for the date first, so a result about several days should say which day is today. "What's the weather like now?" then took at most 13 words and "How is the weather this week?" at most 24, but "the next few days" still reached 30 and "Is it going to snow this week?" 28. So for several days the instructions ask for the overall picture and the one day that differs most, within the 25 words that every answer has. The exact wording is the run's to choose; the operator measures it.

These are the starting point. The run itself cannot call the real model or the service: the operator measures the finished change, so the documents quote the numbers above and say that they come from a try before the change was built.

## Limits

`evals/golden.yaml` is the owner's and stays exactly as it is. Tests never touch the network, a sound device or a real model. No new dependency.

## Acceptance criteria

1. The agent is offered a weather tool that gives the weather now, for the rest of today, for tonight, for tomorrow and for each of the next 7 days: temperatures in degrees Celsius, the chance of rain and the hours in which it is likely, the wind, and the conditions in words. It gives only the time that was asked for.
2. Times are those of `SPEAKER_TIMEZONE`, also in a week in which the clocks change, and rain is reported for the hour in which it falls.
3. Without a place the tool answers for `SPEAKER_HOME_POSITION`. Without that setting it says that the position of the home is not set, asks no service, and everything else works as before. A value that is no position is refused like any other wrong setting, without showing the value.
4. With a place the tool answers for that place and names the place found, with its region and country. When no place is found it says so.
5. The position is sent with one decimal only. Neither the exact nor the rounded position is in a log line at any level, an error text, a trace, a tool result or the printed settings, also when the service fails or refuses the request.
6. A tool call ends within 3 seconds, and when the service does not answer, answers with an error or sends something unreadable, the result says that the weather is not available.
7. A second question about the same place within 10 minutes makes no request.
8. The agent's instructions say to call the tool for every question about the weather, never to repeat an earlier answer, and, when several days are asked about, to give the overall picture and the one day that differs instead of a list of days.
9. `homespeaker eval` runs with fixed weather and asks no weather service.
10. `.env.example`, `docker-compose.yml`, the setup guide and the README cover the setting and name Open-Meteo and GeoNames as sources with their licence.
11. `evals/golden.yaml` is unchanged.
