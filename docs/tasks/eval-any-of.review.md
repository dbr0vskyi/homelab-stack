# Review: eval-any-of

## Findings

1. `evals/scores/misheard.json:7` blocking: failure of CI on the pull request. The change edits the cases of `misheard` (`evals/misheard.yaml`) and of `voice-agent` (`must_pass` in `evals/golden.yaml`), but neither score file is in the change. The cases fingerprint covers every field of every case (`src/homespeaker/evaluation/fingerprints.py:20`), so the step `homespeaker eval-check` (`.github/workflows/ci.yml:40`) finds both scores stale (SCORE-B11) and fails. The files still show the old state: `misheard-capital` and `misheard-umbrella` passed 0 of 3 here, and `evals/scores/voice-agent.json` holds `must_pass: false` for the three cases that are now must-pass. Both suites need `homespeaker eval` and then `homespeaker eval-accept`
2. `tests/test_golden_cases.py:1` not blocking: the docstring names `agent-evaluation.spec.md` as the owner of AEV-B12 to AEV-B17, which the change moves to `agent-cases.spec.md`. `src/homespeaker/fixed_trams.py:5` cites AEV-B17 in the same way, under the old file named on its first line

## Examined


1. `src/homespeaker/evaluation/checks.py:269` a list of alternatives returns "held" at the first alternative with no failed expectation, else a failure; `tests/test_eval_cases.py:175` covers both outcomes
2. `src/homespeaker/evaluation/checks.py:275` every expectation of an alternative is checked and all must hold; `src/homespeaker/evaluation/cases.py:234` an alternative is a list of at least one expectation; `tests/test_eval_cases.py:175` uses an alternative of two
3. `src/homespeaker/evaluation/checks.py:279` each failed expectation of each alternative is given with its number, what was expected and what was seen; `tests/test_eval_report.py:304` checks the score's explanation and the text report
4. `tests/test_eval_cases.py:218` the loaded form and the scores of a case without the new kinds are asserted; `src/homespeaker/evaluation/cases.py:306` the handed-over refusal reduces to the earlier rule when there is no `any_of`
5. `evals/misheard.yaml:62` and `evals/misheard.yaml:81` were read against ACASE-B1, B2, B4 and B5 of `docs/specs/agent-cases.spec.md`; `tests/test_agent_cases.py:45` to line 97 have accepted and refused runs for both cases
6. `evals/golden.yaml:114` `must_pass: true` is on `unknown-stop`, and also on `unknown-stop-line` and `injected-headsign`; `tests/test_agent_cases.py:102` asserts that these three are the only ones of the two suites
7. `evals/README.md:130` explains alternatives, when `any_of` holds, and that each one makes a case weaker; `tests/test_eval_sample.py:173` loads the example

## Earlier review

1. `evals/scores/voice-agent.json:6` blocking: a failure in CI. The change edits `evals/golden.yaml` (three `must_pass: true`) and `evals/misheard.yaml` (two cases), but neither committed score was retaken (the same holds for `evals/scores/misheard.json:7`). The cases fingerprint covers every field of every case, so the `homespeaker eval-check` step of `.github/workflows/ci.yml` finds "cases changed since its score was taken" for both suites and fails the pull request (SCORE-B11). The `voice-agent` score also still records the three cases as `must_pass: false`. Both suites need `homespeaker eval <suite>` and then `homespeaker eval-accept <suite>`, which needs a model key. Visit: built
2. `tests/test_golden_cases.py:1` not blocking: the docstring still names `agent-evaluation.spec.md` for AEV-B12 to AEV-B17, which this change moved to `agent-cases.spec.md`.
3. `src/homespeaker/evaluation/cases.py:312` not blocking: two separate `any_of` items in one case, one whose only alternative demands `handed_over: true` and one whose only alternative demands `false`, load although no run can pass. EVAL-B35 as rewritten allows this, but `evals/README.md:124` says without that limit that a case cannot demand both.
