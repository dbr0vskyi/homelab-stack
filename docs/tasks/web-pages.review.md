# Review: web-pages

## Findings

1. `src/homespeaker/brain/service.py:452` blocking: a task's result is put into the chat's memory a second time after a restart (wrong result). With a journal that takes nothing, `_settle` sends and remembers the message but keeps the row, because `journalled` is false (line 512). That it was remembered is held only in memory (`_Ending.remembered`), not in the store. So after a stop or a crash, `recover_tasks` builds the `_Ending` with `sent=task.sent` and `remembered=False`, and `_settle` calls `remember_sent` again (lines 501 to 511). The model is then sent the result twice, once more at each further start while the journal still fails. This also contradicts BTASK-B21, which says to do only what is still to be done. `test_a_start_adds_the_entry_that_a_stop_could_not_write` restarts in this state but checks only the journal, not the memory.
2. `src/homespeaker/brain/service.py:448` not blocking: when the kept tasks take no write from the end of a run until the service stops, while the outbox and the journal do, the answer is sent and the entry is written, but the row still says `running`. At the next start the chat also gets "the work was not finished", and the journal gets a second entry for the same task, since neither mark was kept. The ruling U6 accepts the notice for a disk that takes nothing, not this case where the answer has already arrived. Closing it would seem to need a second place to keep the marks, which U6 rules out.
3. `src/homespeaker/outbox.py:46` not blocking: `send` leaves its `.tmp` file behind when the write fails, as on a full disk. A task's message is now tried every 5 seconds without end, so each try can add one more such file, and nothing removes them (`waiting` reads only `*.json`). A long full disk piles up thousands of them, some holding part of the answer.
4. `src/homespeaker/journal.py:159` not blocking: if a short write stores everything but the final newline, `record` returns `False` although `read` accepts that line as an entry. The retry ends the line and writes it again, so there are two entries. It needs a write cut at exactly that byte.

## Examined


1. `src/homespeaker/brain/instructions.md:8` the line asks for the complete `https://` address of an official page where the model knows it, and `background_instructions.md` line 7 has the same line; `tests/test_brain_agent.py` line 247 checks that the task's words reach the researcher unchanged as a user message
2. `src/homespeaker/brain/limits.py:63` the research page limit is 25,000 and the voice limit on the next line stays 2,500; the tests in `tests/test_brain_limits.py` assert both and `allowed_callers` `["direct"]`
3. `tests/test_brain_limits.py:539` the test of the first Haiku research request; I also read the money check in `limits.py` lines 391 to 440 and the two-task spending test at line 1199 of this test file (read, not run)
4. `src/homespeaker/brain/limits.py:63` only the page limit and the address instruction on which the check rests; the answers of the real models were not checked, which the criterion leaves to the operator
5. `src/homespeaker/brain/tasks.py:150` `add`, `open_of` and `cancel` leave out tasks whose run is over, and `_end_task` marks them before it writes to the store; the test is at `tests/test_brain_tasks.py` line 865
6. `src/homespeaker/brain/service.py:486` the message is sent although the store or the journal failed, and `watch_tasks` tries again while the service runs; see findings 1 to 3
7. `src/homespeaker/brain/service.py:476` the entry is tried until `record` returns true, with the calls held in memory; see findings 2 and 4
8. `src/homespeaker/brain/service.py:539` a waiting caller cut short by a stop now gets a reply and records it: `telegram/bot.py` line 119 and `gateway/turn.py` line 318 add the entry with the brain's calls
9. `src/homespeaker/brain/service.py:539` a pending run, a lost caller and `think` are still journalled by the brain, and a task lost in a crash at the next start (line 451)
