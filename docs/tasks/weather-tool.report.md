# Code report: weather-tool

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_weather_tool.py::test_every_model_call_offers_the_weather_tool` |
| AC 2 | done | `tests/test_weather_forecast.py::test_hours_are_those_of_the_set_zone_across_a_clock_change` |
| AC 3 | done | `tests/test_weather_tool.py::test_without_a_home_position_only_a_named_place_is_answered` |
| AC 4 | done | `tests/test_weather_tool.py::test_the_home_and_a_named_place_are_answered` |
| AC 5 | done | `tests/test_weather_tool.py::test_no_result_trace_or_log_holds_the_position` |
| AC 6 | done | `tests/test_weather_tool.py::test_a_service_that_cannot_answer_ends_in_time` |
| AC 7 | done | `tests/test_weather_forecast.py::test_a_usable_answer_is_kept_for_10_minutes` |
| AC 8 | done | `tests/test_agent.py::test_instructions_say_how_to_answer_about_the_weather` |
| AC 9 | done | `tests/test_agent_evaluation.py::test_eval_gives_the_same_fixed_weather_everywhere` |
| AC 10 | done | `tests/test_readme.py::test_the_readme_names_the_sources_of_the_weather` |
| AC 11 | done | `tests/test_golden_cases.py::test_the_golden_case_file_holds_20_cases` |

## Verification

The plan's commands are `make check` and `uv run pytest`. What the phases' own test runs showed:

- Phase 1: `tests/test_settings.py`, `tests/test_gateway_compose.py` and `tests/test_stack.py`: 54 passed.
- Phase 2: `tests/test_weather_forecast.py`: 53 passed.
- Phase 3: `tests/test_weather_tool.py`, `tests/test_agent.py`, `tests/test_tools.py`, `tests/test_trams_tool.py`, `tests/test_agent_evaluation.py` and `tests/test_golden_cases.py`: 186 passed; ruff check, ruff format check and mypy clean.
- Phase 4: `tests/test_readme.py`: the new tests failed first, then 4 passed.
- After the review of the tests: `tests/test_weather_forecast.py`, `tests/test_weather_tool.py` and `tests/test_settings.py`: 150 passed. With the zone setting ignored in `agent.py` for one run, the three FCST-AC4 cases failed; `agent.py` was then restored.
- After the half-hour rule went into the spec: `tests/test_weather_tool.py`: 60 passed, the new test included without a change to the source of the tool.
- After review finding 1 (a week one hour short): the new test `tests/test_weather_forecast.py::test_the_week_is_whole_from_an_answer_kept_over_midnight` failed first (the last date's highest was 9, not 25); after the fix `tests/test_weather_forecast.py` and `tests/test_weather_tool.py`: 114 passed.

## Deviations

- Row 1.1: the refused-value test uses distinctive positions of its own instead of the row's literal ones, so that no digit matches error boilerplate, and it checks `nan` and `inf` only as part of the whole value, because "inf" occurs in pydantic's help text.
- Row 2.1: FCST-AC4 is asserted on what the weather tool shows, through `default_tools` with `SPEAKER_TIMEZONE=America/New_York`, not on the source's hours with `Europe/Warsaw`. The source gives UTC hours and Warsaw is the default, so the row's form could not fail on an ignored setting.
- Phase 3: the completed marks were written in two plan edits, not one, because row 3.11 has a Guard cell.
- Row 3.12: `fixed_weather` cuts its days and its rainy afternoon in `Europe/Warsaw`, the fixed clock's zone, because UTC days spilled the snowy Saturday into Sunday.

- On the operator's decision, `weather-forecast-tool.spec.md` states how an hour that runs across midnight, 06:00 or 18:00 counts, in a zone that is not a whole number of hours off UTC: new WTOOL-B17 and WTOOL-AC16, WTOOL-B13 and its scenario reworded to build on it, and the time zone added to the `settings.spec.md` row under Depends on. No plan row names the spec. The test is `tests/test_weather_tool.py::test_an_hour_belongs_to_the_time_in_which_it_starts`, in `Asia/Kolkata`; what the tool does is unchanged.
- WTOOL-B17 counts one hour to two dates, as the code does: between 00:00 and 00:30 in `Asia/Kolkata`, the running hour began at 23:30 the date before and is still part of the rest of today.
- In `weather-forecast.spec.md`, the definition of an hour now says "one full hour of UTC" instead of "one full clock hour", which did not hold in such a zone.
- The two docstrings of `src/homespeaker/redaction.py` now name the home's position beside the keys. No plan row names the file.
- Rows 2.1 and 2.8, after review finding 1: the forecast request holds `forecast_days=10`, not the plan's 9, and an answer needs at least 240 hourly entries, not 216. The plan's statement that 9 days cover the new week is wrong where `SPEAKER_TIMEZONE` is at UTC offset 0: an answer kept over midnight lacked 23:00 to 00:00 of the 7th date, against WTOOL-B11. The plan's text still says 9 and 216, since the code step changes only its marks and status.

No row is left unmarked.

Review findings 2 to 5 are marked not blocking and were not sent back; nothing was changed for them.

## Specs outside the plan

Searched for what the changed source files give to someone outside, and read the behaviours found: `conversation-memory.spec.md`, `dev-checks.spec.md`, `evaluation.spec.md`, `speaker-setup.spec.md`, `speaker-voice.spec.md`, `tram-departures-tool.spec.md` (AGT-B28 among them), `tram-departures.spec.md` (TRAM-B32 among them) and `voice-turn.spec.md`. None is made false by the change.
