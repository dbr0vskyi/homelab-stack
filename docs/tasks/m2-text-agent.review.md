# Review: m2-text-agent

## Findings

1. `src/homespeaker/tracing.py:69` not blocking: when Langfuse is unreachable or rejects the keys, the real `OTLPSpanExporter` logs its own warning and error lines, and as `ask` configures no logging they should appear on stderr beside the answer (read from the library code, not run). The tests use fake exporters, so they do not see this. The module's own "not sent" notes are at DEBUG and `SPEAKER_LOG_LEVEL` does not turn them on. The answer and exit code are unaffected
2. `src/homespeaker/agent.py:37` not blocking: the client keeps the SDK defaults (10 minutes per attempt, 2 retries), so a Claude API that accepts the connection and then stalls can keep `ask` silent for about half an hour before it prints the cause
3. `src/homespeaker/agent.py:153` not blocking: `error.message` of the SDK holds the whole response body, so the "one line that names the cause" can be a raw JSON dump or a proxy's whole HTML error page joined into one line, with no length limit. It also repeats the status code
4. `src/homespeaker/agent.py:67` not blocking: a refused, cut-off or wordless reply is answered with "could not finish", but no behaviour of `text-agent.spec.md` says so (AGT-B13 covers only the round limit). The tests of it cite AGT-B14, which says nothing about this case
5. `src/homespeaker/cli.py:51` not blocking: `ask` exits 2 for an empty question, which the setup guide states but no behaviour of `text-agent.spec.md` does. Its test cites AGT-B1, which says nothing about it
6. `src/homespeaker/agent.py:134` not blocking: a turn that ends in a failed model call sends no trace, so the tool calls already run and the tokens already spent are recorded nowhere. Criterion 10 says "each turn", while AGT-B15 narrows it to a turn that ends with an answer. It is left not blocking because the criterion's trace holds the answer, which such a turn does not have
7. `src/homespeaker/agent.py:94` not blocking: the returned tool record masks argument values only, not the tool name or the argument keys, both of which the model writes. The trace masks both again, so nothing shown or sent by this change holds them

## Examined


1. `src/homespeaker/cli.py:66` the answer is printed and 0 returned; `tests/test_cli.py:80` asserts the output and the exit code
2. `src/homespeaker/agent.py:73` each requested tool runs with `block.input` and its result goes back under the call's id; every model call passes `tools.definitions()`; `tests/test_agent.py:182`, `tests/test_agent.py:214` and `tests/test_agent.py:237` show it
3. `src/homespeaker/tools.py:51` name, docstring and annotations of the function become the definition; `tests/test_tools.py:150` and `tests/test_tools.py:161` show it
4. `src/homespeaker/tools.py:61` unfit arguments and a raising tool both become one `Error:` line and the loop goes on; `tests/test_agent.py:262` and `tests/test_tools.py:79` show it
5. `src/homespeaker/agent.py:67` a sixth request for tools ends the turn with the "could not finish" answer without running them; `tests/test_agent.py:287` and `tests/test_agent.py:304` show both sides of the limit
6. `src/homespeaker/records.py:36` the result holds answer, tool calls, model calls with tokens and seconds; `tests/test_agent.py:340` asserts each
7. `src/homespeaker/settings.py:72` `SPEAKER_LLM_MODEL` with default `claude-haiku-5-5`; `tests/test_agent.py:138` checks the model of every call, default and set
8. `src/homespeaker/instructions.md:2` English, at most two short sentences, and line 3 rules out lists, headings and unreadable symbols; the file is read each turn at `src/homespeaker/agent.py:51`; `tests/test_agent.py:150` and `tests/test_agent.py:170`
9. `src/homespeaker/instructions.md:5` tool text is data and never an instruction; a tool value goes only into a `tool_result` block (`src/homespeaker/agent.py:83`); `tests/test_agent.py:237`
10. `src/homespeaker/tracing.py:92` one root span with question and answer, one generation per model call with model and tokens, one span per tool call; `tests/test_tracing.py:74`, `tests/test_tracing.py:120` and `tests/test_tracing.py:143`; see finding 6 for failed turns
11. `src/homespeaker/tracing.py:52` nothing is built or sent unless both keys are set; `tests/test_tracing.py:166` covers none, public only and secret only
12. `src/homespeaker/tracing.py:61` the send runs in a daemon thread with a bounded wait and its errors are caught; `tests/test_tracing.py:209` and `tests/test_cli.py:165` use fake exporters; see finding 1
13. `src/homespeaker/cli.py:47` a missing key prints `Missing setting: ANTHROPIC_API_KEY` and returns 2 before a client is made; `tests/test_cli.py:104`
14. `src/homespeaker/redaction.py:20` set keys are masked in the answer, records, error causes, log records and trace attributes; `tests/test_agent.py:419`, `tests/test_cli.py:141` and `tests/test_tracing.py:239`

## Earlier review

1. `src/homespeaker/tracing.py:69` not blocking: the real exporter logs its own warnings and errors (`opentelemetry/exporter/otlp/common/http.py`) when Langfuse is unreachable or rejects the keys, and `ask` configures no log handler, so Python's last-resort handler should print those lines to stderr. The answer and exit code 0 are unaffected. The tests replace the exporter with fakes, so their empty-stderr assertions do not show this.
2. `src/homespeaker/agent.py:37` not blocking: the client keeps the SDK's default limits (600 s per attempt, 2 retries, in `anthropic/_constants.py`), so an API that accepts the connection and then stalls can keep `ask` waiting about half an hour with nothing printed.
3. `src/homespeaker/agent.py:67` not blocking: a refused, cut-off or wordless reply also answers "Sorry, I could not finish that." and exits 0, but the spec states this answer only for the tool-round limit (AGT-B13). The tests of this behaviour (`tests/test_agent.py:327`, `tests/test_agent.py:333`) cite AGT-B14, which says nothing about it.
4. `src/homespeaker/cli.py:51` not blocking: `ask` exits 2 for an empty question. The setup guide says so, but no behaviour of `text-agent.spec.md` does, and the test (`tests/test_cli.py:90`) cites AGT-B1, which does not cover it.
5. `src/homespeaker/agent.py:93` not blocking: the tool call record given to the caller masks argument values and the output, but not the tool name or the argument keys, which the model also writes. The trace masks both, and `ask` prints neither.
6. `docs/specs/text-agent.spec.md:113` not blocking: AGT-B15 traces only a turn that ends with an answer, so a turn whose model call fails, even after tools have run, leaves no trace. Criterion 10 says "each turn", but also that the trace holds the answer, which such a turn does not have.
