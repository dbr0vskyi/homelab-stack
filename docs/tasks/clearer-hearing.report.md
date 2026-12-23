# Code report: clearer-hearing

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_gateway_hand_over.py::test_the_first_asking_offers_the_hand_over_and_asks_for_it` |
| AC 2 | done | `tests/test_agent_evaluation.py::test_eval_with_spoken_sends_the_instructions_of_a_spoken_question` |
| AC 3 | done | `tests/test_trams_tool.py::test_similar_names_are_those_of_trams_next_and_said_to_be_no_stops` |
| AC 4 | done | `tests/test_trams_tool.py::test_a_name_like_no_stop_is_said_in_words` |
| AC 5 | done | `tests/test_gateway_scrap.py::test_a_scrap_after_an_interruption_is_no_question` |
| AC 6 | done | `tests/test_gateway_scrap.py::test_short_speech_in_a_turn_that_follows_no_interruption_is_transcribed` |
| AC 7 | done | `tests/test_gateway_scrap.py::test_a_dropped_scrap_is_logged_at_debug` |

## Verification

The plan's commands are `uv run pytest` and `make check`. They run once, after this report, and the gate's run of them is the evidence. The runs of the phases showed:

- Phase 1: `tests/test_agent_evaluation.py`, `tests/test_gateway_hand_over.py`, `tests/test_gateway_follow_up.py`, `tests/test_stages.py` and `tests/test_eval_sample.py`: 158 passed; `tests/test_eval_sample.py` again after a wording edit of the README: 3 passed
- Phase 2: `tests/test_trams_stops.py`, `tests/test_trams_tool.py` and `tests/test_trams_cli.py`: 101 passed; ruff check, ruff format check and mypy on `src/homespeaker/trams` and those files passed
- Phase 3: `tests/test_gateway_scrap.py`, `tests/test_detector.py` and `tests/test_gateway_hand_over.py`: 93 passed; ruff check, ruff format check and mypy passed
- After the phases: `tests/test_gateway_scrap.py`, extended as said under Deviations: 18 passed

## Deviations

- Row 2.8: besides `Bronowice`, the names `Bronowice Małe` and `Wieliczka` also reach a likeness of 0.55 and were dropped from the test; `Hogwarts` and `kalinowa` remain
- Row 2.9: `trams next lagiewnicki` now lists Łagiewniki and both Dworzec Główny stops
- Row 2.11: only comments of the test needed to change
- Row 3.1: the contrast case of 0.288 s ran only with no turn held. `tests/test_gateway_scrap.py` now runs it after an interrupted answer too, as the row says
- The plan's list of tests that pin what changes leaves out `tests/test_golden_cases.py`, which catches `UnknownStopError` from `find_stop`. No row names it, it was not changed, and no phase ran it; it is part of `uv run pytest`

## Specs read beyond the plan

Searched the other specs for what the changed files give to someone outside (the recording and the report of an interruption, `homespeaker eval`, case files, instruction lines, stop names): `follow-up-turn.spec.md`, `voice-gateway.spec.md`, `question-cases.spec.md`, `question-journal.spec.md`, `evaluation.spec.md`, `case-check-evaluation.spec.md`, `agent-traces.spec.md`, `brain.spec.md`, `brain-tasks.spec.md`, `tram-timetable.spec.md`, `dev-checks.spec.md` and `overview.spec.md`. No behaviour found there is made false by the change.
