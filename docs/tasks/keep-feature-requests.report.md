# Code report: keep-feature-requests

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_unanswered_requests.py::test_a_feature_request_is_kept_with_what_was_asked` |
| AC 2 | done | `tests/test_unanswered_requests.py::test_a_further_one_for_an_ability_is_known_and_kept` |
| AC 3 | done | `tests/test_unanswered_issues.py::test_with_no_kept_days_a_request_opens_and_reopens_its_issue` |
| AC 4 | done | `tests/test_telegram_bot.py::test_sending_an_alert_puts_no_word_of_it_into_the_log` |
| AC 5 | done | `tests/test_telegram_watch.py::test_each_new_request_is_listed_once_from_nine` |
| AC 6 | done | `tests/test_unanswered_requests.py::test_the_command_lists_every_feature_request_and_no_case` |
| AC 7 | done | No test can show how the real model judges the new check cases, because tests never touch the network, so the operator measures that with `homespeaker case-eval` and the repository's tests only pin what the cases and the check's instructions hold. |

## Verification

The plan's commands are `uv run pytest` and `make check`. The phases ran only their own test files, and their results are:

- Phase 1, `tests/test_unanswered_requests.py`: 39 passed
- Phase 2, `tests/test_unanswered_requests.py`: 39 passed
- Phase 3, `tests/test_unanswered_issues.py`, `tests/test_telegram_watch.py`, `tests/test_telegram_bot.py`: 203 passed
- Phase 4, `tests/test_logs.py`, `tests/test_telegram_bot.py`: 89 passed
- Phase 5, `tests/test_unanswered_notes.py`, `tests/test_unanswered_eval.py`: 67 passed

The full commands run once in the preview after this report, and again in the gate.

## Deviations

- None. The first preview found two assignments in `src/homespeaker/unanswered/store.py` (the file of row 1.4) that `ruff format --check` rejected. This visit added the missing space in each, with no change of behaviour.

## Notes

- After the review, this visit changed only `tests/test_unanswered_requests.py` and this report. It removed or corrected criterion ids on four tests that did not assert what the criterion states, and the FREQ-AC16 test now also checks that the setup guide says a request is kept until the owner deletes it.
- The real-model measurement (`uv run homespeaker case-eval`) was not run. The plan leaves it to the operator, and the pull request should say so.
- Rows 1.1 to 1.3 and 3.4 were marked in a visit that found their tests and code already present, so their tests were not seen to fail in that visit.
- The change to `evals/case-checks.yaml` only adds lines, so no existing check case or expected verdict changed.
- Specs outside the plan's front matter that were searched for what the changed files give to someone outside: `telegram-bot.spec.md`, `question-cases.spec.md`, `brain-records.spec.md`, `brain-service.spec.md`, `voice-gateway.spec.md`, `agent-traces.spec.md` and `overview.spec.md`. No behaviour found there is made false.
