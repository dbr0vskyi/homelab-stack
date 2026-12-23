# Code report: eval-phoenix

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_evaluation_in_phoenix.py::test_eval_send_sends_a_saved_report_of_the_suite` |
| AC 2 | done | `tests/test_evaluation_in_phoenix.py::test_eval_with_send_sends_its_report_and_keeps_the_verdict` |
| AC 3 | done | `tests/test_evaluation_in_phoenix.py::test_the_first_sending_makes_a_dataset_with_an_example_for_each_case` |
| AC 4 | done | `tests/test_evaluation_in_phoenix.py::test_a_later_report_of_unchanged_cases_adds_nothing_to_the_dataset` |
| AC 5 | done | `tests/test_evaluation_in_phoenix.py::test_the_dataset_follows_the_case_file` |
| AC 6 | done | `tests/test_evaluation_in_phoenix.py::test_the_metadata_of_the_experiment_says_what_was_measured` |
| AC 7 | done | `tests/test_evaluation_in_phoenix.py::test_every_run_is_a_run_of_the_experiment` |
| AC 8 | done | `tests/test_evaluation_in_phoenix.py::test_every_score_of_a_run_is_an_evaluation` |
| AC 9 | done | `tests/test_evaluation_in_phoenix.py::test_a_report_with_added_scores_reaches_its_experiment` |
| AC 10 | done | `tests/test_evaluation_in_phoenix.py::test_eval_send_says_why_nothing_was_sent` |
| AC 11 | done | `tests/test_evaluation_in_phoenix.py::test_eval_send_refuses_a_name_that_is_no_suite` |
| AC 12 | done | `tests/test_evaluation_in_phoenix.py::test_the_page_leads_from_sending_reports_to_comparing_them` |

## Verification

The plan's commands are `make check` and `uv run pytest tests/test_evaluation_in_phoenix.py`. The preview, `tempergraph self-check`, exited 127 with `tempergraph: the engine is not installed` and ran nothing. `make check` was not run in this visit, so the gate's run is the evidence for both commands. The phases' own test runs, as their notes give them:

- Phase 1: `tests/test_evaluation_in_phoenix.py`: 15 passed (failed first on the missing module); `tests/test_tracing.py` and `tests/test_cli.py`: 78 passed, unchanged
- Phase 2: `tests/test_evaluation_in_phoenix.py`: 48 passed
- Phase 3: `tests/test_evaluation_in_phoenix.py` was run
- Phase 4: `tests/test_evaluation_in_phoenix.py`: 93 passed; ruff check, ruff format check and mypy clean
- Phase 5: `tests/test_evaluation_in_phoenix.py`: 94 passed; ruff check and format check clean on it

In the last visit, after the review's findings were fixed:

- `uv run pytest tests/test_evaluation_in_phoenix.py tests/test_brain_client.py`: 114 passed
- ruff check and format check on those two files, and `uv run mypy`: clean

## Deviations

One file changed that no plan row names: `tests/test_brain_client.py` gained `import homespeaker.evaluation_in_phoenix` in the program that lists what every command but `brain` imports. `eval-send` is such a command, and without the line no test showed that it loads no LangChain or Deep Agents library (BSVC-B9).

No phase reports a deviation from the plan's design. Details the notes name:

- Phase 1: the test reuses `FakeSocket` by importing it from `tests.test_tracing`.
- Phase 2: one test was added, for a dataset that lacks a case of the suite.
- Phase 3: the fake's break-off switch is `fail(..., after=n)`; a 507 there spares the evaluation route (research F8). The run without an answer of PHX-AC10 is the run that raised.
- Phase 4: row 4.2 is read with the plan's Command line section: `NotSentError` and `PhoenixError` print `Not sent to Phoenix: <message>`, while bad settings print `Invalid settings:` and bad suites `Cannot load the suites:`, as elsewhere. All of them exit as the plan says. Test reports are built from the suite as `find_suites` loads it, since loading sets run counts that change the cases fingerprint.
- Phase 5: the section of `evals/README.md` also links Phoenix's documentation and says that sending again repeats nothing and adds later judge scores.

Changed after the phases, in `tests/test_evaluation_in_phoenix.py`:

- The sender's test of failed connections now asserts that the one connection goes to the host and port of the request (AGT-AC48).
- The PHX-AC13 test has two `contains` checks in one case, with another check between them, so it shows `contains 2` and that the number counts one name only.
- The failed `max_words` score of the PHX-AC12 test comes from `run_cases`, and no run's answer is set by hand.
- The criterion ids were removed from tests that do not show the criterion's condition: no report file or an unreadable one (PHX-AC17), a dataset that lacks a case (PHX-AC19), and `eval-send` saying why nothing was sent (PHX-AC16).

- The tests of the dataset and the experiment called `send_report` directly. Those that send successfully now run `homespeaker eval-send`, so that each acceptance criterion has a test that starts at a command. The tests of refusals and failed requests still call `send_report`.
- The test of what `eval-send` says when nothing is sent gained the cases without `PHOENIX_API_KEY` (PHX-AC18) and with Phoenix unreachable, and checks for one line and an unchanged report.
- Each test named under Rows carries its task criterion id (`AC <n>`); the test of `eval --send` also carries `AC 10`, and now checks the one line, the absent key and the kept report.
- The tests of the experiment's metadata (its name too) and of added scores (nothing twice) assert more of their task criteria.
- The separate test of PHX-AC6 was merged into `test_the_dataset_follows_the_case_file`, so that the one test of `AC 5` shows both the changed dataset and the unchanged earlier experiment.

## Not tried against a real Phoenix

- The plan's check by hand was not done, in the phases or in this visit: no request was made to a real Phoenix. The `{"data": ...}` envelopes (among them `{"data": {"examples": [...]}}`), the `dataset_example_id` of the run listing being the `node_id`, and `"output": null` being accepted are still assumed.
- The steps of `evals/README.md` for finding and comparing experiments in Phoenix were not tried on a running Phoenix. They follow research F9 and F10 (`docs/research/phoenix-datasets-and-experiments.rsrch.md`), which were read in Phoenix's source and guide.

Try both against a local Phoenix 23.2.0, bound to 127.0.0.1, before relying on them.

## Specs outside the plan

Searched for the commands, settings and messages that the changed files give to someone outside, and read the matching lines: `overview.spec.md`, `trace-store.spec.md`, `agent-traces.spec.md`, `brain-records.spec.md`, `brain-service.spec.md`, `follow-up-turn.spec.md`, `question-cases.spec.md`, `question-journal.spec.md`, `prompts.spec.md`, `telegram-bot.spec.md`. None was found to be made false.
