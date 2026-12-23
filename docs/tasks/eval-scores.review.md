# Review: eval-scores

## Findings

1. `src/homespeaker/cli.py:286` blocking: wrong result. `eval-check` judges only the suites that the case files here still name, and never looks at which score files the base branch or `evals/scores/` holds. If a pull request deletes a suite's case file, removes its `suite:` key or renames the suite, the check exits 0 and does not mention the old suite, its cases (criterion 17) or its must-pass cases, although every case of a scored suite changed (criterion 13). After a rename, the new name has no score on the base, so `check_suite` and `accept` both skip the drop comparison and a clear drop is accepted and merged with no reason (criteria 15 and 19). The check needs to notice a score of the base branch whose suite is gone.
2. `src/homespeaker/evaluation/merge_check.py:105` blocking: wrong result. The command that the check names for a new score is `eval <suite> && eval-accept <suite>`. `eval` exits 1 whenever any case failed any run (`cli.py:235`, threshold 1), so `&&` then never runs `eval-accept` and no new score is written. That happens even when only a case that is not must-pass failed once and there is no clear drop, which the design expects to be common. Following the printed command leaves the check failing (criterion 13). Name the two commands so that the second runs after a failed case too; `tests/test_eval_check.py` asserts the `&&` form and would change with it.
3. `src/homespeaker/evaluation/suites.py:28` not blocking: a folder that does not exist gives no suites, so `eval-check` run from any directory but the repository root prints nothing and exits 0. That reads as a pass although nothing was judged. It could fail, or say that it found no suite.
4. `src/homespeaker/agent_evaluation.py:81` not blocking: a name in a suite's `prompts` other than `spoken-lines` is ignored without a word. A typo such as `spoken_lines` runs the misheard cases without the spoken lines, and the resulting score agrees with the check.
5. `evals/README.md:227` not blocking: "What the check cannot see" does not say that a suite with no score on either side passes whatever changed. The change commits no score file, so until the owner accepts a first one, every edit of a prompt passes the check, which a learner would not expect from this section.
6. `docs/adr/only-clear-drops-block-a-merge.adr.md:9` not blocking: the line citations are stale in the tree that this change leaves. `cases.py:134`, `report.py:86-93` and `report.py:232-239` no longer point at the code described (now about `cases.py:135`, `report.py:138` and `report.py:312`), and "A case runs once unless its file says otherwise" no longer holds for a suite.

## Examined


1. `src/homespeaker/evaluation/cases.py:154` `CaseFile` takes an optional `suite` and a `prompts` list that is empty by default; `tests/test_eval_cases.py:121` loads a file with both and one with neither
2. `src/homespeaker/evaluation/cases.py:138` `must_pass`, `covers` and `judge` have defaults; `tests/test_eval_cases.py:139` loads a case with all three and one with none
3. `src/homespeaker/cli.py:568` the suite argument defaults to `voice-agent`, which `evals/golden.yaml` now names; the default model has a price, so the new refusal does not apply to it
4. `src/homespeaker/cli.py:178` the suite is looked up by name among those of `evals/`; `tests/test_agent_evaluation.py:339` shows that only the named suite's cases run
5. `src/homespeaker/cli.py:178` an unknown name prints every suite and returns 2 before any run; `tests/test_agent_evaluation.py:367` covers it
6. `src/homespeaker/evaluation/report.py:110` the report, case, run and score models hold the fields that the task file lists under the report's shape
7. `src/homespeaker/evaluation/runner.py:27` each expectation gives one `CODE` score with an explanation only when it failed; `tests/test_eval_report.py:261` covers it
8. `src/homespeaker/evaluation/report.py:115` every new field has a default; `tests/test_eval_report.py:367` reads and compares a report of the earlier shape
9. `src/homespeaker/evaluation/runner.py:113` no run starts once the counted cost reached the limit; `cli.py` defaults it to 2 and refuses a model without a price unless `--no-limit`, and a stopped report is refused by `accept`; `tests/test_agent_evaluation.py:893` covers the command
10. `src/homespeaker/evaluation/scores.py:207` `accept` writes `evals/scores/<suite>.json` with the listed fields from the suite's latest report; `tests/test_eval_scores.py:103` compares the whole file
11. `src/homespeaker/evaluation/scores.py:143` the score is built only from fingerprints, models, date, cost, the given reason and each case's id, must-pass mark and counts
12. `.github/workflows/ci.yml:40` CI runs `eval-check` against the base branch on pull requests with full history and no secret; the command takes default settings and makes no request; `tests/test_eval_check.py:139` covers the local run
13. `src/homespeaker/evaluation/merge_check.py:58` prompts, cases, tool definitions and models are compared; `tests/test_eval_check.py:195` covers each, but see findings 1 and 2
14. `src/homespeaker/evaluation/merge_check.py:119` a must-pass case with fewer passed runs than runs fails and is named; `tests/test_eval_check.py:245` covers it
15. `src/homespeaker/evaluation/drops.py:95` the case and suite rules match the task's numbers; `tests/test_eval_drops.py:93` is the seeded simulation of 500 comparisons; the renamed suite of finding 1 escapes the comparison
16. `src/homespeaker/evaluation/merge_check.py:87` a drop that is not clear is printed and does not fail; `tests/test_eval_check.py:301` covers it
17. `src/homespeaker/evaluation/merge_check.py:93` cases of one side are listed within a suite that is still there; `tests/test_eval_check.py:314` covers it, and finding 1 covers a suite that is gone
18. `src/homespeaker/evaluation/runner.py:126` 3 further runs are added once when the case's share is below the accepted one, and all count; `tests/test_agent_evaluation.py:840` covers the command
19. `src/homespeaker/evaluation/merge_check.py:89` a clear drop with a stored reason is printed with it and passes; `tests/test_eval_check.py:287` covers it
20. `src/homespeaker/evaluation/scores.py:226` a failed must-pass case is refused before the reason is considered; `tests/test_eval_scores.py:228` covers both forms
21. `src/homespeaker/evaluation/merge_check.py:58` only measured prompts, cases, tools and models make a score stale; `tests/test_eval_check.py:230` passes after changes of order, comment and other files
22. `evals/README.md:9` the page explains suite, path and repeated runs with links, and from line 210 must-pass cases and what the check can and cannot see; see finding 5
23. `evals/README.md:234` the steps lead from an edited prompt through `eval`, `eval-accept` and `eval-check` to the merged pull request
24. `src/homespeaker/agent_evaluation.py:81` a suite naming `spoken-lines` gets the spoken lines and their own fingerprint entry; `tests/test_agent_evaluation.py:384` and `tests/test_eval_check.py:213` show the instructions and that only that suite turns stale
