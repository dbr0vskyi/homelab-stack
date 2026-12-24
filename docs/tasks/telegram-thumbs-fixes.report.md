# Code report: telegram-thumbs-fixes

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_answer_buttons.py::test_a_start_deletes_the_old_answers_that_nobody_marked` |
| AC 2 | done | `tests/test_answer_buttons.py::test_one_change_after_a_wait_shows_what_the_last_press_left` |
| AC 3 | done | `tests/test_answer_buttons.py::test_an_answer_that_arrived_and_timed_out_can_be_marked` |
| AC 4 | done | `tests/test_answer_buttons.py::test_a_kept_answer_holds_the_prompts_and_models_of_its_reply` |
| AC 5 | done | `tests/test_telegram_bot.py::test_listing_says_when_accounts_may_be_missing` |
| AC 6 | done | The criterion is the wording of a spec sentence, which no public entry point of the program reaches, so a test in the settings tests compares the sentence itself. |
| AC 7 | done | `tests/test_outbox.py::test_a_message_is_kept_without_details_that_do_not_fit` |

## Verification

The plan's commands are `uv run pytest` and `make check`. Their one run comes after this report, and the gate runs them itself.

The phases' own runs, as their notes give them:

- Phase 1: `tests/test_telegram_bot.py`, `tests/test_answer_buttons.py` and `tests/test_marked_answers.py`, 185 passed
- Phase 2: `tests/test_answer_buttons.py` and `tests/test_telegram_bot.py`, 142 passed; mypy, `ruff check` and `ruff format --check` were run too
- Phase 3: `tests/test_telegram_bot.py` and `tests/test_answer_buttons.py`, 148 passed; ruff check and format check clean on `tests/test_telegram_bot.py`
- Phase 4: `tests/test_answer_buttons.py`, `tests/test_telegram_bot.py`, `tests/test_settings.py` and `tests/test_outbox.py`, 226 passed

## Deviations

- Row 1.1: besides the change of the fake, one BTN-AC16 test was added to `tests/test_telegram_bot.py` (a two-part answer whose last part arrives and times out), so that the row's file carries the criterion. It was not seen failing, as the source was already changed; the earlier attempt's new tests were seen failing first.
- Row 2.1: besides the change of the fake, one BTN-AC19 test was added to `tests/test_telegram_bot.py`, for the same reason. It passed at once, as the behaviour was built already.
- Row 3.1: `test_strangers_and_groups_get_nothing` also keeps an old unmarked answer and asserts that the start deletes it, so that the row's file carries MARK-AC22. It was added after the code, so it was not seen failing.
- Row 3.9: `post_init` asks for the waiting count before it creates the background tasks, so a stop during the asking leaves no task, and alerts and the delivery of the outbox start only once Telegram answers. The `Telegram: <type>` line is logged as a warning.
- Row 4.4: its test compares the text of a spec, as the plan asks.

## Row 4.5

`git log -p -- docs/specs/settings.spec.md` shows that the first task had reworded CFG-B8 beyond the BTN-B24 lines. The sentence in the file is now the one from before that task with only `, or that would quote a pressed or changed message (BTN-B24),` added, and it is the sentence that row 4.4 expects.

## Specs read beyond the plan's

Searched the other specs for what the changed source files give to someone outside (the start and stop of the bot, the outbox, the listing, sent answers and their buttons) and read what the search found in `owner-alerts.spec.md`, `question-cases.spec.md`, `case-store.spec.md`, `brain-client.spec.md`, `brain-tasks.spec.md`, `reminders.spec.md`, `brain-service.spec.md` and `ability-issues.spec.md`. None of their behaviours is made false by the change.
