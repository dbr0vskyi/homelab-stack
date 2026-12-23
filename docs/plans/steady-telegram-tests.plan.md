---
task: steady-telegram-tests
complexity: simple
status: completed
specs: [docs/specs/dev-checks.spec.md, docs/specs/owner-alerts.spec.md, docs/specs/ability-issues.spec.md]
---

# Plan: the bot's tests give the same result at any hour

## 0. Hand-off

- Triage note: `docs/tasks/steady-telegram-tests.triage.md`
- Discovery hand-off: `docs/tasks/steady-telegram-tests.handoff.md`
- Specs read: `docs/specs/dev-checks.spec.md`, `docs/specs/owner-alerts.spec.md`, `docs/specs/ability-issues.spec.md`, and `docs/specs/question-cases.spec.md` and `docs/specs/telegram-bot.spec.md`, which the triage note names
- Why this design: the two test files that start the bot replace `homespeaker.telegram.bot.utc_now` with a fixed time in their shared setup, so the watch loop sends nothing on its own and `src/` stays as it is (A1). To show both hours, `pytest --clock HH:MM` moves the whole program's clock by replacing `datetime` in `homespeaker.clock`: `utc_now` looks it up at each call, so the move also reaches the journal and the case stores that took `utc_now` as a default. The option may be given more than once, and each test then runs once at each hour, so one command shows both.

Files opened or searched beyond the hand-off's reading list:

- `tests/test_unanswered_store.py`, `tests/test_unanswered_notes.py`, `tests/test_unanswered_gateway.py`, `tests/test_unanswered_hand_over.py`, `tests/test_unanswered_eval.py` and `tests/test_unanswered_issues.py` (lines 140-168): whether each still passes with the program's clock moved
- A search of `src/` for `utc_now` and `datetime.now`: that moving `homespeaker.clock` reaches every clock these tests read
- `tests/test_dev_checks.py`, `tests/test_outbox.py` and a search of `tests/` for spec ids: which tests carry an id of an edited spec or name an edited file
- `Makefile`, `tempergraph.commands.json` and `src/homespeaker/settings.py` (the default time zone and amounts): the verification commands and the defaults the tests run with

How the lines left to the plan are settled:

- U1 (which files run at both hours): R2; the first command of section 3 names them
- U2 (how the clock is set): R2, row 1.4
- The race after 9:00: row 1.1 stops the bot only after a whole check of the watch loop has ended, so it does not pass by luck
- The spending message counts the month's journal (A3): row 1.2 gives that test a time on the date of the entry it wrote
- A test that sets the bot's clock itself keeps it (A4): R1. The shared setup runs before the test body, so `test_a_long_message_about_cases_arrives_whole_in_parts` needs no row. It keeps cases and watches at one and the same 12:00 UTC, which is after 9:00 in Warsaw on every date
- Midnight and the end of a month: the shared fixed time is a constant, and no message a test expects depends on its date; the one test that counts the journal through the watch takes the date from the entry (row 1.2). So DEV-B11 holds at every time of day, not only at the two hours of DEV-AC11
- No test carries ALR-AC14, ISS-AC14 or DEV-AC11: rows 1.1, 2.1 and 2.2
- ALR-B5's second scenario names two starting states: the existing test of the daily message covers "has sent today's message" and row 2.1 covers "ran with no case"

The code in the hand-off's `Reach` section (`bot.py`, `watch.py`, `journal.py`, `store.py`, `notes.py`) does not change.

The second command of section 3 runs the other files that carry an id of an edited spec: `tests/conftest.py`, `tests/fake_feeds.py`, `tests/test_dev_checks.py`, `tests/test_brain_records.py`, `tests/test_costs.py` and `tests/test_gateway_compose.py`. It runs them at the real time: AC 2 names only the files of the bot and of the unanswered questions, and `tests/test_brain_records.py` compares the real date with what the program's clock wrote. `tests/test_outbox.py`, which names `test_telegram_watch.py`, carries no id of an edited spec and is run by `make check`.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | Every test that starts `homespeaker telegram` gives the watch loop a fixed time before 9:00 of Warsaw time through its file's shared setup; a test about what the bot tells on its own sets the time it needs | DEV-B11, DEV-AC11, TGB-B9, ALR-B5 |
| R2 | AC 2 | The test files of the bot and of the unanswered questions (`test_telegram_bot.py`, `test_telegram_watch.py`, `test_unanswered_*.py`) pass with the program's clock set to 08:00 and to 10:00 Warsaw time, and a test run sets that clock with `--clock HH:MM`, given once for each hour | DEV-B11, DEV-AC11 |
| R3 | AC 3 | No file under `src/` changes, and no test is skipped or loses an assertion | DEV-B11 |
| R4 | AC 1 | The hours that a test's clock stays clear of are pinned by tests: nothing about cases before 9:00, a case kept after a 9:00 with nothing to tell waits for the next day, and nothing is asked of GitHub before 9:00 | ALR-B5, ALR-AC14, ISS-B1, ISS-AC14 |

## 2. Phases

### Phase 1: The hour changes no result

Goal: a test that runs the bot gets the same messages at every hour, and a test run can set the clock to show it.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 1.1 | test | R1, R2 | `tests/test_unanswered_telegram.py` | DEV-AC11 | New test after `keep_case`, parametrized over `"08:00"` and `"10:00"`, with the comment `# DEV-AC11 (DEV-B11), AC 1, AC 2`. It calls `set_clock(monkeypatch, at)` (row 1.4) and `keep_case("Rain?", days_old=1)`. It replaces `Watch.check` with an async wrapper that awaits the real method and then appends to a list `checks`. It runs the bot with `Until(update(1, voice=...), done=lambda: bool(checks) and seen(caplog, 1)())` and `SortingClaude()`, and asserts an exit code of 0, `checks` not empty and `telegram.sent == [(OWNER, bot.TEXT_ONLY)]` | ✓ 2026-12-23 | DEV-B11: the bot sends this test the hint alone at both hours. The bot's program does not change |
| 1.2 | test | R1, R3 | `tests/test_telegram_bot.py` | DEV-AC11 | Add the module constant `BEFORE_NINE = datetime(2026, 12, 22, 6, 0, tzinfo=UTC)` with the comment `# 7:00 in Warsaw`, and in the `environment` fixture `monkeypatch.setattr(bot, "utc_now", lambda: BEFORE_NINE)`. In `test_a_running_bot_tells_the_owner_of_a_passed_amount_once`, after the first `run`, take `[entry] = journalled()`, turn `entry["at"]` into a `datetime` in the zone `Settings().timezone`, and replace `bot.utc_now` with a function that returns it with `hour=8`; comment that the watch counts the month up to its own date. Keep every assertion and add `AC 3` to the test's comment. No signature changes | ✓ 2026-12-23 | TGB-B10: a passed amount is told to the owner once, also after a restart |
| 1.3 | test | R1, R3 | `tests/test_unanswered_telegram.py` | DEV-AC11 | Import `BEFORE_NINE` from `tests.test_telegram_bot` and add `monkeypatch.setattr(bot, "utc_now", lambda: BEFORE_NINE)` to the `environment` fixture. The test of the long message about cases keeps the time it sets itself. No other test changes | ✓ 2026-12-23 | DEV-B11: the tests of this file that are not about the bot's own messages get the same messages as before 9:00 |
| 1.4 | chore | R2 | `tests/conftest.py` | | Add `set_clock(monkeypatch: pytest.MonkeyPatch, at: str) -> None`: the wanted instant is `at` (`HH:MM`) on today's date in `Europe/Warsaw`; the shift is that instant in UTC minus `datetime.now(UTC)`, so that a change of daylight saving time does not move it. It replaces `homespeaker.clock.datetime` with `SimpleNamespace(now=...)`, a typed function of one time zone that returns `datetime.now(zone) + shift`, so the clock goes on running; comment why the name `utc_now` is not replaced (defaults hold the function). Add `pytest_addoption` with the option `--clock`, metavar `HH:MM`, `action="append"` and `default=[]`; an autouse fixture `wall_clock(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None` that calls `set_clock(monkeypatch, request.param)` when `request` has a `param`; and `pytest_generate_tests(metafunc: pytest.Metafunc) -> None` that, when the option was given, calls `metafunc.parametrize("wall_clock", hours, indirect=True)`, so that each test runs once at each given hour. Comment what the hook does | ✓ 2026-12-23 | |

### Phase 2: The hours of the watch loop are pinned

Goal: ALR-AC14 and ISS-AC14 each have a test that carries them.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 2.1 | test | R4, R3 | `tests/test_telegram_watch.py` | ALR-AC14 | New test with the comment `# ALR-AC14`, using the `home` fixture: add 2 hours to `home.now` (9:00) and `pass_time(1)` with no case kept, then `keep(home, Ability.WEATHER)`, `pass_time(60)`, `home.start()`, `pass_time(60)` and assert `home.sent == []`; then add 1 day, `pass_time(1)` and assert `home.sent == [cases_told(1, "• weather: 1")]`. Add `ALR-AC14` to the comment of `test_the_new_cases_are_told_once_a_day_from_nine`, which covers the silence before 9:00 and a case kept after the day's message | ✓ 2026-12-23 | ALR-B5: a case kept after the bot has run at 9:00 with nothing to tell is counted the next day |
| 2.2 | test | R4, R3 | `tests/test_unanswered_issues.py` | ISS-AC14 | Add `ISS-AC14` to the comment of `test_the_bot_makes_one_run_a_day_from_nine`, which already asserts no request at 8:59, one run from 9:00 and no second one after a restart | ✓ 2026-12-23 | ISS-B1: one issue run a day, from 9:00 |

## 3. Verification

- `uv run pytest tests/test_telegram_bot.py tests/test_telegram_watch.py tests/test_unanswered_eval.py tests/test_unanswered_gateway.py tests/test_unanswered_hand_over.py tests/test_unanswered_issues.py tests/test_unanswered_notes.py tests/test_unanswered_store.py tests/test_unanswered_telegram.py --clock 08:00 --clock 10:00`
- `uv run pytest tests/conftest.py tests/fake_feeds.py tests/test_dev_checks.py tests/test_brain_records.py tests/test_costs.py tests/test_gateway_compose.py`
- `make check`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_unanswered_telegram.py` | `make check` |
| AC 2 | `tests/test_unanswered_telegram.py` | `uv run pytest tests/test_telegram_bot.py tests/test_telegram_watch.py tests/test_unanswered_eval.py tests/test_unanswered_gateway.py tests/test_unanswered_hand_over.py tests/test_unanswered_issues.py tests/test_unanswered_notes.py tests/test_unanswered_store.py tests/test_unanswered_telegram.py --clock 08:00 --clock 10:00` |
| AC 3 | `tests/test_telegram_bot.py` | `make check` |

## 4. Docs to update

- None
