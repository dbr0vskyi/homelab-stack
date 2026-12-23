---
task: eval-phoenix
complexity: complex
status: planned
specs: [docs/specs/evaluation-in-phoenix.spec.md, docs/specs/agent-evaluation.spec.md, docs/specs/text-agent.spec.md, docs/specs/settings.spec.md, docs/specs/evaluation-report.spec.md, docs/specs/evaluation.spec.md]
---

# Plan: show evaluations in Phoenix

## 0. Hand-off

- Triage note: `docs/tasks/eval-phoenix.triage.md`; hand-off: `docs/tasks/eval-phoenix.handoff.md`
- Specs read: `docs/specs/evaluation-in-phoenix.spec.md`, `docs/specs/agent-evaluation.spec.md`, `docs/specs/text-agent.spec.md`, `docs/specs/settings.spec.md`, `docs/specs/evaluation-report.spec.md`, `docs/specs/evaluation.spec.md`
- Why this design: the sending reads a saved report and the suite's case file and calls Phoenix's REST API with the standard library, so nothing in an evaluation, its report or the merge check depends on Phoenix and no dependency is added. The sender that traces already use (no redirect, no proxy) moves to a module of its own and gives back the answer's body, which both use.

**Files.** New: `src/homespeaker/phoenix_http.py` (the sender), `src/homespeaker/evaluation_in_phoenix.py` (all of the sending), `tests/test_evaluation_in_phoenix.py` (every new test and criterion), `tests/fake_phoenix.py` (the fake). Changed: `src/homespeaker/tracing.py`, `src/homespeaker/cli.py`, `evals/README.md`, `CHANGELOG.md`. The report, its models, the case and score files and the merge check do not change; no report field is added.

**Sender.** `phoenix_http.send_once(request, *, timeout) -> bytes` is the opener of `tracing.post_once` with `_NoRedirect` and the empty `ProxyHandler`, returning the body. `phoenix_http.failure_reason(error) -> str` is `tracing._reason` moved, with the same texts. `tracing.post_once` keeps its name, signature and `None` result and calls `send_once`, so the tests that replace it (`tests/test_tracing.py`, `tests/test_cli.py`) stay unchanged and guard this.

**Sending module.** `send_report(name, suite, path, settings) -> None` raises `NotSentError` (no request was made: the key or the report does not allow it) or `PhoenixError` (Phoenix did not take it); each message is one line. In this order:

1. No `PHOENIX_API_KEY`: the message names it.
2. Read the report with `read_report`. No file: say so with `uv run homespeaker eval <name>`. Not readable or not a report: say so without the error's text.
3. Refuse when `report.suite` is not `name` (also none), when `cases_fingerprint` is missing, and when it differs from `cases_fingerprint(suite.cases)` or a case id of the report is not one of the suite's.
4. `POST /v1/datasets/upload?sync=true`: `action` `update`, `name`, and per case of `suite.cases`, in file order: `inputs` `{question, earlier: [{question, answer}]}`, `outputs` `{expect: [...]}` (the case's expectations dumped as JSON), `metadata` `{case_id}`, `example_ids` the id. Nothing that varies between reports goes in. Gives `dataset_id`.
5. `GET /v1/datasets/{dataset_id}/examples`: maps each example's `id` (the case id) to its `node_id`; a case without one is a `PhoenixError`.
6. `GET /v1/datasets/{dataset_id}/experiments`, following `next_cursor` as `?cursor=`: take the first whose `metadata.report` equals the report's identity.
7. Else `POST` to the same path: `name`, `metadata`, `repetitions`, no `version_id` (the latest).
8. `GET /v1/experiments/{id}/runs`, following `next_cursor`: the held runs by (`dataset_example_id`, `repetition_number`).
9. For each run of each case: if not held, `POST /v1/experiments/{id}/runs`. A held run is never sent again (without an error it answers 409, with one it loses its evaluations). Then `POST /v1/experiment_evaluations` for each of its scores, every time: Phoenix updates the one of that name, so a changed added score is replaced. A removed one stays, as no behaviour asks for deletion.

**Values.**

- Identity: a copy of the report with only the `CODE` scores in each run, `model_dump(mode="json", exclude_defaults=True)`, as JSON with sorted keys and no spaces, SHA-256 in hex. Leaving defaults out keeps it the same when a run without scores gets its first added one, and when the report gains a field with a default. Computed before masking.
- Experiment name: `<suite>: <prompt> <12 digits>, <prompt> <12 digits>` in the order of `prompts`; the suite alone without prompts.
- Experiment metadata: `prompts`, `models` (both `{}` when the report has none), `cost_usd` (`null` when not known), `share_passed`, `stopped_at_limit`, `report` (the identity).
- `repetitions`: the largest number of runs of a case, at least 1.
- Run: `dataset_example_id` the `node_id`, `repetition_number` from 1, `output` the answer (`null` when none), `error` only when the run raised, `start_time` 00:00 UTC of `made_on` (of 1970-01-01 without a date), `end_time` that plus `seconds` (0 when none). The times come from the report alone, so a second sending gives the same ones.
- Evaluation: `experiment_run_id`, `name`, `annotator_kind`, `start_time` and `end_time` both the run's `end_time`, `result` with those of `score`, `label` and `explanation` that are not `None` (always present, `{}` when none; a score of 0 is kept), `metadata`.
- Name within a run, in the report's order: the first of a name keeps it, the n-th is `<name> <n>`; a name already given in that run (an added score literally called `contains 2`) counts n up until the name is free. So a name already sent never changes when scores are appended.

**Requests.** `PHOENIX_URL` without its trailing `/`; `Authorization: Bearer <key>`; `Content-Type: application/json`; ids percent-encoded in paths. One helper sends every request: it applies `redaction.redact` to every string, keys included, of the body, waits `REQUEST_TIMEOUT_SECONDS = 30.0`, and turns any error into `PhoenixError(...) from None` with `failure_reason`; a bare `OSError` or `http.client.HTTPException` (the connection closed with no answer) reads "Phoenix gave no answer". No body of an answer, no address and no key goes into a message. Nothing is retried; the first failure ends the sending. Answers are read with small pydantic models that ignore other fields (`{"data": ...}`, lists with `next_cursor`); one that does not fit is "Phoenix's answer could not be read".

**Command line** (small: standing decision 2). `eval-send <suite> [--report PATH]` loads the settings (exit 2 as elsewhere), then calls a helper that `eval --send` shares: find the suites, refuse an unknown one with `_unknown_suite`, call `send_report` inside `redacted_logs`, and print `Not sent to Phoenix: <message>` on stderr. Exit codes: 0 sent in full; `EXIT_NOT_SENT = 1` for `PhoenixError`; 2 for `NotSentError`, settings or suites. A sending prints nothing when it succeeds. `eval --send` calls the helper after both report files are written, with the suite's report path, and ignores its result; when that file could not be written it prints `Not sent to Phoenix: the report was not written.` An interrupted evaluation writes no report and so sends none. The helper reads the case file anew, so a file edited during the evaluation is refused by step 3.

**Tests.** `fake_phoenix.py` replaces `send_once` in the sending module and keeps state as research F1 to F9 say: datasets with versions, examples with `id` and `node_id`, experiments that copy the examples of their version, one run per experiment, example and number (409), one evaluation per run and name (updated), 507 when full, experiments listed in pages, and a switch that breaks off after a given number of requests. Redirect, proxy and host (AGT-AC48) are tested through a replaced `socket.create_connection`, as `tests/test_tracing.py` does (`FakeSocket`). Reports come from `run_cases` with a made-up suite and a fake answer function; all data is invented and hosts end in `.example`. Each new test carries its `PHX-AC`, `AEV-AC46`, `AGT-AC48` or `CFG-AC5` id. `tests/test_eval_sample.py` pins headings of `evals/README.md`: the new part is a section of its own at the end, and no command is added under the existing headings.

**Check by hand** (no row, no test depends on it; standing decision 3). Nothing of the research was run, and the `{"data": ...}` envelopes, that the run listing's `dataset_example_id` is the `node_id` and that `"output": null` is accepted are assumed. When a local Phoenix 23.2.0 can be run, bound to 127.0.0.1 and removed afterwards, try these and research F3, F6 and F7 against it; where Phoenix differs, the code and the fake follow Phoenix. The code report says whether this was done.

**README** (R13): what a dataset and an experiment are (research F11); `PHOENIX_URL` and `PHOENIX_API_KEY`; `uv run homespeaker eval-send <suite>`, `--report` and `eval --send`; only the repository's suites, unchanged since the report; the side menu `Datasets & Experiments`, the suite's dataset, its `Experiments` tab, tick two experiments and `Compare` (the oldest ticked one is the base and its cases are listed; a selector picks the run number). No address or device name.

**Left to the plan**, by line of the hand-off and triage rows:

- U9: run and evaluation times under Values (R7, R8). U10: exit codes and the 30 seconds under Requests and Command line (R12). U11: missing values and `stopped_at_limit` under Values (R6); no suite or cases fingerprint is refused (R11).
- Recognising a report: Identity (R5). Example content: step 4 (R3). `node_id`: step 5 (R7). 409 and order of evaluations: step 9 (R9). Empty `result` and numbered-name collision: Values (R8).
- Unmasked error text in the report: masked on sending, the file untouched (R10). Changed or removed added score: step 9 (R9).
- Report not written or interrupted: Command line (R2). No report or no report file: step 2 (R11).
- Dataset or experiment made, edited or deleted by hand: no extra code; `update` overwrites or makes it anew (R4, R5).
- Renamed or removed suite, experiments kept and counting toward the 2 GiB (TRC-B17), no trace and no link to traces: no requirement, as no behaviour asks for deletion, tracing or a link.
- Two sendings of one report at once: no lock; PHX-B15 covers sending to an experiment that exists, and the owner runs the command by hand.
- Trial by hand: Check by hand. README text: README (R13). Standing decisions 1 and 2: Files, Sender and Command line.

**Reach.** `report.py`, `suites.py`, `fingerprints.py`, `runner.py`, `scores.py`, `agent_evaluation.py` and `redaction.py` are used as they are.

**Files opened beyond the reading list:** `tempergraph.commands.json` and `Makefile` (verification commands), `tests/conftest.py` (fixtures), `tests/test_cli.py` around its use of `post_once`, `README.md` and `CHANGELOG.md` (what the change makes incomplete; `README.md` stays true, so it is not listed), `EVAL-B2`, `EVAL-B33` and `EVAL-B37`.

**Verification.** `make check` runs every test, so every test that carries an id of a spec this run edits.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | `homespeaker eval-send <suite>` sends the suite's latest report, or with `--report <path>` that saved report, to the Phoenix at `PHOENIX_URL` and to no other host or port, without following a redirect or using a proxy | PHX-B1, PHX-B2, PHX-AC1, PHX-AC2, AGT-B49, AGT-B50, AGT-AC48 |
| R2 | AC 2 | `homespeaker eval --send` sends the suite's report once it is written, as `eval-send` does; the exit code stays the verdict's, and without `--send` nothing is sent | AEV-B40, AEV-AC46, AEV-B10, AEV-B7, AEV-B38 |
| R3 | AC 3 | The dataset has the suite's name and one example for each case of the case file, with the case's id, question, earlier exchanges and expectations, also for a case without a run | PHX-B3, PHX-AC3, EVAL-B2, EVAL-B33, EVAL-B37 |
| R4 | AC 4, AC 5 | One `update` upload keeps the dataset equal to the case file: unchanged cases add nothing; a changed, added or removed case changes it; earlier experiments keep their examples, runs and evaluations | PHX-B4, PHX-B5, PHX-B6, PHX-AC4, PHX-AC5, PHX-AC6 |
| R5 | AC 6, AC 9 | Each report is one experiment: a report that differs only in `LLM` and `HUMAN` scores from a sent one is found among all of the dataset's experiments and reaches it, any other gets a new one | PHX-B7, PHX-B14, PHX-AC7, PHX-AC14, EREP-B12 |
| R6 | AC 6 | The experiment's name holds the suite and each prompt with 12 digits of its fingerprint; its metadata holds the prompts' fingerprints, the models, the cost and the share of cases passed | PHX-B8, PHX-B9, PHX-AC8, PHX-AC9, PRM-B6, EREP-B2, EREP-B3, EVAL-B21, EVAL-B32 |
| R7 | AC 7 | Every run of every case is a run on the case's example, numbered from 1, with its answer, time and error; the repetitions are the largest number of runs of a case, at least 1 | PHX-B10, PHX-B11, PHX-AC10, PHX-AC11 |
| R8 | AC 8 | Every score of a run is an evaluation with name, kind, score, label, explanation and metadata, also without a score; scores of one name get names of their own | PHX-B12, PHX-B13, PHX-AC12, PHX-AC13, EREP-B10 |
| R9 | AC 9 | Sending again, after a sending that ended or broke off, leaves one dataset, one experiment and each run and evaluation once | PHX-B14, PHX-B15, PHX-AC15 |
| R10 | AC 7, AC 8, AC 10 | No value of a secret setting is stored in Phoenix or printed: it is replaced by `**********` | PHX-AC22, CFG-B5, CFG-AC5 |
| R11 | AC 11 | Only a suite of `evals/` is sent, and only a report that names it and holds the fingerprint of its file's cases; otherwise no request is made and the reason is said | PHX-B16, PHX-B17, PHX-AC16, PHX-AC17, EREP-B1, EREP-B4, EREP-B15 |
| R12 | AC 10 | Without `PHOENIX_API_KEY`, or when Phoenix refuses, is full, redirects, cannot be reached or does not answer, one line says so without the key; report, case files, score files and verdict stay as they are | PHX-B18, PHX-B19, PHX-B20, PHX-AC18, PHX-AC19, PHX-AC20, AGT-AC48, CFG-B2 |
| R13 | AC 12 | `evals/README.md` explains what a dataset and an experiment are, where Phoenix shows them and how two prompt versions are compared there | PHX-B21, PHX-AC21 |

## 2. Phases

### Phase 1: One sender for Phoenix

Goal: a module of its own sends one request to the named host only and gives back the answer's body and the wording of a failure; traces are sent through it and nothing about them changes (R1, R12).
Weight: light

### Phase 2: A report's cases become a dataset

Goal: given a suite and a sendable report, Phoenix holds the suite's dataset as the case file has it; a report that may not be sent, or a missing key, makes no request; a failed request ends in one reason without the key; every body is masked (R3, R4, R10, R11, R12).
Weight: light

### Phase 3: A report becomes an experiment

Goal: the dataset has one experiment of the report with every run and score, and sending again, after a full or a broken sending or with added scores, leaves everything once (R5, R6, R7, R8, R9, R10).
Weight: heavy (many-tests)

### Phase 4: The commands

Goal: `homespeaker eval-send` and `homespeaker eval --send` send a report, print one line for each failure and leave files and the verdict as they are (R1, R2, R11, R12).
Weight: light

### Phase 5: The pages

Goal: the owner reads in `evals/README.md` how to send a report and compare two prompt versions, and the changelog names the new command and option (R13).
Weight: light

## 3. Verification

- `make check`
- `uv run pytest tests/test_evaluation_in_phoenix.py`

## 4. Docs to update

- `evals/README.md`: it says nothing of datasets, experiments or sending a report (PHX-B21)
- `CHANGELOG.md`: its Unreleased section names neither `eval-send` nor `eval --send`
