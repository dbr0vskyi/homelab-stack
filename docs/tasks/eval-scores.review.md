# Review: eval-scores

## Findings

1. `src/homespeaker/evaluation/drops.py:95` blocking: wrong result. A suite with only four worse cases and none better can count as clearly dropped, so the check fails and `eval-accept` refuses. This happens when another case has the same share on both sides but a different number of runs, because swapping its two results moves the pooled shares. Example: four cases go from 3 of 3 to 3 of 6 (no case drop is clear) and a fifth goes from 2 of 3 to 4 of 6 (no drop). The counts are 14 of 15 before and 16 of 30 now, a drop of 0.40. Only the unswapped choice reaches it (swapping the fifth case alone gives 0.37), so the chance is 1 in 32, below 5 percent. Further runs make such unequal counts normal. This contradicts the second scenario of SCORE-B14 (`docs/specs/evaluation-scores.spec.md:116`: four worse and none better is not clear, whatever the size), `evals/README.md:232` ("spread over fewer than five cases, however big") and `docs/adr/only-clear-drops-block-a-merge.adr.md`. By the same effect, five cases at 0 of 3 then 0 of 6 beside five at 3 of 3 on both sides give a clear suite drop (50% to 33%, chance 1 in 32) although no case's share changed. The tests of a drop that is not clear use equal run counts only (`tests/test_eval_drops.py:63`)
2. `evals/README.md:18` blocking: missing result. Criterion 22 and EVAL-B42 ask the page to explain why the result is scored and not the path. The paragraph only states that it is "often better to grade what the agent produced" and links a source. It gives a learner no reason (for example, that an agent may reach a right answer by calls the case's author did not foresee). The test checks only that the paragraph holds the word "path" and a link (`tests/test_eval_sample.py:68`)
3. `src/homespeaker/evaluation/scores.py:187` not blocking: a report in which every run raised (an outage or a refused key) is accepted like any other. With no score on the base branch and no must-pass case, `eval-accept` writes a score of 0 passed runs without a word. Later evaluations then give no case further runs and no drop can be found against it. A refusal or a warning for runs that raised would prevent this
4. `tests/test_eval_suites.py:33` not blocking: the tests of finding suites by name (also at lines 52, 75 and 83) carry `AEV-B22`, which is the behaviour about the instructions of `ask`. The behaviour they prove is AEV-B26, or EVAL-B37

## Examined


1. `src/homespeaker/evaluation/cases.py:156` a case file takes `suite` and `prompts`, both with defaults; `tests/test_eval_cases.py:121` covers a file with and without them
2. `src/homespeaker/evaluation/cases.py:138` `must_pass`, `covers` (one text) and `judge` (list of texts) have defaults; `tests/test_eval_cases.py:139` covers them
3. `src/homespeaker/cli.py:605` the suite argument defaults to `voice-agent`, which `evals/golden.yaml` names; a case of a suite without `runs` now runs 3 times
4. `src/homespeaker/cli.py:186` the named suite's cases are run; `tests/test_agent_evaluation.py:345`
5. `src/homespeaker/cli.py:183` an unknown name exits 2 and lists the suites; `tests/test_agent_evaluation.py:381`
6. `src/homespeaker/evaluation/report.py:122` the report fields were compared with `docs/specs/evaluation-report.spec.md`; the task text that the criterion calls "above" was not opened
7. `src/homespeaker/evaluation/runner.py:27` one `CODE` score per expectation, with an explanation when it failed; `tests/test_eval_report.py:261`
8. `src/homespeaker/evaluation/report.py:115` newer fields have defaults; `tests/test_eval_report.py:367` reads and compares an old report
9. `src/homespeaker/evaluation/runner.py:113` no run starts at the limit (default 2, set in `cli.py`), a stopped report says so and `scores.py` refuses it; `tests/test_agent_evaluation.py:949`
10. `src/homespeaker/evaluation/scores.py:230` `eval-accept` writes `evals/scores/<suite>.json` with the listed fields; `tests/test_eval_scores.py:103`
11. `src/homespeaker/evaluation/scores.py:187` only fingerprints, models, date, cost, reason, ids, must-pass marks and counts go into a score
12. `.github/workflows/ci.yml:40` CI runs `eval-check` on pull requests with full history and no secret; `cli.py` builds default settings without reading `.env`
13. `src/homespeaker/evaluation/merge_check.py:60` prompts, cases, tools and models are compared and the two commands named; `tests/test_eval_check.py:195`
14. `src/homespeaker/evaluation/merge_check.py:133` a must-pass case with a failed run fails and is named; `tests/test_eval_check.py:249`
15. `src/homespeaker/evaluation/drops.py:95` clear case and suite drops fail the check; the simulation is at `tests/test_eval_drops.py:93`; finding 1 is a drop wrongly counted as clear
16. `src/homespeaker/evaluation/merge_check.py:88` an unclear drop is printed and passes; `tests/test_eval_check.py:305`
17. `src/homespeaker/evaluation/merge_check.py:94` cases of one side are listed and left out of the drop; `tests/test_eval_check.py:318`
18. `src/homespeaker/evaluation/runner.py:120` 3 further runs below the share in the suite's local score file, all counted; `tests/test_agent_evaluation.py:896`
19. `src/homespeaker/evaluation/merge_check.py:90` a clear drop with a reason is printed with it and passes; `tests/test_eval_check.py:291`
20. `src/homespeaker/evaluation/scores.py:249` a failed must-pass case is refused before the reason is looked at; `tests/test_eval_scores.py:228`
21. `src/homespeaker/evaluation/merge_check.py:63` only the four measured things make a score stale; `tests/test_eval_check.py:234`
22. `evals/README.md:18` suite, several runs, must-pass and the check's limits are explained; the reason for judging the result is missing (finding 2) and one stated limit is untrue (finding 1)
23. `evals/README.md:239` steps from an edited prompt to a merged pull request; `tests/test_eval_sample.py:91`
24. `src/homespeaker/agent_evaluation.py:97` `misheard` adds the spoken lines and fingerprints them in an entry of their own; `tests/test_eval_check.py:217` shows only that suite going stale
