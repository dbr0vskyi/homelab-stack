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

The plan's commands are `uv run pytest` and `make check`. Their one run through the preview of the gate's check comes after this report is written, so its result is not stated here.

The phases' own test runs, as their notes give them:

- Phase 1, `tests/test_trams_board.py` and `tests/test_trams_cli.py`: 89 passed. The TRAM-AC65 test is a guard and passed before the change.
- Phase 2, `tests/test_trams_tool.py` and `tests/test_golden_cases.py`: 76 passed. When the phase was first built, 16 tests failed before the code change, for the missing directions and sentences.
- Phase 3, `tests/test_agent.py`: 36 passed. When the phase was first built, the test was seen failing first.

After the label comments were moved (see Deviations), `tests/test_agent.py` and `tests/test_trams_tool.py` gave 92 passed, and `uv run ruff format --check` accepted both files.

`make check` does not run `homespeaker eval-check`. The plan expects that check to fail on this branch until the operator evaluates with the real model (SCORE-B11).

## Open before the merge

Review finding 1 is not resolved: CI's merge check is expected to fail for the suites `voice-agent` and `misheard`, because the prompt changed since their scores were taken (read in `src/homespeaker/evaluation/merge_check.py`; `eval-check` was not run). Resolving it takes an evaluation with the real model, which needs an API key and writes score files under `evals/`. The task's Limits forbid changing any file there, say the run has no key, and call this failure no defect of the run. No score file was edited.

The operator runs these after the run, the second of each pair also when a case failed, and commits the score files:

- `uv run homespeaker eval voice-agent`, then `uv run homespeaker eval-accept voice-agent`
- `uv run homespeaker eval misheard`, then `uv run homespeaker eval-accept misheard`

The review's two other findings do not block and are left as they are: `CHANGELOG.md` is named by no task row, and `evals/golden.yaml` is under `evals/`.

## Specs checked outside the plan

Searched `docs/specs/` for what the changed source files give to someone outside. No behaviour found was made false.

- `agent-cases.spec.md` (AEV-B17): the two new fixed headsigns are public stop names.
- `question-cases.spec.md`: its `directions` is an unrelated missing ability.
- `brain-evaluation.spec.md` (BEV-B14): the brain still gets the same fixed data.
- The preview also lists `agent-traces.spec.md`, `evaluation-report.spec.md`, `evaluation-scores.spec.md`, `prompts.spec.md`, `settings.spec.md`, `text-agent.spec.md` and `voice-turn.spec.md`, whose tests read `src/homespeaker/fixed_trams.py`. A search of the specs for the fixed data and the tram result found nothing in them that the added directions make false; they were not read in full.

## Deviations

- `tests/test_trams_tool.py` (phase 2): the lookup of the tool's description in the existing TTOOL-AC11 test moved into a helper, `offered_description()`, which the new TTOOL-AC15 test shares.
- Phase 2: one probe command, `uv run python -c "pass"`, was denied. It was not needed.
- Rows 1.8 and 1.9: an earlier visit had reopened them, and `src/homespeaker/trams/board.py` already held what they ask, so they were compared with the file and marked with no new change.
- Row 2.11: its new assertions were not seen to fail first, because the code of row 2.12 was already in place.
- Label comments: a review found the labels of row 3.1's test below its `def` line, while the task and row 3.1 put them directly above it. They were moved in `tests/test_agent.py`. The same was done for two changed tests in `tests/test_trams_tool.py`: `test_a_closest_stop_with_no_tram_is_named_and_logged_without_names` (row 2.2) and `test_the_offered_tool_tells_of_a_line_that_never_stops_there`. No assertion changed.
