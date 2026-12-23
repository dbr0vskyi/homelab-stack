# Triage: steady-telegram-tests

## Task

Given by the run's prompt. `tests/test_unanswered_telegram.py::test_a_service_message_gets_the_hint_and_is_no_case` fails now and then after 9:00 Warsaw time: the bot's watch loop runs with the real clock, so the message 'Questions without a useful answer since the last message' can be sent before the test ends, and `telegram.sent` has one more item.

## Acceptance criteria

1. Every test that runs the bot gives the watch loop a fixed time before SUMMARY_TIME, or none of its messages, unless the test is about those messages.
2. The result of the test files of the bot and of the unanswered questions does not depend on the time of day: they pass with the clock set to 08:00 and to 10:00 Warsaw time.
3. Nothing in src/ changes, unless a clock cannot be passed in otherwise, and no test is skipped or loosened.

## Intent

- Goal: the tests of the bot and of the unanswered questions give the same result at any hour, so that a red run means a defect
- In scope: the clock or the messages of the watch loop in every test that runs the bot; the rule of the specs that these tests' result does not depend on the time of day; the rules of the specs for the hour from which the watch loop sends the message about cases and starts the issue run
- Out of scope: any change to when or what the bot sends; new alerts or settings; other causes of unsteady tests; tests that do not run the bot
- Assumptions:
  - A1: the bot's clock can be passed in from a test by replacing the name `utc_now` in `homespeaker.telegram.bot`, as `tests/test_unanswered_telegram.py:319` does, so nothing in `src/` changes. If wrong: criterion 3's exception applies and a code file in `src/` changes
  - A2: "a test that runs the bot" is one that starts `homespeaker telegram`, which the tests do through `run` of `tests/test_telegram_bot.py:207`; a test that builds `Watch` itself and passes its own `now` is not one. If wrong: tests such as `tests/test_brain_records.py:1905`, which passes the real time, also need a fixed time
  - A3: a fixed time keeps today's Warsaw date. The spending message does not wait for `SUMMARY_TIME` (`src/homespeaker/telegram/watch.py:147-163`) and counts the current month's journal, which the tests write at the real time. If wrong: `test_a_running_bot_tells_the_owner_of_a_passed_amount_once` (`tests/test_telegram_bot.py:452`) loses its message
  - A4: a test about the daily messages keeps the time it sets itself: `test_a_long_message_about_cases_arrives_whole_in_parts` (`tests/test_unanswered_telegram.py:313`) sets `bot.utc_now` to after 9:00 before it calls `run`, so a clock set inside `run` must not override it. If wrong: that test gets no message about cases
  - A5: the independence from the time of day is asked only of the test files that criterion 2 names, not of every test of the repository. If wrong: the other test files also have to be checked at both hours, and some may need a fixed time

## Existing documents

- `docs/specs/owner-alerts.spec.md`: the bot's alerts. TGB-B9 states 9:00 for yesterday's errors; ALR-B5 (the message about cases) states once a day and no hour
- `docs/specs/ability-issues.spec.md`: the day's issue run (ISS-B1), one run a day with no hour stated; it sends no message of its own, and the tests that run the bot reach it only with `GITHUB_ISSUES_TOKEN` set
- `docs/specs/question-cases.spec.md`: what becomes a case; the failing test proves CASE-B27 and CASE-B5
- `docs/specs/telegram-bot.spec.md`: the bot, its hint for a message that is not text (TGB-B6)
- `docs/specs/dev-checks.spec.md`: what `make check` runs; DEV-B7 and DEV-B8 say what the tests may not depend on or do (network, sound device, speech model), nothing about the time of day

## Uncertainties

- U1 scope: which files are "the test files of the bot and of the unanswered questions"? Detail: which files the run at both hours covers; `tests/test_telegram_bot.py`, `tests/test_telegram_watch.py` and `tests/test_unanswered_*.py` are the candidates. Route: plan
- U2 limits: how is the clock set to 08:00 and to 10:00 Warsaw time for the check of criterion 2, when the tests also read the real clock for journal entries and case ages? Detail of how the criterion is shown. Route: plan

## Gaps

- G1 existing behaviour: the hour of the day from which the message about cases is sent. The code sends it only from 9:00 of `SPEAKER_TIMEZONE` (`src/homespeaker/telegram/watch.py:183`); the owner is `docs/specs/owner-alerts.spec.md` (ALR-B5), which states no hour. Searched `docs/specs/` for "9:00": only TGB-B9 and TGB-AC8, about yesterday's errors. Findable
- G2 spec gap: the result of the tests does not depend on the time of day at which they run. The owner is `docs/specs/dev-checks.spec.md`, whose DEV-B7 and DEV-B8 state sibling rules about the tests. Searched `docs/specs/` for "time of day", "clock" and "hour": no rule about the tests. Findable
- G3 existing behaviour: the hour of the day from which the day's issue run starts. The code starts it only from 9:00 of `SPEAKER_TIMEZONE` (`src/homespeaker/telegram/watch.py:170`); the owner is `docs/specs/ability-issues.spec.md` (ISS-B1), which states no hour. Searched `docs/specs/` for "9:00": nothing about the issue run. Findable

## Owner decisions

None

## Route

- Deliver: code
- Route: discovery
