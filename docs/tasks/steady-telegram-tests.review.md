# Review: steady-telegram-tests

## Findings

1. `tests/test_unanswered_telegram.py:323` not blocking: the test for both hours calls `set_clock`, but the watch still gets `BEFORE_NINE` from this file's `environment` fixture, so `08:00` and `10:00` give the watch the same time. It can catch the loss of that fixture's patch (in the `10:00` case) but not of the separate patch at `tests/test_telegram_bot.py:208`, which no test here guards.
2. `tests/conftest.py:119` not blocking: the only way to run the bot's and the unanswered-question tests as a whole at a set hour is `--clock`, and neither `make check` nor CI passes it (no match for it in `Makefile`, `pyproject.toml` or `.github/`). DEV-AC11 is therefore shown only by a run made by hand, and a later test that depends on the hour would pass or fail with the time of the CI run.
3. `docs/specs/owner-alerts.spec.md:88` not blocking: the sentence says the message counts the cases "kept by then", at the first run at 9:00 or later. When that send fails, `src/homespeaker/telegram/watch.py:185-192` leaves the day open and the retry reads the cases again, so it also counts cases kept after that first run.

## Examined


1. `tests/test_telegram_bot.py:208` the autouse fixture gives the bot's watch 7:00 Warsaw time, and `tests/test_unanswered_telegram.py:71` does the same. The two tests that replace it are about the watch's messages: the spending alert at 8:00 (`tests/test_telegram_bot.py:469`) and the message about cases at noon (`tests/test_unanswered_telegram.py:350`). A search of `tests/` found no other file that starts the bot.
2. `tests/test_unanswered_telegram.py:318` one test is run with the clock at 08:00 and 10:00, and `tests/conftest.py:137` sets the clock for every test when `--clock` is given. I read the code only and ran nothing, so whether the files pass at both hours was not observed.
3. `tests/test_unanswered_telegram.py:139` the changed parametrised test now builds its brain inside the test and keeps its assertions. The file list holds no file under `src/`, and the diff adds no skip and removes no assertion.
