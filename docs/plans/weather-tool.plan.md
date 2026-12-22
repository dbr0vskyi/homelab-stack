---
task: weather-tool
complexity: complex
status: in-progress
specs: [docs/specs/weather-forecast-tool.spec.md, docs/specs/weather-forecast.spec.md, docs/specs/settings.spec.md, docs/specs/voice-gateway.spec.md, docs/specs/text-agent.spec.md, docs/specs/agent-evaluation.spec.md, docs/specs/overview.spec.md]
---

# Plan: a weather tool that never tells where the home is

## 0. Hand-off

- Triage note: `docs/tasks/weather-tool.triage.md`; discovery hand-off: `docs/tasks/weather-tool.handoff.md`; task: `docs/tasks/weather-tool.task.md`
- Specs read: the seven of the front matter; decision record `docs/adr/gateway-keys-as-compose-secrets.adr.md`; research `docs/research/open-meteo-and-geonames-facts.rsrch.md`
- Why this design: the weather follows the trams' shape: a data source that `default_tools` can swap for fixed data, and a tool that turns it into a small result. The source reads the home's position and returns no coordinate, so the tool, the model and the traces never hold one. It fetches with `homespeaker.trams.web.fetch`, which already limits a whole fetch, name lookup included, so no dependency is added.
- Opened beyond the reading list: `tests/conftest.py` and `tests/fake_feeds.py` (how tests fake the web); `tests/test_agent.py`, `tests/test_tools.py`, `tests/test_trams_tool.py`, `tests/test_settings.py`, `tests/test_gateway_compose.py`, `tests/test_stack.py` (what pins the changed code); `redaction.py`, `logs.py`, `cli.py`, `voice/stages.py`, `agent_evaluation.py` (Reach); `overview.spec.md` and the decision record (above); `CHANGELOG.md`, `evals/README.md` (documents to update); `Makefile`, `tempergraph.commands.json` (commands)
- Tests not run: `tests/test_real_models.py`, which pytest's configuration leaves out (it needs fetched speech models) and which carries no id of an edited spec and names no changed file

### Design: setting and gateway

- `settings.py`: `parse_position(text: str) -> tuple[float, float]` takes two numbers with one comma, each `[+-]?[0-9]+(\.[0-9]+)?`, spaces around each allowed (a regular expression, so `nan`, `inf` and `1e3` are refused), latitude -90 to 90, longitude -180 to 180. It raises `ValueError` with one fixed message that holds no digit and nothing of the value. The field is `home_position`, alias `SPEAKER_HOME_POSITION`, a `SecretStr | None` with that check as `AfterValidator`; the type makes CFG-B5, CFG-B6 and the Compose secrets test apply.
- `Settings.model_config` gets `hide_input_in_errors=True`: the error's text would otherwise quote the refused value where `voice/models.py` and `trams/board.py` let it through (CFG-B10).
- `docker-compose.yml`: the secret in the gateway's `secrets:` and in the top-level `secrets:` (`environment: SPEAKER_HOME_POSITION`), never under `environment:`; a comment naming Open-Meteo and GeoNames with CC BY 4.0. `scripts/lib/services.sh`: the name joins the list of `add_missing_secret_names`. `.env.example`: an empty `SPEAKER_HOME_POSITION=` under a comment that says what it is for and names both sources with CC BY 4.0.

### Design: forecast (`src/homespeaker/weather/`)

- `forecast.py`: frozen dataclasses `Hour` (start in UTC, temperature, wind, code, rain_chance or `None`, rain_mm or `None`), `Current` (temperature, wind, code), `Place` (name, region or `None`, country or `None`) and `PlaceWeather` (current, hours, place or `None` for the home), none with a coordinate; errors `NoHomePositionError`, `UnknownPlaceError`, `WeatherUnavailableError`; `WeatherSource = Callable[[str | None], PlaceWeather]`; `KeptAnswers` with an injected `clock` (default `time.monotonic`) and a module instance `KEPT`; `open_meteo_weather(settings, kept=None) -> WeatherSource`, which takes `KEPT` when `kept` is `None`, looked up when it is called.
- `open_meteo.py`: the URLs, the deadline and the parsing. The query strings are built with `urlencode(..., safe=",")` in exactly this order, as tests match whole URLs:
  - `https://api.open-meteo.com/v1/forecast`: `latitude`, `longitude` (each `format(x, ".1f")`), `current=temperature_2m,wind_speed_10m,weather_code`, `hourly=temperature_2m,wind_speed_10m,weather_code,precipitation_probability,precipitation`, `timeformat=unixtime`, `timezone=GMT`, `forecast_days=9`
  - `https://geocoding-api.open-meteo.com/v1/search`: `name`, `count=1`, `language=en`
- Time limit: one deadline of 2.8 seconds for the whole question (search and forecast), leaving the rest of the 3 seconds to the program. Each request is `fetch(url, left, silent_seconds=left)`, one try; with nothing left it is not started. A late request's daemon thread ends on its own and its result is dropped.
- No URL leaves the module: `FetchError` becomes `WeatherUnavailableError` raised `from None`; any other exception from the fetch becomes a `RuntimeError` that holds only the type's name, `from None`. At most one INFO line, naming "forecast" or "place search" and nothing else; no place name, URL, error text or body is logged.
- Search answer: not a JSON object, or with `error` true, is unreadable; no `results` or an empty list is no place found; else `results[0]` needs a text `name` and number `latitude` and `longitude`; `admin1` and `country` are optional.
- Forecast answer: `latitude`, `longitude` and `elevation` are never read. `current` needs its three numbers. The `hourly` lists have equal length, at least 216 entries, times 3600 apart, and a number for every temperature, wind speed and weather code; a `null` chance or amount of rain is kept as `None`. Anything else is unreadable.
- An `Hour` that starts at `T[i]` takes temperature and wind of `i`, chance and amount of `i+1`, and as condition `code[i+1]` when `code[i+1]` or `code[i]` is precipitation (any code but 0, 1, 2, 3, 45, 48), else `code[i]`. The last entry starts no hour.
- Memory: the key is the home, or the name stripped and casefolded. Kept are a `PlaceWeather`, or "no place found", for less than 600 seconds from when it arrived; never a failure, and never a found place without its weather. Expired entries are dropped at each write, so no other bound is needed. A `threading.Lock` guards reads and writes only, not requests: two questions at once may both request.
- A blank `place` counts as no place. Without a place and without a position the source raises `NoHomePositionError` before any request.

### Design: tool, agent and evaluation

- `weather/tool.py`: `weather_tool(source, timezone, now)` returns `weather(when: When, place: str | None = None) -> dict[str, object]`, `When = Literal["now", "today", "tonight", "tomorrow", "week"]`. The docstring says what each value means (`today` is the rest of today, `week` the 7 days after today), that a weekday, the weekend or the next few days are `week`, that `place` is left out for the home and given only when the person names one, the units, that rain includes snow, and that a result with `place` names the place found.
- Windows are worked out at each call from `now()` in `SPEAKER_TIMEZONE`, their ends held in UTC (Python compares two times of one zone without regard to the repeated hour). An hour belongs to a window when it starts at or after the begin and before the end; when the window has begun already, the begin is the start of the running hour. So a kept answer used after an hour or midnight has turned gives the right hours.
- Result: `place` (only for a named place; absent parts left out) and `when`. `now`: `temperature`, `wind_kmh`, `conditions` from `current`; `rain_chance` and `rain_likely` of the running hour. `today`, `tonight`, `tomorrow`: `rain_likely` and `blocks` of 3 consecutive hours (the last may be shorter), each `from`, `to`, `lowest`, `highest`, `rain_chance`, `wind_kmh`, `conditions`, `rain_mm`. `week`: `today` (weekday) and `days`, each `day` (weekday), the same summed values and its own `rain_likely`.
- Values: temperatures and wind as whole numbers; `rain_mm` the sum, one decimal, left out when 0; `rain_chance` the highest known, left out when none is known; `rain_likely` a list of ranges such as `15:00 to 18:00`, neighbouring hours of 50 percent or more merged, left out when empty; `conditions` the words of the highest code.
- Code words (WMO, from the source's documentation): 0 clear sky, 1 mainly clear, 2 partly cloudy, 3 overcast, 45 fog, 48 rime fog, 51/53/55 light/moderate/dense drizzle, 56/57 light/dense freezing drizzle, 61/63/65 slight/moderate/heavy rain, 66/67 light/heavy freezing rain, 71/73/75 slight/moderate/heavy snowfall, 77 snow grains, 80/81/82 slight/moderate/violent rain showers, 85/86 slight/heavy snow showers, 95 thunderstorm, 96/99 thunderstorm with slight/heavy hail; any other code "unknown conditions".
- Messages, each a result of its own under `message`: home position not set ("The position of the home is not set, so the weather at home is not known."), "No place of this name was found.", "The weather is not available." The last also when a window holds no hour.
- `agent.py`: `default_tools(..., weather: WeatherSource | None = None)` adds the tool third, with `settings.timezone` and `now`; `None` means `open_meteo_weather(settings)`.
- `instructions.md`: line 8 says "call the tram departures tool again" (with two data tools, "the tool" is unclear), and three lines are added: "The weather changes too: call the weather tool for every question about the weather, also for a coat or an umbrella, and never repeat an earlier answer about the weather.", "For the weather, say only what was asked, with units in words, such as \"minus three degrees\".", "For the weather of several days, give the overall picture and the one day that differs most, not a list of days."
- `fixed_weather.py`: `fixed_weather(place) -> PlaceWeather`, invented, built as `Hour`s for 11 days from 9 March 2026 00:00 UTC around `FIXED_NOW`, with rain of 50 percent or more on the fixed Tuesday afternoon and one Saturday that differs from the rest of the week. It ignores the home's position. `None` and blank are the home; `Gdańsk`, `Warsaw`, `Paris` and `Berlin`, case and diacritics aside, are found with their region and country; any other name raises `UnknownPlaceError`. It is rendered in `SPEAKER_TIMEZONE`, as the fixed clock is. `agent_evaluation.py` passes it to `default_tools`.

### Tests

- New: `tests/test_weather_forecast.py` (FCST, with `FakeWeb` of `tests/fake_feeds.py`) and `tests/test_weather_tool.py` (WTOOL, with a source and a clock of the test's own). Positions are made up or Berlin's `52.52,13.41`.
- Pinned by existing tests, each needs a change: `tests/test_agent.py` (instruction line 8 word for word, two tool names), `tests/test_tools.py` and `tests/test_trams_tool.py` (two tool names), `tests/test_gateway_compose.py` (the setup script's added lines).
- `tests/conftest.py` needs an autouse fixture that gives each test a fresh `KEPT` (a `chore` row in phase 2).
- AC 11's proof is a guard: a test row in `tests/test_golden_cases.py` whose test, marked `AC 11`, says `evals/golden.yaml` still holds its 20 cases, with a `Guard` text; no row changes `evals/golden.yaml`.

### Left to the plan, settled

| Item | Settled by |
|---|---|
| U6 form of the position | R7, design: setting |
| U7 licences | R15: CC BY 4.0 for both, a link to https://open-meteo.com/ |
| U8 layout | R2, R3, design: tool |
| U9 no URL leaves, logging of a place name | R10, design: forecast (no place name is logged at any level) |
| Argument values and description | R1, design: tool |
| Words for weather codes | R3, design: tool |
| Gaps in a source answer | R11, design: forecast answer |
| Empty place name | R6, design: forecast (no place) |
| Place with no country | R9, `Place.country` is optional |
| `unixtime` and clock changes; 9 forecast days | R4, R5, design: forecast |
| Kept answer after the hour or midnight; 9 days cover the new week | R2, R12, design: tool (windows) |
| 3 seconds with name lookup, retries, late requests | R11, design: time limit |
| Kept answers outlive the tool; two questions at once; a failed forecast after a search; number of entries | R12, design: memory |
| No day stands out; numbers in words | R13: "differs most" always names a day, so no further line; units in words follows AGT-B6 |
| Instruction line 8 | R13 |
| Named place in an evaluation; zone of the fixed weather | R14, design: evaluation |
| Criterion 10 in all four files | R15, R8 |
| `README.md` on `eval` | R15 |
| Upgrade of an older `.env` | R8, R15: the setup guide says to run `setup.sh volumes` |
| Criterion 11 | R16 |

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | Every model call offers a `weather` tool with a time argument and an optional place name, also with no home position, and `eval` offers the same tools as `ask` | WTOOL-B1, WTOOL-AC1, AGT-B8, AGT-B9, AEV-B3 |
| R2 | AC 1 | The tool gives now, the rest of today, tonight, tomorrow or the 7 dates after today, each date by its weekday and with today's weekday, and no weather outside the time asked for | WTOOL-B7, WTOOL-B8, WTOOL-B9, WTOOL-B10, WTOOL-B11, WTOOL-B12, WTOOL-B13 |
| R3 | AC 1 | A result gives temperatures in degrees Celsius, chance of rain, wind in km/h and conditions in words, summed up by stretch, and names the hours with a chance of 50 percent or more | WTOOL-B14, WTOOL-B15, WTOOL-AC13, WTOOL-AC14 |
| R4 | AC 2 | Hours and dates are those of `SPEAKER_TIMEZONE`, for a place in any zone and on both sides of a clock change | FCST-B3, FCST-AC4 |
| R5 | AC 2 | A chance, an amount and a condition of rain count for the hour that ends at their time | FCST-B4, FCST-AC5 |
| R6 | AC 3 | Without a place the tool answers for the home's position; without that setting it says so and sends no request | WTOOL-B2, WTOOL-B3, WTOOL-AC2, WTOOL-AC3 |
| R7 | AC 3, AC 5 | `SPEAKER_HOME_POSITION` is a secret setting, unset by default, refused when it is no position without showing any part of it, and masked wherever settings are printed | CFG-B2, CFG-B5, CFG-B6, CFG-B9, CFG-B10 |
| R8 | AC 3, AC 5, AC 10 | The gateway service gets the position as a Compose secret and not in its environment, the setup script adds a missing secret name to `.env` without changing other lines, and `docker-compose.yml` names the sources | GATE-B20, GATE-B22, GATE-AC20, GATE-AC22 |
| R9 | AC 4 | A named place is answered, with or without a home position, for the first place found, which the result names with its region and country; a name with no place is said so | WTOOL-B4, WTOOL-B5, WTOOL-B6, FCST-B5 |
| R10 | AC 5 | A position is sent with one decimal, and no log line, error text, trace, tool result or file holds the home's position, exact or rounded, or a coordinate or elevation returned for it | FCST-B1, FCST-B2, FCST-AC1, FCST-AC2, FCST-AC3 |
| R11 | AC 6 | A question ends within 3 seconds, and a service that is silent, answers with an error or sends something unreadable gives "weather not available" | FCST-B6, FCST-B7, WTOOL-B16 |
| R12 | AC 7 | A usable answer is kept in memory only for 10 minutes and shared by the program's questions; a failure is not kept | FCST-B8, FCST-B9, FCST-B10 |
| R13 | AC 8 | The instructions say to call the weather tool for every weather question, never to repeat an earlier answer, and for several days to give the overall picture and the one day that differs most | AGT-B43, AGT-B44, AGT-B6 |
| R14 | AC 9 | `homespeaker eval` answers the weather tool from fixed invented weather, the same with and without a home position, and requests nothing | AEV-B4, AEV-B5, AEV-B17, AEV-AC22 |
| R15 | AC 10 | `.env.example`, the setup guide and the README cover the setting and name Open-Meteo, with a link, and GeoNames with CC BY 4.0 | FCST-B11, FCST-B12, FCST-B13 |
| R16 | AC 11 | `evals/golden.yaml` stays as it is | AEV-B16 |

## 2. Phases

### Phase 1: The home position as a secret setting

Goal: `homespeaker` reads, checks and hides `SPEAKER_HOME_POSITION`, and the stack gives it to the gateway as a secret, with its line in `.env.example` and in the setup script's list (R7, R8, R15 for `.env.example`; design: setting and gateway).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 1.1 | test | R7 | `tests/test_settings.py` | CFG-AC10 | New tests. `homespeaker config` exits 0 for `52.52,13.41`, for spaces around each number, for signs and for the bounds `-90,-180` and `90,180`. It exits 2 and names `SPEAKER_HOME_POSITION` for `91,13.41`, `52.52,181`, `52.52`, `1,2,3`, `nan,13.41`, `inf,13.41` and `1e3,13.41`. CFG-AC11: for refused values, neither the command's output nor `str()` of the `ValidationError` holds any part of the value. The same holds for `str()` of that error when it is let through by a direct `Settings()` call | ✓ 2026-12-23 |
| 1.2 | test | R7 | `tests/test_settings.py` | CFG-AC6 | With `SPEAKER_HOME_POSITION` set, `homespeaker config` prints `SPEAKER_HOME_POSITION=**********` and, unset, `SPEAKER_HOME_POSITION=not set`. CFG-AC2: add `home_position is None` to `test_defaults`. CFG-AC5: the printed settings object and `redact` show the mask and never the position | ✓ 2026-12-23 |
| 1.3 | test | R8 | `tests/test_gateway_compose.py` | GATE-AC20 | `test_the_gateways_keys_are_secrets_and_not_in_its_environment` also asserts that `SPEAKER_HOME_POSITION` is among the secret names it derives from `Settings`. A further assertion, marked AC 10, says the text of `docker-compose.yml` names Open-Meteo, GeoNames and CC BY 4.0 | ✓ 2026-12-23 |
| 1.4 | test | R8 | `tests/test_gateway_compose.py` | GATE-AC22 | `test_the_setup_script_reads_from_env_file_whether_to_run_the_gateway` makes an older `.env` without the lines of `LANGFUSE_SECRET_KEY` and `SPEAKER_HOME_POSITION` and, when enabled, expects both added as empty lines in that order. A further case with the line `SPEAKER_HOME_POSITION=52.52,13.41` expects it unchanged after `setup.sh volumes` and `services` | ✓ 2026-12-23 |
| 1.5 | test | R15 | `tests/test_stack.py` | FCST-AC13 | New test: `.env.example` holds exactly the line `SPEAKER_HOME_POSITION=`, with nothing after the `=` | ✓ 2026-12-23 |
| 1.6 | code | R7 | `src/homespeaker/settings.py` | | Add `parse_position(text) -> tuple[float, float]` as the design says, with one fixed `ValueError` message without digits or any part of the value. Add the field `home_position: SecretStr \| None`, default `None`, alias `SPEAKER_HOME_POSITION`, checked by an `AfterValidator` that calls `parse_position` on the secret's value and returns the `SecretStr`. Set `hide_input_in_errors=True` in `model_config`. Update the docstrings that say secrets are keys. No existing test builds `Settings` by position | ✓ 2026-12-23 |
| 1.7 | code | R8 | `docker-compose.yml` | | Add `SPEAKER_HOME_POSITION` to the `gateway` service's `secrets:` and to the top-level `secrets:` with `environment: SPEAKER_HOME_POSITION`, never under `environment:` of the service. Add a comment that names Open-Meteo (weather) and GeoNames (place names), each CC BY 4.0 | ✓ 2026-12-23 |
| 1.8 | code | R8 | `scripts/lib/services.sh` | | Add `SPEAKER_HOME_POSITION` as the last name of the list in `add_missing_secret_names` | ✓ 2026-12-23 |
| 1.9 | code | R7, R15 | `.env.example` | | Add an empty `SPEAKER_HOME_POSITION=` under a comment that says it is the home's position, latitude and longitude with a comma between them, whose weather is given when no place is named, and that names Open-Meteo (https://open-meteo.com/) and GeoNames, each CC BY 4.0 | ✓ 2026-12-23 |

### Phase 2: Forecast and place search

Goal: the package `homespeaker.weather` gets the weather of the home or a named place within the time limit, in hours that hold the right rain, keeps it for 10 minutes and lets no position or URL out (R4, R5, R9, R10, R11, R12; design: forecast).
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 2.1 | test | R4, R5 | `tests/test_weather_forecast.py` | FCST-AC4 | New file, with `FakeWeb` of `tests/fake_feeds.py`, whole URLs built as the design says, made-up positions or `52.52,13.41`, and a helper that builds a 216-hour forecast body. With `SPEAKER_TIMEZONE=Europe/Warsaw` over a week in which the clocks go back and one in which they go forward, and for a named place in another zone, the hours start at the right UTC moments and show as the right local times. FCST-AC5: rain chance, amount and a precipitation condition stamped 15:00 are on the hour that starts 14:00, temperature and wind stamped 15:00 on the hour that starts 15:00, a dry `code[i+1]` keeps `code[i]` unless that is precipitation, the last entry starts no hour, and a `null` chance or amount is `None`. AC 2 | ✓ 2026-12-23 |
| 2.2 | test | R10 | `tests/test_weather_forecast.py` | FCST-AC1 | The forecast URL holds `latitude=52.5` and `longitude=13.4` for the home `52.5163,13.3777`, and `54.4` and `18.6` for a place found at `54.3521,18.6466`. FCST-AC2: at DEBUG, after a refused request whose reason repeats the position, an unreachable service whose error names the URL, an unreadable body and an unexpected exception that names the URL, no log line, error text or traceback holds the position, exact or rounded, or the URL, and no log line holds the place name. FCST-AC3: after success, neither the returned value's `repr` nor the logs hold the position, or a coordinate or elevation from the answer. AC 5 | ✓ 2026-12-23 |
| 2.3 | test | R9 | `tests/test_weather_forecast.py` | FCST-AC6 | Of two results for `Paris` the first is taken and its name, region and country returned, with absent `admin1` or `country` as `None`. A search with no `results` or an empty list raises `UnknownPlaceError`. A named place is answered with no home position. A blank `place` means the home, and with no position raises `NoHomePositionError` with no request | ✓ 2026-12-23 |
| 2.4 | test | R11 | `tests/test_weather_forecast.py` | FCST-AC7 | A search that answers after 2 seconds with a silent forecast, a silent search and a slow name lookup each end within 3 seconds with `WeatherUnavailableError`, a search and forecast that take 2 seconds together give the weather, and each request is made once. FCST-AC8: a search or forecast that fails, answers with an HTTP error or `error` true, sends no JSON object, or lacks a required field, has lists of unequal length, fewer than 216 entries, times not 3600 apart or a `null` temperature, wind or code raises `WeatherUnavailableError` and never `UnknownPlaceError`. AC 6 | ✓ 2026-12-23 |
| 2.5 | test | R12 | `tests/test_weather_forecast.py` | FCST-AC9 | With a `KeptAnswers` on a clock of the test's own, a second question about the home, or the same name in other capitals with spaces around, makes no request under 600 seconds and does at 600. "No place found" is kept the same way. Two sources made with `kept=None` share `KEPT`. FCST-AC10: after a failed search or forecast the next question requests again, and a found place whose forecast failed is not kept. FCST-AC11: a second interpreter run of a script with a faked web requests again, and no file in the working or data folder holds an answer. AC 7 | ✓ 2026-12-23 |
| 2.6 | code | R4 | `src/homespeaker/weather/__init__.py` | | New package with a docstring that names `weather-forecast.spec.md` and `weather-forecast-tool.spec.md` | ✓ 2026-12-23 |
| 2.7 | code | R9, R10, R12 | `src/homespeaker/weather/forecast.py` | | New: the frozen dataclasses `Hour`, `Current`, `Place`, `PlaceWeather` without coordinates, the errors `NoHomePositionError`, `UnknownPlaceError`, `WeatherUnavailableError`, `WeatherSource`, `KeptAnswers` with injected `clock` and lock, the instance `KEPT` and `open_meteo_weather(settings, kept=None)`, as the design says (memory, blank place, no home position, position read with `parse_position`). It uses `open_meteo.py` for the requests; keep the imports free of a cycle, as `open_meteo.py` uses the dataclasses and errors of this module | ✓ 2026-12-23 |
| 2.8 | code | R4, R5, R9, R10, R11 | `src/homespeaker/weather/open_meteo.py` | | New: the two URLs with `urlencode(..., safe=",")` in the design's order, positions with `format(x, ".1f")`, one deadline of 2.8 seconds for the whole question, `homespeaker.trams.web.fetch(url, left, silent_seconds=left)` once per request and none with nothing left, the errors raised `from None` and at most one INFO line without name, URL or body, and the parsing of the search and forecast answers into the dataclasses with the hour rules of the design | ✓ 2026-12-23 |
| 2.9 | chore | R12 | `tests/conftest.py` | | An autouse fixture that sets `homespeaker.weather.forecast.KEPT` to a fresh `KeptAnswers()` for each test with `monkeypatch`, so no kept answer passes from one test to another | ✓ 2026-12-23 |

### Phase 3: The tool, the agent and the evaluation

Goal: the agent offers the `weather` tool with its time windows, results and messages, is told how to use it, and `eval` answers it from fixed weather (R1, R2, R3, R6, R9, R11, R13, R14, R16; design: tool, agent and evaluation).
Weight: heavy (large-context)

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 3.1 | test | R2 | `tests/test_weather_tool.py` | WTOOL-AC8 | New file, with a source and a clock of the test's own. At 14:20 `today` runs from the running hour to midnight. WTOOL-AC9: `tonight` at 12:00, 22:00 and 01:00. WTOOL-AC10: `tomorrow` at 23:30. WTOOL-AC11 and WTOOL-AC12: `week` on a Tuesday gives Wednesday to the next Tuesday by weekday, no weather of today, and `today` is Tuesday. A source answer used after an hour and after midnight has turned gives the right hours, and the windows hold across a clock change. AC 1 | ✓ 2026-12-23 | |
| 3.2 | test | R3 | `tests/test_weather_tool.py` | WTOOL-AC13 | Blocks of 3 consecutive hours, the last maybe shorter, and `week` days give lowest and highest whole temperature, highest known `rain_chance`, highest wind, the words of the highest code (all codes of the design's list and an unknown one) and `rain_mm` with one decimal, absent when 0. Absent chances leave `rain_chance` out. WTOOL-AC14: 50 percent is named in `rain_likely`, 49 is not, neighbouring hours merge and the key is absent when empty. WTOOL-AC7: `now` holds current temperature, wind and conditions with the running hour's chance and no later hour | ✓ 2026-12-23 | |
| 3.3 | test | R6, R9, R11 | `tests/test_weather_tool.py` | WTOOL-AC2 | Without a place the tool gives the home's weather and with one the found place's, with `place` only for a named place and absent parts left out (WTOOL-AC5). WTOOL-AC4: a named place with no home position is answered. WTOOL-AC6: an unknown name gives only the message "No place of this name was found.". WTOOL-AC3: a turn with no home position gives the message of the design, sends no request and ends with an answer. WTOOL-AC15: in a turn with a silent and a failing service (`FakeWeb`) the call ends within 3 seconds with "The weather is not available." and the turn ends with an answer. A window without hours gives the same message. AC 3, AC 4 | ✓ 2026-12-23 | |
| 3.4 | test | R1, R10 | `tests/test_weather_tool.py` | WTOOL-AC1 | A model call of `default_tools` with no home position offers `weather` with required `when` of the five values, optional `place` and a description that says what the design lists. FCST-AC2 and FCST-AC3 at turn level: after a success and after a refused, unreachable and unreadable request, at DEBUG, with traces captured by `InMemorySpanExporter`, no tool result, trace or log holds the home's position, exact or rounded, or a returned coordinate or elevation | ✓ 2026-12-23 | |
| 3.5 | test | R13 | `tests/test_agent.py` | AGT-AC42 | New test: the instructions hold word for word the design's sentence "The weather changes too: ...". AGT-AC43: they hold the sentences for units and for several days. In `test_instructions_say_what_earlier_exchanges_are_for` line 8 now reads "call the tram departures tool again". AC 8 | ✓ 2026-12-23 | |
| 3.6 | test | R1 | `tests/test_agent.py` | AGT-AC20 | `test_default_tools_tell_the_time_of_the_set_zone` expects the names `current_date_and_time`, `tram_departures`, `weather` | ✓ 2026-12-23 | |
| 3.7 | test | R1 | `tests/test_tools.py` | AGT-AC20 | `test_a_turn_tells_the_time_of_the_set_zone` expects the three names in that order | ✓ 2026-12-23 | |
| 3.8 | test | R1 | `tests/test_trams_tool.py` | AC 1 | `test_ask_offers_the_tool_and_gives_a_lines_departures` expects the set of three tool names; mark it AC 1 of this task | ✓ 2026-12-23 | |
| 3.9 | test | R1, R14 | `tests/test_agent_evaluation.py` | AEV-AC22 | New tests: in `eval`, `weather` for the home and for `Gdansk` gives the same result with `SPEAKER_HOME_POSITION` set and unset, and on two days. An unknown name is said so. AEV-AC6: with `FakeWeb`, a weather call for a named place requests nothing. AEV-AC3: `test_eval_offers_the_tools_of_ask` also asserts `weather` is among the offered names. AC 9 | ✓ 2026-12-23 | |
| 3.10 | test | R14 | `tests/test_golden_cases.py` | AEV-AC20 | New test: `fixed_weather` gives the home for `None` and blank, finds only `Gdańsk`, `Warsaw`, `Paris` and `Berlin` (case and diacritics aside) with their region and country, raises `UnknownPlaceError` else, holds rain of 50 percent or more on the fixed Tuesday afternoon and one Saturday unlike the rest of the week | ✓ 2026-12-23 | |
| 3.11 | test | R16 | `tests/test_golden_cases.py` | AC 11 | Mark `test_the_golden_case_file_holds_20_cases` with `AC 11` of this task in its comment; `evals/golden.yaml` is not changed | ✓ 2026-12-23 | `evals/golden.yaml` still holds its 20 cases |
| 3.12 | code | R14 | `src/homespeaker/fixed_weather.py` | | New: `fixed_weather(place) -> PlaceWeather` as the design says: invented `Hour`s for 11 days from 9 March 2026 00:00 UTC, the home's position ignored, the four places, `UnknownPlaceError` for any other name | ✓ 2026-12-23 | |
| 3.13 | code | R1, R2, R3, R6, R9, R11 | `src/homespeaker/weather/tool.py` | | New: `weather_tool(source, timezone, now)` returning `weather(when: When, place: str \| None = None) -> dict[str, object]` with the docstring, windows, result layout, values, code words and the three messages of the design; no exception text of the source reaches the result | ✓ 2026-12-23 | |
| 3.14 | code | R1 | `src/homespeaker/agent.py` | | `default_tools` takes `weather: WeatherSource \| None = None` (`None` means `open_meteo_weather(settings)`) and adds `weather_tool(weather, settings.timezone, now)` third. Existing callers pass keywords only | ✓ 2026-12-23 | |
| 3.15 | code | R13 | `src/homespeaker/instructions.md` | | Line 8 says "call the tram departures tool again"; add the three lines of the design word for word | ✓ 2026-12-23 | |
| 3.16 | code | R14 | `src/homespeaker/agent_evaluation.py` | | Pass `weather=fixed_weather` to `default_tools` and name the fixed weather in the docstring of `answer_function` | ✓ 2026-12-23 | |

### Phase 4: Documents

Goal: `README.md`, `docs/setup-guide.md` and `CHANGELOG.md` say what the setting is for, name the sources and their licence, and describe `eval` with fixed weather; the setup guide also says that an older `.env` needs `setup.sh volumes` (R15, whose rows include the one for `CHANGELOG.md`).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 4.1 | test | R15 | `tests/test_readme.py` | FCST-AC12 | New test, marked also AC 10: `README.md` links https://open-meteo.com/ and names Open-Meteo and GeoNames, each with CC BY 4.0. FCST-AC14: `README.md` and `docs/setup-guide.md` each name `SPEAKER_HOME_POSITION` and say what it is for (the guide: the weather given when no place is named, latitude and longitude with a comma); the guide names both sources with CC BY 4.0 and says an older `.env` needs `setup.sh volumes` | ✓ 2026-12-23 |
| 4.2 | docs | R15 | `README.md` | | Say that `ask` also answers weather questions, what `SPEAKER_HOME_POSITION` is for, name Open-Meteo with the link https://open-meteo.com/ (CC BY 4.0) and GeoNames (CC BY 4.0), and say that `eval` runs with a fixed time, fixed tram data and fixed weather. The existing tram and evaluation section keeps its commands | ✓ 2026-12-23 |
| 4.3 | docs | R15 | `docs/setup-guide.md` | | Add `SPEAKER_HOME_POSITION` to the gateway settings table (the position whose weather is given when no place is named, latitude and longitude with a comma between them) and to the paragraph on values that reach the container as files; name Open-Meteo, with link, and GeoNames with CC BY 4.0; say that an older `.env` needs `./scripts/setup.sh volumes` before the gateway starts | ✓ 2026-12-23 |
| 4.4 | docs | R15 | `CHANGELOG.md` | | In Unreleased, Added gets the weather tool and `SPEAKER_HOME_POSITION` (sources Open-Meteo and GeoNames, CC BY 4.0), and the `homespeaker eval` line names fixed weather too | ✓ 2026-12-23 |

## 3. Verification

- `make check`
- `uv run pytest`

The file `tests/test_real_models.py` is not run, because pytest's configuration leaves it out (it needs fetched speech models), it carries no id of an edited spec and it names no changed file.

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_weather_tool.py` | `uv run pytest` |
| AC 2 | `tests/test_weather_forecast.py` | `uv run pytest` |
| AC 3 | `tests/test_weather_tool.py` | `uv run pytest` |
| AC 4 | `tests/test_weather_tool.py` | `uv run pytest` |
| AC 5 | `tests/test_weather_forecast.py` | `uv run pytest` |
| AC 6 | `tests/test_weather_forecast.py` | `uv run pytest` |
| AC 7 | `tests/test_weather_forecast.py` | `uv run pytest` |
| AC 8 | `tests/test_agent.py` | `uv run pytest` |
| AC 9 | `tests/test_agent_evaluation.py` | `uv run pytest` |
| AC 10 | `tests/test_readme.py` | `uv run pytest` |
| AC 11 | `tests/test_golden_cases.py` | `uv run pytest` |

## 4. Docs to update

- `README.md`: it must name Open-Meteo, with a link, and GeoNames, each with CC BY 4.0, and say what `SPEAKER_HOME_POSITION` is for (FCST-B11, FCST-B13); its sentence that `eval` runs with a fixed time and fixed tram data becomes incomplete, as does its account of what `ask` answers
- `docs/setup-guide.md`: its gateway settings table and its paragraph on the keys that reach the container as files leave out the position; it must say that this is the position whose weather is given when no place is named, written as latitude and longitude with a comma between them, name both sources with CC BY 4.0, and say that an older `.env` needs `setup.sh volumes` before the gateway starts
- `CHANGELOG.md`: its Unreleased section lists all notable changes, so it gains the weather tool and the setting, and its line that `eval` runs with fixed tram data names the fixed weather too
