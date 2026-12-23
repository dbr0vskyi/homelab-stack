---
task: voice-manners
complexity: complex
status: in-progress
specs: [docs/specs/text-agent-instructions.spec.md, docs/specs/weather-forecast.spec.md, docs/specs/weather-forecast-tool.spec.md, docs/specs/agent-evaluation.spec.md]
---

# Plan: the speaker's manners and the feels-like temperature

## 0. Hand-off

- Triage note: `docs/tasks/voice-manners.triage.md`; discovery hand-off: `docs/tasks/voice-manners.handoff.md`; task with the measured wording: `docs/tasks/voice-manners.task.md`
- Specs read: `docs/specs/text-agent-instructions.spec.md`, `docs/specs/weather-forecast.spec.md`, `docs/specs/weather-forecast-tool.spec.md`, `docs/specs/agent-evaluation.spec.md`
- Why this design: the prompt is edited as text only. The feels-like value travels the path the temperature already takes (request, record, tool result), and the tool applies the 3-degree rule so the model never compares numbers.
- Complexity: `complex`, for 4 phases, more than 3 verification commands, and more than 200,000 bytes of files and specs to read.
- Opened beyond the reading list: `tempergraph.commands.json` and `Makefile` (commands); `src/homespeaker/tools.py` (how a docstring becomes a description); `src/homespeaker/prompts.py` and `src/homespeaker/settings.py` (the prompt text a test compares, the default time zone); `tests/test_outbox.py` (whether a test reads the edited specs: none does).

### Design of the prompt (phase 1)

- `src/homespeaker/instructions.md` gets five lines, copied from section 1 of the task (the same text as AGT-B61 to AGT-B67), with no blank lines. Two after the line ending `ask one short question back.` (AGT-B61; then AGT-B62 and AGT-B63 on one line), one after the line ending `never repeat a time from an earlier answer.` (AGT-B64), two after the line ending `"zero degrees" for 0.` (AGT-B65; then AGT-B66 and AGT-B67 on one line). No other line changes, the front matter included.
- The test of AC 1 in `tests/test_agent.py` writes out the whole expected prompt as a list of its 16 lines (11 of today, 5 new) and compares it with `system.splitlines()` of each model call of a turn that makes two (a tool call, then the answer), with no added line and no follow-up. This is what proves "the rest is unchanged". It also means a later edit of the prompt has to edit this list.

### Design of the forecast (phase 2)

- `Hour` and `Current` in `src/homespeaker/weather/forecast.py` each get `feels_like: float | None = None` as their last field. The default means "the service gave no value" and keeps the existing positional constructions in `src/homespeaker/fixed_weather.py` and `tests/test_weather_tool.py` valid.
- `src/homespeaker/weather/open_meteo.py` adds `apparent_temperature` at the end of the `current` list and at the end of the `hourly` list of the request.
- Present moment: `_number_or_none(current.get("apparent_temperature"))`. `.get` is what makes a key left out mean no value instead of an unreadable answer.
- Hours: `hourly.get("apparent_temperature")`. When that is `None` (left out or null as a whole), every hour gets `None`; otherwise each item of `_list(...)` goes through `_number_or_none`. The column joins the existing length check, so a list shorter or longer than the times stays unreadable (FCST-B7). An hour takes the value at its own index, its start, as temperature does, not the next one as rain does.
- A value that is present and no number stays unreadable (FCST-B17, triage A4).
- Tests that pin what changes, all in `tests/test_weather_forecast.py`: `forecast_url` (the request address, also used by `tests/test_weather_tool.py`) gets the two new names; `forecast_body` gets `apparent_temperature`, 4.0 under `current` and the same list as `temperature_2m` under `hourly`, so no existing result gains a feels-like value; the equality on `Current` in `test_rain_counts_for_the_hour_that_ends_at_its_time` then names `feels_like=4.0`, and that test also checks the value given with 15:00 (FCST-B4). `BROKEN_FORECASTS` gets a text value and a list of the wrong length. New tests cover null for one hour, null and left out for the present moment, and no feels-like values at all.

### Design of the weather tool (phase 3)

- In `src/homespeaker/weather/tool.py`: a constant `FEELS_GAP = 3` and one helper `_feels(key: str, feels: float | None, temperature: int) -> dict[str, object]`. It gives `{}` when `feels` is `None` or `abs(round(feels) - temperature) < FEELS_GAP`, and `{key: round(feels)}` otherwise. `temperature` is the already rounded one. Built-in `round` sends a half to the even number (WTOOL-B18).
- The result for now adds `_feels("feels_like", ...)`. `_sum_up` adds `feels_lowest` (lowest feels-like against the rounded lowest temperature) and `feels_highest` (highest against highest) only when every hour of the stretch has a value. Blocks and days of the week both go through `_sum_up`.
- The docstring of the inner `weather` function gets the sentence of WTOOL-B23 word for word right after `name it in the answer.`, wrapped to the line limit. The test joins the description on single spaces, as `test_every_model_call_offers_the_weather_tool` does, and checks the old sentence and the new one together.
- Tests in `tests/test_weather_tool.py` give hours a value through the `changes` argument of `hours()` and give now one through `Current(..., feels_like=...)`.

### Design of the evaluation's weather (phase 4)

- `src/homespeaker/fixed_weather.py`: the present moment gets `feels_like=2.0`; an hour of `_SNOWY_DAY` (Saturday 14 March) gets its own temperature minus 6; every other hour, the rainy afternoon included, its temperature minus 2.
- The test in `tests/test_agent_evaluation.py` sets `SPEAKER_TIMEZONE=Europe/Warsaw`, because the fixed days are Warsaw days. It asks for now (6 and `feels_like` 2), the week (only Saturday holds values: `lowest` -8, `feels_lowest` -14, `highest` -1, `feels_highest` -7) and today (no block holds one).
- `CHANGELOG.md`: under `[Unreleased]`, `### Changed`, one line for the speaker's manners (friendly tone, one question back on a matter of taste, what a temperature is like) and one for the feels-like temperature of the weather tool. The docs row is in phase 4 and serves R1 and R4 to R7.

### Lines left to the plan, and leads

- `CHANGELOG.md` (U1): yes, see above.
- Rest of the prompt unchanged: the whole-prompt test of R1.
- A feels-like key left out, and a list of unequal length: R3, designed above.
- "Ask that only once" where no earlier answer is given: no requirement. What earlier exchanges a turn gets is not changed by this task, and the paragraph is word for word.
- A reply to the choice question heard as a follow-up: no requirement, the task keeps that handling. The answer check and taste: no requirement, no change is asked.
- A time zone other than Warsaw in an evaluation test: the phase 4 test fixes the zone (R8).
- Reach: `src/homespeaker/agent.py`, `tools.py`, `agent_evaluation.py`, `evaluation/merge_check.py` and `brain/assistant.py` need no edit. The smart agent gets the new values through the shared tool.
- `uv run homespeaker eval-check` fails on this branch until the operator renews the accepted scores (triage A3). It is not a verification command, and nothing under `evals/` changes.
- `tests/test_trams_speed.py`, part of `make check`, can fail on a busy machine. It is not to be changed.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | Every model call of the voice agent carries the five new paragraphs word for word at the places the task names, and every other line of the prompt is as before | AGT-B61, AGT-B62, AGT-B63, AGT-B64, AGT-B65, AGT-B66, AGT-B67, AGT-B41, AGT-AC40, AGT-AC60, AGT-AC61, AGT-AC62, AGT-AC63, AGT-AC64, AGT-AC65, AGT-AC66 |
| R2 | AC 2 | Each forecast request asks for `apparent_temperature` among the current and among the hourly values | FCST-B16, FCST-AC17 |
| R3 | AC 5 | The forecast gives the weather with all other values when a feels-like value is left out or null, for now or an hour; a value that is no number, or an hourly list of the wrong length, leaves the weather not available | FCST-B17, FCST-B4, FCST-B7, FCST-AC18 |
| R4 | AC 3 | The result for now holds `feels_like`, rounded, exactly when it differs from the rounded temperature by 3 degrees or more, above or below | WTOOL-B18, WTOOL-B19, WTOOL-AC17, WTOOL-AC18 |
| R5 | AC 4 | Each stretch holds `feels_lowest` and `feels_highest`, each exactly when, both rounded, it differs from the stretch's lowest or highest temperature by 3 degrees or more | WTOOL-B18, WTOOL-B20, WTOOL-B21, WTOOL-AC17, WTOOL-AC19, WTOOL-AC20 |
| R6 | AC 5 | With no feels-like value for now, or for an hour of a stretch, the result for now or that stretch holds no feels-like value and every other value unchanged | WTOOL-B22, WTOOL-AC21 |
| R7 | AC 6 | The tool's description holds the sentence of WTOOL-B23 right after `name it in the answer.` | WTOOL-B23, WTOOL-AC22 |
| R8 | AC 7 | The fixed weather of an evaluation feels like 2 degrees now, 6 degrees below the temperature in the hours of the snowy day and 2 below it in every other hour | AEV-B40, AEV-AC46 |

## 2. Phases

### Phase 1: The prompt's manners

Goal: every model call of the voice agent carries the five new paragraphs, and the rest of the prompt is as before (R1).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 1.1 | test | R1 | `tests/test_agent.py` | AGT-AC60, AGT-AC61, AGT-AC62, AGT-AC63, AGT-AC64, AGT-AC65, AGT-AC66, AGT-AC40, AC 1 | New test, with those ids and `AC 1` in its comment: write out the whole expected prompt as a list of its 16 lines (the 11 of today and the 5 new ones of section 1 of the task, placed as under "Design of the prompt") and, for a turn that makes two model calls (`asks(use("say_hello", {}))`, then `words()`) with no added line and no follow-up, assert that `request["system"].splitlines()` of each call equals that list | ✓ 2026-12-24 |
| 1.2 | code | R1 | `src/homespeaker/instructions.md` | | Add the five lines word for word as section 1 of the task and AGT-B61 to AGT-B67 give them, with no blank lines: after the line ending `ask one short question back.` the line of AGT-B61 and then one line with the sentences of AGT-B62 and AGT-B63; after the line ending `never repeat a time from an earlier answer.` the line of AGT-B64; after the line ending `"zero degrees" for 0.` the line of AGT-B65 and then one line with the sentences of AGT-B66 and AGT-B67. No other line changes, the front matter included | ✓ 2026-12-24 |

### Phase 2: The forecast's feels-like temperature

Goal: the forecast asks Open-Meteo for the feels-like temperature and holds it for now and for each hour where the service gives one (R2, R3).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 2.1 | test | R2 | `tests/test_weather_forecast.py` | FCST-AC17, AC 2 | `forecast_url`, which `tests/test_weather_tool.py` uses too, adds `apparent_temperature` at the end of the `current` list and at the end of the `hourly` list. A new test, with `FCST-AC17` and `AC 2` in its comment, answers that address, asks for the home's weather and asserts that the request made is it | ✓ 2026-12-24 |
| 2.2 | test | R3 | `tests/test_weather_forecast.py` | FCST-AC18, AC 5 | `forecast_body` gets `apparent_temperature`: 4.0 under `current` and, under `hourly`, the same list object as `temperature_2m`. In `test_rain_counts_for_the_hour_that_ends_at_its_time` the equality on `Current` names `feels_like=4.0`, and the test gives the hourly `apparent_temperature` a copy of the temperatures with another value at index 15 and asserts it on the 15:00 hour (FCST-B4). New tests with `FCST-AC18` in their comment: null for one hour (that hour has `None`, the others and its other values are kept); null and left out for the present moment; no feels-like values at all (key left out in `current` and in `hourly`, and `hourly` null as a whole), with every other value given. `BROKEN_FORECASTS` gets a text value for an hour, a text value for now, and an hourly list of 239 values | ✓ 2026-12-24 |
| 2.3 | code | R3 | `src/homespeaker/weather/forecast.py` | | Add `feels_like: float \| None = None` as the last field of `Hour` and of `Current`. The default keeps the positional constructions in `src/homespeaker/fixed_weather.py` and `tests/test_weather_tool.py` valid; the one test that compares `Current` is changed by row 2.2 | ✓ 2026-12-24 |
| 2.4 | code | R2, R3 | `src/homespeaker/weather/open_meteo.py` | | Add `apparent_temperature` at the end of the `current` and of the `hourly` list of the request. Read now as `_number_or_none(current.get("apparent_temperature"))`. In `_read_hours` take `hourly.get("apparent_temperature")`: when `None`, every hour gets `None`, otherwise each item of `_list(...)` goes through `_number_or_none`. The column joins the existing length check, and an hour takes the value at its own index, as temperature does | ✓ 2026-12-24 |

### Phase 3: What the weather tool says

Goal: the tool's result and description say how warm it feels when that differs by 3 degrees or more (R4, R5, R6, R7).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 3.1 | test | R4 | `tests/test_weather_tool.py` | WTOOL-AC18, WTOOL-AC17, AC 3 | New test of the result for now, with those ids in its comment, giving `Current(..., feels_like=...)` as (temperature, feels-like): (24, 27) holds `feels_like` 27; (5, 2) holds 2; (4, 2) holds none; (4.6, 2.4) holds temperature 5 and `feels_like` 2; (5, 2.5) holds `feels_like` 2, a half going to the even one. `body_of_today` with a `temperature` also sets the hourly `apparent_temperature` to that list, so no existing result gains a feels-like value | ✓ 2026-12-24 |
| 3.2 | test | R5 | `tests/test_weather_tool.py` | WTOOL-AC19, WTOOL-AC20, WTOOL-AC17, AC 4 | New test of stretches, with those ids in its comment. Every hour of a tested stretch gets `feels_like` through the `changes` argument of `hours()`. In blocks of tomorrow: lowest 2 with lowest feels-like -1, felt in an hour that is not the coldest, holds `feels_lowest` -1; lowest 2 with 0 holds none; highest 5 with 2 holds `feels_highest` 2; highest 5 with 3 holds none; a half is rounded to the even number before the comparison. One day of the week with all its hours given holds both values | ✓ 2026-12-24 |
| 3.3 | test | R6 | `tests/test_weather_tool.py` | WTOOL-AC21, AC 5 | New test, with `WTOOL-AC21` and `AC 5` in its comment: now with `feels_like=None` gives exactly the result of `test_now_holds_the_present_moment_and_the_running_hour` for the same input; of two stretches whose hours feel 5 degrees colder, the one with an hour of `feels_like=None` holds neither `feels_lowest` nor `feels_highest` and every other value as without feels-like values, and the other holds both | ✓ 2026-12-24 |
| 3.4 | test | R7 | `tests/test_weather_tool.py` | WTOOL-AC22, AC 6 | `test_every_model_call_offers_the_weather_tool` adds `WTOOL-AC22` and `AC 6` to its comment and asserts that the description joined on single spaces holds `name it in the answer. feels_like, or feels_lowest and feels_highest, says how warm it feels, and is given only when that differs from the temperature by 3 degrees or more.` | ✓ 2026-12-24 |
| 3.5 | code | R4, R5, R6 | `src/homespeaker/weather/tool.py` | | Add the constant `FEELS_GAP = 3` and the helper `_feels(key: str, feels: float \| None, temperature: int) -> dict[str, object]`: `{}` when `feels` is `None` or `abs(round(feels) - temperature) < FEELS_GAP`, else `{key: round(feels)}`, with the already rounded `temperature`. The result for now adds `_feels("feels_like", ...)`. `_sum_up` adds `feels_lowest` (lowest feels-like against the rounded lowest) and `feels_highest` (highest against the rounded highest) only when every hour of the stretch has a value; blocks and days both go through it | ✓ 2026-12-24 |
| 3.6 | code | R7 | `src/homespeaker/weather/tool.py` | | In the docstring of the inner `weather` function, add right after `name it in the answer.` the sentence of WTOOL-B23 word for word, wrapped to the line limit | ✓ 2026-12-24 |

### Phase 4: The evaluation's weather

Goal: an evaluation's fixed weather gives the feels-like values, and the changelog names the new manners and values (R8).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 4.1 | test | R8 | `tests/test_agent_evaluation.py` | AEV-AC46, AC 7 | New test, with `AEV-AC46` and `AC 7` in its comment, that sets `SPEAKER_TIMEZONE=Europe/Warsaw` and uses `evaluate_tools` with the weather tool for now, week and today: now holds `temperature` 6 and `feels_like` 2; in the week only Saturday holds feels-like values (`lowest` -8, `feels_lowest` -14, `highest` -1, `feels_highest` -7); no block of today holds one | ✓ 2026-12-24 |
| 4.2 | code | R8 | `src/homespeaker/fixed_weather.py` | | Give the present moment `feels_like=2.0`; an hour of `_SNOWY_DAY` gets its own temperature minus 6; every other hour, the rainy afternoon included, its temperature minus 2 | ✓ 2026-12-24 |
| 4.3 | docs | R1, R4, R5, R6, R7 | `CHANGELOG.md` | | Under `[Unreleased]`, `### Changed`, add one line for the speaker's manners (friendly tone, one question back on a matter of taste, what a temperature is like) and one for the feels-like temperature of the weather tool | ✓ 2026-12-24 |

## 3. Verification

- `uv run pytest tests/test_agent.py`
- `uv run pytest tests/test_weather_forecast.py`
- `uv run pytest tests/test_weather_tool.py`
- `uv run pytest tests/test_agent_evaluation.py`
- `uv run pytest tests/test_gateway_follow_up.py tests/test_gateway_hand_over.py tests/test_stages.py`
- `uv run pytest tests/test_readme.py tests/test_stack.py`
- `uv run pytest tests/test_golden_cases.py tests/test_eval_check.py tests/test_eval_sample.py tests/test_eval_scores.py tests/test_eval_suites.py`
- `make check`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_agent.py` | `uv run pytest tests/test_agent.py` |
| AC 2 | `tests/test_weather_forecast.py` | `uv run pytest tests/test_weather_forecast.py` |
| AC 3 | `tests/test_weather_tool.py` | `uv run pytest tests/test_weather_tool.py` |
| AC 4 | `tests/test_weather_tool.py` | `uv run pytest tests/test_weather_tool.py` |
| AC 5 | `tests/test_weather_tool.py` | `uv run pytest tests/test_weather_tool.py` |
| AC 6 | `tests/test_weather_tool.py` | `uv run pytest tests/test_weather_tool.py` |
| AC 7 | `tests/test_agent_evaluation.py` | `uv run pytest tests/test_agent_evaluation.py` |

## 4. Docs to update

- `CHANGELOG.md`: its `[Unreleased]` part names what users notice, and would leave out the speaker's new manners and the feels-like temperature
