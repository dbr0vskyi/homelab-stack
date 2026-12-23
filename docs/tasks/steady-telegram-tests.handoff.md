# Hand-off: steady-telegram-tests

## Problem

A test that runs the Telegram bot can fail after 9:00 in the home's time zone: the bot's watch loop runs on the real clock and can send its message about new cases before the test ends, so the test sees one message more. The tests of the bot and of the questions without a useful answer are to give the same result at any hour, with nothing changed in when or what the bot sends.

## Gaps closed

- G1: `docs/specs/owner-alerts.spec.md` (ALR-B5, ALR-AC8, ALR-AC14)
- G2: `docs/specs/dev-checks.spec.md` (DEV-B11, DEV-AC11)
- G3: `docs/specs/ability-issues.spec.md` (ISS-B1, ISS-AC14)

## Changed documents

- `docs/specs/owner-alerts.spec.md`: ALR-B5 and ALR-AC8 rewritten with the hour and the one look a day; ALR-AC14 new
- `docs/specs/ability-issues.spec.md`: ISS-B1 rewritten with the hour; ISS-AC14 new
- `docs/specs/dev-checks.spec.md`: DEV-B11, DEV-AC11 and a `Depends on` row for `owner-alerts.spec.md` new

## Decisions

- The triage note lists no owner decision
- The specs state when the bot sends as the code does it today (the task rules out a change to when or what it sends)
- DEV-B11 covers the tests of the bot and of the questions without a useful answer only (criterion 2; assumption A5 of the triage note)

## Inferred behaviours

- ALR-B5, nothing before 9:00: tested in `tests/test_telegram_watch.py` (lines 362-371), read in `src/homespeaker/telegram/watch.py` (lines 180-183). The criteria ask for no behaviour of the bot; the note's intent puts the hour in scope
- ALR-B5 and ALR-AC14, one look a day, so a case kept after a 9:00 with nothing to tell waits: read in `src/homespeaker/telegram/watch.py` (lines 180-192), designed so in `docs/plans/unanswered-questions.plan.md` (line 85), pinned by no test; finding 1 of `docs/tasks/unanswered-questions.review.md` asked for specs and code to say the same
- ISS-B1 and ISS-AC14, the run from 9:00: tested in `tests/test_unanswered_issues.py` (lines 494-515), read in `src/homespeaker/telegram/watch.py` (lines 165-173)

## Open questions

- Is a case kept after a 9:00 with nothing to tell meant to wait for the next day? Options: a) yes, as the code does and ALR-B5 now says; b) no, it is told the same day, which changes what the bot sends and is a task of its own. Until answered: a

## Left to the plan

- U1: which files the run at both hours covers. Only `tests/test_telegram_bot.py` and `tests/test_unanswered_telegram.py` start `homespeaker telegram` (through `run`); `tests/test_telegram_watch.py` and `tests/test_unanswered_issues.py` build `Watch` with a clock of their own
- U2: how the clock is set to show criterion 2. Replacing `bot.utc_now` moves the watch loop and its store of cases only; the journal, the bot's notes and the tidying of cases keep the `utc_now` bound as a default when their module was loaded, so replacing the name in those modules moves nothing
- Read, not run: the failure is a race too. The first check reads the journal in a thread before it looks for cases (`watch.py`, lines 136-145 and 180-192), so after 9:00 a run can pass by luck, and one green run shows little
- The spending message waits for no hour (`watch.py`, lines 147-163) and counts the month's journal, written at the real time: a fixed time in another month loses the message `tests/test_telegram_bot.py` (lines 451-467) waits for (A3)
- A test that sets the bot's clock itself keeps it: `tests/test_unanswered_telegram.py` (lines 317-319) sets it before `run` (A4), to 12:00 of the current UTC date, which late in the UTC evening is the day before in the home's zone
- Midnight and the end of a month: a fixed time taken when a run starts can fall on another day than the journal entries written after it, and DEV-B11 says every time of day
- No test pins the waiting case of ALR-AC14, and none carries ALR-AC14, ISS-AC14 or DEV-AC11

## Reach

- `src/homespeaker/telegram/bot.py` (lines 259-285): `build` passes `utc_now` to `Watch` and makes the journal and the notes without it
- `src/homespeaker/telegram/watch.py` (lines 65-89, 100-192): the checks and their hour gates; passes its clock to `CaseStore`
- `src/homespeaker/journal.py` (lines 72-76): the journal has a clock of its own
- `src/homespeaker/unanswered/store.py` (lines 44-48, 142-143, 168-175): the clock of the cases, their age and the tidying
- `src/homespeaker/unanswered/notes.py` (line 56): the bot keeps cases on the real clock

## Reading list

- `docs/specs/dev-checks.spec.md` (DEV-B11, DEV-AC11): the rule the plan implements
- `docs/specs/owner-alerts.spec.md` (ALR-B5, ALR-AC8, ALR-AC14, TGB-B9): the hour of the messages a test's clock stays clear of
- `docs/specs/ability-issues.spec.md` (ISS-B1, ISS-AC14): the hour of the issue run
- `tests/test_telegram_bot.py` (lines 69-228, 451-467, 848-864): the fake Telegram, `run`, `quick_tries`, the test that waits for a message of the watch loop and one with noting on
- `tests/test_unanswered_telegram.py` (lines 56-81, 189-211, 305-336): the setup, the failing test and the test that sets the clock
- `tests/test_telegram_watch.py` (lines 30-67, 361-381, 460-469): the tests of the hour of the message about cases
- `tests/test_unanswered_issues.py` (lines 432-455, 491-515): the tests of the hour of the issue run
- `tests/conftest.py` (lines 20-41, 83-96): `noting`, and `clean_env`, which leaves `SPEAKER_TIMEZONE` at its default
- `src/homespeaker/telegram/bot.py` (lines 253-306): where the clock is passed in and what else starts with the bot
- `src/homespeaker/telegram/watch.py` (lines 29-53, 91-192): the loop, what it keeps between checks and its hour gates
- `src/homespeaker/clock.py` (lines 10-12): `utc_now`
- `src/homespeaker/journal.py` (lines 72-76, 133-140): the journal's clock and its days
- `src/homespeaker/unanswered/store.py` (lines 44-48, 94-101, 142-143, 168-175): which cases count as kept at a given time
- `src/homespeaker/unanswered/notes.py` (line 56): the store the bot notes cases with
- `pyproject.toml` (lines 112-129): the options of the test run
