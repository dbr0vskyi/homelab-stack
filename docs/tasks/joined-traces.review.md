# Review: joined-traces

## Findings

1. `docs/specs/agent-traces.spec.md:107` not blocking: the scenario says Phoenix shows the run in the conversation's session when the turn's part is refused, but the test (`tests/test_brain_records.py:2116`) only shows that the run's entry holds `session.id` when no turn part is sent. The research note says nothing was run against Phoenix and that the drawing of a trace whose top entry never arrived was not read, so what Phoenix shows here is unverified
2. `docs/research/phoenix-traces-in-parts-and-sessions.rsrch.md:57` not blocking: a consequence worth telling the owner. Phoenix's session view takes input and output only from entries with no parent, and the turn's entry of an answered hand-over holds no answer (HAND-B21). So the session view would show such a question without its answer, which can be read only inside the trace. No spec line or scenario says this
3. `docs/specs/agent-traces.spec.md:5` not blocking: the Purpose now also defines "trace context", "session name" and "spoken conversation" in one long paragraph, while the spec rule asks for one short paragraph on what the capability is for
4. `tests/test_brain_records.py:2054` not blocking: the check that the plain message is a trace of its own compares with the traces of the answered and failing runs only, and leaves out the cancelled one

## Examined


1. `src/homespeaker/tracing.py:439` the chosen entry id goes to the first hand-over call that did not fail, and `send_trace` takes the chosen trace id; `tests/test_gateway_hand_over.py:814` checks that the run lies below that entry
2. `tests/test_gateway_hand_over.py:814` covers answered, pending, failed and cancelled runs, each with the run's part first and with the turn's part first; `src/homespeaker/tracing.py:380` puts the run below the named entry
3. `src/homespeaker/brain/service.py:375` a background task's message carries no trace context and no session name; `tests/test_brain_records.py:2143` and `:2171`, and `tests/test_tracing.py:1053`, check the task, `think`, `ask` and evaluation cases
4. `src/homespeaker/gateway/turn.py:304` a turn not meant for the speaker sends no trace, and a turn that handed over always counts as meant, so no run of the brain is traced for one; `tests/test_gateway_sessions.py:94`
5. `src/homespeaker/gateway/turn.py:95` a new name is drawn when a turn is given no earlier exchange, else the last one is kept; `tests/test_gateway_sessions.py:28` covers follow-ups, the quiet time, a failed first turn and a restart
6. `src/homespeaker/tracing.py:88` the name is 16 random bytes in hexadecimal; `tests/test_gateway_hand_over.py:862` checks the log lines at INFO and above, and `src/homespeaker/brain/messages.py:51` keeps the name out of `repr`
7. `docs/specs/agent-traces.spec.md:83` TRACE-B7 says each call is costed on one own entry only; `tests/test_tracing.py:1023` checks the two costs
8. `src/homespeaker/gateway/hand_over.py:61` without the key nothing is added to the message; `tests/test_gateway_hand_over.py:694` checks that answers do not wait for a Phoenix that does not answer
9. `src/homespeaker/tracing.py:78` only the version `00` form with ids that are not zero is taken, and `src/homespeaker/brain/messages.py:29` drops a value that is not text; `tests/test_brain_records.py:2070`
10. `src/homespeaker/brain/messages.py:50` both new values have defaults, and unknown values are ignored on reading; `tests/test_brain_client.py:120` and `:130`
11. `Makefile:6` `make check` was not run, as this review has no shell; the imports and helpers that the new tests use were only looked up by reading and searching
