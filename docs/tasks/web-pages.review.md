# Review: web-pages

## Findings

1. `src/homespeaker/brain/service.py:450` not blocking: `_write_kept` calls the store on the event loop, and it now runs again every 5 seconds for each ended task. While another program holds `tasks.sqlite` locked, each such call can block the whole service for SQLite's default wait of 5 seconds. For a task with only its row left to delete, that is about 10 seconds of every try, so chats and voice questions stall for as long as the lock is held.
2. `tests/test_brain_service.py:614` not blocking: the third scenario of BASK-B18, a message still waiting for its turn when the stop cuts it short, has no test that I found. This test covers only a message whose run has had one reply.
3. `tests/test_brain_limits.py:542` not blocking: BLIM-B40 speaks of a text message and of a background task, but this test sends a text message only, so the background task's half is not shown.
4. `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md:104` not blocking: the risk says that web content steering a text conversation is limited because "pages are read only at addresses already present". The new instruction asks the answering model, which holds the chat, to write addresses it knows into the task, and the researcher gets that task as a user message. An address the model composes therefore counts as present, and the line could say that this limit does not cover it.

## Examined


1. `src/homespeaker/brain/instructions.md:8` the chat instructions ask for the complete `https://` address of an official page, and `background_instructions.md` line 7 says the same; the tests at `tests/test_brain_agent.py` lines 221 and 247 check both lines and the unchanged user message
2. `src/homespeaker/brain/limits.py:63` the researcher's page limit is 25,000 tokens and the voice limit on the next line stays 2,500; `web_tools` keeps direct calls only, and `tests/test_brain_limits.py` checks both
3. `tests/test_brain_limits.py:542` the Haiku first research request is checked as not closing; the tests at lines 630 and 1202 bill at the most with each priced researcher and check the 1.06 dollars and that messages and tasks are answered
4. `src/homespeaker/brain/limits.py:63` read the page limit and the address instruction that this check rests on; no test of the repository asks the real models, so the two answers are left to the operator, as the criterion says
5. `src/homespeaker/brain/tasks.py:150` the count of open tasks leaves out those whose run is over, as do the list and the cancel; `tests/test_brain_tasks.py` line 867 covers a store that takes no write
6. `src/homespeaker/brain/service.py:488` `_settle` sends from memory, a failing store or journal does not stop the send, and a failed send is tried again by `watch_tasks`; `tests/test_brain_tasks.py` line 912 covers each of the three failing
7. `src/homespeaker/brain/service.py:498` the entry is tried until `record` says that nothing is left, with the calls held in memory, and `task_began` keeps it from being added twice; tests at `tests/test_brain_records.py` lines 1653 and 1691
8. `src/homespeaker/brain/service.py:592` a stopped spoken question gets a `connection` reply and the brain writes no entry, so the gateway writes the one entry (`tests/test_gateway_hand_over.py` line 373); a text message gets a `brain` reply that its caller records
9. `src/homespeaker/brain/service.py:567` the brain still journals pending, lost and `think` runs; only the stop was taken out of the condition, and a pending run cut by a stop still sends the not-finished notice

## Earlier review

1. `src/homespeaker/brain/service.py:468` blocking: wrong result, a task's result enters the chat's memory again after a restart. While the journal takes nothing, `_settle` sends and remembers the message but keeps the row (lines 524-530), and the store records only `journalled` and `sent` (`_write_kept`, lines 444-447), not that it was remembered. At the next start `recover_tasks` builds the ending with `remembered=False`, so lines 513-519 append the same `AIMessage` a second time, and once more at each later start while the entry is still unwritten. The model is then sent the result twice or more. BTASK-B21 says to send and remember only what is still to be done. Before this change the row was deleted once the result was remembered. No test restarts in this state and reads the memory. Visit: built
2. `src/homespeaker/outbox.py:45` not blocking: a message about a task is now tried every 5 seconds until it is left (`settle_ended_tasks`). On a full disk, `touch` can succeed while `write_text` fails, so each try can leave one more `.tmp` file that nothing removes, about 17,000 a day for each ended task. Due reminders already retry through the same function.
3. `tests/test_brain_records.py:396` not blocking: the test can fail by chance. `let_through = 3` assumes that the first request of all three questions arrives before the second request of any of them. The voice question waits for no turn and reads no memory, so under load its second request can arrive before another question's first one. The held requests are then not one per question, and line 406 or line 412 fails. Holding each request by what it is (a second request has a tool result) would force the order.
