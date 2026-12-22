---
task: m2-eval-harness
complexity: complex
status: in-progress
specs: [docs/specs/evaluation.spec.md, docs/specs/dev-checks.spec.md]
---

# Plan: evaluation harness for golden cases

## 0. Hand-off

- Triage note: `docs/tasks/m2-eval-harness.triage.md`; hand-off: `docs/tasks/m2-eval-harness.handoff.md`
- Specs read: `docs/specs/evaluation.spec.md`, `docs/specs/dev-checks.spec.md`, `docs/specs/settings.spec.md` (no new setting), `docs/specs/overview.spec.md`
- Why this design: a small subpackage with one module per job stays readable for a Python learner. pydantic (already used by `settings.py`) validates the case file and reads reports back, and every check is a plain function, so no model or network is involved.
- Opened beyond the reading list: `tempergraph.commands.json` and `Makefile` (commands), `uv.lock` (lines 114-144, dependency entries), `tests/test_stack.py` (it scans tracked files), `.pre-commit-config.yaml` and `docs/tasks/m2-tram-departures.task.md` (named by the hand-off), `src/homespeaker/cli.py` (style), `docs/specs/overview.spec.md` and `docs/specs/settings.spec.md` (named by the triage note).

### Files

| File | Holds |
|---|---|
| `src/homespeaker/evaluation/__init__.py` | a docstring only; callers import from the modules |
| `src/homespeaker/evaluation/folding.py` | `strip_polish_marks(text)`, `fold(text)` |
| `src/homespeaker/evaluation/cases.py` | expectation models, `Case`, `load_cases(path) -> list[Case]`, `CaseFileError` |
| `src/homespeaker/evaluation/interface.py` | frozen dataclasses `ToolCall(name: str, arguments: Mapping[str, object])` and `AgentResult(answer: str, tool_calls: Sequence[ToolCall], seconds: float)`; `type AnswerFunction = Callable[[str], AgentResult]` |
| `src/homespeaker/evaluation/checks.py` | `values_equal(expected, seen)`, `check(expectation, result) -> Failure \| None` |
| `src/homespeaker/evaluation/runner.py` | `run_cases(cases, answer: AnswerFunction) -> Report` |
| `src/homespeaker/evaluation/report.py` | report models, `build_report`, `to_text`, `write_report`, `read_report`, `Comparison`, `compare`, `passes` |
| `tests/test_eval_cases.py` | EVAL-AC1 to EVAL-AC4, EVAL-AC12 |
| `tests/test_eval_checks.py` | EVAL-AC5 to EVAL-AC11, EVAL-AC13 |
| `tests/test_eval_run.py` | EVAL-AC14 to EVAL-AC18 |
| `tests/test_eval_report.py` | EVAL-AC19 to EVAL-AC27 |
| `tests/test_eval_sample.py` | EVAL-AC28, EVAL-AC29 |
| `evals/sample.yaml`, `evals/README.md` | the sample case file and the learner page |

`report.py` imports nothing from `checks.py` or `runner.py`, so there is no import cycle. Ruff's `ANN401` refuses `Any` in annotations: use `object`, or pydantic's `JsonValue`. mypy's `files` stay `src` and `tests` (`tests/test_dev_checks.py` pins them), so no Python goes under `evals/`.

### Case file (`cases.py`)

- Models use `ConfigDict(extra="forbid", strict=True, frozen=True)`. `CaseFile.cases: list[Case]` with `min_length=1`. `Case`: `id: str`, `question: str`, `runs: int = 1` (`ge=1`), `expect: list[Expectation]` (`min_length=1`).
- One model per kind: `ToolCallExpected(tool_call: str, args: dict[str, JsonValue] = {})`, `NoToolCall(no_tool_call: bool)` with a validator that accepts only `True`, `Contains(contains: str)`, `NotContains(not_contains: str)`, `Matches(matches: str)`, `MaxWords(max_words: int)` with `ge=1`. `Expectation` is their tagged union with a callable `Discriminator`: the tag is the single kind key the item has, and an item with none or two is an error whose message lists the six kinds. The callable also accepts a model instance (`dict(item)`), so tests can build a `Case` directly.
- `Matches` compiles both the pattern and `strip_polish_marks(pattern)`; `re.error` becomes a validation error.
- `JsonValue` keeps argument values to the kinds of EVAL-B7, so an unquoted date is refused.
- `load_cases`: read as UTF-8; `yaml.safe_load`; then `yaml.compose(text, Loader=yaml.SafeLoader)` and a recursive walk of the node tree that finds a key written twice in one mapping (compare `(tag, value)`), because `safe_load` silently keeps the last one. Then validate with `CaseFile`, then refuse repeated ids.
- Every refusal is a `CaseFileError(ValueError)` raised before the function returns, so no case can run. It has one line per problem: the case label (when the problem is inside `cases[i]`), the field path and the problem. The label is `case '<id>'` when that item has a text id, else `case number <i+1>`. Repeated keys and validation errors share the labelling. YAML syntax errors and non-UTF-8 content are `CaseFileError` too. A missing or unreadable file raises Python's own `OSError`, which names the path.

### Comparing and checking (`folding.py`, `checks.py`)

- `strip_polish_marks`: `unicodedata.normalize("NFC", text)`, then a `str.maketrans` table of the nine Polish letters in both cases (`ł` does not decompose, so the table is explicit). `fold` is `strip_polish_marks(text).casefold()`.
- `matches`: `re.search(strip_polish_marks(pattern), strip_polish_marks(answer), re.IGNORECASE)`. Never lower-case the pattern (`\S` would become `\s`).
- `contains` and `not_contains` compare `fold` of both sides. `max_words` is `len(answer.split()) <= n`.
- `values_equal` decides the kind first: `bool` before numbers (`True == 1` in Python), then text (by `fold`), number, `None`, list (a tuple seen counts as a list), mapping (same keys, exactly). The accepted values are the items of an expected list, else the value itself.
- `tool_call` holds when any call has exactly that name and every expected argument, by exact name, with an accepted value.
- An empty text in `contains` or `not_contains`, and a case with both `no_tool_call` and `tool_call`, are not refused: no behaviour says so.
- `Failure(expected: str, seen: str)` is text, so a report can always be written whatever objects a call holds. `seen` shows the answer for text checks (with the word count for `max_words`), and each call with its arguments, or `no tool call`, for tool checks.

### Running (`runner.py`)

- Cases run one after another in file order, each `case.runs` times, which keeps times comparable.
- Only the call of the function is inside `try`; `except Exception` gives a failed run with `error = "<ExceptionType>: <message>"` and no time. `KeyboardInterrupt` and `SystemExit` stop the whole run.
- No time limit, and no guard for a result of the wrong shape (mypy checks the signature). An asynchronous agent is wrapped by the caller.

### Report, comparison, verdict (`report.py`)

- pydantic models with `extra="forbid"`; these names are the JSON fields. `Failure(expected, seen)`; `RunResult(passed, seconds: float \| None, error: str \| None, failures: list[Failure])`; `CaseResult(id, passed, share_passed, runs: list[RunResult])`; `Report(share_passed, median_seconds: float \| None, p95_seconds: float \| None, cases: list[CaseResult])`. The fields of `Report` have no defaults.
- Median: `statistics.median`. 95th percentile: nearest rank, the value at position `ceil(95 * n / 100)` (counted from 1) of the sorted times. Both are `None` when no run returned a result.
- `to_text`: share of cases passed, median and 95th percentile (two decimals, `no data` for `None`), then per case `PASS` or `FAIL`, its id and its share of runs passed, and under a failed run each failure or the error. The JSON keeps the times unrounded, so the EVAL-AC23 test formats the JSON values to two decimals before comparing them with the text.
- `write_report(report, path)` writes `model_dump_json(indent=2)` as UTF-8 and overwrites. `read_report(path)` is `Report.model_validate_json`; a file that is not a report raises pydantic's `ValidationError`.
- `compare(earlier, later) -> Comparison(newly_failing: list[str], newly_passing: list[str], median_change_seconds: float \| None)`, ids matched, listed in the later report's order; the change is `None` when either median is. Reports with no shared id give empty lists. The dataclass is the comparison's only form.
- `passes(report, *, threshold: float, comparison: Comparison \| None = None) -> bool`; `threshold` has no default and a value outside 0 to 1 raises `ValueError`.

### Sample, page, repository

- `evals/sample.yaml`: at least three cases with invented data that use all six kinds, one argument given as a list of accepted values and one case with `runs: 3`; text values quoted.
- `evals/README.md` has the headings `## Add a case` (steps and the fields) and `## Why code checks tool calls, not a model` (same answer every time, no cost, no network, says what differed). It also says to quote text (YAML reads `yes`, `no`, `on`, `off` as booleans and dates as dates), shows a short Python example with a fake function (load, run, print, write, compare, verdict to exit code, wrapping an async function), and says to write reports under `evals/reports/`, keeping a baseline under its own name, because writing overwrites and reports hold answers and error texts.
- `.gitignore` ignores `evals/reports/`, a repository detail that goes with the page's advice (its row serves R10).
- `pyproject.toml`: add `pydantic>=2.14.4` and move `pyyaml>=6.0.5` from the `dev` group to `dependencies`, because the code under `src/` imports both (its row serves R1); `types-pyyaml` stays in `dev`. `uv.lock` is updated to match (`uv lock`, which `uv run` also does).

### Settled without work

- The tram task's matching rule is the same, but that task is built in parallel; one shared folding function is not part of this task.
- EVAL-AC5's words are used as the criterion writes them.
- This plan edits no spec, so the overview's `Depends on` rows stay as they are.
- Verification runs the whole `tests/` folder, so no test is left out.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | A YAML case file loads into typed cases | EVAL-B1, EVAL-B2, EVAL-AC1, EVAL-AC2 |
| R2 | AC 4 | A file that breaks the format, a repeated key or a bad pattern included, is refused before any run, naming the case and the problem | EVAL-B3, EVAL-B11, EVAL-AC3, EVAL-AC4, EVAL-AC12 |
| R3 | AC 3 | Expected arguments take one value or a list of accepted values; text is compared without case or Polish diacritics, and kinds are never mixed | EVAL-B4, EVAL-B6, EVAL-B7, EVAL-AC5, EVAL-AC7, EVAL-AC8 |
| R4 | AC 2 | The six kinds of expectation are checked in plain code | EVAL-B5, EVAL-B8, EVAL-B9, EVAL-B10, EVAL-B11, EVAL-B12, EVAL-AC6, EVAL-AC9, EVAL-AC10, EVAL-AC11, EVAL-AC13 |
| R5 | AC 5, AC 7 | Each case runs its number of times against the caller's function; a run passes when every expectation holds, and a case when every run passes | EVAL-B13, EVAL-B14, EVAL-B15, EVAL-B16, EVAL-AC14, EVAL-AC15, EVAL-AC16, EVAL-AC17 |
| R6 | AC 6 | An error fails its run, is recorded, and the other runs and cases still run | EVAL-B17, EVAL-B18, EVAL-AC18 |
| R7 | AC 5, AC 7, AC 8 | The report gives each case's result, share and failure reasons, the share of cases passed, and the median and nearest-rank 95th percentile, as text and JSON | EVAL-B19, EVAL-B20, EVAL-B21, EVAL-B22, EVAL-B23, EVAL-AC19, EVAL-AC20, EVAL-AC21, EVAL-AC22, EVAL-AC23 |
| R8 | AC 9 | Two JSON reports are compared: newly failing, newly passing, change in median | EVAL-B24, EVAL-B25, EVAL-B26, EVAL-AC24, EVAL-AC25, EVAL-AC26 |
| R9 | AC 10 | The verdict is a failure below the threshold or with a newly failing case, and a pass otherwise | EVAL-B27, EVAL-AC27 |
| R10 | AC 11 | The repository holds the sample case file and the learner page | EVAL-B28, EVAL-B29, EVAL-AC28, EVAL-AC29 |

## 2. Phases

### Phase 1: Case file

Goal: a case file loads into typed cases or is refused with the case and the problem, with its libraries declared as runtime dependencies (R1, R2).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 1.1 | test | R1, R2 | `tests/test_eval_cases.py` | EVAL-AC1, EVAL-AC2, EVAL-AC3, EVAL-AC4, EVAL-AC12 | New file; each test commented with its spec id and task criterion (`# EVAL-AC1, AC 1`; `# EVAL-AC4, AC 4`). Write invented YAML to `tmp_path` and call `load_cases`: two cases load as two; one case with one item of each kind has six expectations; an item naming two kinds, or none, is refused; an unknown field, a repeated id and an empty or missing `expect` each raise `CaseFileError` naming the case (by id, else `case number <n>`) and the problem, with a recording fake answer function that is never called; `matches: '('` is refused. Also refused: an empty `cases` list, a key written twice in one mapping, an unquoted date as an argument value, `no_tool_call: false`, `max_words: 0`, `runs: 0`, a YAML syntax error and a non-UTF-8 file; a missing file raises `OSError` | ✓ 2026-12-22 |
| 1.2 | chore | R1 | `pyproject.toml` | | Add `pydantic>=2.14.4` to `dependencies` and move `pyyaml>=6.0.5` from the `dev` group to `dependencies`; `types-pyyaml` stays in `dev` | ✓ 2026-12-22 |
| 1.3 | chore | R1 | `uv.lock` | | Update with `uv lock` so the `homespeaker` entry lists `pydantic` and `pyyaml` as runtime dependencies and `pyyaml` leaves the `dev` group | ✓ 2026-12-22 |
| 1.4 | code | R1 | `src/homespeaker/evaluation/__init__.py` | | New subpackage holding a docstring only; callers import from the modules | ✓ 2026-12-22 |
| 1.5 | code | R2, R3, R4 | `src/homespeaker/evaluation/folding.py` | | New `strip_polish_marks(text: str) -> str` (NFC, then a `str.maketrans` table of the nine Polish letters in both cases) and `fold(text: str) -> str` (`strip_polish_marks(text).casefold()`) | ✓ 2026-12-22 |
| 1.6 | code | R1, R2 | `src/homespeaker/evaluation/cases.py` | | New module as section 0 "Case file" says: frozen strict pydantic models with `extra="forbid"` (`CaseFile`, `Case`, the six expectation models and their tagged union with a callable `Discriminator` that also accepts a model instance), `Matches` compiling the pattern and its stripped form, `CaseFileError(ValueError)` and `load_cases(path) -> list[Case]` (UTF-8 read, `safe_load`, repeated-key walk over `yaml.compose`, validation, repeated ids), one message line per problem with the case label and field path | ✓ 2026-12-22 |

### Phase 2: Checks and runs

Goal: loaded cases run against a function, every run is checked in plain code and an error stays in its run (R3, R4, R5, R6).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 2.1 | test | R3, R4 | `tests/test_eval_checks.py` | EVAL-AC5, EVAL-AC6, EVAL-AC7, EVAL-AC8, EVAL-AC9, EVAL-AC10, EVAL-AC11, EVAL-AC13 | New file; each test commented with its spec id and task criterion (`# EVAL-AC6, AC 2`; `# EVAL-AC5, AC 3`). Build expectation models and `AgentResult` values and call `check` and `values_equal`: `swietych` matches `Świętych` in the answer and in an argument; `zrodlo` matches `Źródło` and `cafe` differs from `café`; `tool_call` holds with extra arguments and other calls, not with a missing or different one; a list of accepted values against a single value, a list value written as a nested list; `1` against `"1"` and `True`, `1` against `1.0`, lists item by item, a tuple seen, mappings with the same keys only; `no_tool_call`; `contains` and `not_contains` inside a longer word; `matches` with `\d+`, `^warm` and `\S` kept upper-case; `max_words: 3` on three and four words; a `Failure` shows what was expected and what was seen | ✓ 2026-12-22 |
| 2.2 | test | R5, R6 | `tests/test_eval_run.py` | EVAL-AC14, EVAL-AC15, EVAL-AC16, EVAL-AC17, EVAL-AC18 | New file; each test commented with its spec id and task criterion (`# EVAL-AC16, AC 5`; `# EVAL-AC18, AC 6`; `# EVAL-AC15, AC 7`). Call `run_cases` with fake answer functions: the fixed answer is checked and the reported 2 seconds is the run's time; `runs: 3` calls three times and no `runs` once; one failing expectation fails the run, whose failures give what was expected and what was seen; one failed run of three fails the case; a function raising for one case (and for the first of two runs) gives `error` as `<ExceptionType>: <message>` with no time while every other run and case is made; `KeyboardInterrupt` stops the whole run | ✓ 2026-12-22 |
| 2.3 | code | R5, R6, R7 | `src/homespeaker/evaluation/report.py` | | New module with the pydantic models `Failure`, `RunResult`, `CaseResult` and `Report` (`extra="forbid"`, the field names of section 0, no defaults on `Report`) and `build_report`: a case passes when every run passes, its share of runs passed, the share of cases passed, `statistics.median` and the nearest-rank 95th percentile over the runs that returned a result, both `None` when there is none. It imports nothing from `checks.py` or `runner.py` | ✓ 2026-12-22 |
| 2.4 | code | R5 | `src/homespeaker/evaluation/interface.py` | | New frozen dataclasses `ToolCall(name: str, arguments: Mapping[str, object])` and `AgentResult(answer: str, tool_calls: Sequence[ToolCall], seconds: float)`, and `type AnswerFunction = Callable[[str], AgentResult]` | ✓ 2026-12-22 |
| 2.5 | code | R3, R4 | `src/homespeaker/evaluation/checks.py` | | New `values_equal(expected, seen)` (kind decided first: boolean, text by `fold`, number, null, list or tuple, mapping) and `check(expectation, result) -> Failure \| None` for the six kinds as section 0 "Comparing and checking" says, with `seen` showing the answer (and word count for `max_words`) or each call with its arguments, or `no tool call` | ✓ 2026-12-22 |
| 2.6 | code | R5, R6 | `src/homespeaker/evaluation/runner.py` | | New `run_cases(cases, answer: AnswerFunction) -> Report`: cases in file order, each `case.runs` times; only the call of `answer` inside `try`, with `except Exception` giving a failed run with its error and no time; a run passes when every expectation holds; the result goes through `build_report` | ✓ 2026-12-22 |

### Phase 3: Report, comparison and verdict

Goal: the results come as text and JSON, two reports can be compared and a pass or fail verdict is given (R7, R8, R9).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 3.1 | test | R7 | `tests/test_eval_report.py` | EVAL-AC19, EVAL-AC20, EVAL-AC21, EVAL-AC22, EVAL-AC23 | New file; each test commented with its spec id and task criterion (`# EVAL-AC19, AC 7`; `# EVAL-AC23, AC 8`). 3 of 4 runs gives a failed case with share 0.75; a failed run lists both failed expectations with expected and seen, or the error; 3 of 4 cases gives 0.75; median and 95th percentile come only from runs that returned (1, 2, 9 gives median 2; 1, 3 and an error gives 2), nearest rank, `None` and `no data` with no result; `to_text` and the file from `write_report` (parsed with `json`, times formatted to two decimals) hold the same cases, reasons, share and times; `read_report` gives the report back and refuses a file that is not one | ✓ 2026-12-22 |
| 3.2 | test | R8 | `tests/test_eval_report.py` | EVAL-AC24, EVAL-AC25, EVAL-AC26 | Tests of `compare`, commented `# EVAL-AC24, AC 9` and so on: only the case that passed earlier and failed in the later report is newly failing, only the one that failed and then passed is newly passing, a case in only one report is in neither list, medians of 2 then 3 seconds give +1, a `None` median gives a `None` change, no shared id gives empty lists | ✓ 2026-12-22 |
| 3.3 | test | R9 | `tests/test_eval_report.py` | EVAL-AC27 | Tests of `passes`, commented `# EVAL-AC27, AC 10`: a failure below the threshold and above it with a newly failing case, a pass at the threshold with no comparison and with a comparison listing none, `ValueError` for a threshold outside 0 to 1 | ✓ 2026-12-22 |
| 3.4 | code | R7 | `src/homespeaker/evaluation/report.py` | | Add `to_text(report)` (share of cases passed, median and 95th percentile with two decimals or `no data`, per case `PASS` or `FAIL`, id and share of runs passed, under a failed run each failure or the error), `write_report(report, path)` (`model_dump_json(indent=2)`, UTF-8, overwrites) and `read_report(path)` (`Report.model_validate_json`) | ✓ 2026-12-22 |
| 3.5 | code | R8 | `src/homespeaker/evaluation/report.py` | | Add the `Comparison` dataclass (`newly_failing`, `newly_passing`, `median_change_seconds: float \| None`) and `compare(earlier, later) -> Comparison`, ids matched and listed in the later report's order | ✓ 2026-12-22 |
| 3.6 | code | R9 | `src/homespeaker/evaluation/report.py` | | Add `passes(report, *, threshold: float, comparison: Comparison \| None = None) -> bool`: false below the threshold or with a newly failing case; `ValueError` for a threshold outside 0 to 1 | ✓ 2026-12-22 |

### Phase 4: Sample, page and repository documents

Goal: the repository holds a sample that loads, a page that teaches how to add a case, and lists both (R10).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 4.1 | test | R10 | `tests/test_eval_sample.py` | EVAL-AC28, EVAL-AC29 | New file, paths from `tests.conftest.REPO_ROOT`; tests commented `# EVAL-AC28, AC 11` and `# EVAL-AC29, AC 11`: `load_cases` accepts `evals/sample.yaml`, which holds at least three cases and all six expectation models; `evals/README.md` has the headings `## Add a case` and `## Why code checks tool calls, not a model`, with numbered steps under the first and the reasons under the second | ✓ 2026-12-22 |
| 4.2 | code | R10 | `evals/sample.yaml` | | New sample file with invented data: at least three cases using all six kinds, one argument given as a list of accepted values, one case with `runs: 3`, text values quoted | ✓ 2026-12-22 |
| 4.3 | docs | R10 | `evals/README.md` | | New learner page as section 0 "Sample, page, repository" says: `## Add a case` (steps and fields), `## Why code checks tool calls, not a model` (same answer every time, no cost, no network, says what differed), the advice to quote text, a short Python example with a fake function (load, run, print, write, compare, verdict to exit code, wrapping an async function), and reports written under `evals/reports/` with a baseline under its own name, because writing overwrites and reports hold answers and error texts | ✓ 2026-12-22 |
| 4.4 | chore | R10 | `.gitignore` | | Ignore `evals/reports/` | ✓ 2026-12-22 |
| 4.5 | docs | R10 | `README.md` | | Add `src/homespeaker/evaluation/` (the harness) and `evals/` to the repository layout, and a link to `evals/README.md` in the Documentation list | ✓ 2026-12-22 |
| 4.6 | docs | R10 | `CHANGELOG.md` | | Under Unreleased, in its `Added` list, add the evaluation harness: golden cases in YAML, text and JSON reports, comparison and pass or fail verdict | ✓ 2026-12-22 |

## 3. Verification

- `uv run pytest`
- `make check`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_eval_cases.py` | `uv run pytest` |
| AC 2 | `tests/test_eval_checks.py` | `uv run pytest` |
| AC 3 | `tests/test_eval_checks.py` | `uv run pytest` |
| AC 4 | `tests/test_eval_cases.py` | `uv run pytest` |
| AC 5 | `tests/test_eval_run.py` | `uv run pytest` |
| AC 6 | `tests/test_eval_run.py` | `uv run pytest` |
| AC 7 | `tests/test_eval_report.py` | `uv run pytest` |
| AC 8 | `tests/test_eval_report.py` | `uv run pytest` |
| AC 9 | `tests/test_eval_report.py` | `uv run pytest` |
| AC 10 | `tests/test_eval_report.py` | `uv run pytest` |
| AC 11 | `tests/test_eval_sample.py` | `uv run pytest` |

## 4. Docs to update

- `evals/README.md`: new, the learner page of EVAL-B29
- `README.md`: the repository layout and documentation lists gain the harness, `evals/` and the page
- `CHANGELOG.md`: the Unreleased section gains the evaluation harness
