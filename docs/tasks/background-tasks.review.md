# Review: background-tasks

## Findings

1. `src/homespeaker/brain/service.py:316` not blocking: `_carry_task` handles only `CancelledError`. A `sqlite3.Error` from `begin`, `end` or a step of `_settle` (a full disk, for one) ends the asyncio task with only a warning. A row that is still `waiting` or `running` then counts against the five open tasks and is listed to the chat, and the chat hears nothing of it until the service starts again.
2. `src/homespeaker/brain/tasks.py:100` not blocking: `_readable` catches `sqlite3.DatabaseError`, which includes `sqlite3.OperationalError`. A passing error at the start (file locked, disk I/O) would set a sound store aside as damaged, and the results and notices kept in it would not be sent. BTASK-B23 speaks only of a damaged file or another version.
3. `docs/specs/question-journal.spec.md:5` not blocking: the journal is described as the record of the questions asked, but each background task now adds an entry of its own (BREC-B4). The owner's daily alert (`owner-alerts.spec.md`, "3 of 20" failed questions) therefore counts a task as a question, so one message with two tasks counts as three. Neither spec says so.
4. `tests/test_brain_tasks.py:611` not blocking: BTASK-AC12 names a message that "failed, could not finish or was cut short". The cases are failed, limit and cancelled by its program. No test stops the service while a message that has started or cancelled a task is pending, so the names in the stop's notice are not proven.

## Examined


1. `tests/test_brain_tasks.py:200` the message is replied to while its task is held at work, and the answer is then in the outbox of that chat. The start tool (`src/homespeaker/brain/tasks.py:257`) does not await the run.
2. `src/homespeaker/brain/service.py:221` a message takes its chat's lock in the order of arrival, and a task takes that lock only after its run, to remember the result (line 392). `tests/test_brain_tasks.py:302` answers two messages in order while a task is held.
3. `src/homespeaker/brain/tasks.py:136` at most five tasks are open (2 running, 3 waiting) and a further one is refused to the model. `tests/test_brain_limits.py:887` covers the refusals and the order in which waiting tasks begin.
4. `src/homespeaker/brain/tasks.py:280` the list holds the chat's waiting and running tasks with id, name, state and seconds for a running one. `tests/test_brain_tasks.py:482` checks the exact list.
5. `src/homespeaker/brain/tasks.py:187` a cancel is one transaction, so either it or the end wins, and the run is then stopped. `tests/test_brain_tasks.py:520` shows nothing sent, `tests/test_brain_records.py:590` the cost journalled once. Asking on an unclear cancel is an instruction only (`src/homespeaker/brain/chat_tasks_instructions.md:6`).
6. `src/homespeaker/brain/service.py:278` task tools go only to a chat message, not to voice or `think`. List and cancel filter by conversation. `tests/test_brain_tasks.py:572` refuses another chat's cancel.
7. `src/homespeaker/brain/service.py:119` each message begins with the request, and `_settle` adds it to memory, cut at 8,000 characters (line 389). `tests/test_brain_tasks.py:381` covers a later message, also after a restart.
8. `src/homespeaker/brain/service.py:348` kept tasks that are waiting or running are told as not finished at the next start. `tests/test_brain_service.py:955` covers an orderly stop and `tests/test_brain_service.py:1058` a kill.
9. `src/homespeaker/brain/limits.py:65` 900 seconds, 2 at once, 3 waiting, 2 per message. A task's run has its own limits and no task tools. `tests/test_brain_limits.py:965`, `:991` and `:1029` cover cost, requests and time. BLIM-B30 and BLIM-B32 state both amounts.
10. `src/homespeaker/brain/service.py:165` a third voice question is turned away, and voice waits for no place. `tests/test_brain_service.py:273` and `:299` cover this. The voice graph's tools are unchanged.
11. `tests/test_brain_memory.py:112` measures 3 messages, 2 tasks and 2 voice questions at once against the Compose limit (`docker-compose.yml:378`). The 278M in the comment was not re-measured, as no command is run in this step.
12. `src/homespeaker/brain/service.py:365` a task's calls are journalled from the store and then marked, and its trace input begins with `Background task: ` (line 111). `tests/test_brain_records.py:546`, `:631` and `:665` cover this.
