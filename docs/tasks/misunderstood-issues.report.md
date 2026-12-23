# Code report: misunderstood-issues

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_unanswered_issues.py::test_the_message_about_cases_links_the_issues_of_the_causes` |
| AC 2 | done | `tests/test_unanswered_issues.py::test_the_message_about_cases_links_the_issues_of_the_causes` |
| AC 3 | done | `tests/test_telegram_watch.py::test_misunderstood_and_contradicted_cases_are_counted_apart_from_missing_abilities` |
| AC 4 | done | `tests/test_unanswered_store.py::test_the_command_keeps_a_misheard_or_contradicted_case_under_its_ability` |
| AC 5 | done | `tests/test_unanswered_issues.py::test_an_issue_holds_fixed_words_and_closed_lists_only` |
| AC 6 | open | No test can prove what the real model answers, because tests never touch the network, and the operator's 3 runs of `homespeaker case-eval` have not been made. |

## Verification

What the phases' own test runs showed, as their notes say:

- `uv run pytest tests/test_unanswered_notes.py tests/test_unanswered_store.py` (phase 1): 71 passed
- `uv run pytest tests/test_unanswered_issues.py` (phase 2): 86 passed
- `uv run pytest tests/test_telegram_watch.py` (phase 3): 26 passed
- `uv run pytest tests/test_unanswered_eval.py` (phase 4): 17 passed

After the changes to the tests that the review asked for:

- `uv run pytest tests/test_unanswered_issues.py tests/test_unanswered_eval.py tests/test_unanswered_notes.py`: 149 passed
- `uv run ruff check tests`, `uv run ruff format --check tests` and `uv run mypy`: passed

The plan's verification commands were not run in this step. The preview, `tempergraph self-check`, exited 127 with "the engine is not installed" and ran none of them, so their result is the gate's:

- `uv run pytest tests/test_unanswered_notes.py tests/test_unanswered_issues.py tests/test_telegram_watch.py tests/test_unanswered_eval.py tests/test_unanswered_store.py`
- `uv run pytest tests/test_brain_noting.py tests/test_unanswered_gateway.py tests/test_unanswered_hand_over.py tests/test_unanswered_telegram.py`
- `uv run pytest tests/test_brain_records.py tests/test_costs.py tests/test_gateway_compose.py tests/test_telegram_bot.py tests/test_outbox.py`
- `uv run pytest tests/test_readme.py tests/test_trace_store.py tests/test_settings.py tests/test_eval_sample.py`
- `make check`

## Specs read outside the plan

The spec folder was searched for what the changed files give to someone outside: the causes, the issue titles and lines, the message's words, `homespeaker case-eval` and the check cases. The lines found in `overview.spec.md`, `settings.spec.md` (CFG-B14), `brain-service.spec.md`, `telegram-bot.spec.md`, `follow-up-turn.spec.md` and `dev-checks.spec.md` were read; none is made false by this change.

## Deviations

- Phase 2: several existing tests were parametrized for the two causes instead of adding twins; the failed-request test also gained a 401 status.
- Phase 2: the `words` dict of the ISS-AC7 test is typed `dict[str, Any]` for mypy.
- Phases 2 and 3: the completed marks of a phase were written in three and in two edits of the plan, not in one.
- Row 4.4: its two exit-2 inputs already passed before the code change, because `cause` was then refused as an unknown field.
- Row 1.2: the new test's comment leaves out CASE-AC8, as the test asserts only the contradiction part of it; two other tests of the file carry it.
- Row 2.1: there is no "none" case of one `misunderstood` or contradicted case opening its issue. A check that finds a case always names an ability, so the tests' `case` helper gives these causes `other` where no ability is named.
- Row 2.4: the test of the message's links leaves out ISS-AC9, as it makes one run and no retry; other tests of the file carry it.
- Row 2.6: the ISS-AC7 test keeps its technical failures as the program writes them, with no explanation, the stage `agent` and a kind on no list, so the issue it expects is `Technical failure: agent, other`.
- Row 4.4: its comment leaves out CEV-AC13, as refusing a case file proves nothing about the report's wrong causes; `test_case_eval_lists_each_wrong_cause` carries it.
- AC 6 is open: the measurement with the real model is the operator's, after delivery.
