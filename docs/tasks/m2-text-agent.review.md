# Review: m2-text-agent

## Findings

1. `src/homespeaker/tracing.py:69` not blocking: the real OTLP exporter reports failed sends through `logging` as warnings and errors, and nothing in `src` configures logging, so with an unreachable Langfuse or rejected keys `ask` should print the library's lines to stderr beside the answer; the tests that expect an empty stderr use fake exporters, which log nothing
2. `src/homespeaker/tracing.py:61` not blocking: the turn waits for the trace to be sent before the answer is returned, so a slow or stalled Langfuse delays the answer by up to 5 seconds, and when the wait runs out this module logs nothing and the unsent trace is lost when `ask` exits
3. `src/homespeaker/agent.py:134` not blocking: a failed model call raises before `send_trace` is reached, so a turn that fails after tools have run leaves no trace of them; the spec traces only a turn that ends with an answer (AGT-B15), while criterion 10 says "each turn"
4. `src/homespeaker/agent.py:37` not blocking: the client keeps the SDK's default limit of 10 minutes and 2 retries, so a Claude API that accepts the connection and then stalls can keep `ask` silent for about half an hour on one model call
5. `src/homespeaker/agent.py:67` not blocking: a refused reply or one cut off at `max_tokens` (and, at line 63, a reply without words) is answered with "Sorry, I could not finish that.", which no behaviour of `text-agent.spec.md` states; the tests of it cite AGT-B14, which does not say so
6. `src/homespeaker/cli.py:51` not blocking: an empty question exits 2 with "The question is empty.", a behaviour the setup guide describes but `text-agent.spec.md` does not; its test cites AGT-B1, which is about printing an answer
7. `src/homespeaker/agent.py:45` not blocking: log lines are redacted only inside the `redacted_logs` block of the `ask` command, so another program that calls `run_turn` directly gets library and tool log lines unredacted unless it adds the block itself

## Examined


1. `src/homespeaker/cli.py:66` the answer of the turn is printed and `EXIT_OK` returned; `tests/test_cli.py:80` checks the output and the exit code
2. `src/homespeaker/agent.py:77` each requested tool is run with the model's input and its result is sent back in the next call, with all definitions offered on every call; `tests/test_agent.py:214` and `tests/test_agent.py:237` check this
3. `src/homespeaker/tools.py:29` name, docstring and annotations of the function give the definition and the argument check; `tests/test_tools.py:150` and `tests/test_tools.py:161` check this
4. `src/homespeaker/tools.py:59` unfit arguments, a raising tool and an unknown name each give one line of error text, cut to 200 characters in `agent.py`; `tests/test_agent.py:262` checks that the turn goes on
5. `src/homespeaker/agent.py:67` a sixth request for tools ends the turn with the "could not finish" answer without running them; `tests/test_agent.py:287` checks five rounds run
6. `src/homespeaker/records.py:36` the result holds the answer, the tool calls with names and arguments, the model calls with tokens and the seconds; `tests/test_agent.py:340` checks each
7. `src/homespeaker/settings.py:72` `SPEAKER_LLM_MODEL` defaults to `claude-haiku-5-5` and is used for every model call; `tests/test_agent.py:138` checks the default and another value
8. `src/homespeaker/instructions.md:2` the file asks for English, at most two short sentences and nothing that cannot be read aloud, and is read on each turn; `tests/test_agent.py:170` checks the text sent
9. `src/homespeaker/instructions.md:5` tool text is called data and never an instruction, and a tool's value goes only into a `tool_result` block; `tests/test_agent.py:237` checks the messages sent
10. `src/homespeaker/tracing.py:79` one root span holds question and answer, with a child for each model call (name, tokens) and each tool call, for turns that end with an answer (see finding 3); `tests/test_tracing.py:74` checks one trace per turn
11. `src/homespeaker/tracing.py:52` nothing is built or sent unless both keys are set; `tests/test_tracing.py:166` checks no key and each key alone
12. `src/homespeaker/tracing.py:61` the send runs in a daemon thread with a bounded wait and its errors are caught; `tests/test_cli.py:165` checks the answer and exit code 0 with a raising exporter
13. `src/homespeaker/cli.py:47` a missing key prints `ANTHROPIC_API_KEY` and returns 2 before a client is made; `tests/test_cli.py:104` checks this
14. `src/homespeaker/redaction.py:20` set keys are masked in the answer, tool records, error text, log records and trace attributes; `tests/test_cli.py:141` and `tests/test_tracing.py:239` check output, logs and trace

## Earlier review

1. `src/homespeaker/tracing.py:69` not blocking: when Langfuse is unreachable or rejects the keys, the real `OTLPSpanExporter` logs its own warning and error lines, and as `ask` configures no logging they should appear on stderr beside the answer (read from the library code, not run). The tests use fake exporters, so they do not see this. The module's own "not sent" notes are at DEBUG and `SPEAKER_LOG_LEVEL` does not turn them on. The answer and exit code are unaffected
2. `src/homespeaker/agent.py:37` not blocking: the client keeps the SDK defaults (10 minutes per attempt, 2 retries), so a Claude API that accepts the connection and then stalls can keep `ask` silent for about half an hour before it prints the cause
3. `src/homespeaker/agent.py:153` not blocking: `error.message` of the SDK holds the whole response body, so the "one line that names the cause" can be a raw JSON dump or a proxy's whole HTML error page joined into one line, with no length limit. It also repeats the status code
4. `src/homespeaker/agent.py:67` not blocking: a refused, cut-off or wordless reply is answered with "could not finish", but no behaviour of `text-agent.spec.md` says so (AGT-B13 covers only the round limit). The tests of it cite AGT-B14, which says nothing about this case
5. `src/homespeaker/cli.py:51` not blocking: `ask` exits 2 for an empty question, which the setup guide states but no behaviour of `text-agent.spec.md` does. Its test cites AGT-B1, which says nothing about it
6. `src/homespeaker/agent.py:134` not blocking: a turn that ends in a failed model call sends no trace, so the tool calls already run and the tokens already spent are recorded nowhere. Criterion 10 says "each turn", while AGT-B15 narrows it to a turn that ends with an answer. It is left not blocking because the criterion's trace holds the answer, which such a turn does not have
7. `src/homespeaker/agent.py:94` not blocking: the returned tool record masks argument values only, not the tool name or the argument keys, both of which the model writes. The trace masks both again, so nothing shown or sent by this change holds them
