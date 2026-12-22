# Hand-off: m2-eval-harness

## Problem

No prompt, model or tool of the assistant may change without a measurement, and nothing in the repository measured any of them. The harness reads golden cases from YAML, runs them against any question-to-answer function, checks each run in plain code, reports as text and JSON, compares two reports and gives a pass or fail verdict.

## Gaps closed

- G1: `docs/specs/evaluation.spec.md` (new; EVAL-B1 to EVAL-B29), named in the Purpose of `docs/specs/overview.spec.md`
- G2: `docs/specs/evaluation.spec.md` (EVAL-B4, EVAL-B6, EVAL-B7)
- G3: `docs/specs/evaluation.spec.md` (EVAL-B24 to EVAL-B27)

## Uncertainties closed

- U1: Assumed: a case passes only when every one of its runs passed (default a; no owner answer reached this step; EVAL-B16). If wrong: the share of cases passed and the newly failing list are stricter than wanted, and EVAL-B16 is rewritten.
- U2: Assumed: every expected argument must be present and match, and extra arguments are allowed (default a; no owner answer reached this step). Other tool calls may also occur, and `no_tool_call` means no call at all (EVAL-B5, EVAL-B8). If wrong: cases pass while unwanted calls or arguments are made, and EVAL-B5 changes or an expectation that forbids extras is added.
- U3: Assumed: no file states a format, so it is a mapping with the key `cases`; each case has `id`, `question`, optional `runs` (default 1, no override by the caller) and `expect`, a list whose items are `tool_call: <tool name>` with `args` beside it, `no_tool_call: true`, `contains`, `not_contains`, `matches` or `max_words` (EVAL-B1, EVAL-B2, EVAL-B14). If wrong: the sample file, the page and every case file are rewritten.
- U4: Assumed: a pattern is a Python regular expression found anywhere in the answer, with letter case and Polish diacritics disregarded; `^` and `$` ask for the whole answer (EVAL-B4, EVAL-B11). If wrong: EVAL-B11 and the pattern cases are rewritten.
- U7: Assumed: text is folded at any depth inside lists and mappings; tool names, argument names and mapping keys are compared exactly; values of different kinds are never equal and numbers compare by value (EVAL-B4, EVAL-B7). If wrong: some argument expectations pass or fail the other way, and EVAL-B7 is rewritten.
- U8: Assumed: cases are matched by id; a case in only one report is in neither list; the change in median is the later report's median minus the earlier's, even when their case sets differ (EVAL-B24 to EVAL-B26). If wrong: a new failing case or a removed case goes unnoticed by the comparison (only the threshold can catch the new one).

## Changed documents

- `docs/specs/evaluation.spec.md`: new
- `docs/specs/overview.spec.md`: the Purpose names the new spec

## Decisions

- U1: default taken a
- U2: default taken a
- The median and 95th percentile are one figure each per report, over every run that returned a result, not one per case (reading of criterion 8; EVAL-B22).
- Shares and the threshold are numbers from 0 to 1 (EVAL-B19, EVAL-B21, EVAL-B27); times are in seconds (EVAL-B13).
- A case file holds at least one case, so an empty set cannot pass the gate and the share of cases passed always exists (EVAL-B1).

## Inferred behaviours

- EVAL-B13: no numbered criterion states the shape of the function under test; it comes from the task's second paragraph (`docs/tasks/m2-eval-harness.task.md`, line 5) and assumptions A1 and A2 of the triage note

## Open questions

- None

## Left to the plan

- U5 (what a word is): settled in EVAL-B12 (a run of characters without white space), because the behaviour could be read two ways without it.
- U6 (percentile): choose the method (nearest rank is the easiest to explain), and say what the report and the change in median give when no run returned a result.
- U9 (`pyyaml`): move it to the runtime dependencies and update `uv.lock`; `types-pyyaml` stays a dev dependency. `pydantic` arrives only through `pydantic-settings`; declare it if the case models use it.
- U10 (JSON report): its field names, and writing it to a path the caller gives.
- YAML loading: use `yaml.safe_load`. It reads unquoted `yes`, `no`, `on` and `off` as booleans and dates as date objects, so the page tells a learner to quote such text. As far as known (not verified here) PyYAML also keeps the last of a key repeated in one mapping without complaint, so a second `cases` or `expect` key would drop content silently; refuse it or say why not.
- A case file that is missing or unreadable: how it is reported (EVAL-B3 covers content that breaks the format).
- Folding traps (general Python and Unicode knowledge, not verified here): lower-casing a pattern turns `\S` into `\s`, so use a case-insensitive flag for case; `ł` has no decomposition, so stripping combining marks leaves it; an answer may hold `ś` as two code points.
- EVAL-B7: in Python `True == 1`, so compare the kind before the value.
- An empty text in `contains` or `not_contains` (always holds, never holds), and a case that expects both `no_tool_call` and a `tool_call` (can never pass): refuse or leave.
- A function that never returns (no time limit is asked), or returns something other than the stated shape.
- Which errors fail a run: ordinary errors; an interrupt or a program exit stops the whole run.
- An asynchronous agent: the harness calls a plain function, so the caller wraps it.
- The threshold: whether it has a default, and what a value outside 0 to 1 does.
- Comparing: a file that is not a report or comes from an older harness; two reports that share no case list nothing and so pass; the form the comparison is shown in.
- Writing a report over an existing one loses a baseline, and two runs may write one path at once.
- Reports hold the answers and error texts of the function under test; keep them out of this public repository once real cases exist.
- Order of cases in the report; runs made one after another keep times comparable.
- Where things live: the harness in `src/homespeaker/` (A3), the sample under `evals/` as the layout record says, the page beside it or in `docs/`; then the README's layout and documentation lists and the changelog.
- The tram task states the same matching rule for stop names (`docs/tasks/m2-tram-departures.task.md`, line 19) and is built in parallel; after both merge, one folding function and one spec rule could serve both.

## Reach

- `pyproject.toml` (lines 7-9, 18-27, 53, 63): `pyyaml` is a dev dependency only; mypy checks `src` and `tests`, pytest runs `tests`
- `tests/test_dev_checks.py` (lines 23-27): asserts mypy's files are exactly `src` and `tests`, so adding `evals` there fails it
- `.pre-commit-config.yaml` (line 20): `check-yaml` parses the sample case file at each commit

## Reading list

- `docs/specs/evaluation.spec.md` (EVAL-B1 to EVAL-B29, EVAL-AC1 to EVAL-AC29): the behaviours to implement and the criteria the tests carry
- `docs/tasks/m2-eval-harness.task.md` (lines 3-21): scope and the eleven acceptance criteria
- `docs/adr/python-project-at-the-repository-root.adr.md` (lines 18-23, 35-37): package under `src/homespeaker/`, evals under `evals/`
- `docs/specs/dev-checks.spec.md` (DEV-B2, DEV-B7): strict types and no-network tests the harness must meet
- `pyproject.toml` (lines 7-28, 50-67): dependencies to extend, and what mypy and pytest cover
- `src/homespeaker/settings.py` (lines 17-62): the package's pydantic style, a model for the case-file types
- `tests/conftest.py` (line 11): `REPO_ROOT`, for a test that loads the sample file
- `tests/test_dev_checks.py` (lines 15-27, 55-64): the mypy file list it pins and the YAML `on` trap
- `docs/tasks/m2-text-agent.task.md` (lines 13-16): the tool and turn-result shape the function interface mirrors; joining them is a later task
- `README.md` (lines 35-45, 64-70): the layout and documentation lists to extend
- `.gitignore` (lines 80-88): no pattern covers report files
- `CHANGELOG.md` (lines 8-25): the Unreleased section
