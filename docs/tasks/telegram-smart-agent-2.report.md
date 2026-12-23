# Code report: telegram-smart-agent-2

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_telegram_bot.py::test_an_approved_account_gets_the_whole_answer` |
| AC 2 | done | `tests/test_telegram_bot.py::test_a_question_the_brain_cannot_answer_gets_its_sentence` |
| AC 3 | done | `tests/test_telegram_bot.py::test_each_reply_that_is_not_pending_adds_one_entry` |
| AC 4 | done | `tests/test_telegram_watch.py::test_the_alert_counts_cached_tokens_long_prompts_and_searches` |
| AC 5 | done | `tests/test_telegram_bot.py::test_the_bot_asks_claude_for_the_check_only` |
| AC 6 | done | `tests/test_telegram_bot.py::test_the_result_of_a_pending_reply_arrives_through_the_outbox` |
| AC 7 | done | `tests/test_gateway_compose.py::test_the_setup_guide_says_the_bot_needs_the_smart_agent_and_what_the_alerts_count` |
| AC 8 | done | `tests/test_unanswered_telegram.py::test_a_reply_that_names_a_failure_is_a_case_without_a_check` |
| AC 9 | done | `tests/test_telegram_bot.py::test_the_bots_text_agent_is_gone` |

## Verification

The phases ran only the test files of their rows:

- Phase 1: `tests/test_telegram_bot.py`, `tests/test_unanswered_telegram.py`, `tests/test_brain_service.py`, `tests/test_stages.py` and `tests/test_tracing.py`, 185 passed.
- Phase 2: `tests/test_telegram_watch.py` and `tests/test_telegram_bot.py`, 92 passed.
- Phase 3: `tests/test_gateway_compose.py` and `tests/test_trace_store.py`, 36 passed.
- Phase 4: `tests/test_unanswered_issues.py`, 10 new cases failed before the change to `cases.py`, then 40 passed.

The plan's two commands, `make check` and the `uv run pytest` run over the listed test files, were not run by the code step. The preview, `tempergraph self-check`, exited 127 with "the engine is not installed" and ran neither. Their only evidence is the gate's own run.

## Deviations

- Phases 1 to 3: the changes of their rows were already in the files from earlier visits, so no test of theirs was seen failing first in this visit.
- Row 1.3 and the other bot tests: `FakeTelegram` has a `done` condition with a 10 second deadline, which `Until` uses, so that a failing test cannot hang.
- Row 1.2: the case of TGB-AC5 with no brain starts the fake brain during the run, after the first reply, to show that the same bot answers the next question.
- Row 3.1: a comment in `tests/test_gateway_compose.py` on the services that offer the weather tool was corrected from three to both.
- Row 3.7: the `telegram` service's comment "Only makes requests to Telegram and Claude" was also corrected, to name GitHub and the smart agent's socket.
- Row 3.10: `README.md` says "the smart agent" where it said "that larger agent".
- The plan's proof table repeats one command for every criterion; it is unchanged, as no row covers it.

## Specs outside the plan

Searched for what the changed files give to someone outside (the bot, its service, the alert, the settings they name and the stages and kinds of failures), and read the lines found in `agent-evaluation.spec.md`, `brain.spec.md`, `brain-limits.spec.md`, `case-store.spec.md`, `follow-up-turn.spec.md`, `outbox.spec.md`, `settings.spec.md`, `text-agent.spec.md` and `voice-turn.spec.md`. The change makes none of them false.
