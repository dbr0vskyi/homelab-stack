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

- Phase 1: `uv run pytest tests/test_telegram_bot.py tests/test_answer_buttons.py tests/test_marked_answers.py`: 203 passed
- Phase 2: `uv run pytest tests/test_telegram_bot.py tests/test_answer_buttons.py`: 149 passed
- Phase 3: `uv run pytest tests/test_answer_buttons.py tests/test_telegram_bot.py`: 149 passed, with deprecation warnings
- Phase 4: `uv run pytest tests/test_answer_buttons.py tests/test_telegram_bot.py tests/test_settings.py tests/test_outbox.py`: 226 passed

## Deviations

- Tests not seen failing first: the changes of the rows that the phases marked (1.1 to 1.9, 2.1 to 2.10, 3.1 to 3.10 and 4.1 to 4.4) were in the files already from earlier visits. The phases checked them against their Change cells and marked them, with no edit of a source, test or doc file.
- Row 1.1: besides the change of the fake, `tests/test_telegram_bot.py` holds a BTN-AC16 test (a two-part answer whose last part arrives and times out), so that the row's file carries the criterion.
- Row 2.1: besides the change of the fake, the same file holds a BTN-AC19 test, for the same reason.
- Row 3.1: `test_strangers_and_groups_get_nothing` asserts more than the row states: it also keeps an old unmarked answer and asserts that the start deletes it, so that the row's file carries MARK-AC22.
- Row 3.9: `post_init` asks for the waiting count before it creates the background tasks, so a stop during the asking leaves no task, and alerts and the delivery of the outbox start only once Telegram answers. The `Telegram: <type>` line is logged as a warning.
- Row 4.4: its test compares the text of a spec, as the plan asks. It is a guard and passed at once.
- Three tests assert more than their rows ask, after the review's findings, and no source changed for it, so these assertions were not seen failing. The BTN-AC17 test compares the whole warning line. The test of an answer that arrived and timed out also carries MARK-AC21: it checks the kept answer's details after a restart, before any press. The test of a keep under a given id (row 1.5) also checks the kept question, answer and empty verdict.

## Weak checks

- The BTN-AC21 test of a wait that ends during a stop shows that no further change is made by sleeping 0.2 seconds. On a slow machine it can pass when it should fail, but it cannot fail when the code is right.
- The MARK-AC23 test would hang, not fail, if the hourly deletion needed Telegram.

## A case left as it is

When a late answer is marked between a try that timed out and the next try, the message of the next try shows the two thumbs although the mark is kept. A press on one of them marks the answer as that thumb says and shows the mark. No row of the plan covers this case.

## Row 4.5

The git history of `docs/specs/settings.spec.md` shows that the first task had reworded CFG-B8 beyond the BTN-B24 lines. The file holds the sentence from before that task with only `, or that would quote a pressed or changed message (BTN-B24),` added, and it is the sentence that row 4.4 expects. CFG-AC8 keeps its wording, as AC 6 names CFG-B8 only.

## Specs read beyond the plan's

Searched the specs outside the plan's front matter for what the changed source files give to someone outside (the start and stop of the bot, the outbox, the listing, sent answers, their buttons and marks) and read the lines the search found in `ability-issues.spec.md`, `brain-client.spec.md`, `brain-evaluation.spec.md`, `brain-limits.spec.md`, `brain-records.spec.md`, `brain-service.spec.md`, `brain-tasks.spec.md`, `case-store.spec.md`, `feature-requests.spec.md`, `overview.spec.md`, `owner-alerts.spec.md`, `question-cases.spec.md`, `reminders.spec.md`, `speaker-voice.spec.md`, `voice-gateway.spec.md` and `voice-turn.spec.md`. None of the behaviours found is made false by the change.
