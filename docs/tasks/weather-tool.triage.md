# Triage: weather-tool

## Task

`docs/tasks/weather-tool.task.md` (issue 27): give the agent a weather tool, in a package `src/homespeaker/weather/`, fed by Open-Meteo, for the home or a named place, without ever disclosing the home's position. The task file holds facts later steps need (source behaviour, the results of a try with the real model, example instruction wording): read it.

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

## Intent

- Goal: a person who asks the home speaker or `homespeaker ask` about the weather gets a short, current and true answer, and the public repository and everything the program writes or sends to the model never reveal where the home is
- In scope: a weather tool offered by `agent.default_tools`; forecasts for the home and for a named place; the setting `SPEAKER_HOME_POSITION` and its way into the gateway as a Compose secret; instructions about weather questions; fixed weather for evaluations; `.env.example`, `docker-compose.yml`, setup guide and README
- Out of scope: the other, more expensive agent that may later use the tool; adding or changing golden cases; correcting misspelled place names or asking which of several places of one name is meant; keeping the 10-minute memory on disk; weather beyond a week ahead; weather warnings, air quality or past weather; a new dependency; calling the real model or service in the run or in tests
- Assumptions:
  - A1: the model chooses with a time argument and an optional place only (as in the try), not with a choice of quantities such as temperature alone. If wrong: the tool's arguments and results are redesigned
  - A2: "rain is reported for the hour in which it falls" means the source's precipitation value and chance stamped 15:00 belong to 14:00 to 15:00. If wrong: every rain time is one hour off
  - A3: for a named place in another time zone, times and day borders are still those of `SPEAKER_TIMEZONE` (criterion 2). If wrong: answers about far places name the wrong hours or day
  - A4: wind is given in km/h, the source's default. If wrong: the wind values and their wording change
  - A5: a named place is answered also when `SPEAKER_HOME_POSITION` is not set, and the first result of the search is taken. If wrong: criteria 3 and 4 are read differently
  - A6: an evaluation gives the same fixed weather whether or not the home's position is set. If wrong: two machines measure different things
  - A7: a result about several days says which day is today (the task's "should", no criterion). If wrong: one line of the result is superfluous
  - A8: the line in `.env.example` has an empty value, as the file is public. If wrong: a placeholder position is shown instead

## Existing documents

- `docs/specs/text-agent.spec.md`: how tools are described, offered and run, the instructions (AGT-B6, AGT-B42), traces, the date and time tool; says nothing about weather
- `docs/specs/tram-departures-tool.spec.md`: the only other data tool; a model for the shape of a tool spec (AGT-B32 unavailable in words)
- `docs/specs/tram-departures.spec.md`: a fetched data source with time limits, cache and a README source line (TRAM-B32)
- `docs/specs/settings.spec.md`: settings, defaults, invalid values (CFG-B4), masking of keys and secrets (CFG-B5, CFG-B6); no home position
- `docs/specs/agent-evaluation.spec.md`: fixed clock and tram data (AEV-B3 to AEV-B5, AEV-B17); no weather
- `docs/specs/voice-gateway.spec.md`: the gateway service gets its keys as Compose secrets (GATE-B20)
- `docs/specs/overview.spec.md`: names every component spec in its Purpose; SYS-B4 covers passwords, keys and tokens in `.env.example`
- `docs/adr/gateway-keys-as-compose-secrets.adr.md`: secrets from `.env`; a name with no line in `.env` stops the start of the service that uses the secret. No criterion contradicts it

## Uncertainties

- U1 data: does a question about one named weekday ("on Saturday") get that day alone, or the whole week's lines from which the model picks, as in the try? Shapes the tool's time argument and what criterion 1's "only the time that was asked for" means. Route: owner
- U2 limits: which hours are "the rest of today" and "tonight", also when asked after midnight? Shapes the behaviours for the time windows. Route: owner
- U3 limits: are "the next 7 days" the 7 days after today, or 7 days with today as the first? Shapes which days are fetched and given. Route: owner
- U4 terms: from what chance of rain is rain "likely" (criterion 1)? Shapes which hours a result names. Route: owner
- U5 failures: after a failed request, does the next question about the same place within 10 minutes ask the service again? Shapes what criterion 7's memory holds. Route: owner
- U6 names: what exactly counts as "no position" (criterion 3): ranges, spaces, more decimals. Detail of the setting's check. Route: plan
- U7 dependencies: under which licence is the GeoNames data, which criterion 10 has the documents name and the task does not state? Detail of the README and guide text; check at https://www.geonames.org/. Route: plan
- U8 limits: the layout of a result (3-hour blocks, one line per day, its size) within "as small as possible". Detail; the try in the task file is the starting point. Route: plan
- U9 failures: how is criterion 5 kept and shown for libraries' own log lines and for the source's error reason, which repeats the position, and may a place name be logged? Detail of the request code and its tests (`src/homespeaker/tools.py` passes an exception's text to the model, so the tool lets none with a URL out). Route: plan

## Gaps

- G1 spec gap: the weather tool the agent offers the model: its arguments, time windows, what a result holds, naming the place found, and its words for a home position not set, no place found and weather not available. No spec owns it yet (a new tool capability beside `tram-departures-tool.spec.md`). Searched `docs/specs/` for "weather", "forecast": only the scenarios in `evaluation.spec.md` that use a made-up `weather` tool call, and no behaviour of such a tool. Findable
- G2 spec gap: the weather forecast and place search: requests to Open-Meteo, the position rounded to one decimal before it is sent and never written out in either form, times in `SPEAKER_TIMEZONE` across a clock change, the hour rain belongs to, the 3-second limit, unreadable or refused answers, the 10-minute memory, the README naming both sources. No spec owns it yet. Searched `docs/specs/` for "forecast", "Open-Meteo", "GeoNames", "position": nothing about them. Findable
- G3 spec update: the home position as a setting. `docs/specs/settings.spec.md` lists every setting and its default (CFG-B2), refuses invalid values (CFG-B4) and masks keys and secrets (CFG-B5, CFG-B6); it has no position, and a refused value must not be shown. Findable
- G4 spec update: the gateway service gets the home position as a secret file and not in its environment. `docs/specs/voice-gateway.spec.md` states it for keys only (GATE-B20, GATE-AC20). Findable
- G5 existing behaviour: `./scripts/setup.sh volumes` adds to `.env` the secret names that have no line, without which the gateway does not start (`add_missing_secret_names` in `scripts/lib/services.sh`, which lists four names, so an older `.env` needs the new one). Owner: `voice-gateway.spec.md`. Searched `docs/specs/` for "setup.sh", "missing name": nothing. Findable
- G6 spec update: the instructions about weather questions (criterion 8). `docs/specs/text-agent.spec.md` states them for trams only (AGT-B42). Findable
- G7 spec update: an evaluation answers the weather tool from fixed weather and requests none. `docs/specs/agent-evaluation.spec.md` names a fixed moment and tram data only (AEV-B4, AEV-B5, AEV-B17, AEV-AC4). Findable

## Owner decisions

- U1: When someone asks about one weekday, such as "on Saturday", what should the tool give?
  - Options: a) the week, one line per day, and the model picks the day, as in the try; b) that day alone, the tool's time argument also naming weekdays
  - Default: a
  - If wrong: criterion 1's "only the time that was asked for" is not met for a single day, and results are larger than needed
- U2: Which hours are "the rest of today" and "tonight"?
  - Options: a) today is from now to midnight, tonight is 18:00 to 06:00, and after midnight tonight is the rest of the running night; b) today is from now to midnight, tonight is 21:00 to 06:00, and after midnight the rest of the running night; c) today is from now to 18:00, tonight is 18:00 to 06:00
  - Default: a
  - If wrong: answers leave out or add hours, and the time-window behaviour and its tests are rewritten
- U3: Which days are "the next 7 days"?
  - Options: a) the 7 days after today, so the same weekday next week is included; b) today and the 6 days after it
  - Default: a
  - If wrong: one day more or less is fetched and given
- U4: From what chance of rain does the tool call rain "likely" in an hour?
  - Options: a) 50 percent; b) 30 percent; c) 40 percent
  - Default: a
  - If wrong: the answer misses hours someone would take an umbrella for, or names too many
- U5: After the weather service failed, should the next question about the same place within 10 minutes ask it again?
  - Options: a) yes, only a usable answer is remembered; b) no, a failure is remembered for the 10 minutes too
  - Default: a
  - If wrong: an unreachable service costs up to 3 seconds on each question, or a short fault hides the weather for 10 minutes

## Route

- Deliver: code
- Route: discovery
