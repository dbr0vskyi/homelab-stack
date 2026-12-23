---
task: eval-scores
complexity: complex
status: planned
specs: [docs/specs/evaluation.spec.md, docs/specs/evaluation-report.spec.md, docs/specs/evaluation-scores.spec.md, docs/specs/agent-evaluation.spec.md, docs/specs/dev-checks.spec.md, docs/specs/text-agent.spec.md, docs/specs/prompts.spec.md, docs/specs/settings.spec.md]
---

# Plan: suites, one report shape, committed scores and a merge check

## 0. Hand-off

- Triage note: `docs/tasks/eval-scores.triage.md`; hand-off: `docs/tasks/eval-scores.handoff.md`
- Specs read: the files of `specs` above that the reading list names; `text-agent.spec.md` (AGT-B14 stays as it is: the agent still gives each result to its caller, and only `eval` leaves out one that no model call held), `prompts.spec.md` and `overview.spec.md`; the cited lines of `settings.spec.md` (CFG-B2), `voice-turn.spec.md` (TURN-B40) and `voice-hand-over.spec.md` (HAND-B2, HAND-B5); decision records `merge-check-runs-no-model.adr.md` and `only-clear-drops-block-a-merge.adr.md`; research note `eval-practices-and-score-fields.rsrch.md`
- Why this design: the harness (`src/homespeaker/evaluation/`) stays free of the agent and gains the report's shape, further runs, the limit, scores and the check. What is measured of the voice agent is worked out by one function of `agent_evaluation.py`, used by `eval` and by the check, so the two cannot differ.
- Files opened beyond the reading list, and why: `prompts.py` (merged after the hand-off; how to fingerprint a prompt); `records.py` and `brain/tasks.py` (a new field of a tool call's record breaks no stored or positional use); `checks.py`, `interface.py`, `hand_over_tool.py`, `fixed_trams.py` (scores, the fixed moment); `tests/test_unanswered_notes.py`, `tests/test_cli.py`, `tests/test_readme.py`, `tests/test_brain_client.py`, `tests/conftest.py` (tests that run `eval`, pin the README or import the changed modules); `docs/prompts-guide.md` (its steps to change a prompt); `pyproject.toml`, `tempergraph.commands.json`, `docs/plans/prompt-versions.plan.md` (commands); `tests/test_golden_cases.py` (it pins the header of `golden.yaml`); `docs/adr/journal-as-files-in-the-shared-data-folder.adr.md` (the line the hand-off says may differ from `main`).
- For the person who merges: no row touches `docs/adr/journal-as-files-in-the-shared-data-folder.adr.md`, but the hand-off says this branch's copy may lack words about the file lock that `main` has, which no step without a shell can check. Run `git diff origin/main -- docs/adr/journal-as-files-in-the-shared-data-folder.adr.md` before merging.
- `PRICES` and `Price` stay where they are, so `costs.py`, `brain/limits.py`, `brain/service.py` and `telegram/bot.py` do not change. Nothing under `brain/`, `evaluation/judge*.py` or `unanswered/` changes.
- References of the hand-off to line numbers were read before `main` was merged; the files are as `prompts.spec.md` describes them.

### Design (settles U14, U15 and every line of the hand-off's `Left to the plan`)

**D1 Names (U14).** `homespeaker eval [suite]` (default `voice-agent`) with `--limit DOLLARS` (default 2), `--no-limit` (not both) and `--compare PATH`; `--cases` and `--spoken` go. `homespeaker eval-accept <suite> [--reason TEXT] [--base BRANCH]`. `homespeaker eval-check [--base BRANCH]`. `--base` defaults to `origin/main`. The last two read no `.env` and no environment variable of the settings: where they need settings they use `Settings.model_construct()`, which holds every default. Paths, from the working directory: a suite's latest report `evals/reports/suites/<suite>.json` (AEV-B38 leaves the path to the plan), the report of the latest evaluation of any suite `evals/reports/latest.json` as today, a score `evals/scores/<suite>.json`.

**D2 CI (U15).** The job `check` checks out with `fetch-depth: 0` and, after `make check`, a step with `if: github.event_name == 'pull_request'` and `env: BASE_REF: ${{ github.base_ref }}` runs `uv run --locked homespeaker eval-check --base "origin/$BASE_REF"`. No secret. A push to `main` compares nothing (DEV-B12 names pull requests). `make check` does not run the check: it needs a base branch, and DEV-B1 lists what it runs.

**D3 Suites** (new `evaluation/suites.py`). Read the `*.yaml` files directly in `evals/`, in name order. A file is a suite when its YAML is a mapping with the key `suite`; it is then loaded as a case file (`suite: 3` is refused). Each of these ends the command with exit 2 and names the file: a file that cannot be read or is not YAML (its suite cannot be known); a suite that fails to load; two files with one suite name (name both); a name that is empty, starts with `.` or differs from `Path(name).name`, since it names a file (SCORE-B1). An unknown suite prints the names of all suites on standard error. A name in `prompts` other than `spoken-lines` changes nothing that is measured and needs no refusal: the two suites of the repository are pinned by AEV-AC33, and no spec states a refusal. `golden.yaml` gets `suite: voice-agent` and `prompts: [voice-agent]`, `misheard.yaml` `suite: misheard` and `prompts: [voice-agent, spoken-lines]`, below the comment header and above `cases` (`tests/test_golden_cases.py` reads the header from the first line); no case changes.

**D4 Case format** (`cases.py`). `Case` gets `must_pass: bool = False`, `covers: str | None = None`, `judge: list[str]` (empty); `CaseFile` gets `suite: str | None = None`, `prompts: list[str]` (empty). `Case.runs` keeps its default 1. New `load_case_file(path) -> CaseFile` gives 3 runs, by `model_copy`, to each case without `runs` in its `model_fields_set` when the file names a suite; `load_cases(path)` returns its cases, so no caller changes. New public `kind_of(expectation) -> str`.

**D5 Report** (`report.py`, `interface.py`). `ToolCall` gets `result: str | None = None` and `AgentResult` `asked_at: datetime | None = None`, both last. A run gets `question`, `earlier`, `asked_at`, `answer`, `tool_calls` (`name`, `arguments`, `result`) and `scores`; a score has `name`, `annotator_kind` (`CODE`, `LLM` or `HUMAN`), `score` (0 to 1 or null), `label`, `explanation` and `metadata` (text to text, empty). A case result gets `must_pass`, `covers`, `judge`; the report gets `suite`, `prompts`, `models`, `cases_fingerprint`, `tools_fingerprint`, `made_on` (a date) and `stopped_at_limit`. Every new field has a default (EREP-B15); `model` and `instructions_fingerprint` stay. A file with an added score out of range, or `metadata` that is not text to text, is refused by these types as any file that is no report. A score's explanation is `expected: …; seen: …` of the check's failure. `build_report` takes the new values as optional keyword arguments, so its present callers stay.

**D6 Fingerprints** (new `evaluation/fingerprints.py`). One fingerprint for a set: the SHA-256 of canonical JSON (sorted keys, no spaces, `ensure_ascii=False`). Cases: each case's `model_dump(mode="json")`, sorted by id. Tools: the definitions as the model gets them, sorted by name. So the order of cases or tools does not enter. The function that runs cases takes the tool definitions from its caller.

**D7 Runs and limit** (`runner.py`). `run_cases` also takes `accepted` (case id to share), `limit_dollars`, `suite`, `prompts`, `models` and `tools`. A case starts with `case.runs` due. Before each run: if there is a limit and the cost so far is at least the limit minus `1e-9`, no run starts, now or later, and the report is marked stopped. Once `case.runs` runs are made and their share is below the accepted one, 3 more are due, made at once, before the next case. A run's cost is a new `run_cost(run, price)` of `report.py`, which its sums use too; a run without tokens, or with no price, adds 0. A case with fewer runs than due has `passed` false, and a share of 0 with none. A stop is marked only when a run that was due did not start. The argument of `--limit` must be a finite number (else argparse's exit 2); 0 or less makes no run, as EVAL-B40 says.

**D8 The eval command** (`cli.py`, `agent_evaluation.py`). Order: settings; key; read `--compare`; find suites; suite known; price (`llm_model` not in `PRICES` and no `--no-limit`: exit 2, `The price of <model> is not known`, naming `--no-limit`); read `evals/scores/<suite>.json` for the accepted shares (there but not a score: exit 2 naming it, before any run, or AEV-B33 could not hold; a case it does not hold gets no further run); make `evals/reports/suites/` and remove the suite's old report there; load prompts and run; print; compare; write `evals/reports/latest.json` and `evals/reports/suites/<suite>.json`, each in its own `try`, a failure naming the path and leaving the verdict. Removing the old report first means `eval-accept` never takes an earlier one after a failed write or a broken-off run.

One function of `agent_evaluation.py`, `measured(suite, settings)`, gives the lines (`SPOKEN_LINES` when `prompts` names `spoken-lines`, else none), the prompt fingerprints, the models `{"SPEAKER_LLM_MODEL": settings.llm_model}` and the tool definitions (the evaluation's `default_tools(...)` with `ask_smart_agent` added, the registry that a turn sends). `voice-agent` is `prompts.load("voice-agent").fingerprint`. `spoken-lines` is the SHA-256 of `"".join(f"{line}\n" for line in SPOKEN_LINES)`, the text as appended to the instructions. No other code of this task hashes a prompt or reads its file. `instructions_fingerprint` is made as today, from `read_instructions(lines)` (AEV-B8).

A tool's result: `records.ToolCall` gets `sent: bool = True` as its last field; `run_turn` replaces it with `False` on the calls of the reply at which a turn ends handed over, and `answer_function` gives `call.output if call.sent else None`. Clock times are not compared. `asked_at` is `FIXED_NOW.astimezone(ZoneInfo(settings.timezone))`.

**D9 Scores and accepting** (new `evaluation/scores.py`). A score file has exactly `suite`, `prompts`, `cases_fingerprint`, `tools_fingerprint`, `models`, `made_on`, `cost_dollars` (null when not known), `reason` (null when none) and `cases` (`id`, `must_pass`, `runs` at least 1, `passed` from 0 to `runs`; ids unique); unknown fields are refused; written indented with a final newline. Accept, in order, writing nothing on any refusal: find suites (unknown: exit 2); read `evals/reports/suites/<suite>.json` (missing or unreadable: 2); the report is of this suite and holds `prompts`, both fingerprints, `models` and `made_on` (else 2, `evaluate again`); not stopped (else 1); no must-pass case with a failed run (else 1, naming each); read the base score (exit 2 as SCORE-B20 says); compare; a clear drop with no reason, or a blank one, exits 1, names the drops and says that a reason is needed; write (a failed write: 2). The base score is read with git, found by `shutil.which`, arguments as a list: `rev-parse --verify --quiet --end-of-options <base>^{commit}` (fails: the branch cannot be read), `ls-tree <base> -- evals/scores/<suite>.json` (empty: the base has none), `show <base>:./evals/scores/<suite>.json`. The `subprocess` call carries `# noqa: S603` with its reason.

**D10 Drops** (new `evaluation/drops.py`, pure, exact). A case has clearly dropped when `3*bp >= 2*br` and `3*np <= nr` (passed and runs, base and new). A suite, over the ids both hold, with totals: `10*(Bp*Nr - Np*Br) >= Br*Nr`, so 54 of 60 against 60 of 60 counts, and `20*count < 2**n`. `count` is exact, by dynamic programming over (passed, runs) of one side: each case is kept or swapped, and the assignments whose drop (a `Fraction`) is at least the seen one are counted. No random number and no library: the same files give the same verdict. A drop that is not clear is any smaller share. With no common case there is no suite drop.

**D11 The check** (new `evaluation/merge_check.py`). For each suite of `evals/`, in name order. No score file: list it, and fail exactly when the base has one. Stale: compare `prompts`, both fingerprints and `models` with `measured(suite, defaults)` and fail with `suite <s>: <what> changed since its score was taken. Run: uv run homespeaker eval <s> && uv run homespeaker eval-accept <s>`. A must-pass case with `passed < runs` fails, named. With a base score: a clear drop fails, named, unless the score holds a reason, then it is printed with the reason; other drops are printed; cases of one side are listed. A stale score is still compared. Exit 1 for any failure, else 0; whatever cannot be read (base, score, case file, prompt) exits 2 and is named; nothing is ever written. A removed or renamed suite is no suite, so its score files are not judged.

**D12 Needs no rule of its own.** A branch that accepted a clear drop gets no further runs for a case no worse than that score (AEV-B33). A reason stays until the next acceptance (SCORE-B16). With no score file no case gets further runs (AEV-B33). `--compare` with another suite's report matches by id as ever (EVAL-B24). Two evaluations or acceptances at once: the last write wins, on one owner's computer.

**D13 Pages and tests.** `evals/README.md` keeps the headings `Add a case`, `Why code checks tool calls, not a model` and `Run the cases` with `fake_answer(question, earlier)` as its first Python block (`tests/test_eval_sample.py` pins them). Its table of case fields gains `must_pass`, `covers` and `judge`, its `runs` row gives the default of 3 in a suite and 1 otherwise, and it names the file keys `suite` and `prompts`. It links the three sources of the research note, and says: a `tool_call` is checked for name and arguments, never for order or count, so it judges a result and not a path; the check misses a suite drop under 10 points or spread over fewer than five cases, a case that passes only sometimes, a forged score and a model that changes behind its name; the permutation test in a few sentences; the steps from an edited prompt (branch, edit, `make check`, `eval`, `eval-accept`, `eval-check`, commit with the score, pull request, merge); a suite's first score has no further runs; a reason holds no question, answer, name or place, which the command cannot check (the help of `--reason` says it too), and stays until the next acceptance; a `SPEAKER_LLM_MODEL` other than the default gives a score that fails. The docstring of `spoken_lines.py` no longer names `--spoken`.

Tests that pin what changes and need a row: `tests/test_agent_evaluation.py` (each case file it writes, `CASES` first, needs `suite: voice-agent`, and each of its cases without `runs` needs `runs: 1`; its unpriced model needs a price set on `PRICES` in the fixture, removed again in the test of an unknown price, which runs `--no-limit`; a missing case file is now an unknown suite; the `--cases` and `--spoken` tests become suite tests; `SPEECH_LINE` and `HAND_OVER_DESCRIPTION` keep their names, two other test files import them); `tests/test_unanswered_notes.py` (`GOLDEN` needs `suite` and `runs: 1`, the command `--no-limit`); `tests/test_eval_sample.py` (the old command). New test files: `tests/test_eval_suites.py`, `tests/test_eval_drops.py` (with the SCORE-B22 simulation on the real runner and rule, a seeded `random.Random` marked `# noqa: S311`), `tests/test_eval_scores.py`, `tests/test_eval_check.py` (repositories made in `tmp_path` with `git init -b main`, with a fake author and `commit.gpgsign=false` given by `-c`). No case of the two suites is must-pass: criteria 14 and 20 are tested on made-up suites.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | A case file may name its suite and prompts; one that names neither loads as before | EVAL-B37, EVAL-AC38 |
| R2 | AC 2 | A case may have `must_pass`, `covers` (one text) and `judge` (a list of texts); one without them loads as before | EVAL-B38, EVAL-AC39 |
| R3 | AC 15, AC 18 | A case without `runs` runs three times in a file that names a suite and once otherwise | EVAL-B14, EVAL-AC15 |
| R4 | AC 3, AC 4, AC 5, AC 24 | `eval` runs `voice-agent`, `eval <suite>` the suite of that name found in `evals/`, an unknown name exits 2 with every suite; the spoken lines go to a suite that names them; `--cases` and `--spoken` are gone; the two case files name their suites and prompts | AEV-B1, AEV-B22, AEV-B24, AEV-B26, AEV-B27, AEV-B28, AEV-B37, AEV-AC29, AEV-AC30, AEV-AC32, AEV-AC33 |
| R5 | AC 6 | The JSON report has the suite, prompts, models, fingerprints of cases and tools, date, each case's own fields and, per run, question, earlier, `asked_at`, answer and tool calls with their results, keys masked | EREP-B1, EREP-B2, EREP-B3, EREP-B4, EREP-B5, EREP-B6, EREP-B7, EREP-B8, EREP-B9, EVAL-B13, AEV-B8, AEV-B29, AEV-B30, AEV-B31, AEV-B32, AGT-B14 |
| R6 | AC 7 | Each expectation of a run is a score of kind `CODE`, with an explanation when it failed; added `LLM` and `HUMAN` scores are read; a raised run has none | EREP-B10, EREP-B11, EREP-B12, EREP-B13 |
| R7 | AC 8 | A report written before this change is still read and compared | EREP-B15, EVAL-B32 |
| R8 | AC 9 | No run starts once the runs made cost 2 dollars or the limit given; the report says that it stopped, unfinished cases do not pass, a model without a price is refused unless `--no-limit` is given, and a stopped report cannot be accepted | EVAL-B40, EVAL-B41, EREP-B14, AEV-B10, AEV-B34, AEV-B35, AEV-B36, SCORE-B6 |
| R9 | AC 18 | A case that did worse than its accepted score gets 3 more runs and all count | EVAL-B39, AEV-B33 |
| R10 | AC 10 | One command accepts the latest report of a suite into `evals/scores/<suite>.json`; each suite keeps its own latest report, under the git-ignored `evals/reports/` | SCORE-B1, SCORE-B2, SCORE-B3, AEV-B7, AEV-B38, EREP-B16 |
| R11 | AC 11 | A score file holds no question, answer, tool call, error text or explanation | SCORE-B4 |
| R12 | AC 12 | A check with no key and no request compares the score files with the repository and a base branch; CI runs it on every pull request; its exit code is the verdict | SCORE-B9, SCORE-B10, SCORE-B20, SCORE-B21, DEV-B12 |
| R13 | AC 13, AC 21, AC 24 | A changed prompt, model default, tool definition or case makes the score of its suites stale, the check naming suite and command; anything else does not; the spoken lines touch `misheard` only | SCORE-B11, AEV-B29 |
| R14 | AC 14, AC 20 | A failed must-pass case fails the check and cannot be accepted, with or without a reason | SCORE-B5, SCORE-B12 |
| R15 | AC 15, AC 16, AC 17 | A clear drop of a case or suite fails the check, an unclear one is printed, one-side cases are listed, a suite without a score fails only when the base has one, and a simulation shows the false alarm rate | SCORE-B13, SCORE-B14, SCORE-B15, SCORE-B17, SCORE-B18, SCORE-B19, SCORE-B22 |
| R16 | AC 19 | A clear drop is accepted only with a reason, which stands in the score; the check prints it and passes | SCORE-B7, SCORE-B8, SCORE-B16 |
| R17 | AC 22, AC 24 | `evals/README.md` explains suites, result not path, several runs, must-pass, what the check can and cannot see, and `homespeaker eval misheard` | EVAL-B29, EVAL-B42, SCORE-B23, AEV-B25 |
| R18 | AC 23 | `evals/README.md` gives the steps from an edited prompt to a merged pull request | SCORE-B24 |

## 2. Phases

### Phase 1: Case format and suites

Goal: a case file loads with `suite`, `prompts`, `must_pass`, `covers`, `judge` and the suite's default of 3 runs, the suites of a folder are found by name, and the two case files name theirs (R1, R2, R3, R4; D3, D4).
Weight: light

### Phase 2: Report shape and code scores

Goal: a report made by the harness has the new shape, with fingerprints and a `CODE` score per expectation, and older reports are still read (R5, R6, R7; D5, D6).
Weight: heavy (many-tests)

### Phase 3: Further runs and the cost limit

Goal: the harness makes 3 further runs of a case that did worse than accepted and starts no run once the limit is reached (R8, R9; D7).
Weight: light

### Phase 4: The eval command

Goal: `homespeaker eval [suite]` with `--limit` and `--no-limit` measures a suite of the agent, says what was measured, uses the accepted shares and keeps the suite's latest report (R4, R5, R8, R9, R10, R13; D1, D6, D8).
Weight: heavy (large-context)

### Phase 5: Accepting a score

Goal: `homespeaker eval-accept <suite>` writes a score file without words of a run and refuses what may not be accepted, with the drop rules as a module of their own and the simulation of their false alarms (R10, R11, R14, R15, R16; D1, D9, D10).
Weight: heavy (many-tests)

### Phase 6: The merge check and CI

Goal: `homespeaker eval-check` gives the verdict on every suite with no key and no request, and CI runs it on every pull request (R12, R13, R14, R15, R16; D2, D11).
Weight: heavy (many-tests)

### Phase 7: The pages

Goal: `evals/README.md`, `README.md`, the prompts guide and the changelog say what the commands and the check now do (R4, R17, R18; D13).
Weight: light

## 3. Verification

- `uv run pytest`
- `make check`

## 4. Docs to update

- `evals/README.md`: its `runs` row, its `--cases evals/misheard.yaml --spoken` command and its paragraph on reports become false; EVAL-B42, SCORE-B23, SCORE-B24 and AEV-B25 ask for new text
- `README.md`: how `eval` is run, what stops it and what it writes, and what CI runs on a pull request; the section on tram questions keeps a plain `homespeaker eval` line and an `eval --compare` line (SYS-B6, `tests/test_readme.py`)
- `docs/adr/merge-check-runs-no-model.adr.md`: new with this change; its `Current state` cites `src/homespeaker/cli.py:111-113` for the key check of `eval`, lines that are now inside `_ask`, and this change moves the check again, so cite `src/homespeaker/cli.py` without line numbers there and change nothing else
- `CHANGELOG.md`: the unreleased line that names `--cases` and `--spoken`, and entries for suites, the report, the two new commands and the CI step
- `docs/prompts-guide.md`: its steps to change a prompt stop at `make check`, so a change of the voice agent's prompt made by them now fails CI for want of a new score
