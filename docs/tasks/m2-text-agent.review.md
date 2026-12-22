# Review: m2-text-agent

## Findings

1. `src/homespeaker/tracing.py:69` not blocking: the real exporter logs its own warnings and errors (`opentelemetry/exporter/otlp/common/http.py`) when Langfuse is unreachable or rejects the keys, and `ask` configures no log handler, so Python's last-resort handler should print those lines to stderr. The answer and exit code 0 are unaffected. The tests replace the exporter with fakes, so their empty-stderr assertions do not show this.
2. `src/homespeaker/agent.py:37` not blocking: the client keeps the SDK's default limits (600 s per attempt, 2 retries, in `anthropic/_constants.py`), so an API that accepts the connection and then stalls can keep `ask` waiting about half an hour with nothing printed.
3. `src/homespeaker/agent.py:67` not blocking: a refused, cut-off or wordless reply also answers "Sorry, I could not finish that." and exits 0, but the spec states this answer only for the tool-round limit (AGT-B13). The tests of this behaviour (`tests/test_agent.py:327`, `tests/test_agent.py:333`) cite AGT-B14, which says nothing about it.
4. `src/homespeaker/cli.py:51` not blocking: `ask` exits 2 for an empty question. The setup guide says so, but no behaviour of `text-agent.spec.md` does, and the test (`tests/test_cli.py:90`) cites AGT-B1, which does not cover it.
5. `src/homespeaker/agent.py:93` not blocking: the tool call record given to the caller masks argument values and the output, but not the tool name or the argument keys, which the model also writes. The trace masks both, and `ask` prints neither.
6. `docs/specs/text-agent.spec.md:113` not blocking: AGT-B15 traces only a turn that ends with an answer, so a turn whose model call fails, even after tools have run, leaves no trace. Criterion 10 says "each turn", but also that the trace holds the answer, which such a turn does not have.

## Examined


1. `src/homespeaker/cli.py:43` `_ask` runs the turn, prints `result.answer` and returns 0; `tests/test_cli.py:80` asserts the output and the exit code
2. `src/homespeaker/agent.py:67` the loop sends every tool definition on each call, runs each requested tool with `block.input` and appends the results before the next call; `tests/test_agent.py:214` and `tests/test_agent.py:237` cover arguments and results
3. `src/homespeaker/tools.py:29` name, docstring and annotations build the definition through a pydantic model; `tests/test_tools.py:150` asserts name, description and argument type
4. `src/homespeaker/tools.py:59` unfit arguments, unknown names and raised exceptions become one "Error:" line, cut to 200 characters in `agent.py`; `tests/test_agent.py:262` shows the turn going on to an answer
5. `src/homespeaker/agent.py:25` the limit is 5 rounds, and a sixth tool request ends the turn with the could-not-finish answer; `tests/test_agent.py:287` asserts five runs and six model calls
6. `src/homespeaker/records.py:24` the records hold each call's name and arguments, and the result holds the answer, token sums and seconds; `tests/test_agent.py:340` asserts them
7. `src/homespeaker/settings.py:72` `SPEAKER_LLM_MODEL` defaults to `claude-haiku-5-5` and is passed to every model call; `tests/test_agent.py:138` covers the default and another name
8. `src/homespeaker/instructions.md:2` asks for English, at most two short sentences, and no lists, headings or unreadable symbols; `tests/test_agent.py:150` shows the file is what each model call carries
9. `src/homespeaker/instructions.md:5` says tool text is data and never an instruction; a tool's value goes only into a `tool_result` block, asserted at `tests/test_agent.py:237`
10. `src/homespeaker/tracing.py:50` with both keys, one root span holds question and answer, with one child per model call (model and tokens) and per tool call; `tests/test_tracing.py:74`, `:120` and `:143` assert these (see finding 6 for failed turns)
11. `src/homespeaker/tracing.py:52` returns before building or sending anything when either key is missing; `tests/test_tracing.py:166` covers no key and each single key
12. `src/homespeaker/tracing.py:55` sending is in a `try` and a daemon thread joined for 5 s; `tests/test_tracing.py:209` and `tests/test_cli.py:165` use fake exporters (see finding 1)
13. `src/homespeaker/cli.py:47` a missing key prints `Missing setting: ANTHROPIC_API_KEY` and returns 2 before a client is made; `tests/test_cli.py:104` asserts this
14. `src/homespeaker/redaction.py:20` set keys are masked in the answer, error lines, log records, tool records and span attributes; `tests/test_tracing.py:239`, `tests/test_cli.py:141` and `tests/test_agent.py:419` check for the keys (see finding 5)

## Earlier review

1. `src/homespeaker/cli.py:51` not blocking: `ask` with an empty or blank question exits 2 with its own message, and `docs/setup-guide.md` documents this, but no behaviour of `text-agent.spec.md` states it (`tests/test_cli.py:93` cites AGT-B1, which says nothing about it)
2. `src/homespeaker/agent.py:67` not blocking: a refused reply, a reply cut off at `max_tokens` and a reply without words all answer "Sorry, I could not finish that.", but the spec states that answer only for the limit on rounds of tool calls (AGT-B13); the tests of the other cases cite AGT-B14, which does not say it
3. `src/homespeaker/tracing.py:69` not blocking: the real `OTLPSpanExporter` logs its own warnings and errors ("Transient error ... retrying", "Failed to export ... batch") when Langfuse is unreachable or rejects the keys, and with no logging configured these reach stderr next to the answer. The answer and exit code 0 are unaffected. The test at `tests/test_tracing.py:235` asserts an empty stderr only with fake exporters that log nothing
4. `src/homespeaker/agent.py:93` not blocking: in the returned `ToolCall` the tool name, and at lines 94 and 164 the keys of the argument dictionaries, are not redacted, only the argument values are; both are text the model chooses (the trace redacts them again, the value given to a calling program does not)
5. `src/homespeaker/agent.py:37` not blocking: the client keeps the SDK defaults of a 10 minute read timeout and 2 retries, so a stalled API can keep `ask` waiting for about half an hour before it prints the one-line cause
