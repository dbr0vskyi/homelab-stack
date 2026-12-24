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
- After the ruling on the review: the two new key cases and the new pair cases failed before the code change; then `tests/test_brain_formatting_signs.py`, `tests/test_eval_run.py`, `tests/test_brain_evaluation.py` and `tests/test_brain_agent.py` passed, 201 tests; ruff check, ruff format check and mypy clean

## The ruling on the review

- Finding 1: keys are masked before and after the signs are taken out, inside `without_formatting_signs`, which now takes the settings, so a caller cannot leave it out. The text answer, the background answer, the report in `ReportWords` and the stand-in's report all go through it. Test: `tests/test_brain_formatting_signs.py::test_a_key_is_in_no_answer_report_or_record`, which also reads the report in the run's record
- Findings 2 and 3: the exceptions for single characters are replaced, in the removal and in `no_markdown` each with its own code, by the rule of opening and closing signs, written into BSIGN-B3 and EVAL-B51. BSIGN-B7 is removed
- Finding 4 and finding 5: no change, as ruled
- Finding 6: BRAIN-B44 and BRAIN-AC32 say that the other thing comes with at most the link of its source. The instruction already asked for that

## Specs read outside the plan's

Searched `docs/specs/` for what the changed files give to someone outside (reports, answers, questions back, Markdown signs): `brain-limits.spec.md`, `brain-service.spec.md`, `brain-feature-requests.spec.md`, `agent-traces.spec.md`, `telegram-bot.spec.md`, `agent-cases.spec.md`, `follow-up-turn.spec.md`. No behaviour found there is made false.

## Deviations

- Join: `tests/test_brain_formatting_signs.py` was changed after row 2.1 was marked. The test of a report's signs now also holds a list item, a sum, a hashtag and a lone asterisk and carries BSIGN-AC3 and AC 3, so that AC 3 has a test that starts at what a caller runs
- Row 1.1: two long-text cases beyond the row (many underscores in one word, many signs in one address), for the linear time of the design
- Row 1.3: underscores just before a name-with-path address are treated as marks outside it, so `_example.org/page_` loses them. The one edge: after `-_` or `._` such a name is not seen as an address
- Row 3.5: the "not found" rule also says that it does not apply when only one detail is missing, as the second scenario of BRAIN-B45 asks
- Row 4.2: one case beyond the row's examples: `_example.org/page_`, a pair around a whole name-with-path address, fails the check
- Phase 4 set the plan's status to `completed`, as every row of the plan was then marked
- The ruling: section 0 and rows 1.3 and 4.3 of the plan describe a sign by the character before and after it (no letter or digit). The code follows the ruling's rule of opening and closing signs instead
- The ruling: `without_formatting_signs` takes `(text, settings)`, not `(text)` as row 1.3 says, and imports `redaction` and `settings` (still nothing of the brain). `ReportWords` and the stand-in take the settings for it
- An address also ends at a dash, a curly or single quotation mark, an apostrophe, a bar and the ellipsis, in the removal and in the check
- A hyphen counts as a dash in the rule of opening and closing signs, and BSIGN-B3 and EVAL-B51 say so. Within an address a hyphen stays part of the address
- `docs/specs/brain-formatting-signs.spec.md` (BSIGN-B3, BSIGN-AC3), `docs/specs/evaluation.spec.md` (EVAL-B51, EVAL-AC53) and `docs/specs/brain.spec.md` (BRAIN-B44, BRAIN-AC32) were changed by the code step although no task row names them, for the ruling and the earlier findings

## What the ruled rule leaves in

These follow from the rule as ruled. The signs stay, and `no_markdown` does not fail for them:

- Bold or code that begins with another mark, such as `**-5°C**`, `**~10**`, `**#1**`, `` `.env` ``, `` `-v` `` or `` `/etc/hosts` ``
- Bold or code that ends with another mark, such as `**C#**` or `` `C++` ``
- A sign written directly after `/`, as in `and/**or**`
- A key written in bold: the mask and the signs make one long run of asterisks, which holds no part of the key

In the other direction, `"*" or "*"` on one line is a pair by the rule and reads `"" or ""`.

A key that holds a pair of signs and is also split by further signs, such as `abc-_xy_-**def**` for the key `abc-_xy_-def`, is not masked by either pass.

## After the run

Merged main with the new cases and scores (pull request 67) and changed two things by hand, in the removal, in the check and in both specs:

- A pair may also stand around a signed number, `#1` or `C++`, and beside a slash: `**-5 °C**` and `**open**/**closed**` are cleaned. This was the remark of the last review.
- Two or more `#` signs before a word count within a line as well. The saved report that led to this task holds `#### Article 1` in the middle of a line. Its lone asterisk stays, as criterion 3 says.

What still stays as written: a file name such as `.env` between backticks, and a lone sign.

The old and the new check were tried without a model on 667 saved answers. Only that one report holds signs: both checks find it, and after the removal the new check passes. No answer without formatting fails.

### Measured with the real models

All calls together cost 0.73 dollars.

| Suite | Before | After | Note |
|---|---|---|---|
| `chat` | 99 of 99 | 99 of 99 | The accepted score |
| `background` | 9 of 9 | 9 of 9 | The accepted score |
| `researcher` | 13 of 15 | 15 of 15 | Once, for comparison; no score accepted |

`voice-research` was not measured, because its answers do not change.

Read by hand: in all three runs of `gift-for-a-friend` the agent asks one question about one thing. The three reports on the museum that does not exist give no opening hours. They are still longer than the one or two sentences that the instructions ask for, and the other museum they name is a loose guess.
