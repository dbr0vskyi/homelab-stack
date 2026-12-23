# Review: trace-details

## Findings

1. `src/homespeaker/brain/service.py:328` not blocking: the run's `ended_ns` is read before `all_model_calls` and `all_tool_calls` read their own clock for requests and tool calls with no end, so those entries end slightly after the run's own entry, while BREC-B25, BREC-B26 and BREC-AC19 say they end when the run does; the tests of those times freeze or hand-move `time.time_ns`, so they cannot see the difference
2. `src/homespeaker/brain/limits.py:466` not blocking: a `task` call from an agent that has no such tool (the voice agent or a researcher) takes the `task` branch, is answered by the library without running a tool and is never given to `refused_call`, so the trace has no entry for it, although BREC-B15 (written by this change) says a refused call is marked as an error; the file itself is unchanged
3. `tests/test_brain_records.py:426` not blocking: no test has a researcher make a refused call (the researcher here only reports), so the parent look-up that `refused_call` does through `ensure_config` to put such a call below its `task` entry (criterion 2) is not proved
4. `docs/specs/question-journal.spec.md:139` not blocking: the only edit to this spec removes the newline at the end of the file; no behaviour or criterion changes, so it is a collateral edit of a spec

## Examined


1. `src/homespeaker/tracing.py:354` cache reads and the sum of both kinds of cache write are set as `prompt_details` parts when not zero, and searches go in the call's `metadata` when there were any
2. `src/homespeaker/brain/recorder.py:175` `_task_of` follows parent runs to a `task` run, and `tracing.py` places a call below that task's entry or else below the run; the two-task and cancelled-researcher tests in `tests/test_brain_records.py` cover model requests, searches and page reads
3. `src/homespeaker/brain/service.py:315` a run says terminal, voice or Telegram; the gateway passes voice, the bot passes Telegram, `ask` and `voice-check` take the default terminal and an evaluation overrides it; the added `metadata` holds no conversation, chat or account
4. `src/homespeaker/tracing.py:290` the cost is `calls_cost` of the calls that got a reply and a run also gets its number of searches; `docs/specs/agent-traces.spec.md:53` gives the reasons why Phoenix can show another cost
5. `src/homespeaker/brain/service.py:322` a run without an answer gets the text of stage and kind, with `TimeoutError` for a voice question given up as too late, and only an answered run can carry the limit mark
6. `src/homespeaker/brain/recorder.py:122` a summary is told by its `lc_source` metadata and a closing request by `tool_choice` of type none, which `limits.py` sets; each kind has its own entry name
7. `src/homespeaker/agent.py:203` the light agent's records hold model and input and output tokens and no cache or search numbers, and its traces get the source and the cost from the shared builder
8. `src/homespeaker/brain/recorder.py:140` `model_calls` is still appended only for a request with a reply; the new fields have defaults, and the journal copies only the fields it named before
9. `src/homespeaker/tracing.py:194` building and sending stay inside the `try` with a time limit, and the brain sends from threads of its own at `service.py:337`, after which no reply waits
10. `Makefile:6` `make check` is lint, format check, mypy, shell syntax and pytest; this review ran no command, so its result was not verified here
