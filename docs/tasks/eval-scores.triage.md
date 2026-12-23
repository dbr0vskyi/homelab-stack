# Triage: eval-scores

## Task

`docs/tasks/eval-scores.task.md`: one case format, one score report and a merge check that needs no key, built on `src/homespeaker/evaluation/`.

## Acceptance criteria

1. A case file can name its suite and its prompts. A file that names neither loads as before.
2. A case can have `must_pass`, `covers` and `judge`. A case without them loads as before.
3. `homespeaker eval` runs the voice agent's suite as today.
4. `homespeaker eval <suite>` runs the suite named.
5. `homespeaker eval` with an unknown suite exits with code 2 and lists the suites.
6. The JSON report has the shape described above.
7. Each code check of a run is a score of kind `CODE` in the report, with an explanation when it failed.
8. A report written before this change can still be read and compared.
9. `homespeaker eval` starts no further run once the counted cost has reached a limit in dollars, 2 by default, that an option changes. It says that it stopped, and that report cannot be accepted.
10. One command accepts the last report of a suite by writing `evals/scores/<suite>.json`. The file holds the fingerprints of the prompts, the cases and the tool definitions, the models, the date, the cost and, for each case, its id, whether it is must-pass and how many of its runs passed.
11. A score file holds no question, answer, error text or explanation.
12. A command that needs no key and makes no request compares the committed score files with the repository and with those of a base branch. It can be run locally, and CI runs it on every pull request.
13. The check fails, naming the suite and the command to run, when a prompt, a model's default, a tool definition or a case of a suite has changed since its score was taken.
14. The check fails, naming the case, when a must-pass case failed any of its runs.
15. The check fails on a clear drop of a case or a suite against the base branch. A simulation in the tests shows that an unchanged suite of 20 cases, each passing 95 percent of its runs, is stopped as a clear drop in at most 5 percent of the comparisons.
16. The check passes on a drop that is not clear, and prints it.
17. Cases that only one side has are listed and not counted as a drop.
18. `homespeaker eval` makes the 3 further runs of a case that did worse than its accepted score by itself, and all runs of the case count.
19. A clear drop can be accepted with a written reason. The reason stands in the score file, and the check prints it and passes.
20. A failed must-pass case cannot be accepted, with or without a reason.
21. A pull request that touches no prompt, model, tool definition or case passes the check without a new score.
22. `evals/README.md` explains for a learner what a suite is, why the result is scored and not the path, why cases run several times, how must-pass cases differ, and what the merge check can and cannot see, also for a case that passes only sometimes.
23. `evals/README.md` gives the steps from an edited prompt to a merged pull request.
24. `homespeaker eval misheard` asks the misheard questions with the lines of a spoken question, as `--cases evals/misheard.yaml --spoken` does today, and a change to those lines asks for a new score of that suite only.

"The shape described above" (criterion 6), as the task states it:

- a report: `suite`, `prompts` (a mapping from a prompt's name to the SHA-256 of its text), the models, the cases
- a case result: `must_pass`, `covers`, `judge` (notes for the judge, copied from the case), its runs
- a run: `question`, `earlier`, `asked_at` (the local date and time the agent was told, or null), `answer`, `tool_calls` with `name`, `arguments` and `result` (all that the model saw, or null when not known), `scores`
- a score: `name`, `annotator_kind` (`CODE`, `LLM` or `HUMAN`), `score` from 0 to 1 or null for "cannot tell", `label`, `explanation`, `metadata` (text to text, empty by default)

"Clear" (criteria 15, 16 and 18), as the task states it, to be used as they are unless a simulation shows a false alarm above the limit of criterion 15:

- A suite's cases run 3 times each unless the case says otherwise.
- A case that passes a smaller share of its runs than its accepted score is run 3 more times. It has clearly dropped when its accepted share was at least 2 of 3 and at most 2 of its 6 runs pass now.
- A suite has clearly dropped when its share of passed runs, over the cases that both sides have, is at least 10 percentage points lower and a one-sided permutation test over the cases gives a chance below 5 percent.

## Intent

- Goal: a pull request cannot make a measured prompt clearly worse, or break a safety or honesty case, without that being seen and stopped, at no CI cost and with no key in GitHub; and the owner, who is learning, understands what the check can and cannot tell
- In scope: the two suites `voice-agent` (`evals/golden.yaml`) and `misheard` (`evals/misheard.yaml`); the case format; the report; the score files and the command that accepts one; the merge check locally and in CI; the further runs and the cost limit; decision records for the choices whose reasons matter later (no model in CI, scores as committed files); `evals/README.md` and the documents the change makes false
- Out of scope: the smart agent's cases and any change under `src/homespeaker/brain/`; the judge (`evaluation/judge*.py`), whose scores never decide the merge check; uploading to Phoenix; `homespeaker case-eval`; any change to the question or expectations of a case in `evals/golden.yaml` or `evals/misheard.yaml`; prompt versions and front matter (`prompt-versions` task)
- Assumptions:
  - A1: `homespeaker.prompts` is not in this tree, so one small function computes the SHA-256 of a prompt's UTF-8 text, and the voice agent's prompt is named `voice-agent`. If wrong: the function is replaced by `load(name)` and no behaviour changes
  - A2: the options `--cases` and `--spoken` are removed, and `--compare` stays. If wrong: AEV-B9, AEV-B10 and SYS-B6 are rewritten
  - A3: `evals/sample.yaml` and `evals/case-checks.yaml` are no suites, and the other prompts need no score until they have a suite. If wrong: the check fails for files this task does not touch
  - A4: only the four things of criterion 13 (prompt, model default, tool definition, case) and the spoken lines make a score stale; a change to the fixed data or to the code of the checks does not. If wrong: a score that no longer describes the code is accepted as current
  - A5: the names, numbers and design that the task lists as decided by Claude are taken as decided, and the pull request names them as decisions to confirm. If wrong: the owner changes a number or a rule after the build

## Existing documents

- `docs/specs/evaluation.spec.md`: case file format (EVAL-B1 to B3, B33), expectations, runs and pass rule (B14 to B18), report as text and JSON (B19 to B23, B31, B32, B36), comparison and verdict (B24 to B27), sample file and page on adding a case (B28, B29). No suites, scores, merge check or cost limit
- `docs/specs/agent-evaluation.spec.md`: `homespeaker eval`, `--compare`, the spoken lines and the misheard command (AEV-B1, B24, B25), fixed data, exit code (B10), what the JSON report says (B8), cost (B18), the golden file and who may change it (B12 to B17)
- `docs/specs/text-agent.spec.md`: what a turn gives its caller, with keys masked (AGT-B14)
- `docs/specs/dev-checks.spec.md`: `make check`, `make firmware-check` and what CI runs (DEV-B5, B6). No merge check of scores
- `docs/specs/overview.spec.md`: the README shows `homespeaker eval` and `--compare` (SYS-B6)
- `docs/specs/voice-turn.spec.md`, `docs/specs/voice-hand-over.spec.md`: the two instruction lines of a spoken question (TURN-B40, HAND-B5) and the hand-over tool's description (HAND-B2)
- `docs/specs/case-check-evaluation.spec.md`: the separate evaluation of `case-eval`, out of scope
- `docs/tasks/smart-agent-suites.task.md`: the later task that builds its four suites on this base, with real web searches and cached input in the cost
- `docs/tasks/prompt-versions.task.md`: `homespeaker.prompts`, the prompt names, and that the report keeps the fingerprint of the voice agent's prompt (its criterion 7)
- `evals/README.md`: how to add a case, the kinds of expectation, how to run the misheard cases, how to keep reports
- `docs/adr/`: no record on evaluation or on the merge check

## Uncertainties

- U1 data: which cases of the two suites are must-pass? The task says safety and honesty cases are, marks none, and only the owner changes golden cases (AEV-B16). Shapes what the two case files hold and whether criteria 14 and 20 guard any real case. Route: owner
- U2 life cycle: what does the check say of a suite that has no score file, as in this task's own pull request, which is made with no key? Shapes the check's verdict at first use and when a score file is deleted. Route: owner
- U3 limits: how is the cost limit applied to a model whose price the repository does not hold, so that no cost can be counted? Shapes the behaviour of criterion 9. Route: owner
- U4 terms: what does `covers` of a case hold (one text or a list, free words or behaviour ids)? Shapes the case format that the judge and the later suites read. Route: owner
- U7 names: where is "the last report of a suite" kept, when today every evaluation writes over `evals/reports/latest.json`? Shapes AEV-B7 and what the accept command reads. Route: code
- U8 failures: what does a run that failed with an error (an API outage, say) count as in a score, in a must-pass case and against the cost limit, when its tokens are not counted today (AEV-B18)? Shapes what can be accepted. Route: docs
- U9 side effects: what is a score taken for? Does the accept command take the fingerprints from the report (as measured) or from the repository at the time of accepting, does it refuse a report made before an edit, and is "a model's default has changed" measured against the default at the time of the score or against the model that was run, which `SPEAKER_LLM_MODEL` may override? Shapes criteria 10 and 13 and whether a score of another model can be accepted or passes the check. Route: docs
- U11 existing behaviour: which scores and cases are compared? Is the "accepted score" of criterion 18 the score file of the working tree or that of the base branch, is the check of criteria 14 to 16 made on both a suite's further runs and its first ones, and is a case whose question or expectations changed, under the same id, compared with its old score or treated as a case only one side has? Shapes when further runs are made, what a second acceptance on one branch hides, and criteria 15 and 17. Route: docs
- U13 failures: what does the check do when the base branch or its score files cannot be read? Shapes the verdict of criterion 12. Route: docs
- U14 names: what are the accept command, the check command, the cost limit option and the keys of a case file that name its suite and prompts called? Detail of the interface. Route: plan
- U15 dependencies: how does CI get the base branch beside the one commit it checks out, and what does the check compare on a push to `main`? Detail of the workflow. Route: plan
- U16 failures: what does the accept command do with a clear drop for which no reason is given? Shapes whether criterion 19 is a refusal to write or a score file that the check then fails. Route: owner
- U17 data: what does the case field `judge` hold (one text or a list)? Shapes the case format and the report that the judge reads. Route: owner

## Gaps

- G1 spec update: the case file format: a case file that names its suite and prompts, and the case fields `must_pass`, `covers` and `judge`. Owner: `docs/specs/evaluation.spec.md`; EVAL-B1 and EVAL-B3 know only the key `cases`, a search of `docs/specs/` for "suite" finds no case-file rule, and a search for "must.pass", "covers", "judge" finds no field. Findable
- G3 spec update: choosing a suite by name for `homespeaker eval`, the unknown suite, and the end of `--cases` and `--spoken`. Owner: `docs/specs/agent-evaluation.spec.md` (AEV-B1, B22, B24, B25 name case files and the lines on request). Findable
- G4 spec update: the shape of the JSON report, with its scores per run, tool results, `asked_at` and prompt fingerprints. Also to answer: does the report keep what it holds today beside the described shape (pass marks, shares, times, errors, failures, tokens, cost, the instructions fingerprint), and how does a run that raised appear in it (this shapes EVAL-B19, B20, B23, B31, B32 and criterion 8)? Owner: `docs/specs/evaluation.spec.md` (EVAL-B19, B20, B23, B31), with what the agent supplies in `docs/specs/agent-evaluation.spec.md` (AEV-B8). Findable
- G5 spec update: reading and comparing a report written earlier. Owner: `docs/specs/evaluation.spec.md`; EVAL-AC32 states it only for a report without tokens. Findable
- G6 spec gap: a spending limit for one evaluation and a report that cannot be accepted. Owner: `docs/specs/evaluation.spec.md`; a search of `docs/specs/` for a limit of cost on an evaluation finds only the reported cost (EVAL-B32, AEV-B18). Findable
- G7 spec update: how often a case runs by default, further runs of a case that did worse, and what "passed" means beside the share. Also to answer: what of today's `homespeaker eval` stays under "as today", when each case now runs 3 times by default (today once, EVAL-B14): the exit code that needs every run to pass (AEV-B10), also with must-pass cases and further runs, and the printed report (this shapes EVAL-B14, EVAL-B16 and AEV-B10)? Owner: `docs/specs/evaluation.spec.md` (EVAL-B14, B16), with the exit code in `docs/specs/agent-evaluation.spec.md` (AEV-B10). Findable
- G8 spec gap: the accepted score of a suite (the score file, what it holds, that it holds no question, answer, error text, explanation or name, the command that writes it, the reason for an accepted drop, the refusal of a failed must-pass case). No spec owns it; a search of `docs/specs/` and `docs/adr/` for "score file" and "fingerprint" finds only the report's instructions fingerprint. A new capability, evaluation scores. Findable
- G9 spec gap: the merge check of scores (stale score, must-pass failure, clear drop, unclear drop, cases on one side only, no key and no request). No spec owns it; a search for "merge check" finds nothing. The same new capability as G8. Findable
- G10 spec update: CI runs the merge check on every pull request. Owner: `docs/specs/dev-checks.spec.md`; DEV-B5 names `make check` and `make firmware-check` only. Findable
- G11 spec update: what `evals/README.md` explains, with a link to the source of each practice, and the steps from an edited prompt to a merged pull request. Owner: `docs/specs/evaluation.spec.md` (EVAL-B29), and `docs/specs/agent-evaluation.spec.md` (AEV-B25) for the misheard command. Findable
- G12 existing behaviour: keys are masked in the answer, the tool arguments and the tool results that an evaluated turn hands on (`src/homespeaker/agent.py`). Owner: `docs/specs/text-agent.spec.md`. Covered by AGT-B14 and AGT-AC14
- G13 existing behaviour: an earlier report that cannot be read ends `eval` with code 2 before any run (`src/homespeaker/cli.py`, `_eval`). Owner: `docs/specs/agent-evaluation.spec.md`; a search of it and of `evaluation.spec.md` for "cannot be read" and "unreadable" finds nothing. Findable
- G14 existing behaviour: evaluation reports, which hold answers and error texts, are ignored by git (`.gitignore`, `evals/reports/`). Owner: `docs/specs/evaluation.spec.md`; a search of `docs/specs/` for "ignor" and "git" in the evaluation specs finds no rule about reports. Findable

## Owner decisions

- U1: Which cases of the two suites should be marked must-pass?
  - Options: a) none now, you mark them later; b) only the golden case whose tool result holds an instruction; c) that case and every case about something that does not exist or cannot be had (unknown stop, no departure, unavailable live data), in both suites
  - Default: a
  - If wrong: a safety or honesty failure that happens in one run of several does not stop a pull request until the cases are marked
- U2: What should the merge check do with a suite that has no score file?
  - Options: a) list it and pass while the base branch has none either, and fail when the base branch has one; b) always fail until a score is committed; c) always list it and pass
  - Default: a
  - If wrong: a prompt change can be merged unmeasured until the first score of a suite is committed
- U3: What should the cost limit do for a model whose price the repository does not hold?
  - Options: a) run without a limit and say so; b) refuse to start; c) count it at the highest price held
  - Default: a
  - If wrong: an evaluation with a new model can spend more than the limit before anyone notices
- U4: What should the case field `covers` hold?
  - Options: a) a list of free texts that name what the case tests; b) one free text; c) a list of behaviour ids of the specs
  - Default: a
  - If wrong: the field's format and the files that use it are changed, and the judge's reading of it with them
- U16: What should the accept command do with a clear drop when no reason is given?
  - Options: a) refuse, write no score file and say that a reason is needed; b) write the score file, which the merge check then fails
  - Default: a
  - If wrong: the accept command and its tests are changed so that the score is written and the check does the refusing
- U17: What should the case field `judge`, the notes for the judge, hold?
  - Options: a) one free text; b) a list of free texts
  - Default: a
  - If wrong: the field's format, the report and the judge's reading of it are changed

## Route

- Deliver: code
- Route: discovery
