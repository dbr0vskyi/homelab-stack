# Code report: m4-voice-gateway

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_gateway_turn.py::test_the_question_is_heard_and_its_answer_is_played` |
| AC 2 | done | `tests/test_gateway_tracing.py::test_a_turn_that_asked_the_agent_is_traced_once` |
| AC 3 | done | `tests/test_gateway_turn.py::test_the_first_sentence_plays_before_the_last_is_made` |
| AC 4 | done | `tests/test_gateway_turn.py::test_a_turn_without_words_ends_in_silence` |
| AC 5 | done | `tests/test_gateway_turn.py::test_speech_that_does_not_stop_is_answered_after_15_seconds` |
| AC 6 | done | `tests/test_gateway_failures.py::test_a_failure_is_apologised_for_and_the_next_question_answered` |
| AC 7 | done | `tests/test_gateway_ending.py::test_a_wake_word_during_an_answer_stops_it_and_records_the_next` |
| AC 8 | done | `tests/test_gateway_connection.py::test_each_loss_is_logged_once_and_a_return_once` |
| AC 9 | done | `tests/test_gateway_command.py::test_a_missing_setting_is_named_and_nothing_is_connected` |
| AC 10 | done | `tests/test_say.py::test_say_goes_through_a_running_gateway` |
| AC 11 | done | `tests/test_gateway_compose.py::test_the_services_health_check_follows_the_models_and_the_process` |
| AC 12 | done | `tests/test_gateway_privacy.py::test_no_line_above_debug_quotes_the_transcript` |
| AC 13 | done | `tests/test_speech_to_text.py::test_voice_check_hints_the_listed_names_and_speaks_english` |

AC 10 also covers `voice-check`, proved by `tests/test_voice_check.py`.

## Verification

The plan's commands are `make check` and `uv run pytest tests`. Their one final run is made after this report, and the gate's own run is the evidence.

The phases' own test runs, each of that phase's files only, showed:

- Phase 1: 104 passed; mypy and ruff clean.
- Phase 2: `tests/test_place_names.py`, 1 passed.
- Phase 3: 45 passed; ruff, format check and mypy clean.
- Phase 4: 32 passed; ruff, format check and mypy clean.
- Phase 5: 31 passed; mypy and ruff check clean.
- Phase 6: 38 passed; ruff, format check and mypy clean.
- Phase 7: `tests/test_stack.py` and `tests/test_gateway_compose.py`, 12 passed; mypy clean.
- After the phases: `tests/test_speech_to_text.py`, 11 passed.
- After the review: the changed test files and every test that uses the fake device, 99 passed; `ruff check`, format check and mypy clean. Before the two source fixes, 6 of these tests failed: five on the client library's connection lines, one on the late speech.
- After the second review: the 23 test files that carry this change's criterion ids, 204 passed; `ruff check`, format check and mypy clean. Before the detector fix, the new test of 20 s of speech through the Silero detector failed with 15.5 s recorded.
- After the review verdict: `tests/test_say.py` and `tests/test_gateway_compose.py`, 22 passed; `ruff check`, format check and mypy clean. Before the two fixes, both new tests failed: `say` exited 0 after the connection dropped, and `setup.sh` made no gateway volume with `ENABLE_GATEWAY=true` in `.env`.
- After the gate's finding on TURN-AC3: `tests/test_gateway_turn.py` and `tests/test_detector.py`, 20 passed; `ruff check`, format check and mypy clean. No source file changed.

Not verified:

- `uv run pytest -m real_models` (row 7.3) was run once and failed with `ModelError`: the voice model is not in the data folder, the tests block its download, and the `speech` extra is not installed. Whether the listed names are heard through Piper is not shown.
- `docker compose --profile gateway build` (row 7.6) was not run, as the command is not allowed in the run. The image, the `uv:0.13` tag and the assumption that the wheels need no system library are unverified.
- `scripts/lib/services.sh` was run only through `scripts/setup.sh volumes` and `services` with a stand-in `docker` command, not against Docker.
- With the `speech` extra not installed, these are unverified: the format of Piper's `Wrote <file>` line, the module name `piper_tts`, its `--model` and `--output-dir` options, the faster-whisper signatures and the voice's `v1.0.0` address. Run row 7.3 with the extra.

## Deviations

To confirm:

- Memory limit: the service declares 1600M, not the plan's 1G, as twice the recorded peaks of speech-to-text (560 MB) and Piper (241 MB) together. The phase 2 note gives 1800M. No record holds a combined peak or that figure.

Phase 1:

- `pyproject.toml` gains `tool.uv.environments` (Linux and arm64 macOS): the lock has no solution for Intel macOS, as `aioesphomeapi` 46.34.0 needs `cryptography>=50.0.2`.
- `uv.lock` was relocked by `uv run`, as `uv lock` was not an allowed command.
- The new dependencies got lower version bounds.
- `logs.py` also shortens long hex dumps and `b'...'` text, with a test in `tests/test_logs.py`. Audio already formatted into a loguru message is covered only in those two forms.

Phase 2:

- Rows 2.3 to 2.7 were done by the operator (commit 6a1dbee) and marked by the phase, which did not check the measured numbers again. The phase finished row 2.6 by removing `moonshine_voice` from the mypy override.

Phase 3:

- The detector reports quiet, speech or pause and has an async `hear()`. `Recorder.record` reads a queue of chunks, where `None` means the audio ended. `transcribe()` is async.
- The Whisper model folder's version is the project's own `1`.
- Piper's standard error is logged under the logger `piper` at each line's level, and lines without a level at `DEBUG`.
- Rows 3.11 and 3.12 use what phase 2 measured: `int8`, one worker, no conditioning on earlier text, no timestamps, and Piper's `Wrote` line as the end of a sentence, so no filler line. The speech-to-text record does not state the compute type or the decoding options.
- `voice/audio.py` imports `pipecat_resampler`, which `pyproject.toml` does not declare: it is a dependency of Pipecat.

Phase 4:

- `stages.speak` is an async generator that appends its `StageTime` to a list of the caller, and counts synthesis only.
- `stages.answer` returns an `asyncio.Task` of the turn and its time.
- `voice-check` prints a failed stage as `<stage> failed: <cause>` on standard error. A failure to load the models prints one line and exits 1. Its text-to-speech time includes Piper loading the voice.

Phase 5:

- `PipelineWorker` replaces the deprecated `PipelineTask`. No `EndFrame` is queued, as Pipecat held the cancel behind it; a marker frame says the stages are done.
- `gateway/turn.py` calls `forward_loguru()` before it imports Pipecat.
- `tests/fake_device.py` also holds the shared test harness.
- The `aioesphomeapi` client and errors are imported from submodules for mypy.
- `turn.py` casts `stages.speak` to `AsyncGenerator` to close it on cancel.
- A warning keeps only the part of an agent failure's cause before the colon.

Phase 6:

- The `say` turn (`SayTurn`) is in `gateway/say.py`, shared with `service.py`, so `turn.py` did not change.
- `say` without a gateway connects with `log_errors=False`, so that a failure prints one line.
- `tests/test_say.py` has one extra test, for a wake word that comes before the `say` turn.

Phase 7:

- The memory limit, above.
- The Dockerfile installs no system library.

After the phases:

- One test added to `tests/test_speech_to_text.py` (row 3.5's file). No test reached the place-name list through a command, as the command tests replace the loading of the speech models.

After the review:

- The gateway connects with `log_errors=False`. The plan says the client library's per-try lines are written and are not the gateway's line, but they made more than the one line of GATE-B5 and GATE-B6. `tests/fake_device.py` now logs as the library does, and the connection tests count the warnings and errors of every logger.
- The test of GATE-AC2 makes the device with `make_device`, so it fails if the key of the settings is not passed.
- The wait for the first speech is 5 s plus the detector's start delay, not the plan's flat 5 s, which dropped speech that began just before 5 s (TURN-B4).
- The deadline test of `tests/test_gateway_failures.py` moves the event loop's clock instead of putting 1.5 s in place of 20 s.
- Criterion ids were removed from five tests that do not prove them: two of `voice-check` refusals, two of the Compose files and one of the `barge_in` event.

After the second review:

- The Silero detector reported speech later than its start time, so a question was cut after more than 15 s of speech (TURN-B3): 15.5 s for the first question after a start. `voice/detector.py` now counts 0.2 s for the rise of the analyser's smoothed volume, and fills its volume window with silence before the first question. The wait for the first speech and the audio kept before it grow by the same 0.2 s. The 0.2 s was chosen with synthetic audio and is not measured on real voices.
- Criterion ids were taken off tests that do not observe the criterion's result. Where a plan row's file then had no test that did, one was added that runs the real stage code through the gateway or a command, with the engine, the Piper program and the model's hearing stood in for.
- The test of GATE-AC9 no longer replaces the loading of the models; it counts the loads of each model and the starts of Piper.
- The test of GATE-AC18 in `tests/test_gateway_compose.py` runs the health check's command of the Compose file, though row 7.2 says the test reads the files.
- The test of DEV-AC9 collects the marked test with and without `-m real_models`, though row 1.1 says it asserts from `pyproject.toml`.
- `tests/fake_device.py` gained `served()`, and `tests/fake_speech.py` a fake engine and the fetched models' folders, for those tests.

After the review verdict:

- `scripts/lib/services.sh` reads `ENABLE_GATEWAY` from the environment, or else from `.env`, as the setup guide and `.env.example` say. The other `ENABLE_` variables are still read from the environment only; that is unchanged.
- A send that fails now makes `say` report a lost connection and exit 1, in `gateway/say.py`, both alone and through a gateway. A connection that dies without the client library noticing cannot be seen this way, as the device acknowledges no audio.
- The test of the script is in `tests/test_gateway_compose.py` (row 7.2's file), though that row says the test reads the files.

After the gate's finding on TURN-AC3:

- The two tests that carry TURN-AC3, in `tests/test_gateway_turn.py` and `tests/test_detector.py`, used one kind of speech throughout, so keeping the last 15 s would have passed them. The speech after the first 15 s is now louder, and both check that none of it is heard. `tests/fake_speech.py` gained `louder()` for this.

## Specs read outside the plan

`docs/specs/agent-evaluation.spec.md`, `docs/specs/tram-departures.spec.md` and `docs/specs/evaluation.spec.md`, searched for the commands, settings, traces and output that the changed source files give. No behaviour found there is made false.

## Left open

- The client library still writes two `INFO` lines of its own that `log_errors` does not govern: when the device itself asks to disconnect and gives a reason, and when a write to it fails. At the default level either can stand beside the gateway's line about a loss (GATE-B5). Filtering them would break CFG-B8, which writes every library line at the level or higher.
- The line numbers in `docs/tasks/m4-voice-gateway.handoff.md` were not checked again, and the build has changed many of the files they point to.

## After the run, by hand

- The keys reach the container as Compose secrets (`docs/adr/gateway-keys-as-compose-secrets.adr.md`, CFG-B1, GATE-B20). pydantic-settings counts an empty secret file as a value, so `settings.py` drops it.
- The review's findings on the changelog, the two undeclared dependencies, the stop grace period and the socket folder of another user are addressed. The recorder's wall-clock guards are 6 and 22 s, so that they do not cut a recording before the limits that count its audio.
- The real-model test speaks without Piper's random variation and gives the same result each time.
- After the merge with main, the firmware check is DEV-B10 and DEV-AC10; both branches had used DEV-B8.

Measured on 2026-12-22 on a Mac with the image and fake keys: ready 18 s after the first start, downloads included, and within 12 s after a stop or a kill; 436 MB with the models loaded; no key in the environment or `docker inspect`. Docker Desktop cannot hold the control socket in a folder shared with the Mac, so the test used a volume; on Linux it is an ordinary folder.

Measured on the same day with the speaker, the gateway on the Mac and the real Claude API; macOS voices asked the questions. Seconds from the end of the speech, medians of 18 turns in two rounds of 6 and 12:

| Round | Wait for the end of speech | Speech-to-text | Claude and its tools | First sentence of speech | Total | Slowest |
|---|---|---|---|---|---|---|
| 6 turns | 1.00 | 0.37 | 2.06 | 0.04 | 3.48 | 6.60 |
| 12 turns | 1.00 | 0.35 | 1.80 | 0.06 | 3.25 | 7.91 |

The total ends when the first sound is sent to the speaker, which plays it a little later. The wake word was heard in each of the 18 turns and in 4 of 5 interruptions of an answer. One answer was "Sorry, I could not finish that.", to a question about every tram of ten minutes.
