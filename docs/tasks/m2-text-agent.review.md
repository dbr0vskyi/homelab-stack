# Review: m2-text-agent

## Findings

1. `src/homespeaker/agent.py:61` blocking: missing or wrong result: every stop reason other than `tool_use` is taken as a finished answer. A reply with no text block (a `refusal`, an empty `end_turn` after a tool result, or `max_tokens` reached before any text) gives the answer `""`, so `ask` prints a blank line, exits 0 and traces an empty answer. With `max_tokens`, a cut-off answer, or the words that came before a tool request (the tool is then not run), is presented as the whole answer. No test covers a stop reason other than `end_turn` and `tool_use`.
2. `src/homespeaker/agent.py:130` not blocking: a failed model call raises before `send_trace` (line 106) is reached, so that turn leaves no trace, even when earlier model calls and tools of the turn already ran. Criterion 10 says each turn is one trace; AGT-B15 narrows this to turns that end with an answer.
3. `src/homespeaker/tracing.py:61` not blocking: the answer is held back until the trace has been sent or 5 seconds have passed, because `run_turn` calls `send_trace` before it returns. A slow or unreachable Langfuse therefore delays every spoken answer.
4. `src/homespeaker/tracing.py:76` not blocking: the program's own "trace was not sent" line is logged at `DEBUG` and no code applies `SPEAKER_LOG_LEVEL` or configures a handler, so it is never shown. A failure while building the spans or the exporter is silent. The OpenTelemetry exporter's own warnings and errors, by contrast, reach stderr through Python's last-resort handler; the tests use fake exporters and do not show this.
5. `src/homespeaker/agent.py:37` not blocking: the client keeps the SDK's default time limit (10 minutes a request) and retries, so an API that accepts the connection and never answers leaves `ask` silent for many minutes. No test runs `make_client`, because every test replaces it or builds its own client.
6. `src/homespeaker/cli.py:51` not blocking: exit 2 for an empty question is visible from outside and is in `docs/setup-guide.md`, but no behaviour of `docs/specs/text-agent.spec.md` states it. Its test is labelled AGT-B1, which says nothing about empty questions.

## Examined


1. `src/homespeaker/cli.py:66` the answer is printed and `EXIT_OK` returned; `tests/test_cli.py:80` asserts the output and exit code with a fake model (finding 1 covers a reply without text)
2. `src/homespeaker/agent.py:73` the requested tool is run with `block.input` and its result appended to the messages; `tests/test_agent.py:237` asserts the exact second request and `tests/test_agent.py:214` the arguments
3. `src/homespeaker/tools.py:31` name, docstring and annotations build the definition; `tests/test_tools.py:56` and `tests/test_tools.py:67` read the schema and the description
4. `src/homespeaker/tools.py:59` unfit arguments and a raising tool both return one error line; `tests/test_agent.py:262` shows the turn going on to an answer
5. `src/homespeaker/agent.py:63` a sixth request for tools ends the turn with the could-not-finish text; `tests/test_agent.py:287` and `tests/test_agent.py:304` test both sides of the limit
6. `src/homespeaker/agent.py:100` the result holds the answer, the tool calls, the model calls with their tokens, and the seconds; `tests/test_agent.py:313` asserts them
7. `src/homespeaker/settings.py:72` the setting `SPEAKER_LLM_MODEL` with default `claude-haiku-5-5`; `tests/test_agent.py:138` asserts the model each call names
8. `src/homespeaker/instructions.md:2` English, at most two short sentences, no lists, headings or unreadable symbols; `tests/test_agent.py:150` and `tests/test_agent.py:170` show the file is what is sent
9. `src/homespeaker/instructions.md:5` tool text is called data and never an instruction; `tests/test_agent.py:237` shows a tool value only in a `tool_result` block
10. `src/homespeaker/tracing.py:50` the trace holds question, answer, model calls with model and tokens, and tool calls; `tests/test_tracing.py:74`, `tests/test_tracing.py:120` and `tests/test_tracing.py:143` read the spans (finding 2 covers failed turns)
11. `src/homespeaker/tracing.py:52` returns before anything is built when either key is missing; `tests/test_tracing.py:166` covers no key and each single key
12. `src/homespeaker/tracing.py:61` the wait for the sending thread is bounded and errors are caught; `tests/test_tracing.py:209` and `tests/test_cli.py:165` use raising, failing and blocking fake exporters
13. `src/homespeaker/cli.py:47` exit 2 naming `ANTHROPIC_API_KEY` before a client is made; `tests/test_cli.py:104` asserts it
14. `src/homespeaker/redaction.py:20` set keys are replaced in answers, error text, recorded tool calls, spans and log records; `tests/test_agent.py:382`, `tests/test_cli.py:141` and `tests/test_tracing.py:232` assert it
