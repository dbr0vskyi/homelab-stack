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
| AC 13 | done | The criterion is the exit code of `make check` itself, which a test inside the suite that `make check` runs cannot observe. |

## Verification

The two commands of the plan are `make check` and the `uv run pytest` run over the listed test files. Their final run comes after this report, and the gate runs them itself. What the earlier test runs showed:

- Phase 1: `tests/test_tracing.py` and `tests/test_settings.py`, 51 passed; ruff and mypy clean on the changed Python files.
- Phase 2: the seven test files of the callers, 141 passed, the timing tests repeated 10 times; ruff and mypy clean.
- Phase 3: `tests/test_setup.py`, 21 failed before the code and 21 passed after it; ruff and mypy clean.
- Phase 4: `tests/test_trace_store.py`, `tests/test_stack.py` and `tests/test_gateway_compose.py`, 30 passed; ruff and mypy clean.
- Phase 5: `tests/test_trace_store.py`, 12 passed, the 3 new tests seen failing first; ruff clean.
- After the last change to the guide: `tests/test_trace_store.py`, 12 passed.
- Later visit of the phases: `tests/test_tracing.py`, 24 passed; the seven test files of the callers, 141 passed; `tests/test_setup.py`, 21 passed; `tests/test_trace_store.py`, `tests/test_stack.py` and `tests/test_gateway_compose.py`, 33 passed; `tests/test_trace_store.py`, 12 passed.
- Join, after the guide test was extended: `tests/test_trace_store.py`, 12 passed.
- After the review of the guide test and the failed-send test: `tests/test_tracing.py` and `tests/test_trace_store.py`, 36 passed.

Not run: nothing was tried in a running Phoenix or on a Pi, and no container was started. The owner checks these on the Pi:

- TRC-AC7, TRC-AC8, TRC-AC12, TRC-AC13, TRC-AC14, TRC-AC21 and the health check: the volume is writable by the image's user, `/usr/bin/python3` exists, the sign-in and the refusal of a wrong key.
- AGT-AC42: Phoenix shows a cost for a model call.
- The commands of the guide's `## Traces` part.

## Specs outside the plan

Searched `conversation-memory`, `evaluation`, `outbox`, `owner-alerts`, `question-journal`, `speaker-setup`, `speaker-voice`, `tram-departures-tool` and `tram-departures` for the settings, commands, files and messages of the changed source files. The one mention of tracing, in `docs/specs/tram-departures-tool.spec.md`, points to `text-agent.spec.md` and stays true. No behaviour there is made false.

## Deviations

- Row 1.7: `uv lock` is not an allowed command, so `uv.lock` was rewritten by the automatic lock of `uv run pytest` after the change of `pyproject.toml`, not by hand. The file's `revision` also went from 3 to 5.
- Row 1.9: the DEBUG line written after every send ("Sending the trace ended with ...") is gone. `PhoenixExporter` raises on a failure and the reason is logged instead.
- Row 1.9: the no-answer line takes its seconds from `SEND_TIMEOUT_SECONDS`, which is 5 in use and a patched value in the test.
- Row 2.4: a gateway test without `PHOENIX_API_KEY` was added, so that AC 3 of the row has a real case.
- Rows 2.4 and 2.6: the tests that hold a send patch `SEND_TIMEOUT_SECONDS` above the hold, so that a caller that waited would fail them.
- Row 1.2: `RaisingExporter` in `tests/test_tracing.py` has no user; the plan says it stays.
- Row 3.6: the helpers `append_env_line` and `set_env_line` were added in `scripts/lib/services.sh`.
- Row 4.7: in the setup test with gateway and bot off, the expected `.env` may end with or without a line end, because macOS `sed` adds one and GNU `sed` does not.
- Row 5.5: after review, the guide's commands for the `homelab-tailscale` container were split, so that the `off` command has a block of its own and pasting the add block does not remove the entry.
- Row 1.2: its later change was a comment only (AGT-B16 in place of AGT-AC42), so no failing run preceded it.
- Row 2.9: the rewritten test of AEV-AC22 passed at once, as the behaviour was already built; no source file changed.
- Phase 4: the later change to `tests/test_trace_store.py` was to test comments only (the B ids the rows name), so no failing run preceded it.
- Row 5.1: after review, and after the row was marked, its test also asserts the recreation of the gateway, the bot and Phoenix and more of the facts of R17 (new password, a missed run is not made up, the age is set when the store is new, no backup, users and passwords are deleted too, sign-out after a new secret, a value that is too short). It passed at once, as the guide already stated them.
- Row 5.1: after a second review, its test reads the subsections "Signing in the first time" and "Opening a trace", and asserts in them where the first password is and the step that opens a trace. It passed at once, as the guide already stated both.
- Row 1.5: after review, the failed-send test of AGT-AC19 runs `ask` and asserts its exit code and output, where it called `run_turn` before. It passed at once, as the behaviour was already built.

## Noted in review, not changed

No row or finding asks for a change here, so the code is as the plan describes it. The owner decides whether any of these is worth a task.

- `PhoenixExporter` uses `urllib`'s default redirect handling. A 301, 302 or 303 from a proxy in front of `PHOENIX_URL` would be followed as a GET that keeps the `Authorization` header, and a 2xx answer would count as sent, with no DEBUG line.
- `urlopen` honours `HTTP_PROXY` and `HTTPS_PROXY`. On a host with a proxy set and no exception for loopback, traces could go through the proxy.
- `write_phoenix_secrets` finds only lines that start with `NAME=`. After a hand-written `NAME = value` line it would append a new line with a generated value.
