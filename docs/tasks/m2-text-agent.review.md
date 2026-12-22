# Review: m2-text-agent

## Findings

1. `src/homespeaker/cli.py:51` not blocking: `ask` with an empty or blank question exits 2 with its own message, and `docs/setup-guide.md` documents this, but no behaviour of `text-agent.spec.md` states it (`tests/test_cli.py:93` cites AGT-B1, which says nothing about it)
2. `src/homespeaker/agent.py:67` not blocking: a refused reply, a reply cut off at `max_tokens` and a reply without words all answer "Sorry, I could not finish that.", but the spec states that answer only for the limit on rounds of tool calls (AGT-B13); the tests of the other cases cite AGT-B14, which does not say it
3. `src/homespeaker/tracing.py:69` not blocking: the real `OTLPSpanExporter` logs its own warnings and errors ("Transient error ... retrying", "Failed to export ... batch") when Langfuse is unreachable or rejects the keys, and with no logging configured these reach stderr next to the answer. The answer and exit code 0 are unaffected. The test at `tests/test_tracing.py:235` asserts an empty stderr only with fake exporters that log nothing
4. `src/homespeaker/agent.py:93` not blocking: in the returned `ToolCall` the tool name, and at lines 94 and 164 the keys of the argument dictionaries, are not redacted, only the argument values are; both are text the model chooses (the trace redacts them again, the value given to a calling program does not)
5. `src/homespeaker/agent.py:37` not blocking: the client keeps the SDK defaults of a 10 minute read timeout and 2 retries, so a stalled API can keep `ask` waiting for about half an hour before it prints the one-line cause

## Examined


1. `src/homespeaker/cli.py:66` the redacted answer is printed and line 67 returns exit code 0; `tests/test_cli.py:80` asserts the output and the code
2. `src/homespeaker/agent.py:77` the asked tool runs with `block.input`, its result goes back as a `tool_result` before the next call, and every call passes `tools.definitions()`; `tests/test_agent.py:237` checks the exact messages of the second request
3. `src/homespeaker/tools.py:47` name, docstring and annotations of the function build the definition and its schema; `tests/test_agent.py:182` reads them in the request
4. `src/homespeaker/tools.py:59` unfit arguments, a raising tool and an unknown name return one error line, cut to 200 characters in `agent.py:81`; `tests/test_agent.py:262` shows the turn goes on to an answer
5. `src/homespeaker/agent.py:67` a sixth request for tools ends the turn unrun with the could-not-finish answer; `tests/test_agent.py:287` shows five rounds run
6. `src/homespeaker/records.py:36` `TurnResult` holds the answer, the tool calls with names and arguments, the tokens of each model call and the seconds; `tests/test_agent.py:340` checks them
7. `src/homespeaker/settings.py:72` `SPEAKER_LLM_MODEL` defaults to `claude-haiku-5-5` and `agent.py` passes it to each model call; `tests/test_agent.py:138` checks both cases
8. `src/homespeaker/instructions.md:2` English, at most two short sentences, and line 3 bars lists, headings and unspeakable symbols; the file is read on each turn and `tests/test_agent.py:150` shows it is what is sent
9. `src/homespeaker/instructions.md:5` tool text is called data and never an instruction; `src/homespeaker/agent.py:84` is the only place a tool's output enters the messages, as a `tool_result`
10. `src/homespeaker/tracing.py:79` one root span with question and answer, a generation per model call with model and usage, and a span per tool call; `tests/test_tracing.py:74`, `:120` and `:143` check them with a fake exporter
11. `src/homespeaker/tracing.py:52` nothing is built or sent unless both keys are set; `tests/test_tracing.py:166` covers none, public only and secret only
12. `src/homespeaker/tracing.py:61` the send runs in a daemon thread joined with a time limit and failures are caught; `tests/test_cli.py:165` and `tests/test_tracing.py:209` show the answer and exit code 0
13. `src/homespeaker/cli.py:47` a missing key prints `ANTHROPIC_API_KEY` and returns 2 before any client is made; `tests/test_cli.py:104`
14. `src/homespeaker/redaction.py:20` set keys are replaced in the answer, the error cause, tool records, trace attributes and log records; `tests/test_cli.py:141` and `tests/test_tracing.py:239` check output, logs and trace (see finding 4 for the returned record)

## Earlier review

1. `src/homespeaker/agent.py:61` blocking: missing or wrong result: every stop reason other than `tool_use` is taken as a finished answer. A reply with no text block (a `refusal`, an empty `end_turn` after a tool result, or `max_tokens` reached before any text) gives the answer `""`, so `ask` prints a blank line, exits 0 and traces an empty answer. With `max_tokens`, a cut-off answer, or the words that came before a tool request (the tool is then not run), is presented as the whole answer. No test covers a stop reason other than `end_turn` and `tool_use`. Visit: built
2. `src/homespeaker/agent.py:130` not blocking: a failed model call raises before `send_trace` (line 106) is reached, so that turn leaves no trace, even when earlier model calls and tools of the turn already ran. Criterion 10 says each turn is one trace; AGT-B15 narrows this to turns that end with an answer.
3. `src/homespeaker/tracing.py:61` not blocking: the answer is held back until the trace has been sent or 5 seconds have passed, because `run_turn` calls `send_trace` before it returns. A slow or unreachable Langfuse therefore delays every spoken answer.
4. `src/homespeaker/tracing.py:76` not blocking: the program's own "trace was not sent" line is logged at `DEBUG` and no code applies `SPEAKER_LOG_LEVEL` or configures a handler, so it is never shown. A failure while building the spans or the exporter is silent. The OpenTelemetry exporter's own warnings and errors, by contrast, reach stderr through Python's last-resort handler; the tests use fake exporters and do not show this.
5. `src/homespeaker/agent.py:37` not blocking: the client keeps the SDK's default time limit (10 minutes a request) and retries, so an API that accepts the connection and never answers leaves `ask` silent for many minutes. No test runs `make_client`, because every test replaces it or builds its own client.
6. `src/homespeaker/cli.py:51` not blocking: exit 2 for an empty question is visible from outside and is in `docs/setup-guide.md`, but no behaviour of `docs/specs/text-agent.spec.md` states it. Its test is labelled AGT-B1, which says nothing about empty questions.
