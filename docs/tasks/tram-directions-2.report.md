# Code report: tram-directions-2

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_trams_board.py::test_each_direction_comes_once_the_one_of_the_most_trips_first` |
| AC 2 | done | `tests/test_trams_board.py::test_directions_are_of_the_trips_that_leave_the_stop` |
| AC 3 | done | `tests/test_trams_board.py::test_directions_are_given_only_when_no_departure_is` |
| AC 4 | done | `tests/test_trams_board.py::test_directions_are_of_today_and_tomorrow_first` |
| AC 5 | done | `tests/test_trams_cli.py::test_no_departure_is_one_line_without_directions` |
| AC 6 | done | `tests/test_trams_tool.py::test_no_departure_is_said_in_words` |
| AC 7 | done | `tests/test_trams_tool.py::test_more_than_three_directions_are_summed_up` |
| AC 8 | done | `tests/test_trams_tool.py::test_the_offered_description_is_its_five_texts_and_nothing_else` |
| AC 9 | done | `tests/test_agent.py::test_every_model_call_carries_the_whole_prompt` |
| AC 10 | done | `tests/test_golden_cases.py::test_kopiec_wandy_has_fixed_directions_and_no_departure` |

## Verification

The phases' own test runs, as their notes give them:

- Phase 1, `tests/test_trams_board.py` and `tests/test_trams_cli.py`: 89 passed. The TRAM-AC65 test is a guard and passed before the change. A format check of the three changed files was run too.
- Phase 2, `uv run pytest tests/test_trams_tool.py tests/test_golden_cases.py -q`: 16 failed before the code change, for the missing directions and sentences, and 76 passed after it.
- Phase 3, `uv run pytest tests/test_agent.py`: the test was seen failing first, then 36 passed.

The plan's commands, `uv run pytest` and `make check`, were run through the preview of the gate's check:

- First preview: it named no failure for `uv run pytest`. `make check` failed on one mypy error in `src/homespeaker/trams/board.py`, from row 1.8: the directions code reused the name `wanted`, a `str` earlier in `next_departures`, for a `str | None`. The new variable is now `only_line`. After that, `tests/test_trams_board.py` and `tests/test_trams_cli.py` gave 89 passed, and `uv run mypy src/homespeaker/trams/board.py` found no issues.
- Second preview: run after this report was last written, so its result is not stated here.

`make check` does not run `homespeaker eval-check`. The plan expects that check to fail on this branch until the operator evaluates with the real model (SCORE-B11).

## Specs checked outside the plan

Searched `docs/specs/` for what the changed source files give to someone outside. No behaviour found was made false.

- `agent-cases.spec.md` (AEV-B17): the two new fixed headsigns are public stop names.
- `question-cases.spec.md`: its `directions` is an unrelated missing ability.
- `brain-evaluation.spec.md` (BEV-B14): the brain still gets the same fixed data.
- The preview also lists `agent-traces.spec.md`, `evaluation-report.spec.md`, `evaluation-scores.spec.md`, `prompts.spec.md`, `settings.spec.md`, `text-agent.spec.md` and `voice-turn.spec.md`, whose tests read `src/homespeaker/fixed_trams.py`. A search of the specs for the fixed data and the tram result found nothing in them that the added directions make false; they were not read in full.

## Deviations

- `tests/test_trams_tool.py` (phase 2): the lookup of the tool's description in the existing TTOOL-AC11 test moved into a helper, `offered_description()`, which the new TTOOL-AC15 test shares.
- Phase 2: one probe command, `uv run python -c "pass"`, was denied. It was not needed.
