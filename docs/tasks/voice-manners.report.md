# Code report: voice-manners

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_agent.py::test_every_model_call_carries_the_whole_prompt` |
| AC 2 | done | `tests/test_weather_forecast.py::test_the_feels_like_temperature_is_asked_for` |
| AC 3 | done | `tests/test_weather_tool.py::test_now_says_how_warm_it_feels_when_that_differs` |
| AC 4 | done | `tests/test_weather_tool.py::test_a_stretch_says_how_warm_it_feels_when_that_differs` |
| AC 5 | done | `tests/test_weather_tool.py::test_a_missing_feels_like_value_drops_only_feels_like_values` |
| AC 6 | done | `tests/test_weather_tool.py::test_every_model_call_offers_the_weather_tool` |
| AC 7 | done | `tests/test_agent_evaluation.py::test_the_fixed_weather_feels_colder_than_it_is` |

## Verification

What the phases' own test runs showed. The whole plan's commands are run by the preview and the gate, after this report is written.

- `uv run pytest tests/test_agent.py`: phase 1, 36 passed; the new test failed before the prompt was edited
- `uv run pytest tests/test_weather_forecast.py`: phase 2, 66 passed
- `uv run pytest tests/test_weather_tool.py`: phase 3, 69 passed
- `uv run pytest tests/test_agent_evaluation.py`: phase 4, 60 passed; the new test failed first on the missing `feels_like`
- `uv run pytest tests/test_gateway_follow_up.py tests/test_gateway_hand_over.py tests/test_stages.py`: no phase ran it
- `uv run pytest tests/test_readme.py tests/test_stack.py`: no phase ran it
- `uv run pytest tests/test_golden_cases.py tests/test_eval_check.py tests/test_eval_sample.py tests/test_eval_scores.py tests/test_eval_suites.py`: no phase ran it
- `make check`: no phase ran it; the first preview stopped at its format check on `tests/test_weather_forecast.py`, which was then reformatted (`uv run pytest tests/test_weather_forecast.py` after that: 66 passed)

`homespeaker eval-check` was not run. It is not a verification command, and it is expected to fail on this branch until the operator renews the accepted scores (triage A3).

## Specs read outside the plan

None of these is made false by the change.

- `docs/specs/brain.spec.md`: BRAIN-B25, BRAIN-B26, and the lines that offer the weather tool
- `docs/specs/brain-tasks.spec.md`: BTASK-B8
- `docs/specs/text-agent.spec.md`: AGT-B8
- `docs/specs/voice-turn.spec.md`: TURN-B40
- `docs/specs/evaluation-report.spec.md`: EREP-B5

## Deviations

- Row 3.2: the stretch test also covers a feels-like value above the temperature for `feels_lowest` and `feels_highest`, because a review found that direction untested.
