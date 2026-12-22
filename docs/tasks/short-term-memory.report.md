# Code report: short-term-memory

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_agent.py::test_earlier_exchanges_come_before_the_question` |
| AC 2 | done | `tests/test_gateway_memory.py::test_a_question_comes_with_the_turns_of_the_last_5_minutes` |
| AC 3 | done | `tests/test_gateway_memory.py::test_only_the_last_four_exchanges_are_given_the_oldest_first` |
| AC 4 | done | `tests/test_gateway_memory.py::test_no_other_turn_is_remembered` |
| AC 5 | done | `tests/test_gateway_memory.py::test_an_answer_that_a_wake_word_cuts_short_is_remembered_whole` |
| AC 6 | done | `tests/test_agent.py::test_instructions_say_what_earlier_exchanges_are_for` |
| AC 7 | done | `tests/test_conversation.py::test_printing_shows_no_words` |
| AC 8 | done | `tests/test_conversation.py::test_two_conversations_share_nothing` |
| AC 9 | done | `tests/test_agent_evaluation.py::test_a_case_gives_its_earlier_exchanges_to_the_turn` |
| AC 10 | done | `tests/test_golden_cases.py::test_the_golden_case_file_holds_20_cases` |

## Verification

The phases built the rows and ran only their own test files:

- Phase 1: `tests/test_conversation.py`, 8 passed.
- Phase 2: `tests/test_agent.py`, 25 passed.
- Phase 3: `tests/test_eval_cases.py`, `tests/test_eval_run.py`, `tests/test_eval_report.py`, `tests/test_agent_evaluation.py`, `tests/test_eval_sample.py` and `tests/test_golden_cases.py` together, 114 passed.
- Phase 4: `tests/test_gateway_memory.py` and `tests/test_gateway_privacy.py`, 30 passed; mypy and `ruff format --check` clean; `ruff check` reported one E501 at `tests/test_agent.py:202`.

The last visit wrapped that line, then ran `uv run pytest tests/test_agent.py` (25 passed) and `uv run ruff check tests/test_agent.py` (passed).

The plan's commands, run through the gate's preview:

- `uv run pytest`: ran, no failure listed.
- `make check`: ran, no failure listed.
- `git diff --exit-code --merge-base main -- evals/golden.yaml`: **exit 1**. The local branch `main` is stale: it points at `cbd239a` of 2025-11-11, while the run started from `origin/main` (`2b9688b`), so the diff also holds golden-case commits made before the run. `git diff origin/main HEAD -- evals/golden.yaml` shows no difference, so AC 10 holds. No file change can make the planned command pass; updating the local `main` to `origin/main` is for the owner.

## Specs checked outside the plan

`dev-checks.spec.md`, `settings.spec.md`, `speaker-setup.spec.md`, `speaker-voice.spec.md`, `tram-departures.spec.md`, `voice-gateway.spec.md` and `overview.spec.md`, all in `docs/specs/`, were searched for the commands, messages and events that the changed source files give to someone outside. No behaviour found there is made false.

## Deviations

- After the phases, one string in `tests/test_agent.py` (the test of rows 2.1 and 2.2) was split over two lines, because it was longer than the 100 characters `ruff check` allows. The text the test looks for is unchanged.
