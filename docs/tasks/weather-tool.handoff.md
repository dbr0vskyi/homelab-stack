# Hand-off: weather-tool

## Problem

The agent has no tool for the weather, so a question about it gets no useful answer. It needs a weather tool fed by Open-Meteo, for the home or a named place, that is short, current and true and never tells anyone where the home is.

## Gaps closed

- G1: `docs/specs/weather-forecast-tool.spec.md` (WTOOL-B1 to WTOOL-B16, new)
- G2: `docs/specs/weather-forecast.spec.md` (FCST-B1 to FCST-B13, new), resting on `docs/research/open-meteo-and-geonames-facts.rsrch.md`
- G3: `docs/specs/settings.spec.md` (CFG-B2, CFG-B5, CFG-B6 changed; CFG-B11, CFG-B12 new; "secret setting" defined in its Purpose)
- G4: `docs/specs/voice-gateway.spec.md` (GATE-B20, GATE-AC20 changed)
- G5: `docs/specs/voice-gateway.spec.md` (GATE-B23, GATE-AC23, new)
- G6: `docs/specs/text-agent.spec.md` (AGT-B43, AGT-B44, new)
- G7: `docs/specs/agent-evaluation.spec.md` (AEV-B4, AEV-B5, AEV-B17 changed; AEV-AC22 new)

## Uncertainties closed

- U1: Assumed: a question about one weekday gets the week, one line per date, and the model picks the day (option a). If wrong: criterion 1's "only the time that was asked for" is not met for a single day, and the tool needs a time argument for weekdays (WTOOL-B11, WTOOL-B13).
- U2: Assumed: the rest of today is from now to midnight, tonight is 18:00 to 06:00, and after midnight it is the rest of the running night (option a). If wrong: WTOOL-B8, WTOOL-B9 and their tests are rewritten.
- U3: Assumed: the week is the 7 dates after today (option a). If wrong: one date more or less is fetched and given (WTOOL-B11).
- U4: Assumed: rain is likely in an hour with a chance of 50 percent or more (option a). If wrong: the answer misses hours or names too many (WTOOL-B15).
- U5: Assumed: a failure is not remembered; only an answer with weather or with no place found is (option a). If wrong: FCST-B9 is reversed; as it stands, an unreachable service costs up to 3 seconds on each question.

## Changed documents

- `docs/specs/weather-forecast-tool.spec.md`: new
- `docs/specs/weather-forecast.spec.md`: new
- `docs/research/open-meteo-and-geonames-facts.rsrch.md`: new
- `docs/specs/settings.spec.md`: the home's position as a secret setting
- `docs/specs/voice-gateway.spec.md`: the position as a Compose secret; the setup script adds missing secret names
- `docs/specs/text-agent.spec.md`: the two instructions about weather
- `docs/specs/agent-evaluation.spec.md`: fixed weather and no weather request
- `docs/specs/overview.spec.md`: names the two new specs

## Decisions

- U1: default taken a
- U2: default taken a
- U3: default taken a
- U4: default taken a
- U5: default taken a

## Inferred behaviours

- GATE-B23: tested in `tests/test_gateway_compose.py` (lines 154-184) for `volumes` and `services`; read in `scripts/lib/services.sh` (lines 41-66, 113-116) and `scripts/setup.sh` (lines 34-35) for the full setup. "Each secret of the gateway service" states the script's four hard-coded names as the rule they follow today
- GATE-B20: the position as a secret is asked by the task's text (`docs/tasks/weather-tool.task.md`, line 24), not by a numbered criterion
- FCST-B2 (the part on coordinates and elevation a service returns): the triage note's goal that nothing reveals where the home is
- FCST-B4 (conditions of rain and snow, as well as chance and amount): research note F1
- FCST-B5: triage A5 and the try (task, line 32)
- FCST-B8 (a "no place found" is kept; the same name in other letter case is the same place): criterion 7 and the research note's source for name matching (F7)
- FCST-B9: U5's default
- FCST-B10: the task's text (line 36) and the triage note's out of scope
- FCST-B11 (the link to Open-Meteo): research note F9
- FCST-B12 (the value is empty): triage A8
- WTOOL-B4 (answers without a home position): triage A5
- WTOOL-B11 (each date named by its weekday) and WTOOL-B12: triage A7, and the model has to find "Saturday" in the week (U1's default)
- WTOOL-B14 (highest wind speed, conditions of the highest code): research note F6, the source's own daily convention
- CFG-B11 (the ranges): what a latitude and a longitude are; spaces and decimals are left to the plan
- AEV-B4 (same fixed weather without a home position): triage A6
- AEV-B17 (fixed weather invented, place names public): the existing rule for the fixed data, extended to the weather

## Open questions

- None

## Left to the plan

- U6, the accepted form of `SPEAKER_HOME_POSITION`: spaces around the comma, number of decimals, a sign; Python reads `nan` and `inf` as numbers, so the range check has to refuse both
- U7, licences: both CC BY 4.0, Open-Meteo asks for a link ("Weather data by Open-Meteo.com" to https://open-meteo.com/); see the research note F9
- U8, layout of a result: the try used 3-hour blocks for today, tonight and tomorrow, one line per date for the week, and rain in millimetres when there is any (no criterion asks for the millimetres); the behaviours fix the facts, not the layout or the size
- U9, no URL may leave the request code: `tools.py` gives the model an exception's type and text, libraries log at DEBUG, the HTTP 400 reason and the answer's `latitude`, `longitude` and `elevation` locate the home, and `redact` masks only a whole secret value. A place name from a question may be logged at DEBUG only (TURN-B20)
- Argument values and the description the model reads (the try used `now`, `today`, `tonight`, `tomorrow`, `week`); "on Saturday" and "the weekend" have to lead to `week`
- The words for each weather code, and for a code the list does not name
- A source answer with gaps, such as no chance of rain for a far date: the whole answer unreadable, or that value left out
- An empty or blank place name from the model
- A search that gives a place no country
- `timeformat=unixtime` and hourly values: the source's daily values and local times ignore a clock change (research F3)
- The rain of the last hour of the 7th date after today is stamped 00:00 of the 8th, so the request needs 9 forecast days (today and 8 more); the source gives 7 by default
- A kept answer used after the hour or midnight has turned: the time windows are worked out when the question is asked, and the kept hours still have to cover them
- The 3 seconds cover the name lookup, which `urlopen`'s timeout does not (`trams/web.py`, lines 36-39), and both requests; whether a failed request is tried again inside them; what a request still running afterwards does
- The kept answers must outlive the tool: `voice/stages.py` builds `default_tools` on every question
- Two questions at once: the gateway can run a late turn beside the next one (TURN-B13), so the kept answers are shared between threads and both may request
- Whether a found place is kept when the forecast request after the search failed; how many entries are kept in a long-running gateway
- What the instructions say when no day of several stands out; whether they ask for numbers in words, as a result holds "°C" or "km/h" that AGT-B6 keeps out of the answer
- `instructions.md` line 8 says "call the tool again", which is unclear with two data tools, and `tests/test_agent.py` asserts lines 7 and 8 word for word
- What a named place gets from the fixed weather of an evaluation, one the fixed data does not list included
- The fixed weather is rendered in `SPEAKER_TIMEZONE`, as the fixed clock is today (`clock.py`), so two machines with other zones see other text
- Criterion 10 can be read as every one of the four files naming the sources; a comment in `.env.example` and in `docker-compose.yml` satisfies both readings
- `README.md` line 48 says `eval` runs with a fixed time and fixed tram data; it has to name the weather too
- An upgrade: an older `.env` without the new line stops the gateway's start until `setup.sh volumes` has run; `docs/setup-guide.md` line 91 lists what reaches the container as files
- Criterion 11: `evals/golden.yaml` stays as it is (AEV-B16)

## Reach

- `src/homespeaker/voice/stages.py` (lines 57-86): builds `default_tools` for every question
- `src/homespeaker/cli.py` (lines 27-40, 69-77): prints invalid settings by message only; builds `default_tools` for `ask`
- `src/homespeaker/agent_evaluation.py` (lines 33-35): passes the fixed sources to `default_tools`
- `src/homespeaker/fixed_trams.py` (lines 16-30): `FIXED_NOW`, the moment fixed weather has to fit
- `src/homespeaker/agent.py` (lines 128-156): records tool arguments and output for the trace
- `src/homespeaker/tracing.py` (lines 163-179): sends tool arguments and output to Langfuse
- `src/homespeaker/redaction.py` (lines 20-59): masks whole `SecretStr` values in text and log records
- `src/homespeaker/voice/models.py` (lines 112-116): builds `Settings()` uncaught, and pydantic's error text quotes input values unless told not to
- `src/homespeaker/trams/board.py` (line 75): builds `Settings()` uncaught
- `tests/conftest.py` (lines 18-32, 51-64): blocks `urlopen` and clears every setting's variable by its alias
- `tests/test_gateway_compose.py` (lines 136-151): the Compose secrets must equal the `SecretStr` settings, so the position's type decides it
- `tests/test_agent.py` (lines 195-207, 257-275): asserts instruction sentences and exactly two tool names
- `tests/test_tools.py` (lines 139-147): asserts exactly two tool names
- `tests/test_settings.py` (lines 265-274): one printed line per setting

## Reading list

- `docs/specs/weather-forecast-tool.spec.md` (WTOOL-B1 to WTOOL-B16): the tool to build
- `docs/specs/weather-forecast.spec.md` (FCST-B1 to FCST-B13): requests, privacy, time, limits and what is kept
- `docs/research/open-meteo-and-geonames-facts.rsrch.md` (F1 to F9): what the two services return and their terms
- `docs/tasks/weather-tool.task.md` (lines 11-51): the service facts, the try's results and example instruction wording
- `docs/specs/settings.spec.md` (CFG-B5, CFG-B11, CFG-B12): the new setting
- `docs/specs/voice-gateway.spec.md` (GATE-B20, GATE-B23): the secret and the script
- `docs/specs/text-agent.spec.md` (AGT-B6, AGT-B43, AGT-B44): the instructions
- `docs/specs/agent-evaluation.spec.md` (AEV-B4, AEV-B5, AEV-B17): the fixed weather
- `src/homespeaker/agent.py` (lines 65-74): `default_tools`, which offers the tool and takes a replaceable source
- `src/homespeaker/tools.py` (lines 26-79): how a function becomes a tool and what an exception sends to the model
- `src/homespeaker/clock.py` (lines 10-25): the injected clock and time zone pattern
- `src/homespeaker/trams/tool.py` (lines 49-107): the pattern of a tool whose failures are normal results
- `src/homespeaker/trams/web.py` (lines 23-116): the fetch with a limit on the whole, whose errors hold the URL
- `src/homespeaker/settings.py` (lines 44-51, 91-177): where the field, its check and the masked printing go
- `src/homespeaker/instructions.md` (lines 1-8): the instructions to extend
- `src/homespeaker/fixed_trams.py` (lines 16-80): the model for fixed data
- `docker-compose.yml` (lines 254-268, 294-305): the gateway's environment and secrets
- `scripts/lib/services.sh` (lines 54-66): the list of secret names
- `.env.example` (lines 43-69): where the empty line goes
- `docs/setup-guide.md` (lines 59-97): the gateway's settings and secrets
- `README.md` (lines 27-48): where the sources are named and `eval` is described
- `tests/test_agent_evaluation.py` (lines 235-285): the tests of the eval's tools and requests
- `tests/test_readme.py` (lines 8-16): how a source line is tested
- `pyproject.toml` (lines 7-24): the dependencies, to which none is added
