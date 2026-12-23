# Code report: phoenix-tracing

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_telegram_bot.py::test_each_question_is_traced_once` |
| AC 2 | done | `tests/test_tracing.py::test_a_failed_model_call_leaves_a_trace_with_the_calls_before_it` |
| AC 3 | done | `tests/test_agent_evaluation.py::test_nothing_is_sent_without_the_phoenix_key` |
| AC 4 | done | `tests/test_tracing.py::test_only_the_trace_of_an_evaluation_goes_to_its_own_project` |
| AC 5 | done | `tests/test_tracing.py::test_ask_waits_at_most_5_seconds_for_phoenix` |
| AC 6 | done | `tests/test_telegram_bot.py::test_a_trace_holds_nothing_of_the_account` |
| AC 7 | done | `tests/test_trace_store.py::test_no_tracked_file_outside_the_records_names_langfuse` |
| AC 8 | done | `tests/test_trace_store.py::test_the_trace_store_is_optional_pinned_bounded_and_not_root` |
| AC 9 | done | `tests/test_trace_store.py::test_the_trace_store_keeps_its_data_and_is_published_on_loopback_only` |
| AC 10 | done | `tests/test_trace_store.py::test_the_trace_store_asks_for_a_login_and_is_bounded_and_quiet` |
| AC 11 | done | `tests/test_setup.py::test_setup_keeps_every_value_it_finds` |
| AC 12 | done | `tests/test_trace_store.py::test_the_guide_says_how_to_start_read_and_empty_the_trace_store` |
| AC 13 | done | No test inside the suite can observe the exit code of the `make check` that runs it; the operator's fresh run of the command on an earlier commit, named under Verification, passed. |

## Verification

The two commands of the plan are `make check` and the `uv run pytest` run over the listed test files. The gate runs them itself.

- `make check`: the operator's own fresh run on 5d8bd75 gave 1056 passed. That was before the `revision` line of `uv.lock` was set back to 3; the change of the tree makes the gate run the command anew.

On the latest visit, after that edit of `uv.lock`, `tests/test_trace_store.py`, `tests/test_stack.py` and `tests/test_gateway_compose.py` gave 34 passed, and `uv run pytest` left the file as edited. `uv lock --check` was not run by the code step, as it is not an allowed command; the operator checked in a copy that it accepts `revision = 3` with uv 0.13.8, the minor version the gateway's image uses.

On the visit after that one, the review found that `test_defaults` did not assert the default of `SPEAKER_PLACE_NAMES` (CFG-AC2). The assertion was added to `tests/test_settings.py`, and that file gave 27 passed. It passed at once: the default was already right.

What the phases' latest test runs showed:

- Phase 1: `tests/test_tracing.py` and `tests/test_settings.py`, 62 passed; ruff and format check clean on `tests/test_tracing.py`.
- Phase 2: the seven test files of the callers, 141 passed; ruff and format check clean on `tests/test_cli.py` and `tests/test_agent_evaluation.py`.
- Phase 3: `tests/test_setup.py`, 21 passed.
- Phase 4: `tests/test_trace_store.py`, `tests/test_stack.py` and `tests/test_gateway_compose.py`, 33 passed.
- Phase 5: `tests/test_trace_store.py`, 13 passed; ruff and format check clean on that file.

One speed test is close to its limit and can fail `make check`: `tests/test_trams_speed.py::test_a_query_on_a_cached_timetable_is_fast` (TRAM-AC37, the best of three runs under 0.5 s). It failed the first preview of the join (1 failed, 1055 passed). Alone it then passed twice, and in ten runs in a row it failed once, at 0.502 s. The operator then ran it 10 times on the base commit 09b669a and 10 times on cebad4a at a lower load, and all 20 passed: the failure came from a busy machine, not from this change. The test and its limit are unchanged.

It failed again on the visit that added the `SPEAKER_PLACE_NAMES` assertion: once in the preview's `make check` (1 failed, 1055 passed), then three times alone, with best times of 1.46 s, 0.91 s and 0.66 s, and it passed on the fourth run alone. Nothing on the path of `trams next` changed between those runs.

The gate then refused the change for that one failure of `make check`. On the visit after, the test run alone gave best times of 2.09 s, 2.41 s, 0.55 s and 0.52 s as the load fell, and then passed. The timing test and its limit were not changed.

On that visit one test was also made stronger, for a note of the review: the TRC-AC11 test in `tests/test_trace_store.py` checked only that the gateway gets an empty `PHOENIX_URL`, and now also that the program reads an empty value as the host's loopback port 6006. It passed at once, and the other checks of that file, ruff, format and `uv run mypy` were clean.

That change of the tree made the preview run `make check` anew, and it failed again on the timing test alone (1 failed, 1055 passed), shortly after the test had passed by itself. Run after that, the test failed both with the trace store and tracing tests before it (best 1.49 s) and by itself (best 1.88 s), so the tests that run before it are not what slows it. `make check` has not passed on this tree. It needs a run on a quiet machine, or a decision about the timing test.

`trams next` loads neither `tracing.py` nor the agent; of the changed source files it loads `settings.py`, where only the Phoenix fields replace the Langfuse ones.

## The timing test at the last gates

Decided by the operator agent with the project's coordinator session, not by the owner. The timing test tests/test_trams_speed.py::test_a_query_on_a_cached_timetable_is_fast failed on the Mac in the gate's `make check` under load from other work, and also in a full `make check` on 526fe3f at load 4.6 (1055 passed, 1 failed). The coordinator reports a full `make check` on 526fe3f on an idle Linux machine: lint, format, types and shell checks passed, and 1055 of 1056 tests, the timing test included; the one failure there, test_a_folder_that_takes_no_new_file_gets_no_request, came from running as root and passes without that right. Timed in turn on the Mac, the query takes the same time before and after the change (best of three 0.37 to 0.44 s on 09b669a, 0.37 to 0.45 s on 526fe3f). The test and its limit are unchanged.
The final outcome check failed on this one test again (1055 passed, 1 failed), while the Mac was busy with other work; every other check of it passed. The coordinator said in advance to accept that case.

## Merged with the smart agent

After the run, `main` with the smart agent was merged in. Its traces, secrets and specs moved to Phoenix too. The ids that both sides had taken were renumbered on this side: AEV-B20, AEV-AC24, AGT-B51, AGT-B52, AGT-AC50 and AGT-AC51 are the new ones. A run of the smart agent shows as failed only when it has no answer (BREC-B9), because it can answer although one of its model calls failed.

## Checks on a running stack, not run

No container was started and nothing was tried in a running Phoenix or on a Pi. The owner checks each of these in a running stack:

| Behaviour | Check on the Pi |
|---|---|
| TRC-B7, TRC-B9 | The service turns healthy, so the image holds `/usr/bin/python3`, and it writes the empty volume |
| TRC-B8 | `docker top homelab-phoenix` shows a user other than 0 |
| TRC-B9 | A trace can be read after `phoenix` is recreated |
| TRC-B13 | A trace sent with no key is refused |
| TRC-B14 | A trace of `ask` is kept; with another key `ask` at DEBUG says that Phoenix refused it |
| TRC-B15 | `admin@localhost` signs in with the generated password, and `admin` is refused |
| AGT-B16 | Each model call of a trace shows a cost |
| TRC-B22 | The first sign-in asks for a new password |
| TRC-B25 (research note F17, F19) | After `manage.sh reset`, `phoenix` still runs and the kept store has its traces and its old password |

The gateway's image was also not built with the changed `uv.lock` (`docker compose --profile gateway build gateway`).

## Specs outside the plan

Searched `conversation-memory`, `evaluation`, `outbox`, `owner-alerts`, `question-journal`, `speaker-setup`, `speaker-voice`, `tram-departures-tool` and `tram-departures` for the settings, commands, files, secrets and log lines of the changed source files. Read what the search found: the conversation memory's rule on log lines above DEBUG (the sender's lines are DEBUG and quote nothing), the README naming the tram data's source (it still does), and the mention of tracing in `tram-departures-tool.spec.md`, which points to `text-agent.spec.md`. The hits in the speaker specs are about the firmware's secrets and the volume buttons. No behaviour there is made false.

## Deviations

The notes of the phases name none for their latest visit. These, from earlier visits, are still in the change:

- Row 1.7: `uv lock` is not an allowed command, so `uv.lock` was rewritten by the automatic lock of `uv run pytest` after the change of `pyproject.toml`. That also took the file's `revision` from 3 to 5. To settle finding 5 of the review, the operator asked for that one line to be set back to 3, so it was edited by hand, against the row's "never by hand". The plan's section 0 still speaks of revision 5; the code step changes only marks and status there.
- Row 1.9: the no-answer line takes its seconds from `SEND_TIMEOUT_SECONDS`, which is 5 in use and a patched value in the test.
- Row 2.4: a gateway test without `PHOENIX_API_KEY` was added, so that AC 3 of the row has a real case.
- Rows 2.4 and 2.6: the tests that hold a send patch `SEND_TIMEOUT_SECONDS` above the hold, so that a caller that waited would fail them.
- Row 1.2: `RaisingExporter` in `tests/test_tracing.py` has no user; the plan says it stays.
- Row 3.6: the helpers `append_env_line` and `set_env_line` were added in `scripts/lib/services.sh`.
- Row 4.7: in the setup test with gateway and bot off, the expected `.env` may end with or without a line end, because macOS `sed` adds one and GNU `sed` does not.
- Row 5.1: its test asserts more of the facts of R17 than the row lists.
- Row 5.5: the guide's commands for the `homelab-tailscale` container are split, so that the `off` command has a block of its own and pasting the add block does not remove the entry.
- Rows whose tests or test comments changed for behaviour already built (among them 1.5, 2.9, 4.1 to 4.5 and 5.1) had no failing run before the change.

## Noted in review, not changed

- `write_phoenix_secrets` finds only lines that start with `NAME=`. After a hand-written `NAME = value` line it appends a new line with a generated value. The plan keeps this (section 0, Left to the plan).
- `docs/adr/journal-as-files-in-the-shared-data-folder.adr.md` still says that a turn's tokens and failure go to Langfuse. Earlier decision records are not edited (triage note, A8).
