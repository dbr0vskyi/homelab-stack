# Code report: m2-text-agent

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_cli.py::test_ask_prints_the_answer` |
| AC 2 | done | `tests/test_agent.py::test_tool_value_goes_back_only_as_the_result_of_its_call` |
| AC 3 | done | `tests/test_agent.py::test_every_model_call_offers_every_tool` |
| AC 4 | done | `tests/test_agent.py::test_failed_tool_calls_send_one_short_error_line_and_the_turn_goes_on` |
| AC 5 | done | `tests/test_agent.py::test_sixth_request_for_tools_ends_the_turn` |
| AC 6 | done | `tests/test_agent.py::test_turn_returns_what_happened` |
| AC 7 | done | `tests/test_agent.py::test_every_model_call_names_the_set_model` |
| AC 8 | done | `tests/test_agent.py::test_instructions_ask_for_speakable_answers_and_distrust_tool_text` |
| AC 9 | done | `tests/test_agent.py::test_tool_value_goes_back_only_as_the_result_of_its_call` |
| AC 10 | done | `tests/test_tracing.py::test_each_turn_is_one_trace_with_question_and_answer` |
| AC 11 | done | `tests/test_tracing.py::test_nothing_is_sent_without_both_keys` |
| AC 12 | done | `tests/test_cli.py::test_ask_prints_the_answer_when_langfuse_cannot_be_reached` |
| AC 13 | done | `tests/test_cli.py::test_ask_without_the_api_key_exits_2_and_names_it` |
| AC 14 | done | `tests/test_tracing.py::test_no_key_leaves_in_a_trace` |

## Verification

The plan's commands are `make check` and `uv run pytest`. Their result is the gate's evidence. The phases ran these test files on their own:

- Phase 1, `tests/test_settings.py`: 13 passed
- Phase 2, `tests/test_tools.py`: 23 passed
- Phase 3, `tests/test_agent.py`: 17 passed
- Phase 4, `tests/test_tracing.py`: 11 passed
- Phase 5, `tests/test_cli.py`: 14 passed
- This step, `uv run ruff format --check` after the format fix below: 62 files already formatted
- This step, after the comment changes below, `uv run pytest` on `tests/test_cli.py`, `tests/test_tools.py`, `tests/test_tracing.py` and `tests/test_agent.py`: 65 passed
- A later visit, `uv run pytest tests/test_agent.py` after the clock change in `test_turn_returns_what_happened`: 17 passed. The test replaces the `time` module that `homespeaker.agent` reads with a stepping clock and asserts the exact `seconds` of the turn (AGT-AC14); no source code changed
- The visit after the review, `uv run pytest tests/test_agent.py`: the five new cases for review finding 1 failed first (a blank answer, a cut-off sentence, the words before a tool request); after the change in `src/homespeaker/agent.py`, 22 passed
- The visit after the test-label finding, `uv run pytest tests/test_tools.py tests/test_agent.py tests/test_tracing.py`: 59 passed. `uv run ruff check tests`, `uv run ruff format --check` and `uv run mypy` were clean. No source code changed

## Deviations

- `src/homespeaker/agent.py` (review finding 1): the plan's Design, Turn, says any stop reason other than `tool_use` ends the turn with the reply's text, also when cut off or refused. Instead, only an `end_turn` reply with words is the answer. An empty, refused or cut-off reply, and any other stop reason, gives `Sorry, I could not finish that.`, and tool requests in such a reply are not run. The turn still ends with an answer, so `ask` exits 0 and the turn is traced. No behaviour states what these replies give: AGT-B13 states that answer for the round limit only, and the new tests cite AGT-B14.
- `tests/test_agent.py`, `tests/test_cli.py`, `tests/test_tools.py` and `tests/test_tracing.py`: the test comments carried only spec ids, so this step added the task's `AC <n>` ids to them. No test code changed.
- The same four test files: a test of a boundary case that does not by itself prove a criterion (empty question, unusable function, duplicate tool name, unknown tool name, value with no JSON form, exporter settings, five rounds of two calls) cites the behaviour id and no acceptance id. No test code changed.
- `tests/test_tools.py`, `tests/test_agent.py` and `tests/test_tracing.py`: some tests cited an acceptance id but asked only a component, so they did not prove the criterion. The component tests now cite behaviour ids. The plan's Proves column puts each id in a set file, so each file proves it through a whole turn or through `ask`: two new turn tests in `tests/test_tools.py` (AGT-AC8 to AGT-AC12, and AGT-AC20), the failed-call test in `tests/test_agent.py` also runs `ask` (AGT-AC3), and so does the undelivered-trace test in `tests/test_tracing.py` (AGT-AC19). This repeats some of what `tests/test_agent.py` and `tests/test_cli.py` already assert.
- `tests/test_settings.py`: the format check rejected one function signature written in phase 1. This step joined it onto one line; nothing else changed.
- `src/homespeaker/redaction.py`: beyond the plan, a log record whose arguments do not fit its message keeps both, redacted, and does not raise. No test covers this case.
- `pyproject.toml`: `uv add` was not an allowed command, so `anthropic`, `opentelemetry-sdk` and `opentelemetry-exporter-otlp-proto-http` were added by hand, and `uv run` wrote `uv.lock`. The OpenTelemetry floors are the resolved 1.46.2. No mypy override was needed.
- `tests/test_agent.py` and `tests/test_cli.py`: the plan names `httpx.MockTransport`, but `anthropic` 2.24.0 is built on `httpx2`, so the tests import `httpx2 as httpx`. `httpx2` comes in through `anthropic` and is not declared in `pyproject.toml`.
- `tests/test_agent.py`: AGT-AC6 and AGT-AC7 share one test, since one case proves both.
- `tests/test_cli.py`: the existing CFG-AC4 test of `config` also covers `ask`. The module docstring that row 5.1 names is the test file's.
- After the run, by hand: the plan's design has the SDK's own time limits, sends the trace inside the turn and traces only a turn with an answer. Instead, a model call has 15 seconds per try and one retry, the calling program sends the trace after it has shown the answer, and a turn that ends in a failed model call is traced too (AGT-B21 to AGT-B27).

## Specs checked

The plan's front matter names all four specs of `docs/specs/`, so there is no spec outside it to read.
