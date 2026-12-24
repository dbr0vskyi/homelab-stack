# Code report: telegram-thumbs

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_answer_buttons.py::test_an_answer_has_thumbs_under_its_last_part_and_is_kept` |
| AC 2 | done | `tests/test_answer_buttons.py::test_presses_mark_an_answer_and_show_the_mark` |
| AC 3 | done | `tests/test_answer_buttons.py::test_quick_presses_count_in_their_order` |
| AC 4 | done | `tests/test_answer_buttons.py::test_a_press_that_is_not_allowed_changes_and_sends_nothing` |
| AC 5 | done | `tests/test_answer_buttons.py::test_a_waiting_press_is_done_also_when_no_reply_to_it_is_taken` |
| AC 6 | done | `tests/test_answer_buttons.py::test_a_press_under_an_answer_that_is_not_kept_is_told_it_is_too_old` |
| AC 7 | done | `tests/test_marked_answers.py::test_a_kept_answer_holds_what_was_asked_and_answered` |
| AC 8 | done | `tests/test_marked_answers.py::test_each_answer_is_one_file_that_only_its_owner_reads` |
| AC 9 | done | `tests/test_answer_buttons.py::test_a_start_of_the_bot_deletes_by_the_days_and_keeps_marks` |
| AC 10 | done | `tests/test_answer_buttons.py::test_an_answer_that_is_not_kept_arrives_whole_without_buttons` |
| AC 11 | done | `tests/test_answer_buttons.py::test_a_press_is_shown_while_an_answer_is_made_in_the_chat` |
| AC 12 | done | `tests/test_marked_answers.py::test_the_listing_prints_the_marked_answers_without_their_words` |
| AC 13 | done | `tests/test_answer_buttons.py::test_questions_and_a_press_leave_no_words_above_debug` |
| AC 14 | done | `tests/test_telegram_bot.py::test_a_waiting_press_alone_lists_no_account` |
| AC 15 | done | `tests/test_marked_answers.py::test_the_setup_guide_says_what_is_kept_and_how_to_delete_it` |

## Review findings

- Finding 1 (criterion 5): the bot no longer deletes answers for their age as it starts, so a waiting press is handled first. The first such tidying comes an hour after the start; `SPEAKER_CASE_DAYS=0` still tidies at the start. Test: `tests/test_answer_buttons.py::test_a_waiting_press_marks_an_answer_that_grew_old_while_the_bot_was_stopped`
- Finding 2 (criterion 10): a message kept without its details now logs one warning with the type of the error. Test: `tests/test_outbox.py::test_a_message_is_kept_without_details_that_do_not_fit`
- Findings 3 and 4 are not blocking and are left as they are

## Verification

Earlier visits ran only the test files of their own rows. The results of the plan's commands as a whole are the gate's evidence.

- `uv run pytest tests/test_marked_answers.py tests/test_answer_buttons.py`: not run as one command; on this visit these two files and `tests/test_outbox.py` were run together, 105 passed (the three new assertions failed before the fixes)
- `uv run pytest tests/test_telegram_bot.py tests/test_outbox.py tests/test_brain_tasks.py tests/test_brain_service.py tests/test_brain_reply.py tests/test_cli.py`: not run as one command by the code step's sessions
- `make check`: not run by the code step's sessions before this report

## Specs outside the plan's front matter

Searched `docs/specs/` for what the changed source files give to someone outside (the outbox, presses, the data folder, `SPEAKER_CASE_DAYS`, files that hold questions or answers). No behaviour was found to be made false. Read for this:

- `brain-privacy.spec.md` (BREC-B8, BREC-B36, BPRV-B1 to BPRV-B3) and `feature-requests.spec.md` (FREQ-B18, FREQ-B19): the recorder drops a feature request's arguments before a reply or the kept details are made, so none of its words reach them
- `conversation-memory.spec.md` (CONV-B6): the memory itself still writes no file. Its second scenario says that no file holds an added exchange; a late answer's outbox message and a kept answer do hold the earlier exchange, written by the brain and the bot, as the plan asks
- `weather-forecast.spec.md` (FCST-B10): the forecast writes no file; a kept answer can hold a tool result of the brain, written by the bot

## Deviations

- Design "Store" of the plan says `tidied` tidies now and every hour. That lost a waiting press (review finding 1), so with `SPEAKER_CASE_DAYS` above 0 it first tidies after an hour; the test of row 1.3 that expected a tidying at entry is changed with it. Two limits remain: a bot that cannot reach Telegram for more than an hour after its start can still delete an answer whose press waits, and a bot restarted more often than hourly deletes nothing for age
- The warning of review finding 2 comes from criterion 10; no spec behaviour states it, and no spec is edited because the plan names no such change
- Row 1.1 asks for a result over `REPLY_TEXT_CHARS`: the 2001-character case is dropped on the owner's feedback, because a reply's calls are cut to 2000, so the 2000 case stands for a cut result
- MARK-AC5 also has a test in `tests/test_answer_buttons.py`, besides the one of row 1.1: only the bot and the brain together show that a written question with two answered ones before it keeps the later one alone
- `docs/research/telegram-polling-across-restarts.rsrch.md` (row 5.5): besides the sentence of F4, the end of one sentence of F5 is reworded to "until the bot has first named the kinds it asks for", because the change made "until the bot has first asked for `message` only" stale
