# Review: m2-eval-harness

## Findings

1. `src/homespeaker/evaluation/checks.py:87` blocking: wrong result. A pattern that writes a Polish letter as a regex escape (`matches: 'z\u0142oty'`, also `\xf3` or `\N{...}`) never matches that letter. `strip_polish_marks(pattern)` leaves the escape as it is, while the answer has `ł` turned into `l`, so the answer `złoty` fails the expectation, against EVAL-B11 and criterion 3. No test uses an escaped letter.
2. `src/homespeaker/evaluation/runner.py:19` not blocking: `check` runs outside the `try`, so a function that returns a value of the wrong type (`answer=None`, tool arguments as a JSON string, an `async` function passed unwrapped) makes `check` raise and ends the whole run with no report. Criterion 6 speaks of a function that raises, and the annotations forbid these values, but nothing checks them at run time.
3. `src/homespeaker/evaluation/cases.py:160` not blocking: `_unreadable` constructs each key on its own, and PyYAML has no constructor for the merge key `<<`. A file that uses `<<: *anchor` and is refused for another unreadable value also gets a false line saying `'<<' cannot be read as !!merge`, possibly under another case. The real problem is still reported.
4. `src/homespeaker/evaluation/cases.py:253` not blocking: when `cases` is written twice, a case with a problem is named by its position although it has an id, while EVAL-B3 says "by its id or else its position". The position also does not say which of the two lists is meant.
5. `src/homespeaker/evaluation/report.py:82` not blocking: the text report rounds shares to two decimals, so 399 of 400 cases prints `1.00`, and 269 of 300 prints `0.90` although the verdict at threshold 0.9 is a failure. Times under 5 ms print `0.00 s`.
6. `src/homespeaker/evaluation/report.py:68` not blocking: `run_cases` with an empty list (for example a caller that filtered the loaded cases) ends in `ZeroDivisionError` instead of a message. A loaded file always has at least one case.
7. `tests/test_eval_sample.py:40` not blocking: the test for criterion 11 checks only that the two headings have a list under them. It passes with any wording, and nothing checks that the YAML example on the page loads.

## Examined


1. `src/homespeaker/evaluation/cases.py:263` repeated ids are collected as problems; `Case` requires `id`, `question` and a non-empty `expect`; `tests/test_eval_cases.py:38` loads two cases from a file
2. `src/homespeaker/evaluation/checks.py:65` `check` has a branch for each of the six kinds; the tool call, no-call, text, pattern and word tests are in `tests/test_eval_checks.py` (finding 1 concerns the pattern branch)
3. `src/homespeaker/evaluation/checks.py:52` a list is taken as the accepted values and any other value as the only one; text goes through `fold`; `tests/test_eval_checks.py:34` and `:82` cover it (finding 1 is the gap for patterns)
4. `src/homespeaker/evaluation/cases.py:226` `load_cases` collects the problems and raises `CaseFileError` before returning any case; `tests/test_eval_cases.py:145` asserts the label, the problem and that the function was never called
5. `src/homespeaker/evaluation/runner.py:20` every failed expectation is kept, with expected and seen; `tests/test_eval_run.py:59` and `tests/test_eval_checks.py:183`
6. `src/homespeaker/evaluation/runner.py:16` `except Exception` gives a failed run holding the error type and text, and the loop goes on; `tests/test_eval_run.py:85` (finding 2 concerns errors raised while checking)
7. `src/homespeaker/evaluation/report.py:47` share of runs passed is passed over total, and a case passes only when all do; `runs` defaults to 1; `tests/test_eval_run.py:43` and `tests/test_eval_report.py:57`
8. `src/homespeaker/evaluation/report.py:63` share of cases, median and nearest-rank 95th percentile over the runs that returned; `to_text` and `write_report` give text and JSON; `tests/test_eval_report.py:98` and `:112`
9. `src/homespeaker/evaluation/report.py:118` `compare` lists newly failing and newly passing by id and the median change (None when a report has no median); `tests/test_eval_report.py:176`, `:190` and `:202`
10. `src/homespeaker/evaluation/report.py:132` `passes` is false with a newly failing case or a share below the threshold, and returns a bool the caller can turn into an exit code; `tests/test_eval_report.py:227`
11. `evals/README.md:7` the page gives the steps to add a case and, further down, why code checks tool calls; `evals/sample.yaml:3` holds three cases using all six kinds; `tests/test_eval_sample.py:25`
