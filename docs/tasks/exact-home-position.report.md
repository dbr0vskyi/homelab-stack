# Code report: exact-home-position

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_weather_forecast.py::test_a_position_is_sent_unrounded` |
| AC 2 | done | `tests/test_weather_tool.py::test_nothing_written_holds_the_position` |
| AC 3 | done | `tests/test_readme.py::test_the_setup_guide_says_that_open_meteo_gets_the_exact_position` |
| AC 4 | done | `tests/test_setup_position.py::test_a_position_is_stored_without_spaces_and_counts_as_set` |
| AC 5 | done | `tests/test_setup_position.py::test_anything_else_is_refused_and_changes_nothing` |
| AC 6 | done | `tests/test_setup_position.py::test_only_the_entries_change_and_one_is_left` |
| AC 7 | done | `tests/test_setup_position.py::test_no_program_gets_a_position_and_docker_is_not_needed` |

The test of AC 3 reads the setup guide and the README. For specs, comments, docstrings and example files, a search for `rounded` and `one decimal` outside task notes, plans and reviews found no text that says the position is rounded.

## Verification

These are the plan's commands and what the test runs of the phases showed. The gate runs the commands itself.

- `uv run pytest tests/test_weather_forecast.py tests/test_weather_tool.py tests/test_brain_agent.py`: phase 1 ran it, 138 passed; mypy, `ruff check` and `ruff format --check` were also run.
- `uv run pytest tests/test_setup_position.py tests/test_setup.py tests/test_readme.py`: run in parts. Phase 2 ran `tests/test_setup_position.py`, 56 passed. It also ran 10 copies of that file with `--keep-duplicates`, 560 passed, with no added load and before a later line wrap. Phase 3 ran `tests/test_readme.py`, 8 passed, and it passed again (8) after the last edit of the setup guide. No phase ran `tests/test_setup.py`.
- `uv run pytest tests/test_stack.py tests/test_thermal_exporter.py tests/test_gateway_compose.py tests/test_brain_compose.py tests/test_settings.py tests/test_trace_store.py tests/test_unanswered_issues.py tests/test_unanswered_store.py tests/test_eval_sample.py`: not run by any phase.
- `make check`: not run by any phase.
- After the fix of review finding 1: the three new cases of `test_only_the_entries_change_and_one_is_left` failed before the change of `scripts/lib/position.sh`, and `tests/test_setup_position.py` showed 59 passed after it.
- `test_nothing_written_holds_the_position` searches both model requests of the turn, in all four outcomes, for the position (FCST-AC2, FCST-AC3). With this, `uv run pytest tests/test_weather_tool.py tests/test_setup_position.py` showed 120 passed.
- After the second review: the two new cases with escaped backslashes and the changed message test failed before the change of `scripts/lib/position.sh`. After it, `uv run pytest tests/test_setup_position.py tests/test_readme.py tests/test_trace_store.py` showed 82 passed.

## Deviations

- Rows 2.3 and 2.9 (review finding 1): by the plan's hand-off, a quoted value runs to the first quote of its kind with no backslash before it. The command takes the first one with an even number of backslashes directly before it, none included, as the installed python-dotenv parser closes the value after an escaped backslash. It also asks that only white space and a comment follow that quote; otherwise the assignment is its first line only. The plan's rule removed other settings when the quote on the position's line was mistyped. The installed parser allows only that after a closing quote; what Docker Compose does with other text there was not checked.
- Rows 2.5, 2.9 and 3.3 and the hand-off's U6 line (review): the message and the setup guide name `docker compose --profile <name> up -d --force-recreate <name>` for `gateway`, `telegram` and `brain`, each for the services that run, instead of `./scripts/setup.sh services`, which also recreates the database and Tailscale. POS-B14 and POS-AC14 say so.
- Rows 2.7 and R10 (review): SYS-B16 and SYS-AC16 are taken out of `docs/specs/overview.spec.md` again, as this change does not alter the full setup. The plan still names them. The test of row 2.7 stays, with its `# SYS-AC16` comment, since the row names that id; no spec defines it now.
- Still so after that fix: if the first such quote on a later line ends that line, or has only a comment after it, python-dotenv takes all the lines up to it as the position's value, so the command replaces them as lines of the entry.
- Review note on `docs/setup-guide.md` (row 3.3): the plan's wording stated the 90-day limit twice ("deleted after 90 days (up to 90 days)"). The guide now says that Open-Meteo "may keep coordinates in its server logs for up to 90 days", as FCST-B15 does.
- Row 2.7 (SYS-AC16): the `tailscale` stand-in answers as connected. With it disconnected, the full setup exited 1. By reading the code, `prerequisites.sh` sources `tailscale.sh` again, whose `show_tailscale_info` then replaces the one of `display.sh` and returns 1 when it has no Tailscale information. This is existing behaviour, not changed here, and worth an issue.
- Rows 2.1, 2.4 and 2.5: the terminal cases start a new session led by a small `sh` that prints `stty -a` before the session ends, because macOS takes the terminal away then. A temporarily broken restore failed all nine echo checks.
- Row 2.4: the case of an unreadable `.env` also asserts that no file is left over.
- Row 2.7: the `jq`, `tailscale` and `sudo` stand-ins log their calls.
- Row 2.7 (SYS-AC16): before the second run the test enables the Telegram bot in `.env` and then checks that `postgres`, `telegram` and monitoring are recreated, because `.env.example` enables no optional service. With the start of the Telegram bot temporarily disabled the test failed; with it restored, `tests/test_setup_position.py` showed 56 passed.
- Row 2.8: the line end after the prompt is printed for a pipe too, not only at a terminal.
- Rows 2.3 and 2.9: a `.env` with mode `0400` is rewritten and keeps its mode, as these rows say, although the plan's hand-off line on U7 says that an unwritable file stays unchanged.

## Specs read outside the plan

Searched `docs/specs/` for the commands, files and settings that the changed source files give to someone outside, and read the matching behaviours: GATE-B20 and GATE-B23 (`voice-gateway.spec.md`), BSVC-B6 and BSVC-B8 (`brain-service.spec.md`), TGB-B16 (`telegram-bot.spec.md`), WTOOL-B2, WTOOL-B3 and WTOOL-B4 (`weather-forecast-tool.spec.md`), the behaviours on `homespeaker eval`'s fixed weather and requests (`agent-evaluation.spec.md`) and the matching lines of `trace-store.spec.md`. The change makes none of them false.
