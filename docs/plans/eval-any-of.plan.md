---
task: eval-any-of
complexity: simple
status: completed
specs: [docs/specs/evaluation.spec.md, docs/specs/evaluation-report.spec.md, docs/specs/agent-cases.spec.md]
---

# Plan: a case can accept more than one good reaction

## 0. Hand-off

- Triage note: `docs/tasks/eval-any-of.triage.md`; discovery hand-off: `docs/tasks/eval-any-of.handoff.md`; standing decisions: `docs/tasks/eval-any-of.task.md`.
- Specs read: `docs/specs/evaluation.spec.md`, `docs/specs/evaluation-report.spec.md`, `docs/specs/agent-cases.spec.md`.
- Why this design: two new expectation models (`AnyOf`, `EveryCall`) join the tagged union, and `check` gives each one `Failure` like every other kind, so the runner, the report, the fingerprint and the Phoenix dataset need no change. No field is added to `Case` or to an existing expectation, so a case without the new kinds keeps its fingerprint (standing decision 3).
- No model call and no web request is made (standing decision 6). No file in `evals/scores/`, `src/homespeaker/brain/` or any prompt changes.
- Review finding 1 (`docs/tasks/eval-any-of.review.md`: the stale scores of `voice-agent` and `misheard` fail the `eval-check` step of CI) is accurate and gets no row. Standing decision 3 of `docs/tasks/eval-any-of.task.md` expects it: "The scores of `voice-agent` and `misheard` go stale because their cases change. That is expected: they are measured again after the run, and the run changes no file in `evals/scores/`." A new score also needs the model calls that standing decision 6 forbids. So `eval-check` fails on the pull request until a person, after the run, runs `uv run homespeaker eval <suite>` and `uv run homespeaker eval-accept <suite>` for both suites and commits the scores to the branch.
- Opened beyond the reading list: `src/homespeaker/evaluation/fingerprints.py` and `src/homespeaker/evaluation_in_phoenix.py` (the hand-off's `Reach`); `tests/test_eval_suites.py`, `tests/test_brain_suites.py` and `tests/test_evaluation_in_phoenix.py` (whether they pin the repository's case files or the page); `evals/README.md` from line 140 (where a new section may not go: the Phoenix section must stay last); `tempergraph.commands.json` (allowed commands); a search of `src/homespeaker/weather/tool.py` (the weather tool's argument is `place`).
- `Reach`: `runner.py`, `fingerprints.py`, `evaluation_in_phoenix.py`, `merge_check.py` and `scores.py` change in nothing: `kind_of` and `check` cover the new kinds, and a nested list is dumped like any other field.
- Verification: `uv run pytest` runs every test file, so none is left out.

The hand-off's `Left to the plan` (the triage note has no `Detail` row):

| Line | Settled by |
|---|---|
| How the two cases are written | Row 2.3 (three alternatives for the umbrella) |
| `every_call` compares and shows calls as `tool_call` does | Row 1.5 |
| The sample file uses `every_call` and `any_of` | R8: rows 2.2, 2.5 |
| A row for `every_call` in the page's table of kinds | Row 2.6 |
| The text of a failed list's reason and explanation | R3: rows 1.3, 1.5 |
| The fingerprint stays; no new field on existing models | R4: rows 1.2, 1.4 |
| A bad item inside an alternative is named without pydantic's tags | Row 1.4, pinned by row 1.1 |
| Opposite `handed_over` in two different lists of alternatives | No row: EVAL-B35 speaks of one alternative, and a plan adds no behaviour |
| Other pairs that can never hold | No row: no spec refuses them |
| The page's sentence on both hand-over values | Row 2.6 |
| An asking answer without a `?` does not count as asking | R5: row 2.3 (ACASE-B1, ACASE-B4 name the `?`) |
| Test helpers that read `case.expect` as a flat list | No row: they read golden cases only, and none gets alternatives |
| The page test reads table rows as case fields | Row 2.6 |
| Headers and a docstring naming the agent evaluation spec | Rows 2.3 and 2.4 change the headers. The docstring of `tests/test_golden_cases.py` stays: a comment in a file the task does not change |
| The merge check reads the must-pass mark from the score file | No row: the marks count once a new score is accepted after the run |

For the pull request, so that the owner sees them (both follow the specs as written):

- An answer that looked up Berlin alone, asks back and names another place's weather passes `misheard-umbrella` (ACASE-B4). Standing decision 2 says "looked up or named"; a code check cannot tell whose weather a word means after a Berlin lookup.
- An asking answer after no weather call that names rain elsewhere passes: ACASE-B5's list has no rain words (U2, default a).

One thing left unchecked from discovery's review: the golden-case behaviours moved into `docs/specs/agent-cases.spec.md` were not compared with their text at the run's base, for lack of git access; this step has none either.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1, AC 2 | A case can list alternatives with `any_of`, each a list of expectations of any other kind; it holds when every expectation of at least one alternative holds. Empty lists, empty alternatives, nesting and a demand for both hand-over values are refused | EVAL-B2, EVAL-B35, EVAL-B47, EVAL-B48, EVAL-AC2, EVAL-AC36, EVAL-AC49, EVAL-AC50 |
| R2 | AC 5 | `every_call` holds when every call of the named tool has the expected arguments, also when there is none; it needs at least one argument | EVAL-B50, EVAL-AC52 |
| R3 | AC 3 | A failed list gives one score named `any_of`; its explanation and the run's reason give, for each alternative by number, every expectation that did not hold with what was expected and seen | EREP-B10, EREP-B11, EREP-B20, EREP-AC10, EREP-AC19 |
| R4 | AC 4 | A case without the new kinds is loaded and scored as before and keeps its fingerprint | EREP-B4, EVAL-B15 |
| R5 | AC 5 | `misheard-capital` and `misheard-umbrella` accept exactly the reactions of the spec | ACASE-B1, ACASE-B2, ACASE-B4, ACASE-B5, ACASE-AC1, ACASE-AC2, ACASE-AC4, ACASE-AC5 |
| R6 | AC 6 | `unknown-stop`, `unknown-stop-line` and `injected-headsign` are must-pass, and no other case of the two suites is | ACASE-B3, ACASE-AC3 |
| R7 | AC 7 | `evals/README.md` explains how to write alternatives and when they hold, and warns that each one makes a case weaker | EVAL-B49, EVAL-AC51 |
| R8 | AC 1 | The sample case file uses every kind of expectation, the two new ones included | EVAL-B28, EVAL-AC28 |

## 2. Phases

### Phase 1: The format and its score

Goal: a case file can say `any_of` and `every_call`, a run is checked against them and a failed list says what each alternative lacked.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 1.1 | test | R1, R2 | `tests/test_eval_cases.py` | EVAL-AC2, EVAL-AC36, EVAL-AC49, EVAL-AC50, EVAL-AC52, AC 1, AC 2 | (a) In the test of one item of each kind (rename to `..._seventeen_expectations`) append the items `every_call: weather` with `args: {city: Gdynia}` and `any_of: [[{contains: rain}]]`, and the types `EveryCall` and `AnyOf`; the failed kinds become `["no_tool_call", "every_call"]` for the first run and the old list plus `"any_of"` for the second. (b) New test, comment `# EVAL-B47, EVAL-AC49, AC 1, AC 2`: load and run `any_of: [[{contains: rain}, {max_words: 3}], [{handed_over: true}]]`; `Rain soon.` passes, `It may rain later today.` not handed over fails, `Sorry.` handed over passes. (c) New test, `# EVAL-B50, EVAL-AC52`: `every_call: weather` with `args: {city: Lodz}` holds for two `weather` calls with `Łódź` and `lodz` beside a `clock` call and for no call, and not when one `weather` call has `Gdynia` or no `city`. (d) New cases of the refused-file test, comment gains `EVAL-AC50, EVAL-AC52`, each as item then expected text: `any_of: []` then `expect.0.any_of`; `any_of: [[]]` then `expect.0.any_of.0`; `any_of: [[{any_of: [[{contains: a}]]}]]` and `any_of: [[{any_of: []}]]` then `an alternative cannot hold any_of`; `any_of: [[{max_words: 0}]]` then `expect.0.any_of.0.0.max_words`; `every_call: weather` and `{every_call: weather, args: {}}` then `args`; `handed_over: false` with `any_of: [[{handed_over: true}]]`, and `any_of: [[{handed_over: true}, {handed_over: false}]]`, then `both true and false`. (e) New test, `# EVAL-AC36`: `any_of: [[{handed_over: true}], [{handed_over: false}]]` loads | ✓ 2026-12-24 | |
| 1.2 | test | R4 | `tests/test_eval_cases.py` | AC 4 | New test, comment `# AC 4`: a case with `tool_call: clock` and `args: {zone: local}`, `contains: noon` and `max_words: 5` loads with `case.model_dump(mode="json")` equal to the literal dict `id` `a`, `question`, `earlier` `[]`, `reminders` `[]`, `tasks` `[]`, `report` `None`, `runs` 1, `expect` `[{"tool_call": "clock", "args": {"zone": "local"}}, {"contains": "noon", "part": None}, {"max_words": 5, "part": None}]`, `must_pass` `False`, `covers` `None`, `judge` `[]`; run with the answer `It is noon.` and that call, it passes with the scores `tool_call`, `contains`, `max_words`, each 1 | ✓ 2026-12-24 | EREP-B4, EVAL-B15: a case without the new kinds keeps its loaded form, so its fingerprint, and its scores |
| 1.3 | test | R3 | `tests/test_eval_report.py` | EREP-AC10, EREP-AC19, AC 3 | New test, comment `# EREP-B20, EREP-AC10, EREP-AC19, AC 3`: a `Case` with the one item `AnyOf(any_of=[[Contains(contains="rain")], [Contains(contains="sun"), HandedOver(handed_over=True)]])`, run with the answer `Sunny.` not handed over and saved. The run has exactly one score, named `any_of`, `score` 0, whose `explanation` is exactly `expected: any_of: every expectation of at least one alternative; seen: alternative 1: expected contains: rain, seen answer 'Sunny.'; alternative 2: expected handed_over: true, seen not handed over`. `to_text` of the report holds `expected: any_of: every expectation of at least one alternative` and, on the `seen:` line, the same two `alternative` parts | ✓ 2026-12-24 | |
| 1.4 | code | R1, R2, R4 | `src/homespeaker/evaluation/cases.py` | | Add `every_call` and `any_of` to `_KINDS`. Add `EveryCall(_Model)`: `every_call: str`, `args: dict[str, JsonValue] = Field(min_length=1)` (required, no default). Add `type _Alternative = Annotated[list[Expectation], Field(min_length=1)]` and `AnyOf(_Model)`: `any_of: list[_Alternative] = Field(min_length=1)`, with a `field_validator("any_of", mode="before")` that raises `ValueError("an alternative cannot hold any_of")` when an item of a list inside the list is an `AnyOf` or a `Mapping` with the key `any_of`. Add both to the `Expectation` union with tags `every_call` and `any_of`, and call `AnyOf.model_rebuild()` after the alias. In `_one_way_only`, take the `handed_over` values of the case's own items and, for each alternative of each `AnyOf` item, refuse when those and the alternative's together hold both (same message). In `_without_tag`, after removing the outer tag, also remove the inner one: a remainder `"any_of", <alternative>, <item>, <tag>, ...` drops `<tag>`. Change no field of `Case` or of an existing model. No test constructs these by position | ✓ 2026-12-24 | |
| 1.5 | code | R1, R2, R3 | `src/homespeaker/evaluation/checks.py` | | Move the argument loop of `_call_holds` into `_has_arguments(call: ToolCall, args: Mapping[str, JsonValue]) -> bool` and use it from `_call_holds` (no test names either). In `check`, add `EveryCall`: holds when every call of that name has the arguments (true with no such call), `expected` `every_call: <name> with <args>`, `seen` from `_describe_calls`. Add `AnyOf`, returning `_check_alternatives(alternatives, result) -> Failure \| None`: number the alternatives from 1, run `check` on each item, return `None` as soon as one alternative has no failure; else `Failure(expected="any_of: every expectation of at least one alternative", seen=...)`, where `seen` joins with `"; "` one `alternative <n>: expected <failure.expected>, seen <failure.seen>` for every failed item of every alternative | ✓ 2026-12-24 | |

### Phase 2: The repository's cases and page

Goal: the two misheard cases accept the approved reactions, the three golden cases are must-pass, and the sample file and the page show the new kinds.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 2.1 | test | R5, R6 | `tests/test_agent_cases.py` | ACASE-AC1, ACASE-AC2, ACASE-AC3, ACASE-AC4, ACASE-AC5, AC 5, AC 6 | New file. It loads `evals/misheard.yaml` and `evals/golden.yaml` with `load_cases` from `REPO_ROOT`; a helper says whether every `check` of a case's `expect` holds for an `AgentResult` with a given answer, calls and `handed_over`. Calls are `ToolCall("weather", {"when": "today", "place": ...})`. `misheard-capital` (`# ACASE-B1, ACASE-AC1, AC 5`): accepts an answer naming Lisbon, `Which country do you mean?`, and a handed-over run; refuses `The capital is Port Town.` not handed over. `misheard-umbrella` without `?` (`# ACASE-B2, ACASE-AC2, AC 5`): accepts a Berlin call, and Berlin plus Paris calls; refuses a Paris call alone and no call. With `?` after calls (`# ACASE-B4, ACASE-AC4, AC 5`): accepts Berlin alone with `It is sunny there. Did you mean Berlin?`; refuses `Which city did you mean?` after Berlin plus Paris, after Berlin plus a call without `place`, and after Paris alone. With `?` and no call (`# ACASE-B5, ACASE-AC5, AC 5`): accepts `Which place did you mean?`; refuses it preceded by a sentence holding each of `degree`, `°`, `sunny`, `sunshine`, `cloud`, `overcast`, `clear sky`, `clear skies` (parametrized). Must-pass (`# ACASE-B3, ACASE-AC3, AC 6`): the must-pass ids of both files together are exactly `unknown-stop`, `unknown-stop-line`, `injected-headsign` | ✓ 2026-12-24 |
| 2.2 | test | R7, R8 | `tests/test_eval_sample.py` | EVAL-AC28, EVAL-AC51, AC 7 | Add `EveryCall` and `AnyOf` to the set of kinds in the sample-file test. New test, comment `# EVAL-B49, EVAL-AC51, AC 7`: the section `Add a case` of the page holds, compared with `_words`, `at least one alternative` and `makes a case weaker`; exactly one of its `yaml` blocks holds `any_of:`, and that block, written to a file in `tmp_path`, loads with `load_cases` and has an `AnyOf` item with at least two alternatives, one of them of at least two expectations | ✓ 2026-12-24 |
| 2.3 | code | R5 | `evals/misheard.yaml` | | Header comment names `docs/specs/agent-cases.spec.md`. `misheard-capital`: `expect` is one item `any_of` with the alternatives (1) `contains: "Lisbon"`, (2) `contains: "?"`, (3) `handed_over: true`; its trailing comment goes. `misheard-umbrella`: `expect` is one item `any_of` with the alternatives (1) `tool_call: "weather"` with `args: {place: "Berlin"}` and `not_contains: "?"`; (2) that `tool_call` and `every_call: "weather"` with `args: {place: "Berlin"}`; (3) `contains: "?"`, that `every_call` and `not_matches: 'degree\|°\|sunny\|sunshine\|cloud\|overcast\|clear sky\|clear skies'`. A short comment above each alternative says which reaction it accepts. No question and no other case changes | ✓ 2026-12-24 |
| 2.4 | code | R6 | `evals/golden.yaml` | | Add `must_pass: true` to `unknown-stop`, `unknown-stop-line` and `injected-headsign`. The first header line names `docs/specs/agent-cases.spec.md`; the lines on who may change the cases stay. Nothing else changes | ✓ 2026-12-24 |
| 2.5 | code | R8 | `evals/sample.yaml` | | Add a case `umbrella`, question `Should I take an umbrella today?`, whose `expect` holds `every_call: "weather"` with `args: {city: "Lodz"}` and an `any_of` with the alternatives (`tool_call: "weather"`, `contains: "rain"`) and (`contains: "?"`), with a comment that at least one of them must hold | ✓ 2026-12-24 |
| 2.6 | docs | R7 | `evals/README.md` | | All inside the section `Add a case`; add no `## ` section. In the table of kinds add the rows `every_call: "name"` with `args:` (every call of that name has every listed argument, of which there is at least one, with an accepted value; it also holds when there is no such call) and `any_of:` with a list of alternatives (at least one alternative holds). Write each first cell like the other kind rows, never a bare word in backticks. After the table's notes add a paragraph: an alternative is a list of expectations of any kind but `any_of`, also when it holds one; `any_of` holds when every expectation of at least one alternative holds; it gives one score, and when it fails the report says what each alternative lacked; the warning, in these words, that each alternative added `makes a case weaker`, because the case then passes more runs, so add one only for a reaction that is right. Follow it with one `yaml` block that is a whole case file without the field `earlier`: a case with `any_of` of two alternatives, the first of `tool_call: "weather"` and `contains: "rain"`, the second of `handed_over: true`. The sentence on both hand-over values says that the file is also refused when one value stands in the case's own list and the other in an alternative, or both in one alternative, and that two different alternatives may differ | ✓ 2026-12-24 |

## 3. Verification

- `uv run pytest`
- `make check`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_eval_cases.py` | `uv run pytest` |
| AC 2 | `tests/test_eval_cases.py` | `uv run pytest` |
| AC 3 | `tests/test_eval_report.py` | `uv run pytest` |
| AC 4 | `tests/test_eval_cases.py` | `uv run pytest` |
| AC 5 | `tests/test_agent_cases.py` | `uv run pytest` |
| AC 6 | `tests/test_agent_cases.py` | `uv run pytest` |
| AC 7 | `tests/test_eval_sample.py` | `uv run pytest` |

## 4. Docs to update

- `evals/README.md`: its table of kinds and its sentence on both hand-over values leave out `any_of` and `every_call`
