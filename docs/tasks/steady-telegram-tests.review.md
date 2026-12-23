# Review: steady-telegram-tests

## Findings

1. `tests/test_unanswered_telegram.py:320` not blocking: the test that runs at 08:00 and 10:00 runs only under the autouse `environment` fixture of its own file, so it would still pass if the fixed clock of the other file's fixture (`tests/test_telegram_bot.py:208`) were removed; nothing in a plain run guards that line
2. `Makefile:21` not blocking: `uv run pytest` passes no `--clock`, so a plain `make check` does not run the two whole test files at a set hour; DEV-AC11 is shown for all their tests only when someone passes `--clock` by hand
3. `docs/specs/owner-alerts.spec.md:88` not blocking: "cases have been kept by then" does not cover a message that could not be sent; `_check_cases` (`src/homespeaker/telegram/watch.py:185`) reads the kept cases again at each retry, so the message that finally goes out also counts cases kept after 9:00

## Examined


1. `tests/test_telegram_bot.py:208` the autouse fixture gives the bot `BEFORE_NINE` (7:00 in Warsaw); `tests/test_unanswered_telegram.py:71` does the same; the two tests about the bot's own messages set their own time (`tests/test_telegram_bot.py:469` at 8:00, `tests/test_unanswered_telegram.py:350` at noon)
2. `tests/test_unanswered_telegram.py:318` one test is run with the program's clock at 08:00 and at 10:00; `tests/conftest.py:59` sets the clock for each test when `--clock` is given; no command was run in this review, so no pass at either hour was observed
3. `tests/test_unanswered_telegram.py:139` the changed parametrised test builds its brain inside the test and keeps its assertions; the file list of the change holds nothing under `src/`, and the diff adds no skip and removes no assertion
