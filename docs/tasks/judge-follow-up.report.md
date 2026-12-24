# Code report: judge-follow-up

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_judge.py::test_the_grounded_rubric_says_that_a_page_without_its_words_is_unknown` |
| AC 2 | done | `tests/test_judge.py::test_the_grounded_rubric_still_fails_what_is_seen_to_be_wrong` |
| AC 3 | done | `tests/test_judge_check.py::test_the_grounded_cases_cover_web_pages_and_earlier_answers` |
| AC 4 | done | `tests/test_judge_check.py::test_the_calls_about_an_answer_hold_its_earlier_exchanges_and_time` |
| AC 5 | done | `tests/test_judge_check.py::test_private_rated_answers_are_measured_with_the_public_ones` |
| AC 6 | done | `tests/test_judge_check.py::test_a_stored_result_is_shown_for_the_same_answers_only` |
| AC 7 | done | `tests/test_judge_check.py::test_a_disagreement_on_a_rating_without_a_reason_is_listed_without_one` |
| AC 8 | done | `tests/test_judge_report.py::test_the_spoken_part_is_judged_in_place_of_the_longer_answer` |
| AC 9 | done | `tests/test_judge_report.py::test_a_judged_report_keeps_its_file_mode` |
| AC 10 | done | `tests/test_judge_check.py::test_a_broken_file_of_answers_or_cases_is_named_without_the_ratings_hint` |
| AC 11 | done | `tests/test_settings.py::test_the_documents_say_what_each_model_of_the_smart_agent_does` |
| AC 12 | done | `tests/test_judge_check.py::test_the_cases_that_the_judge_got_wrong_are_listed` |
| AC 13 | done | `tests/test_judge_check.py::test_the_page_says_why_the_judge_cannot_check_a_web_page` |

## Verification

The plan's two commands are run once, by the preview that follows this report, and again by the gate:

- `uv run pytest` with the test files the plan's section 3 lists
- `make check`

What the phases' own test runs showed, before those commands:

- Phase 1: `tests/test_judge.py` and `tests/test_judge_check.py`, 75 passed; ruff check, ruff format --check and mypy clean
- Phase 2: `tests/test_judge_check.py` and `tests/test_judge.py`, 86 passed; 8 new or changed tests failed before the code change
- Phase 3: `tests/test_judge_check.py`, 65 passed; mypy, ruff check and ruff format --check run
- Phase 4: `tests/test_judge_report.py`, 24 passed
- Phase 5: `tests/test_settings.py` and `tests/test_judge_check.py`, 128 passed; the new cases failed first

No real model call was made, and no figure of agreement or cost was measured. Every test uses invented data.

## Deviations

- None

## Notes

- No test row covers the message and code 1 when the store cannot be read again just before the write (row 3.6). The code handles it as the row says.
- `tests/test_settings.py` still holds `AC <n>` words of earlier tasks above tests this task did not change (among them `AC 5` and `AC 1`). They do not claim this task's criteria. The plan removes only the word above the CFG-AC16 test, so the others stay.
- Specs outside the plan's front matter that a search for the changed commands, files and fields found, read at the matching lines: `ability-issues`, `agent-evaluation`, `brain-evaluation`, `case-store`, `dev-checks`, `evaluation`, `evaluation-in-phoenix`, `evaluation-report`, `evaluation-scores`, `feature-requests`, `home-position-entry`, `overview`, `owner-alerts`, `prompts`, `telegram-bot`, `trace-store` and `weather-forecast`. No behaviour read there is made false by the change.
