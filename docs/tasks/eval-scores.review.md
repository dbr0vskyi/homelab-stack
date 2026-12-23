# Review: eval-scores

## Findings

1. `evals/README.md:232` not blocking: "a suite drop ... spread over fewer than five cases, however big" is listed under what the check cannot see. It holds for the suite rule only: the case rule still fails a case that falls from at least 2 of 3 to at most 1 of 3. A learner can read it as saying that four cases going from 3 of 3 to 0 of 3 would pass. Say that such a drop is caught only case by case.
2. `src/homespeaker/evaluation/drops.py:91` not blocking: the suite's share is pooled over runs, and only the cases that did worse get 6 runs, so they weigh twice as much as the others. With 20 cases, five going from 3 of 3 to 4 of 6 count as a drop of 13.3 points and are clear (chance 1 in 32), although the mean of the cases' own shares fell 8.3 points. This follows the task's "share of passed runs", but neither `evals/README.md` nor the decision record tells the owner that "10 percentage points" is weighted this way.
3. `src/homespeaker/evaluation/runner.py:118` not blocking: the limit counts only runs that return tokens. A turn that fails after one or more model calls were paid for raises in `answer_function` and adds nothing, so an evaluation in which later calls keep failing can spend more than the limit. EVAL-B40 allows this for runs that state no tokens; the README's "once the runs made have cost 2 US dollars" does not say so.
4. `src/homespeaker/evaluation/merge_check.py:100` not blocking: when the score was taken with a `SPEAKER_LLM_MODEL` other than the default (set in `.env`), the two commands printed here write the same non-default model again, and `eval-accept` accepts it without a word, so the check keeps failing after they are followed. The message names `models (SPEAKER_LLM_MODEL)` but not that the override has to be removed first.

## Examined


1. `src/homespeaker/evaluation/cases.py:154` `suite` and `prompts` are optional on the case file, and a file with neither loads with `None` and an empty list; `tests/test_eval_cases.py` has a test for both forms
2. `src/homespeaker/evaluation/cases.py:138` `must_pass`, `covers` and `judge` have defaults, `judge` is a list of texts and `covers` one text; tested for a case with all three, with none and with the wrong shapes
3. `src/homespeaker/cli.py:605` the suite argument defaults to `voice-agent`, which `evals/golden.yaml` now names with a header only; its cases now run 3 times each
4. `src/homespeaker/cli.py:186` the suite of the given name is taken from those found in `evals/`; `tests/test_agent_evaluation.py` runs a named suite and shows that no other case runs
5. `src/homespeaker/cli.py:183` an unknown name exits 2 and lists every suite before any run; tested. Without an API key the missing key is reported first
6. `src/homespeaker/evaluation/report.py:110` the report, case, run, tool call and score models hold the fields of the shape in the task file; `tests/test_eval_report.py` reads them from the JSON
7. `src/homespeaker/evaluation/runner.py:27` each expectation gives one `CODE` score, with an explanation only when it failed; tested
8. `tests/test_eval_report.py:369` a report of the earlier shape is read with defaults for the new fields and compared
9. `src/homespeaker/evaluation/runner.py:113` no run starts once the counted cost reaches the limit, 2 by default; a stop is stated in both reports and `eval-accept` refuses such a report; see finding 3 on what is counted
10. `src/homespeaker/evaluation/scores.py:230` `eval-accept` writes `evals/scores/<suite>.json` from the suite's latest report with all the listed fields; tested against the whole file content
11. `src/homespeaker/evaluation/scores.py:56` the score models hold fingerprints, names, counts, date, cost and the written reason only; the test finds no question, answer or explanation in the file
12. `.github/workflows/ci.yml:40` CI runs `eval-check` on pull requests with the base branch fetched; the command takes default settings, reads no key and reads the base through git
13. `src/homespeaker/evaluation/merge_check.py:60` prompts, cases, tool definitions and models are compared and the failure names the suite and two commands; each of the four kinds of change is tested
14. `src/homespeaker/evaluation/merge_check.py:136` a must-pass case of the score with fewer passed than runs fails and is named; tested with a score written by hand
15. `tests/test_eval_drops.py:120` a seeded simulation of 500 comparisons of 20 cases at 95 percent asserts at most 5 percent clear drops; the case and suite rules in `drops.py` match the numbers of the task file
16. `src/homespeaker/evaluation/merge_check.py:89` a drop that is not clear is printed and does not fail; tested
17. `src/homespeaker/evaluation/merge_check.py:95` cases of one side are listed and left out of the drop counts; a whole suite that is gone fails as SCORE-B25 says; both tested
18. `src/homespeaker/evaluation/runner.py:126` a case below its accepted share gets 3 more runs once, and all runs count; tested
19. `src/homespeaker/evaluation/merge_check.py:91` a clear drop with a reason is printed with the reason and passes, and `eval-accept` writes the reason into the score; tested
20. `src/homespeaker/evaluation/scores.py:249` a failed must-pass case is refused before any reason is looked at, and nothing is written; tested with and without a reason
21. `tests/test_eval_check.py:234` reordered cases, a comment and files that are no suite leave the check passing without a new score
22. `evals/README.md:210` the page explains suites, result and not path, several runs, must-pass cases and what the check sees and misses, also a case that passes only sometimes; see finding 1
23. `evals/README.md:239` the steps go from a branch and an edited prompt through `eval`, `eval-accept` and `eval-check` to the merged pull request
24. `src/homespeaker/agent_evaluation.py:93` a suite that names `spoken-lines` is asked with the spoken lines and fingerprints them under that name, so only its score goes stale; tested for the check and for the report

## Earlier review

1. `src/homespeaker/evaluation/drops.py:89` not blocking: the suite's 10-point test pools all runs, so its result depends on how often each side ran a case. Example: the base holds 4 cases at 0 of 6 and 16 at 3 of 3; the new result holds those 4 at 0 of 3, 6 of the others at 3 of 6 and 10 at 3 of 3. Six cases fell by half (chance 1 in 64), yet the pooled share falls only from 48/72 to 48/78, 5 points, so the suite is not counted as clearly dropped. This follows the spec's "share of runs passed", but neither the spec nor `evals/README.md` says that unequal run counts can hide or create a suite drop
2. `src/homespeaker/cli.py:154` not blocking: the API key is checked before the suite's name, so `homespeaker eval nosuchsuite` without `ANTHROPIC_API_KEY` exits 2 naming the key and lists no suite, although criterion 5 and AEV-B27 state no such condition
3. `src/homespeaker/evaluation/scores.py:238` not blocking: `eval-accept` refuses a missing report, an unreadable one and one that is not of the suite, with exit code 2, but no behaviour of `evaluation-scores.spec.md` says so (SCORE-B20 names only the base branch and score files)
4. `docs/adr/merge-check-runs-no-model.adr.md:9` not blocking: "Current state" already describes CI running `homespeaker eval-check`, which is what the record's Context says is still to be decided and its Decision says "We will" build; the sentence is also hard to read, with the merge check inserted in the middle of the list of CI's commands
