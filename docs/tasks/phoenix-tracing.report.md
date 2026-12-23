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
| AC 13 | done | No test inside the suite can observe the exit code of the `make check` that runs it; the latest run of the command, named under Verification, passed. |

## Verification

The two commands of the plan are `make check` and the `uv run pytest` run over the listed test files. The gate runs them itself.

- `make check`, run on the built change before this report was brought up to date: passed (ruff, format check, mypy, shell syntax and pytest, 1056 passed, 1 deselected).

What the phases' latest test runs showed:

- Phase 1: `tests/test_tracing.py` and `tests/test_settings.py`, 62 passed; ruff and format check clean on `tests/test_tracing.py`.
- Phase 2: the seven test files of the callers, 141 passed; ruff and format check clean on `tests/test_cli.py` and `tests/test_agent_evaluation.py`.
- Phase 3: `tests/test_setup.py`, 21 passed.
- Phase 4: `tests/test_trace_store.py`, `tests/test_stack.py` and `tests/test_gateway_compose.py`, 33 passed.
- Phase 5: `tests/test_trace_store.py`, 13 passed; ruff and format check clean on that file.

One speed test is close to its limit and can fail `make check`: `tests/test_trams_speed.py::test_a_query_on_a_cached_timetable_is_fast` (TRAM-AC37, the best of three runs under 0.5 s). It failed the first preview of the join (1 failed, 1055 passed). Alone it then passed twice, and in ten runs in a row it failed once, at 0.502 s. The operator then ran it 10 times on the base commit 09b669a and 10 times on cebad4a at a lower load, and all 20 passed: the failure came from a busy machine, not from this change. The test and its limit are unchanged.

The gate's check of the previous attempt still ended with `make check` failed (1 failed, 1055 passed), and the latest previews show that run as reused, not run again. Run alone on the latest visit, `tests/test_trams_speed.py` passed. `trams next` loads neither `tracing.py` nor the agent; of the changed source files it loads `settings.py`, where only the Phoenix fields replace the Langfuse ones. The gate needs a fresh run of `make check` on a machine that is not busy.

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

The gateway's image was also not built with the rewritten `uv.lock` (`docker compose --profile gateway build gateway`).

## Specs outside the plan

Searched `conversation-memory`, `evaluation`, `outbox`, `owner-alerts`, `question-journal`, `speaker-setup`, `speaker-voice`, `tram-departures-tool` and `tram-departures` for the settings, commands, files, secrets and log lines of the changed source files. Read what the search found: the conversation memory's rule on log lines above DEBUG (the sender's lines are DEBUG and quote nothing), the README naming the tram data's source (it still does), and the mention of tracing in `tram-departures-tool.spec.md`, which points to `text-agent.spec.md`. The hits in the speaker specs are about the firmware's secrets and the volume buttons. No behaviour there is made false.

## Deviations

The notes of the phases name none for their latest visit. These, from earlier visits, are still in the change:

- Row 1.7: `uv lock` is not an allowed command, so `uv.lock` was rewritten by the automatic lock of `uv run pytest` after the change of `pyproject.toml`, not by hand. The file's `revision` also went from 3 to 5.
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
