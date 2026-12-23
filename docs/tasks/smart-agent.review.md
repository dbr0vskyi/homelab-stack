# Review: smart-agent

## Findings

1. `src/homespeaker/telegram/watch.py:167` not blocking: criterion 15, TGB-B10, JRN-B9 and TGB-B10's full cost stay open for the spending alert. `cost`, used by `_check_spending`, adds up only input and output tokens. It leaves out web searches and the cache-write premium, and prices cache reads at the full input price because `input_tokens` includes them. No test proves TGB-B10's full cost. `homespeaker.costs.entries_cost` is the function to call there; `telegram/` belongs to another change.
2. `tests/test_brain_service.py:556` not blocking: the test waits a fixed 0.2 s for the second message to reach the service before cancelling it, then asserts two "not finished" notes. On a busy machine the cancel can come before the service has read the request, and the count is then one. The order should be forced, not left to a sleep.
3. `tests/test_trams_live.py:188` not blocking: the bound `0.28 < second - first < 0.39` leaves under 0.1 s of slack over a 0.3 s pause in real time, so the test can fail under load.
4. `tests/test_tracing.py:429` not blocking: the criterion mark `# BREC-AC4` stands inside the body of this test and of `test_a_run_trace_needs_both_keys_and_never_raises`, not in the comment line directly above `def test_`. The same mark placement is off in `tests/test_costs.py:95` and `tests/test_journal.py:60`, where a decorator stands between the mark and the `def`.

## Examined


1. `tests/test_brain_agent.py:69` the test sends a later message after a restart and reads the earlier one and its answer in the request, and nothing of another conversation; `src/homespeaker/brain/assistant.py:87` names each memory by a hash of the conversation
2. `tests/test_brain_agent.py:190` research goes to the researcher with the task only, the next message is sent its report and no search result, and the instructions ask for links
3. `tests/test_reminders.py:169` due reminders reach the outbox, also after the time passed with no service, and "again in an hour" is sent with the earlier reminder in memory; `src/homespeaker/brain/service.py:324` keeps a reminder until it is in the outbox
4. `tests/test_brain_service.py:461` a slow run replies `pending` and its text goes to the chat, or to the owner for voice; the stop notice is in `_finish` of `src/homespeaker/brain/service.py`
5. `src/homespeaker/brain/service.py:151` a voice question with no owner is given up when its wait ends and is not `pending`
6. `src/homespeaker/brain/service.py:156` a cancel or a lost connection marks the run lost and gives it up
7. `src/homespeaker/brain/assistant.py:368` the voice agent gets the time, tram and web tools only, with no checkpointer; `tests/test_brain_service.py:184` shows one voice question at a time and nothing of the chat sent
8. `src/homespeaker/brain/limits.py:43` the request, task, search, page, time and money limits, lower for voice; `tests/test_brain_limits.py:93` shows the twelfth request closing
9. `src/homespeaker/brain/client.py:61` connection and reply errors come back as a failed reply with a stage and a kind
10. `src/homespeaker/settings.py:145` the setting and its default; `tests/test_costs.py:97` shows the held price and the alert counting the model
11. `tests/test_brain_records.py:335` each run is one trace with the sub-agent's calls; `tests/test_brain_records.py:485` searches log lines and spans for the conversation's name
12. `docker-compose.yml:372` the memory limit with its measurement beside it, in a service with its own profile, no port, a health check and three secrets
13. `tests/test_brain_client.py:192` every other program is loaded in a process of its own and none of the libraries is imported
14. `tests/test_brain_client.py:107` `think` sends a terminal request and prints the answer
15. `tests/test_brain_records.py:236` the reply's calls hold input, output, cache read, cache write and search numbers, the sub-agent's included; the alert's own sum at `src/homespeaker/telegram/watch.py:167` does not count them all (finding 1)
