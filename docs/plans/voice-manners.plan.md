---
task: voice-manners
complexity: complex
status: planned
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

### Phase 2: The forecast's feels-like temperature

Goal: the forecast asks Open-Meteo for the feels-like temperature and holds it for now and for each hour where the service gives one (R2, R3).
Weight: light

### Phase 3: What the weather tool says

Goal: the tool's result and description say how warm it feels when that differs by 3 degrees or more (R4, R5, R6, R7).
Weight: light

### Phase 4: The evaluation's weather

Goal: an evaluation's fixed weather gives the feels-like values, and the changelog names the new manners and values (R8).
Weight: light

## 3. Verification

- `uv run pytest tests/test_agent.py`
- `uv run pytest tests/test_weather_forecast.py`
- `uv run pytest tests/test_weather_tool.py`
- `uv run pytest tests/test_agent_evaluation.py`
- `make check`

## 4. Docs to update

- `CHANGELOG.md`: its `[Unreleased]` part names what users notice, and would leave out the speaker's new manners and the feels-like temperature
