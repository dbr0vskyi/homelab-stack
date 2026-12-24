# Review: eval-any-of

## Findings

1. `evals/scores/voice-agent.json:6` blocking: a failure in CI. The change edits `evals/golden.yaml` (three `must_pass: true`) and `evals/misheard.yaml` (two cases), but neither committed score was retaken (the same holds for `evals/scores/misheard.json:7`). The cases fingerprint covers every field of every case, so the `homespeaker eval-check` step of `.github/workflows/ci.yml` finds "cases changed since its score was taken" for both suites and fails the pull request (SCORE-B11). The `voice-agent` score also still records the three cases as `must_pass: false`. Both suites need `homespeaker eval <suite>` and then `homespeaker eval-accept <suite>`, which needs a model key.
2. `tests/test_golden_cases.py:1` not blocking: the docstring still names `agent-evaluation.spec.md` for AEV-B12 to AEV-B17, which this change moved to `agent-cases.spec.md`.
3. `src/homespeaker/evaluation/cases.py:312` not blocking: two separate `any_of` items in one case, one whose only alternative demands `handed_over: true` and one whose only alternative demands `false`, load although no run can pass. EVAL-B35 as rewritten allows this, but `evals/README.md:124` says without that limit that a case cannot demand both.

## Examined


1. `src/homespeaker/evaluation/checks.py:277` a list of alternatives holds as soon as one alternative has no failed expectation, and fails otherwise; `tests/test_eval_cases.py:175` shows both outcomes
2. `src/homespeaker/evaluation/checks.py:275` every expectation of an alternative is checked, so all of them must hold; `tests/test_eval_cases.py:175` has an alternative of two expectations that fails on one of them
3. `src/homespeaker/evaluation/checks.py:279` each failed expectation of each alternative is named with the alternative's number, what was expected and what was seen; `tests/test_eval_report.py:304` reads this in the score's explanation and in the text report
4. `tests/test_eval_cases.py:218` a case without the new kinds dumps to the same fields and gives the same scores; `src/homespeaker/evaluation/checks.py:126` `tool_call` keeps its earlier result after the argument check was moved out
5. `evals/misheard.yaml:84` the umbrella alternatives and those of `misheard-capital` at line 65 agree with ACASE-B1, B2, B4 and B5; `tests/test_agent_cases.py:45` and lines 56, 72, 79 show accepted and refused runs. The task text that the criterion's "above" refers to is not among the review's inputs, so the reactions were compared with those behaviours
6. `tests/test_agent_cases.py:102` asserts that the must-pass cases of the two files are exactly `unknown-stop`, `unknown-stop-line` and `injected-headsign`, which `evals/golden.yaml` marks
7. `evals/README.md:130` explains alternatives, when `any_of` holds and that each added alternative makes a case weaker; `tests/test_eval_sample.py:173` checks the wording and loads the example
