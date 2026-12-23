# Review: unanswered-late-answers

## Findings

1. `tests/test_brain_memory.py:121` not blocking: the memory measurement now runs with `SPEAKER_CASE_DAYS=0`, so the peak that BSVC-AC7 holds under the limit no longer covers the default configuration, in which the brain checks late results (the check's thread, its client and its JSON of tool results). A fake for the check's client in that process would keep noting on in the measurement.
2. `docs/specs/ability-issues.spec.md:76` not blocking: the new scenario (3 cases of the stage `brain` and the kind `limit` give an issue that names both as `other`) has no test. The test of unlisted values uses the stage `agent` and the kind `Quagga`, so no test shows what the issue of a brain failure looks like, which this change makes reachable.
3. `docs/specs/question-cases.spec.md:136` not blocking: the new scenario (a task still to be checked at start does not hold up a message sent to the brain) has no test. The restart tests in `tests/test_brain_noting.py` send no message while the check of a recovered task is held.

## Examined


1. `src/homespeaker/brain/service.py:481` a message's run is noted only when its caller was told `pending`, it is not from the terminal and it has an answer or a failure; the gateway notes a pending turn as pending only (`src/homespeaker/gateway/turn.py:264`), which keeps no case
2. `src/homespeaker/unanswered/check.py:68` `limit_reached` is added to the check's input only for a result at a limit; an answer at a limit has no failure, so it goes to the check, and the flag is also held in a task's note across a restart
3. `src/homespeaker/brain/service.py:600` `close` drops the checks before it waits for the runs; the check of a message's run and of a task is started in the background, and the outbox message does not wait for it
4. `docker-compose.yml:419` the `brain` service gets `SPEAKER_LLM_MODEL` and `SPEAKER_CASE_DAYS` and lists no GitHub token among its secrets; BSVC-B10 and the compose tests say so
5. `tests/test_brain_noting.py:519` the test looks for made-up words in the journal files and in log records of INFO and above, for a pending run, a task and a failed check; the new log paths in the service write types of errors only
6. `src/homespeaker/telegram/bot.py:82` approved service messages go to `hint`, which notes nothing, ahead of the `refuse` handler that keeps a case for voice messages and photos
7. `src/homespeaker/unanswered/issues.py:166` an issue is found by the whole marker lines in its text, whatever its title; the marker is made from the ability list and from `named_failure`, and the text of issues opened before this change holds the same lines
8. `docs/setup-guide.md:173` commands through the `gateway` service list the cases, show a group, delete one and delete all
9. `src/homespeaker/unanswered/instructions.md:49` both tram rules are in the instructions; `evals/case-checks.yaml` is not among the changed files
10. `src/homespeaker/brain/service.py:430` the note is started before the task is marked journalled and is held in the file of tasks until it is done, its case id keeping a second settle or a restart from adding a second case; a cancelled task gets no note
