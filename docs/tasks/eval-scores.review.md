# Review: eval-scores

## Findings

1. `src/homespeaker/evaluation/drops.py:89` not blocking: the suite's 10-point test pools all runs, so its result depends on how often each side ran a case. Example: the base holds 4 cases at 0 of 6 and 16 at 3 of 3; the new result holds those 4 at 0 of 3, 6 of the others at 3 of 6 and 10 at 3 of 3. Six cases fell by half (chance 1 in 64), yet the pooled share falls only from 48/72 to 48/78, 5 points, so the suite is not counted as clearly dropped. This follows the spec's "share of runs passed", but neither the spec nor `evals/README.md` says that unequal run counts can hide or create a suite drop
2. `src/homespeaker/cli.py:154` not blocking: the API key is checked before the suite's name, so `homespeaker eval nosuchsuite` without `ANTHROPIC_API_KEY` exits 2 naming the key and lists no suite, although criterion 5 and AEV-B27 state no such condition
3. `src/homespeaker/evaluation/scores.py:238` not blocking: `eval-accept` refuses a missing report, an unreadable one and one that is not of the suite, with exit code 2, but no behaviour of `evaluation-scores.spec.md` says so (SCORE-B20 names only the base branch and score files)
4. `docs/adr/merge-check-runs-no-model.adr.md:9` not blocking: "Current state" already describes CI running `homespeaker eval-check`, which is what the record's Context says is still to be decided and its Decision says "We will" build; the sentence is also hard to read, with the merge check inserted in the middle of the list of CI's commands

## Examined


1. `src/homespeaker/evaluation/cases.py:152` `CaseFile` takes `suite` and `prompts`, both with defaults, so a file with neither loads; `tests/test_eval_cases.py:121` shows both
2. `src/homespeaker/evaluation/cases.py:138` `must_pass`, `covers` (one text) and `judge` (a list) have defaults; `tests/test_eval_cases.py:139` loads them and `tests/test_eval_cases.py:163` refuses the wrong shapes
3. `src/homespeaker/cli.py:605` the suite defaults to `voice-agent`, which `evals/golden.yaml` names; `tests/test_agent_evaluation.py:371` runs `eval` with no name and sees the golden cases asked
4. `src/homespeaker/cli.py:186` the named suite is taken from `find_suites`; `tests/test_agent_evaluation.py:345` runs only that suite's case
5. `src/homespeaker/cli.py:183` an unknown name prints every suite and returns 2; `tests/test_agent_evaluation.py:381` proves it (with a key set, see finding 2)
6. `src/homespeaker/evaluation/report.py:80` the run, case, score and report fields match the shape in `docs/tasks/eval-scores.task.md`; `tests/test_eval_report.py:225` reads them back
7. `src/homespeaker/evaluation/runner.py:27` one `CODE` score per expectation, with an explanation only when it failed; `tests/test_eval_report.py:261` proves it
8. `src/homespeaker/evaluation/report.py:115` every new report, case and run field has a default; `tests/test_eval_report.py:367` reads and compares a report of the earlier shape
9. `src/homespeaker/evaluation/runner.py:113` no run starts once the counted cost reaches the limit (default 2 in `cli.py`), the report is marked and `scores.py` refuses it; `tests/test_eval_run.py:181` and `tests/test_eval_scores.py:215`
10. `src/homespeaker/evaluation/scores.py:188` the score holds the fingerprints, models, date, cost and per case the id, must-pass, runs and passed; `tests/test_eval_scores.py:103` compares the whole file
11. `src/homespeaker/evaluation/scores.py:56` the score's model has no field for a question, answer, error or explanation and forbids extra ones; `tests/test_eval_scores.py:125` checks the written text
12. `.github/workflows/ci.yml:40` CI runs `eval-check` against the base branch on pull requests; `src/homespeaker/cli.py:288` reads no setting from the environment; `tests/test_eval_check.py:139` and `tests/test_dev_checks.py:129`
13. `src/homespeaker/evaluation/merge_check.py:60` prompts, cases, tool definitions and models are compared and the failure names the suite and both commands; `tests/test_eval_check.py:195` covers all four
14. `src/homespeaker/evaluation/merge_check.py:133` a must-pass case with a failed run fails the check by its id; `tests/test_eval_check.py:249` proves it
15. `src/homespeaker/evaluation/drops.py:56` the case rule, and at line 96 the suite rule; `tests/test_eval_check.py:267` and `tests/test_eval_check.py:278` fail on each, and `tests/test_eval_drops.py:120` is the seeded simulation of 500 comparisons
16. `src/homespeaker/evaluation/merge_check.py:88` a drop that is not clear is said and does not fail; `tests/test_eval_check.py:305` proves it for a case
17. `src/homespeaker/evaluation/merge_check.py:94` cases of one side are listed and `find_drops` leaves them out of the shares; `tests/test_eval_check.py:318`
18. `src/homespeaker/evaluation/runner.py:120` 3 further runs, once, for a case below its accepted share, and all runs are counted; `tests/test_eval_run.py:150` and `tests/test_agent_evaluation.py:896`
19. `src/homespeaker/evaluation/merge_check.py:90` a clear drop with a reason is printed with it and passes; `tests/test_eval_check.py:291`
20. `src/homespeaker/evaluation/scores.py:249` a failed must-pass case is refused before the reason is looked at; `tests/test_eval_scores.py:228`
21. `src/homespeaker/evaluation/merge_check.py:63` only the four measured parts make a score stale; `tests/test_eval_check.py:234` passes after a change to nothing measured
22. `evals/README.md:7` suites, result not path and several runs, and at line 210 the must-pass rule and what the check cannot see, also for a case that passes only sometimes; `tests/test_eval_sample.py:68` and `tests/test_eval_sample.py:89`
23. `evals/README.md:239` seven steps from a branch to the merged pull request; `tests/test_eval_sample.py:98`
24. `src/homespeaker/agent_evaluation.py:97` the lines are added and fingerprinted only for a suite that names `spoken-lines`; `tests/test_agent_evaluation.py:440` and `tests/test_eval_check.py:217`
