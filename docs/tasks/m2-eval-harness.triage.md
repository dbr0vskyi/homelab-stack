# Triage: m2-eval-harness

## Task

`docs/tasks/m2-eval-harness.task.md`: an evaluation harness for the text agent. It reads golden cases from YAML, checks them with plain code, and reports the results as text and JSON.

## Acceptance criteria

1. Golden cases are read from a YAML file; each has a unique id, a question, and at least one expectation.
2. A case can expect a call of a named tool with given arguments, that no tool is called, that the answer contains or does not contain a text, that the answer matches a pattern, and a largest number of words in the answer.
3. An expected argument can be given as an exact value or as a list of accepted values, and text is compared without regard to letter case or Polish diacritics.
4. A file with an unknown field, a repeated id, or a case without an expectation is refused before any case runs, with a message that names the case and the problem.
5. A case passes only when every expectation of it holds; a failed case reports each expectation that did not hold, with what was expected and what was seen.
6. A case whose function raises an error counts as failed with that error, and the other cases still run.
7. Each case can run several times; the report gives the share of its runs that passed.
8. The report gives the share of cases passed, the result of each case, and the median and 95th percentile of the time taken, as text for a person and as a JSON file for a program.
9. Two JSON reports can be compared: the comparison lists the cases that newly fail, the cases that newly pass, and the change in the median time.
10. The result is a failure when the share of cases passed is below a given threshold, or when a comparison lists a case that newly fails; the caller can turn it into an exit code.
11. The repository holds a sample file of at least 3 cases that shows every kind of expectation, and a page that explains to a Python learner how to add a case and why tool calls are checked by code and not by a model.

## Intent

- Goal: no prompt, model or tool of the assistant changes without a measurement. A person can run a set of golden cases against any question-to-answer function, see what got worse, and have a pass/fail result to gate on.
- In scope: the case file format and its validation; the expectation checks; running cases (several runs each, errors contained); the text and JSON report; the comparison of two reports; the pass/fail result; a sample case file; a learner page.
- Out of scope: a model as judge; joining the harness to the real agent; the 20 real cases; the agent and the tram tool themselves; a `homespeaker` command-line command (the caller turns the result into an exit code); network access; personal data in cases.
- Assumptions:
  - A1: the function under test has one shape: question text in, an object with answer text, a list of tool calls (name and arguments) and a time taken out. If wrong: the harness types and the later join to the agent change.
  - A2: the time taken is supplied by the function, not measured by the harness. If wrong: the harness times the call itself and a behaviour about timing is added.
  - A3: the harness lives in the `homespeaker` package, under `src/`, with tests in `tests/` and no new service. If wrong: the file names and the plan change.
  - A4: the sample file and the page are repository documents or fixtures with fake data. If wrong: the folder of the page changes.

## Existing documents

- `docs/specs/dev-checks.spec.md`: covers `make check`, strict types and tests with no network (DEV-B1, DEV-B2, DEV-B7). The harness code and its tests must meet them; it says nothing about evaluation.
- `docs/specs/settings.spec.md`: covers settings from the environment. The harness needs no new setting.
- `docs/specs/overview.spec.md`: the system as a whole. It names no evaluation capability, and a new component spec must be added to its Purpose.
- `docs/tasks/m2-text-agent.task.md`: a sibling task whose turn result (answer, tool calls with name and arguments, time) is the shape the harness takes (criterion 6 there).
- `docs/adr/`: no record is about evaluation or YAML.

## Uncertainties

- U1 terms: when a case runs several times, does the case count as passed in the share of cases when all of its runs pass, when any pass, or when a given share passes? Shapes which behaviours are written for the report, the comparison (newly fails or passes) and the threshold. Route: owner
- U2 terms: does an expected tool call match when the call has at least the given arguments (extra arguments allowed), or only when the arguments are equal? And with "no tool is called" and a named call, may other tool calls also occur? Shapes the expectation behaviours. Route: owner
- U3 names: what are the YAML field names and the way a case sets its number of runs and its expectations? Shapes the file format, which the sample and the page depend on. Route: docs
- U4 terms: does "matches a pattern" mean a regular expression found anywhere in the answer or matching the whole answer, and is it compared without regard to case and diacritics like other text? Shapes the pattern expectation. Route: docs
- U5 terms: what is a word for the largest number of words (split on whitespace, or letters only)? Detail of one check. Route: plan
- U6 terms: how is the 95th percentile computed on few values (nearest rank or interpolation), and what do the median and percentile report when a case ran zero times or the list is empty? Detail of the numbers. Route: plan
- U7 data: how does a case's compared tool-call argument value (number, list, nested value) meet diacritic and case folding: only for text, or also inside lists and nested values? Shapes criterion 3's behaviour. Route: docs
- U8 failures: what does the comparison do when the two reports share no case, or one has a case the other lacks? Shapes the comparison behaviours. Route: docs
- U9 dependencies: `pyyaml` is only a dev dependency in `pyproject.toml`; reading YAML in `src/` needs it at runtime. Detail of the plan (move it to the dependencies and update `uv.lock`). Route: plan
- U10 data: the JSON report's field names and where it is written (a path the caller gives). Detail of the plan once the format is a spec behaviour. Route: plan

## Gaps

- G1 spec gap: evaluation of an agent with golden cases (case file and its validation, expectations, running with repeated runs and errors, the report, comparison, pass/fail result). No spec owns it; the owner would be a new spec for the evaluation capability, to be added to `docs/specs/overview.spec.md`. Searched `docs/specs/` and the capability list for "eval", "golden", "case", "report", "median", "yaml": nothing. Findable
- G2 spec gap: comparing text without regard to letter case or Polish diacritics. The owner is the same evaluation capability (G1); no existing spec has a text comparison rule. Searched `docs/specs/` and `src/` for "diacritic", "casefold", "normalize", "unicode": nothing. Findable
- G3 spec gap: the two-report comparison and its failure result (newly failing cases, newly passing cases, change in median, threshold). Owned by the evaluation capability (G1). Searched `docs/specs/` for "compare", "threshold", "regression": nothing. Findable

## Owner decisions

- U1: When a case runs several times, when does the case count as passed?
  - Options: a) only when every run passed; b) when at least one run passed; c) when the share of passed runs reaches a given threshold
  - Default: a
  - If wrong: the share of cases passed and the newly failing list are stricter or looser than the owner wants, and the report behaviours are rewritten
- U2: How are the arguments of an expected tool call compared?
  - Options: a) every expected argument must be present and match, extra arguments are allowed; b) the arguments must be equal, with no extra
  - Default: a
  - If wrong: cases fail on harmless extra arguments, or pass on wrong extra ones, and the sample cases and behaviours are changed

## Route

- Deliver: code
- Route: discovery
