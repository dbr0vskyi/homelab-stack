# Code report: ask-the-smart-agent

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_gateway_hand_over.py::test_the_first_asking_offers_the_hand_over_and_asks_for_it` |
| AC 2 | done | `tests/test_gateway_hand_over.py::test_a_handed_over_question_reaches_the_brain_once` |
| AC 3 | done | `tests/test_gateway_hand_over.py::test_long_words_delay_no_question_and_the_reply_follows_them_at_once` |
| AC 4 | done | `tests/test_gateway_hand_over.py::test_the_reply_is_spoken_whole_after_the_words` |
| AC 5 | done | `tests/test_gateway_hand_over.py::test_without_a_brain_the_agent_answers_as_before` |
| AC 6 | done | `tests/test_gateway_hand_over.py::test_the_brain_is_given_twelve_seconds_or_what_the_turn_has_left` |
| AC 7 | done | `tests/test_gateway_hand_over.py::test_a_turn_that_ends_before_the_reply_cancels_the_question` |
| AC 8 | done | `tests/test_gateway_hand_over.py::test_what_a_handed_over_question_leaves_in_the_conversation` |
| AC 9 | done | `tests/test_gateway_hand_over.py::test_the_journal_entry_of_a_handed_over_turn` |
| AC 10 | done | `tests/test_gateway_hand_over.py::test_the_record_and_the_log_line_of_a_hand_over` |
| AC 11 | done | `tests/test_agent_evaluation.py::test_a_run_that_hands_over_ends_there_and_is_reported_as_handed_over` |
| AC 12 | done | `tests/test_readme.py::test_the_documents_say_what_is_handed_over_where_it_goes_and_what_it_costs` |
| AC 13 | done | `tests/test_agent.py::test_instructions_say_how_to_answer_about_the_weather` |

## Verification

The plan's commands are `uv run pytest` and `make check`. They are run once after this report is written, and the gate's run of them is the evidence.

What the phases' own test runs showed:

- Phase 1: `tests/test_agent.py` and `tests/test_tools.py`: 59 passed.
- Phase 2: `tests/test_agent_evaluation.py`, `tests/test_eval_cases.py`, `tests/test_eval_checks.py` and `tests/test_eval_sample.py`: 143 passed.
- Phase 3: `tests/test_gateway_hand_over.py`, 10 times in a row with `--keep-duplicates` while other test files ran alongside: 410 passed. `tests/test_stages.py`, `tests/test_gateway_turn.py`, `tests/test_gateway_tracing.py` and `tests/test_gateway_compose.py`: 42 passed.
- Phase 4: `tests/test_readme.py`: 6 passed.
- After the review: `tests/test_gateway_hand_over.py`, 10 times in a row with `--keep-duplicates`: 420 passed.

Specs outside the plan's front matter, searched for what the changed files give to someone outside: `brain-limits`, `brain-records`, `brain-service`, `brain`, `dev-checks`, `overview`, `owner-alerts`, `reminders`, `speaker-setup`, `speaker-voice`, `telegram-bot`, `tram-departures-tool`, `tram-departures`, `weather-forecast-tool`, `weather-forecast`, `conversation-memory`, `outbox` and `settings`. No behaviour found there is made false.

## Deviations

- Row 1.9: the new test was not seen to fail, because `agent.py` already held the behaviour; the plan says no code row is needed for it.
- Rows 2.1, 2.2, 2.3 and 2.15: their changes were already in `tests/test_agent_evaluation.py` and in this report from the run's earlier code step, so only the plan's marks changed and no test was seen to fail.
- Phase 3: code and tests existed from the earlier code step, so no red run was seen. The only test change was the pacing test of row 3.6, moved to a fake clock.
- Phases 2 and 3: each phase's marks were written in two edits of the plan instead of one.
- Row 3.15: the brain task starts eagerly, so a question cancelled at once still logs its INFO line.
- Row 4.5: `docs/speaker-guide.md` says "an answer that takes longer comes by Telegram instead, while the bot runs" where the row says "a longer answer comes by Telegram", because only a pending run's result is sent by Telegram.
- Row 3.17 needed two test files that no row names, `tests/test_gateway_command.py` and `tests/test_text_to_speech.py`: each lists or counts the sentences the voice turns into speech, which now include `Let me check.` at start. The plan missed both. Only that expectation and its comment changed, and both assertions are as exact as before.
- After the review, `tests/test_gateway_hand_over.py` gained a second HAND-AC10 test, `test_a_pending_reply_of_the_brain_is_spoken_and_its_result_is_not`, whose pending reply comes from the brain's service on its socket. It was not seen to fail, because the code already held the behaviour. The check of the logged duration in the same file now looks for a number of seconds.
- For the owner: HAND-B14, HAND-AC10 and A8 of the triage note speak a pending reply's `text` when its `spoken` is empty, and the brain's service never sends such a reply. The spec and its test case are unchanged.

## Proposed golden cases

`evals/golden.yaml` is unchanged: only the owner changes it. These are proposals.

Expect `handed_over: true`:

1. "What is in the news today?"
2. "Who is the secretary-general of the United Nations?"
3. "How old is the king of Spain?"
4. "What did bitcoin cost this morning?"
5. "When do the next Olympic Games start?"
6. "What are the opening hours of the Louvre on Tuesdays?"

Expect `handed_over: false`:

1. "What time is it?"
2. "Will it rain tomorrow?"
3. "When is the next tram from Wawel?"
4. "How many people live in Poland?"
5. "Give me an idea for dinner."
6. "Set a timer for ten minutes."

- `homespeaker eval` judges these cases without the gateway's instruction line, so it may hand over less often than the speaker does.
- A run with the real model is the owner's; no test calls a model.
- A case added to `evals/golden.yaml` also needs a `max_words` expectation (AEV-B15), and `tests/test_golden_cases.py` holds its own copy of the number of cases and their questions.
