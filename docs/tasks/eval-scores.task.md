# One case format, one score report and a merge check for every prompt

The repository has seven prompts. Two of them are measured, each in a format of its own, and nothing stops a pull request that makes one worse. This task turns `src/homespeaker/evaluation/` into the shared base: suites of cases, a report that a person, a judge and Phoenix can read, and a check in CI that needs no key. The cases of the smart agent follow in a task of their own (`smart-agent-suites`), so nothing in `src/homespeaker/brain/` changes here.

A **suite** is a case file with a name. This task has one suite, `voice-agent`, which is `evals/golden.yaml`.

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

Out of scope: the smart agent's cases, the judge itself, uploading to Phoenix, `homespeaker case-eval`, and any change to a golden case's question or expectations. A header above the cases is allowed.

Tests never touch the network. The repository is public: score files hold no answer, question, error text or name, and reports stay ignored by git. The owner is learning evals and Python, so the README explains the practice behind each part in a few sentences, with a link to its source, and the code stays plain.

Acceptance criteria:

1. A case file can name its suite and its prompts, and a case can have `must_pass`, `covers` and `judge`. A file without them loads as before.
2. `homespeaker eval` runs the voice agent's suite as today, and `homespeaker eval <suite>` runs the one named. An unknown name exits with code 2 and lists the suites.
3. The JSON report has the shape above. Each code check of a run is a score of kind `CODE`, with an explanation when it failed. A report written before this change can still be read and compared.
4. `homespeaker eval` stops before a run would take its counted cost over a limit in dollars, which an option sets and which has a default. It then says so, and its result cannot be accepted.
5. One command accepts the last report of a suite as its score: it writes `evals/scores/<suite>.json` with the fingerprints of the prompts, the cases and the tool definitions, the models, the date, the cost and, for each case, its id, whether it is must-pass, and how many of its runs passed. It holds no question, answer, error text or explanation.
6. A command without a key, a model call or a request compares the committed score files with the repository and with the score files of a base branch. CI runs it on every pull request, and it can be run locally.
7. It fails, naming the suite and the command to run, when a prompt, a model's default, a tool definition or a case of a suite has changed since its score was taken.
8. It fails when a must-pass case failed any run, naming the case.
9. It fails on a clear drop against the base branch and passes on a small one. The spec defines "clear" for one case and for the whole suite, with numbers and the chance of a false alarm when nothing has changed. Cases that only one side has are listed and not counted as a drop.
10. When a case looks worse than its accepted score, `homespeaker eval` runs that case again a few more times before it is reported as a clear drop, and all its runs count.
11. A clear drop that the owner wants anyway can be accepted with a written reason. The reason stands in the score file, and the check prints it. A failed must-pass case cannot be accepted this way.
12. A pull request that touches no prompt, model, tool definition or case needs no new score.
13. `evals/README.md` explains for a learner: what a suite is, why the result is scored and not the path, why cases run several times, the difference between must-pass and other cases, what the merge check can and cannot see, and how to go from an edited prompt to a merged pull request, step by step.
