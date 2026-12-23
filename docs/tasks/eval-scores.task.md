# One case format, one score report and a merge check for every prompt

The repository has seven prompts. Two of them are measured, each in a format of its own, and nothing stops a pull request that makes one worse. This task turns `src/homespeaker/evaluation/` into the shared base: suites of cases, a report that a person, a judge and Phoenix can read, and a check in CI that needs no key. The cases of the smart agent follow in a task of their own (`smart-agent-suites`), so nothing in `src/homespeaker/brain/` changes here.

A **suite** is a case file with a name. This task has two suites. `voice-agent` is `evals/golden.yaml`. `misheard` is `evals/misheard.yaml`, whose cases are asked with the instruction lines of a spoken question (`src/homespeaker/spoken_lines.py`), which are part of what its score is taken for. The suites replace the options `--cases` and `--spoken` of `homespeaker eval`.

Chosen, each with a decision record where the reasons matter later:

- **The merge check runs no model.** Evaluations run on the owner's computer, where the key is. An accepted result is committed as a small score file, and CI only checks that the file belongs to the prompts, models, tools and cases of the pull request and that it is good enough. So no key is stored in GitHub, where a public repository's workflows would have to be guarded against leaking it, and CI costs nothing. The price: whoever has write access could write a false score file. For one owner that is acceptable, and the record says so.
- **Several runs, and only clear drops block.** The same prompt gives different answers from run to run. A check that blocks at any lower number would block good changes and be ignored soon.
- **Must-pass cases** are the exception: safety and honesty, where one failure in several runs is one too many.
- **Code checks and a model's judgement stay apart.** A judge is built beside this task, in files of its own (`evaluation/judge*.py`). It reads a saved report and adds its scores to it. Its scores never decide the merge check.

The report's shape is agreed with the threads that build the judge and the prompt versions. Its names follow Phoenix's evaluations:

- a report: `suite`, `prompts` (a mapping from a prompt's name to the SHA-256 of its text), the models, the cases
- a case result: `must_pass`, `covers`, `judge` (notes for the judge, copied from the case), its runs
- a run: `question`, `earlier`, `asked_at` (the local date and time the agent was told, or null), `answer`, `tool_calls` with `name`, `arguments` and `result` (all that the model saw, or null when not known), `scores`
- a score: `name`, `annotator_kind` (`CODE`, `LLM` or `HUMAN`), `score` from 0 to 1 or null for "cannot tell", `label`, `explanation`, `metadata` (text to text, empty by default)

Starting points, to be verified and not decisions:

- `homespeaker.prompts.load(name)` with `text`, `version` and `fingerprint` is being built on branch `claude/project-thread-8ls9ss`. Use it when it is on main. Until then compute the same SHA-256 of the UTF-8 text in one small function that it can replace.
- `EVAL-B16` says that a case passes only when every run passes. That can stay as the meaning of "passed", beside the share of runs that the check compares.
- CI checks out one commit. To compare with the score file of the base branch it needs that branch too.
- With few cases, a test on the whole suite rarely finds a small drop. The docs should say what the check can and cannot see.

Out of scope: the smart agent's cases, the judge itself, uploading to Phoenix, `homespeaker case-eval`, and any change to the question or expectations of a case in `evals/golden.yaml` or `evals/misheard.yaml`. A header above the cases is allowed.

Tests never touch the network. The repository is public: score files hold no answer, question, error text or name, and reports stay ignored by git. The owner is learning evals and Python, so the README explains the practice behind each part in a few sentences, with a link to its source, and the code stays plain.

Where the criteria come from: the owner agreed on 2026-12-23 to one case format and report for all prompts, to several runs of each case, to a merge check that blocks only on clear drops and must-pass cases, and asked for standards to be followed and explained. The rest (the spending limit, scores as committed files, no key in GitHub, accepting a drop with a reason, the numbers) was decided by Claude under the owner's standing instruction to decide and record. The report names these as decisions to confirm.

The numbers of "clear", to be used as they are unless a simulation shows a false alarm above criterion 15's limit:

- A suite's cases run 3 times each unless the case says otherwise.
- A case that passes a smaller share of its runs than its accepted score is run 3 more times. It has clearly dropped when its accepted share was at least 2 of 3 and at most 2 of its 6 runs pass now.
- A suite has clearly dropped when its share of passed runs, over the cases that both sides have, is at least 10 percentage points lower and a one-sided permutation test over the cases gives a chance below 5 percent.

Acceptance criteria:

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
