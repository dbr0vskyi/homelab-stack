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

## Added after the plan

PHX-B22 with PHX-AC23 (decision U2 of the ruling: git has to track the case file) was added to `docs/specs/evaluation-in-phoenix.spec.md` after the plan was written, so no plan row names it. `eval-send` and `eval --send` now send nothing when git does not track the suite's case file, or when git cannot be asked (not installed, or no repository), and say which in one line. Changes of a tracked file that are not committed are sent.

## Verification

The plan's commands are `make check` and `uv run pytest tests/test_evaluation_in_phoenix.py`. The preview of the last visit, `tempergraph self-check`, exited 127 with `tempergraph: the engine is not installed` and ran nothing, so that visit did not run `make check`; the gate's run is the evidence.

In the last visit, after the review's finding on two tests:

- `uv run pytest tests/test_evaluation_in_phoenix.py`: 104 passed
- `uv run ruff check` on that file and `uv run mypy`: clean; the file is formatted as `ruff format` asks

In the visit that built PHX-B22, where `tempergraph self-check` exited 127 with `tempergraph: the engine is not installed` and ran nothing:

- Before the source change, `uv run pytest tests/test_evaluation_in_phoenix.py` failed: the direct calls of `send_report` passed a case file that it did not take yet, and the refusals of PHX-AC23 did not happen.
- After it, `uv run pytest tests/test_evaluation_in_phoenix.py tests/test_brain_client.py tests/test_eval_check.py tests/test_eval_scores.py tests/test_eval_sample.py`: 181 passed
- `uv run ruff check src tests`, `uv run ruff format --check src tests` and `uv run mypy`: clean

The phases' own test runs, as their notes give them:

- Phase 1: `tests/test_evaluation_in_phoenix.py`: 15 passed (failed first on the missing module); `tests/test_tracing.py` and `tests/test_cli.py`: 78 passed, unchanged
- Phase 2: `tests/test_evaluation_in_phoenix.py`: 48 passed
- Phase 3: `tests/test_evaluation_in_phoenix.py` was run
- Phase 4: `tests/test_evaluation_in_phoenix.py`: 93 passed; ruff check, ruff format check and mypy clean
- Phase 5: `tests/test_evaluation_in_phoenix.py`: 94 passed; ruff check and format check clean on it

In the visit after the first review, once its findings were fixed:

- `uv run pytest tests/test_evaluation_in_phoenix.py tests/test_brain_client.py`: 114 passed
- ruff check and format check on those two files, and `uv run mypy`: clean

## Deviations

For PHX-B22, which no plan row names:

- `send_report` takes the case file too, `send_report(name, suite, suite_file, path, settings)`, where the plan's Sending module has no `suite_file`. The check is inside it, so nothing can be sent past it.
- `src/homespeaker/evaluation/suites.py` gained `find_suite_files`, which gives each suite with the path of its file. `find_suites` returns what it did.
- git is asked with `ls-files --error-unmatch` and `--literal-pathspecs`, so that an untracked file whose name holds a `*` is not taken for a tracked one that the pattern fits.
- The tests that send run in a git repository of their own, with the case file tracked.
- The two U2 rows of `docs/tasks/eval-phoenix.handoff.md` now say that git has to track the case file.
- The spec's `Depends on` has no `Outside:` row for git. The spec was left as it was committed.

One other file changed that no plan row names: `tests/test_brain_client.py` gained `import homespeaker.evaluation_in_phoenix` in the program that lists what every command but `brain` imports. `eval-send` is such a command, and without the line no test showed that it loads no LangChain or Deep Agents library (BSVC-B9).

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
- The test of a refused report (PHX-AC17) asserts the reason of each of its five cases.
- The test of unchanged files (PHX-AC20) makes its report with `eval` and its score file with `eval-accept`, where it wrote a made-up one by hand.
- The test of added scores (PHX-AC14) takes a run that raised as the run without a score, where it emptied the scores of a passed run.

## Tried against a real Phoenix

- An operator tried the command on a real local Phoenix 23.2.0 with two real reports. A first sending, a second one, a report with an added score, a sending broken off and repeated, and refused reports all behaved as the spec says.
- The code sessions made no request to a real Phoenix.
- That account does not name the refusals of PHX-B22, which tests with a real git cover, or the steps of `evals/README.md` for comparing two experiments in Phoenix, which follow research F9 and F10 (`docs/research/phoenix-datasets-and-experiments.rsrch.md`).

## Specs outside the plan

Searched for the commands, settings and messages that the changed files give to someone outside, and read the matching lines: `overview.spec.md`, `trace-store.spec.md`, `agent-traces.spec.md`, `brain-records.spec.md`, `brain-service.spec.md`, `follow-up-turn.spec.md`, `question-cases.spec.md`, `question-journal.spec.md`, `prompts.spec.md`, `telegram-bot.spec.md`. None was found to be made false.

For PHX-B22, searched the specs for `git`, `eval-send` and `eval --send` and read the matching lines of `agent-evaluation.spec.md`, `evaluation-report.spec.md`, `evaluation-scores.spec.md`, `speaker-setup.spec.md` and `dev-checks.spec.md`. None was found to be made false.
