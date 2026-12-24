# Code report: plain-text

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_brain_formatting_signs.py::test_a_report_reaches_its_reader_without_formatting_signs` |
| AC 2 | done | `tests/test_brain_formatting_signs.py::test_only_a_voice_answer_keeps_its_formatting_signs` |
| AC 3 | done | `tests/test_brain_formatting_signs.py::test_a_report_reaches_its_reader_without_formatting_signs` |
| AC 4 | done | `tests/test_brain_agent.py::test_the_researcher_is_told_to_be_brief_about_what_it_does_not_find` |
| AC 5 | done | `tests/test_brain_manners.py::test_a_question_back_is_about_one_thing` |
| AC 6 | done | `tests/test_eval_run.py::test_no_markdown_fails_for_formatting_only` |

## Verification

The plan's commands were not run by the phases. They run once, after this report is written, and the gate runs them itself:

- `make check`
- `uv run pytest tests/test_brain_formatting_signs.py tests/test_brain_agent.py tests/test_brain_evaluation.py tests/test_brain_feature_requests.py tests/test_brain_limits.py tests/test_brain_manners.py tests/test_brain_records.py tests/test_brain_reply.py tests/test_brain_service.py tests/test_brain_suites.py`
- `uv run pytest tests/test_eval_cases.py tests/test_eval_checks.py tests/test_eval_report.py tests/test_eval_run.py tests/test_eval_sample.py tests/test_eval_suites.py tests/test_judge_check.py`
- `uv run pytest tests/test_gateway_compose.py tests/test_journal.py tests/test_logs.py tests/test_readme.py tests/test_setup.py tests/test_stack.py tests/test_thermal_exporter.py tests/test_tracing.py`

What the test runs of the phases showed:

- Phase 1: `tests/test_brain_formatting_signs.py` passed, 35 tests, after failing on the missing module; ruff and mypy clean
- Phase 2: `tests/test_brain_formatting_signs.py` and `tests/test_brain_evaluation.py` passed, 75 tests; ruff check, ruff format check and mypy clean
- Phase 3: `tests/test_brain_agent.py` and `tests/test_brain_manners.py` passed, 35 tests, after 3 new tests failed on the missing wording; ruff check and format check clean
- Phase 4: `tests/test_eval_run.py` passed, 59 tests, after 13 new cases failed before the code change; ruff check, ruff format check and mypy clean
- Join: `tests/test_brain_formatting_signs.py` passed, 39 tests
- After the review: `tests/test_brain_formatting_signs.py` and `tests/test_eval_run.py` passed, 112 tests, after 10 new cases failed before the code change

## Specs read outside the plan's

Searched `docs/specs/` for what the changed files give to someone outside (reports, answers, questions back, Markdown signs): `brain-limits.spec.md`, `brain-service.spec.md`, `brain-feature-requests.spec.md`, `agent-traces.spec.md`, `telegram-bot.spec.md`, `agent-cases.spec.md`, `follow-up-turn.spec.md`. No behaviour found there is made false.

## Deviations

- Join: `tests/test_brain_formatting_signs.py` was changed after row 2.1 was marked. The test of a report's signs now also holds a list item, a sum, a hashtag and a lone asterisk and carries BSIGN-AC3 and AC 3, so that AC 3 has a test that starts at what a caller runs
- Row 1.1: two long-text cases beyond the row (many underscores in one word, many signs in one address), for the linear time of the design
- Row 1.3: underscores just before a name-with-path address are treated as marks outside it, so `_example.org/page_` loses them. The one edge: after `-_` or `._` such a name is not seen as an address
- Row 3.5: the "not found" rule also says that it does not apply when only one detail is missing, as the second scenario of BRAIN-B45 asks
- Row 4.2: one case beyond the row's examples: `_example.org/page_`, a pair around a whole name-with-path address, fails the check
- Phase 4 set the plan's status to `completed`, as every row of the plan was then marked
- Review findings 1 and 2: in the cleaner and in `no_markdown`, each with its own code, an asterisk right after `)` opens no pair, one right before `(` closes none, and one right after `/` outside an address does neither. The plan's section 0 and rows 1.3 and 4.3 do not name these exceptions
- Review finding 3: an address now also ends at a dash, a curly or single quotation mark, an apostrophe, a bar and the ellipsis, in the cleaner and in the check
- `docs/specs/brain-formatting-signs.spec.md` (new BSIGN-B7, named by BSIGN-B3 and BSIGN-AC3) and `docs/specs/evaluation.spec.md` (EVAL-B51, EVAL-AC53, one Depends on row) were changed although no task row names them: without the exception for sums and paths, BSIGN-B3 and EVAL-B51 ask for what criteria 3 and 6 forbid
- Known limit of BSIGN-B7: bold or emphasis written directly after `/`, as in `and/**or**`, keeps its asterisks, and `no_markdown` does not fail for it
