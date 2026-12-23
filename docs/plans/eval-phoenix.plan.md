---
task: eval-phoenix
complexity: complex
status: in-progress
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

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 1.1 | test | R1, R12 | `tests/test_evaluation_in_phoenix.py` | AGT-AC48 | New file. Through a replaced `socket.create_connection` (a fake socket as `FakeSocket` of `tests/test_tracing.py`), `phoenix_http.send_once` returns the body of a 200 answer; for a redirect (301, 302, 303, 307, 308, to another host and to the same one) with `HTTP_PROXY` set to a third host it raises `HTTPError` after one connection to the host and port of the request only; `failure_reason` gives its fixed texts for redirect, 401, 507, unreachable and time-out, none holding the key or the answer's body. Invented data, `.example` hosts | ✓ 2026-12-23 |
| 1.2 | code | R1, R12 | `src/homespeaker/phoenix_http.py` | | New module: `send_once(request: urllib.request.Request, *, timeout: float) -> bytes` with the opener of `tracing.post_once` (empty `ProxyHandler`, `_NoRedirect`), returning the answer's body; `failure_reason(error: Exception) -> str` is `tracing._reason` with the same texts | ✓ 2026-12-23 |
| 1.3 | code | R1, R12 | `src/homespeaker/tracing.py` | | `post_once` keeps its name, signature and `None` result and calls `phoenix_http.send_once`; `_NoRedirect` and `_reason` are removed and `failure_reason` is used in their place, with the imports that become unused removed. No test pins the removed names; `tests/test_tracing.py` and `tests/test_cli.py` replace `post_once` and stay unchanged | ✓ 2026-12-23 |

### Phase 2: A report's cases become a dataset

Goal: given a suite and a sendable report, Phoenix holds the suite's dataset as the case file has it; a report that may not be sent, or a missing key, makes no request; a failed request ends in one reason without the key; every body is masked (R3, R4, R10, R11, R12).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 2.1 | test | R3, R4 | `tests/fake_phoenix.py` | PHX-AC3 | New fake that replaces `send_once` in the sending module and records every request: `POST /v1/datasets/upload?sync=true` with action `update` keeps datasets by name, a new version only when the examples change, and examples with `id` and `node_id`; `GET /v1/datasets/{id}/examples`; `{"data": ...}` envelopes as research F1 to F9 say. It can refuse with a given status (401, 507), raise a time-out, `URLError` or a bare `OSError`, and answer with a body that does not fit | ✓ 2026-12-23 |
| 2.2 | test | R3, R4 | `tests/test_evaluation_in_phoenix.py` | PHX-AC3 | With reports from `run_cases`, a made-up suite and a fake answer function: a first `send_report` leaves one dataset named for the suite with one example per case in file order (`question`, `earlier`, `expect`, `case_id`, id), also for a case without a run (stopped at the limit). Also (PHX-AC4) a second report of unchanged cases adds no dataset, example or version; (PHX-AC5) a changed, added and removed case changes the same example, adds one, leaves one out | ✓ 2026-12-23 |
| 2.3 | test | R11 | `tests/test_evaluation_in_phoenix.py` | PHX-AC17 | `send_report` raises `NotSentError` with one line and makes no request for a report that names another suite or none, holds no or another cases fingerprint, or holds a case id the suite does not have; also for no report file (the line names `uv run homespeaker eval <name>`) and for a file that is no report (without the error's text). Also (PHX-AC18) without `PHOENIX_API_KEY` the line names the variable and no request is made | ✓ 2026-12-23 |
| 2.4 | test | R10, R12 | `tests/test_evaluation_in_phoenix.py` | PHX-AC19 | A refused key, full storage, time-out, unreachable Phoenix, redirect, bare `OSError` or `http.client.HTTPException` ("Phoenix gave no answer") and an answer that does not fit each raise `PhoenixError` with one line that holds no key, address or answer body, and no further request follows. Also (CFG-AC5) a secret setting's value in a case question, in a key of an expectation's `args` or elsewhere in an uploaded body arrives as `**********`; each request has `Authorization: Bearer`, the URL without a doubled `/` and a 30 second time-out | ✓ 2026-12-23 |
| 2.5 | code | R3, R4, R10, R11, R12 | `src/homespeaker/evaluation_in_phoenix.py` | | New module: `NotSentError`, `PhoenixError`, `REQUEST_TIMEOUT_SECONDS = 30.0`, `send_report(name, suite, path, settings) -> None` with steps 1 to 5 of Sending module (key; `read_report`; suite name, `cases_fingerprint` and case ids; dataset upload with `update`; examples giving `node_id`, a missing one being `PhoenixError`), and the one request helper of Requests (masking of every string and key with `redact`, percent-encoded ids, pydantic models of answers, every error turned into `PhoenixError(...) from None`) | ✓ 2026-12-23 |

### Phase 3: A report becomes an experiment

Goal: the dataset has one experiment of the report with every run and score, and sending again, after a full or a broken sending or with added scores, leaves everything once (R5, R6, R7, R8, R9, R10).
Weight: heavy (many-tests)

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 3.1 | test | R5, R7, R8, R9 | `tests/fake_phoenix.py` | PHX-AC15 | Add experiments that copy the examples of the latest version, listed in pages with `next_cursor`; `POST` of an experiment; runs listed in pages, one per experiment, example and number (409 otherwise); `POST /v1/experiment_evaluations` keeping one per run and name (updated); 507 when full; a switch that breaks off after a given number of requests | ✓ 2026-12-23 |
| 3.2 | test | R5 | `tests/test_evaluation_in_phoenix.py` | PHX-AC7 | Two reports of one suite with equal prompts and models that differ in an answer or time give two experiments. Also (PHX-AC14) a report with added `LLM` and `HUMAN` scores, and a copy of a report under another name, reach the same experiment, also when it is found on a later page of the list and when the first run without scores gets its first score | ✓ 2026-12-23 |
| 3.3 | test | R6 | `tests/test_evaluation_in_phoenix.py` | PHX-AC8 | The experiment's name is `<suite>: <prompt> <12 digits>, ...` in the order of `prompts`, the suite alone without prompts. Also (PHX-AC9) its metadata holds `prompts`, `models`, `cost_usd` (`null` when not known), `share_passed`, `stopped_at_limit` and `report`; the upload carries no `version_id` | ✓ 2026-12-23 |
| 3.4 | test | R7 | `tests/test_evaluation_in_phoenix.py` | PHX-AC10 | Every run of every case is a run on the case's example `node_id`, numbered from 1, with `output` (`null` when none), `error` only when it raised, `start_time` 00:00 UTC of `made_on` (1970-01-01 without a date) and `end_time` that plus `seconds` (0 when none); a case without a run has none. Also (PHX-AC11) `repetitions` is the largest number of runs of a case, and 1 for a report without a run | ✓ 2026-12-23 |
| 3.5 | test | R8 | `tests/test_evaluation_in_phoenix.py` | PHX-AC12 | Each score is an evaluation with name, `annotator_kind`, the run's `end_time` as both times, `result` with score (0 kept), label and explanation (`{}` when none, also a null score) and metadata. Also (PHX-AC13) two `contains` scores give `contains` and `contains 2`, a `CODE` and a `HUMAN` score of one name stay apart, and an added score literally called `contains 2` moves the number up without renaming one already sent | ✓ 2026-12-23 |
| 3.6 | test | R9 | `tests/test_evaluation_in_phoenix.py` | PHX-AC15 | A sending broken off after each kind of request (experiment made, some runs, some evaluations) and sent again, and a full sending repeated, leave one dataset, one experiment and each run and evaluation once; no held run is posted again; a changed added score replaces its evaluation; runs listed over several pages are all found | ✓ 2026-12-23 |
| 3.7 | test | R4 | `tests/test_evaluation_in_phoenix.py` | PHX-AC6 | After a case was changed and one removed and a new report sent, the earlier experiment holds the examples, runs and evaluations that it held | ✓ 2026-12-23 |
| 3.8 | test | R10 | `tests/test_evaluation_in_phoenix.py` | PHX-AC22 | A secret setting's value in a run's answer, its error and a score's explanation is stored as `**********`; the report file is unchanged and sending it again adds no experiment, as the identity is computed before masking | ✓ 2026-12-23 |
| 3.9 | code | R5, R6, R7, R8, R9, R10 | `src/homespeaker/evaluation_in_phoenix.py` | | Add steps 6 to 9 of Sending module and the Values: identity (`CODE` scores only, `exclude_defaults=True`, sorted compact JSON, SHA-256, before masking), experiment found by `metadata.report` over all pages or created with name, metadata and `repetitions`, held runs by (`dataset_example_id`, `repetition_number`) over all pages, runs posted only when not held, every evaluation posted each time with the names and results of Values; all through the masking request helper | ✓ 2026-12-23 |

### Phase 4: The commands

Goal: `homespeaker eval-send` and `homespeaker eval --send` send a report, print one line for each failure and leave files and the verdict as they are (R1, R2, R11, R12).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 4.1 | test | R1 | `tests/test_evaluation_in_phoenix.py` | PHX-AC1 | `cli.main(["eval-send", suite])` in a temporary folder with a made-up `evals/` case file sends the suite's kept report to the host of `PHOENIX_URL` only, prints nothing and exits 0. Also (PHX-AC2) `--report` sends the named report and not the latest | ✓ 2026-12-23 |
| 4.2 | test | R11, R12 | `tests/test_evaluation_in_phoenix.py` | PHX-AC16 | `eval-send` with a name of no suite of `evals/`, also one a case file outside `evals/` names, exits 2, prints every suite's name and makes no request. A `NotSentError`, bad settings or bad suites exit 2; a `PhoenixError` exits 1; each prints `Not sent to Phoenix: <message>` on stderr without the key | ✓ 2026-12-23 |
| 4.3 | test | R12 | `tests/test_evaluation_in_phoenix.py` | PHX-AC20 | After a sending that succeeded and after one that failed, the report file, the case files and the score files in `evals/scores/` hold the bytes they held | ✓ 2026-12-23 |
| 4.4 | test | R2 | `tests/test_evaluation_in_phoenix.py` | AEV-AC46 | With a faked model, `eval --send` sends the report it wrote and exits with the verdict's code (0 and 1), also when the sending fails or the report does not allow it; without `--send` no request to the fake is made; when the suite's report file cannot be written it prints `Not sent to Phoenix: the report was not written.` and sends nothing | ✓ 2026-12-23 |
| 4.5 | code | R1, R2, R11, R12 | `src/homespeaker/cli.py` | | Add the `eval-send <suite> [--report PATH]` command and `eval --send`, sharing one helper that finds the suites, refuses an unknown one with `_unknown_suite`, calls `send_report` inside `redacted_logs` and prints `Not sent to Phoenix: <message>`; `EXIT_NOT_SENT = 1` for `PhoenixError`, 2 for `NotSentError`, settings or suites. `eval --send` calls it after both report files are written, ignores its result and, when the suite's file could not be written, prints that the report was not written. Imports stay inside the handlers; no test pins the handler signatures | ✓ 2026-12-23 |

### Phase 5: The pages

Goal: the owner reads in `evals/README.md` how to send a report and compare two prompt versions, and the changelog names the new command and option (R13).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 5.1 | test | R13 | `tests/test_evaluation_in_phoenix.py` | PHX-AC21 | A section of its own of `evals/README.md` explains dataset and experiment and names `PHOENIX_URL`, `PHOENIX_API_KEY`, `uv run homespeaker eval-send`, `--report`, `eval --send`, `Datasets & Experiments`, `Experiments` and `Compare`; the commands it gives parse with `build_parser` | ✓ 2026-12-23 |
| 5.2 | docs | R13 | `evals/README.md` | | Add a section at the end, with no command added under the existing headings: what a dataset and an experiment are (research F11); `PHOENIX_URL` and `PHOENIX_API_KEY`; `uv run homespeaker eval-send <suite>`, `--report` and `eval --send`; only the repository's suites, unchanged since the report; the side menu `Datasets & Experiments`, the suite's dataset, its `Experiments` tab, tick two experiments and `Compare` (the oldest ticked one is the base and its cases are listed; a selector picks the run number). No address or device name | ✓ 2026-12-23 |
| 5.3 | docs | R13 | `CHANGELOG.md` | | Under Unreleased, Added: `homespeaker eval-send` and `homespeaker eval --send` send a saved evaluation report to Phoenix as a dataset and an experiment | ✓ 2026-12-23 |

## 3. Verification

- `make check`
- `uv run pytest tests/test_evaluation_in_phoenix.py`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_evaluation_in_phoenix.py` | `uv run pytest tests/test_evaluation_in_phoenix.py` |
| AC 2 | `tests/test_evaluation_in_phoenix.py` | `uv run pytest tests/test_evaluation_in_phoenix.py` |
| AC 3 | `tests/test_evaluation_in_phoenix.py` | `uv run pytest tests/test_evaluation_in_phoenix.py` |
| AC 4 | `tests/test_evaluation_in_phoenix.py` | `uv run pytest tests/test_evaluation_in_phoenix.py` |
| AC 5 | `tests/test_evaluation_in_phoenix.py` | `uv run pytest tests/test_evaluation_in_phoenix.py` |
| AC 6 | `tests/test_evaluation_in_phoenix.py` | `uv run pytest tests/test_evaluation_in_phoenix.py` |
| AC 7 | `tests/test_evaluation_in_phoenix.py` | `uv run pytest tests/test_evaluation_in_phoenix.py` |
| AC 8 | `tests/test_evaluation_in_phoenix.py` | `uv run pytest tests/test_evaluation_in_phoenix.py` |
| AC 9 | `tests/test_evaluation_in_phoenix.py` | `uv run pytest tests/test_evaluation_in_phoenix.py` |
| AC 10 | `tests/test_evaluation_in_phoenix.py` | `uv run pytest tests/test_evaluation_in_phoenix.py` |
| AC 11 | `tests/test_evaluation_in_phoenix.py` | `uv run pytest tests/test_evaluation_in_phoenix.py` |
| AC 12 | `tests/test_evaluation_in_phoenix.py` | `uv run pytest tests/test_evaluation_in_phoenix.py` |

## 4. Docs to update

- `evals/README.md`: it says nothing of datasets, experiments or sending a report (PHX-B21)
- `CHANGELOG.md`: its Unreleased section names neither `eval-send` nor `eval --send`
