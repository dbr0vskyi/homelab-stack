# Review: smart-agent

## Findings

1. `src/homespeaker/telegram/watch.py:173` blocking: wrong result. The spending alert's own `cost` adds up only input and output tokens, so it prices cache reads at the full input price, prices cache writes below their rate and leaves out web searches. The new `entries_cost` in `costs.py` is not used by any code in `src`. Criterion 15, TGB-B20 and TGB-AC24 (added by this change) are not met, and no test is marked TGB-AC24; the alert test in `tests/test_costs.py` records uncached input only, so it passes all the same
2. `src/homespeaker/brain/limits.py:354` not blocking: a closing request can be sent after a paused reply that left a web search or page read without its result, with a new user message behind it. The tests run this against the fake API only, so whether the real API accepts it is not shown
3. `src/homespeaker/brain/limits.py:84` not blocking: when a closing request answers in words, that the run could not finish rests on the model following "say what could not be checked"; the service adds no such sentence, so the reply of a run that reached a count or spending limit may not say it (criterion 8)
4. `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md:61` not blocking: the largest costs of 1.06 and 0.34 dollars do not hold when a PDF is read, as this line says itself, so for such a message the record gives no largest cost (criterion 15)
5. `src/homespeaker/brain/service.py:208` not blocking: an unfinished run is taken out of the memory, but a reminder it set or cancelled stays set or cancelled, while the reply asks the person to try again; a retry can set the same reminder twice
6. `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md:21` not blocking: the source "a direction of the agents that operate this run" names nothing that a later reader can find

## Examined


1. `src/homespeaker/brain/assistant.py:268` a text run takes the memory thread of its conversation, or the terminal's own; proved in `tests/test_brain_agent.py:69`
2. `src/homespeaker/brain/assistant.py:323` the researcher sub-agent with the web tools, while the text model gets the home's tools; `tests/test_brain_agent.py:191`
3. `src/homespeaker/brain/reminders.py:74` a due reminder is sent unless cancelled and is marked only afterwards; `tests/test_reminders.py:142`
4. `src/homespeaker/brain/service.py:262` a pending run sends its text, or that the work was not finished, through the outbox; `tests/test_brain_service.py:447`
5. `src/homespeaker/brain/service.py:145` a voice question without an owner ends its run instead of being pending; `tests/test_brain_service.py:477`
6. `src/homespeaker/brain/server.py:62` the server waits for the work or a lost connection, and the service gives the run up on cancel; `tests/test_brain_service.py:522`
7. `src/homespeaker/brain/assistant.py:363` the voice agent is built with look-up tools and no checkpointer; `tests/test_brain_agent.py:174` and `tests/test_brain_service.py:182`
8. `src/homespeaker/brain/limits.py:325` where a request becomes a closing one by count, time, input or money; `tests/test_brain_limits.py:309`, and see finding 3
9. `src/homespeaker/brain/client.py:70` a service that is not there becomes a reply, and a failed run carries a stage and a kind only; `tests/test_brain_service.py:645`
10. `src/homespeaker/agent_evaluation.py:33` the held price of `claude-sonnet-5-6`, cache prices included; `tests/test_costs.py:97`, and see finding 1 for the alert's sum
11. `src/homespeaker/brain/service.py:289` each run sends one trace with all its model and tool calls; `tests/test_brain_records.py:320` and `tests/test_brain_records.py:470`
12. `docker-compose.yml:372` the memory limit of the `brain` service, with its measurement above it, in a profile of its own with no port; `tests/test_brain_compose.py:53`
13. `tests/test_brain_client.py:192` every other program is started in a process of its own and loads none of the agent's libraries
14. `src/homespeaker/cli.py:188` `think` asks the running service and prints the answer, or the failure to standard error; `tests/test_brain_client.py:107`
15. `src/homespeaker/telegram/watch.py:173` the record holds every billed number (`tests/test_costs.py:75`), but the alert does not count them: finding 1
