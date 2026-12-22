# Review: m2-eval-harness

## Findings

1. `src/homespeaker/evaluation/cases.py:160` not blocking: `_unreadable` also constructs every mapping key on its own, and PyYAML has no constructor for the merge key `<<`. A file that uses `<<: *anchor` and is refused for another unreadable value gets an extra, false line saying `'<<' cannot be read as !!merge`. When the fault is in the merge itself (`<<: 5`), that false line hides the real reason.
2. `src/homespeaker/evaluation/cases.py:264` not blocking: repeated ids are looked for only among the validated cases, and `cases` stays empty when validation fails. A file with a repeated id and any other format error is refused without naming the repeated id (EVAL-B3); it shows only after the other error is fixed and the file is loaded again.
3. `src/homespeaker/evaluation/report.py:82` not blocking: the text report rounds shares and times to two decimals while the JSON keeps the full value. A share of 199/200 reads `1.00` although a case failed, a share of 0.857 reads `0.86` although a threshold of 0.86 fails it, and a time under 5 ms reads `0.00 s`.
4. `src/homespeaker/evaluation/report.py:68` not blocking: `build_report`, and so `run_cases`, raises a bare `ZeroDivisionError` for an empty list of cases. A loaded file cannot be empty, but a caller that filters the loaded cases can reach this.
5. `evals/README.md:44` not blocking: the `tool_call` row says a call "has every listed argument" and leaves out that each value must also be an accepted one, so a learner can read it as a check of argument names only.
6. `tests/test_eval_sample.py:46` not blocking: the test of the page only looks for the list markers `1.`, `2.` and `-` under the two headings. It would still pass if the text no longer said how to add a case or why code checks tool calls.
7. `docs/adr/python-project-at-the-repository-root.adr.md:22` not blocking: the record still says "evals later under `evals/`", while this change creates `evals/`.

## Examined


1. `src/homespeaker/evaluation/cases.py:109` `Case` has `id`, `question` and `expect` with at least one item, `load_cases` reads the YAML and refuses repeated ids; `tests/test_eval_cases.py:39` loads two cases.
2. `src/homespeaker/evaluation/checks.py:69` `check` has a branch for each of `tool_call`, `no_tool_call`, `contains`, `not_contains`, `matches` and `max_words`; `tests/test_eval_cases.py:52` runs one item of each kind in a holding and a failing run.
3. `src/homespeaker/evaluation/checks.py:56` a list is taken as the accepted values and anything else as the single one; text goes through `fold` or `strip_polish_marks`, whose table has the nine Polish letters in both cases. `tests/test_eval_checks.py:34` and `tests/test_eval_checks.py:88` cover the two halves.
4. `src/homespeaker/evaluation/cases.py:226` `load_cases` raises `CaseFileError` with one line per problem, labelled by case id or number, before it returns any case; unknown fields are forbidden by the model config. `tests/test_eval_cases.py:148` checks label, problem and that the function was not called.
5. `src/homespeaker/evaluation/runner.py:20` every expectation is checked and the run passes only with no failure, each failure holding `expected` and `seen`; `tests/test_eval_run.py:59` and `tests/test_eval_checks.py:199` read this.
6. `src/homespeaker/evaluation/runner.py:16` an `Exception` from the function becomes a failed run with the error text and the loop goes on; `tests/test_eval_run.py:85` covers a later run and a later case.
7. `src/homespeaker/evaluation/report.py:47` the case's share is passed runs over all runs, and `runs` defaults to 1; `tests/test_eval_report.py:57` and `tests/test_eval_run.py:43` read this.
8. `src/homespeaker/evaluation/report.py:63` share of cases, median and nearest-rank 95th percentile over runs that returned; `to_text` and `write_report` give both forms (rounding: finding 3). `tests/test_eval_report.py:98` and `tests/test_eval_report.py:112` check them.
9. `src/homespeaker/evaluation/report.py:118` `compare` matches by id, lists newly failing and newly passing, and gives later minus earlier median; `tests/test_eval_report.py:176` covers the newly failing list.
10. `src/homespeaker/evaluation/report.py:132` `passes` returns a boolean, false below the threshold or with a newly failing case; `tests/test_eval_report.py:227` covers both and the pass at the threshold.
11. `evals/sample.yaml:3` three cases that together use all six kinds; `evals/README.md:7` gives the steps to add a case and `evals/README.md:55` the reasons for checking by code. `tests/test_eval_sample.py:25` loads the sample (the page test: finding 6).

## Earlier review

1. `src/homespeaker/evaluation/checks.py:87` blocking: wrong result. A pattern that writes a Polish letter as a regex escape (`matches: 'z\u0142oty'`, also `\xf3` or `\N{...}`) never matches that letter. `strip_polish_marks(pattern)` leaves the escape as it is, while the answer has `ł` turned into `l`, so the answer `złoty` fails the expectation, against EVAL-B11 and criterion 3. No test uses an escaped letter. Visit: built
2. `src/homespeaker/evaluation/runner.py:19` not blocking: `check` runs outside the `try`, so a function that returns a value of the wrong type (`answer=None`, tool arguments as a JSON string, an `async` function passed unwrapped) makes `check` raise and ends the whole run with no report. Criterion 6 speaks of a function that raises, and the annotations forbid these values, but nothing checks them at run time.
3. `src/homespeaker/evaluation/cases.py:160` not blocking: `_unreadable` constructs each key on its own, and PyYAML has no constructor for the merge key `<<`. A file that uses `<<: *anchor` and is refused for another unreadable value also gets a false line saying `'<<' cannot be read as !!merge`, possibly under another case. The real problem is still reported.
4. `src/homespeaker/evaluation/cases.py:253` not blocking: when `cases` is written twice, a case with a problem is named by its position although it has an id, while EVAL-B3 says "by its id or else its position". The position also does not say which of the two lists is meant.
5. `src/homespeaker/evaluation/report.py:82` not blocking: the text report rounds shares to two decimals, so 399 of 400 cases prints `1.00`, and 269 of 300 prints `0.90` although the verdict at threshold 0.9 is a failure. Times under 5 ms print `0.00 s`.
6. `src/homespeaker/evaluation/report.py:68` not blocking: `run_cases` with an empty list (for example a caller that filtered the loaded cases) ends in `ZeroDivisionError` instead of a message. A loaded file always has at least one case.
7. `tests/test_eval_sample.py:40` not blocking: the test for criterion 11 checks only that the two headings have a list under them. It passes with any wording, and nothing checks that the YAML example on the page loads.
