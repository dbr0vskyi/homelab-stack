# Hand-off: unanswered-late-answers

## Problem

A question that the smart agent cannot answer after its caller stopped waiting is never noted, so it reaches no case, owner's message or issue. The same change stops a Telegram service message from becoming a case, finds issues by a marker in their text, gives the gateway-only commands in the setup guide and tells the check two tram rules.

## Gaps closed

- G1: `docs/specs/question-cases.spec.md` (CASE-B28, CASE-B33, CASE-B21; once only stays CASE-B18, CASE-B19)
- G2: `docs/specs/question-cases.spec.md` (CASE-B29, CASE-B32, CASE-B34, CASE-B35, CASE-B16)
- G3: `docs/specs/question-cases.spec.md` (CASE-B30, CASE-B20)
- G4: `docs/specs/question-cases.spec.md` (CASE-B31, CASE-B14, CASE-B16; a failed check stays CASE-B13)
- G5: no new behaviour: `docs/specs/question-cases.spec.md` CASE-B24 is worded for any program, so it holds for the brain
- G6: no new behaviour: `docs/specs/question-journal.spec.md` JRN-B11 is worded for any program
- G7: `docs/specs/brain-service.spec.md` (BSVC-B11; BSVC-B6 names the only keys, so no GitHub token)
- G8: `docs/specs/question-cases.spec.md` (CASE-B27, CASE-B5)
- G9: `docs/specs/ability-issues.spec.md` (ISS-B14, ISS-B9, ISS-B8, ISS-B10)
- G10: `docs/specs/case-store.spec.md` (STORE-B11)
- G11: `docs/specs/question-cases.spec.md` (CASE-B36, CASE-B37)

## Uncertainties closed

- U1: Assumed: a run given up or cut short before `pending` is not one that nobody waited for; its end is with the program that asked (`src/homespeaker/gateway/hand_over.py`, lines 91-102; `src/homespeaker/gateway/turn.py`, lines 231-266), and a note by the brain could be a second case (CASE-B18). CASE-B33. If wrong: a run given up by a program that keeps no case of it leaves none
- U2: Assumed: a) work that a stop or a crash cut short is no case (the note's default; the run made no pause). If wrong: questions that a restart left unanswered are missing from the cases
- U3: Assumed: a) a task's question is the request line that its chat is shown, cut at 200 characters as BTASK-B16 cuts it (the note's default; the run made no pause). If wrong: the case says less than the worker was asked, and the check judges against the shorter wording. CASE-B29
- U4: Answered: the store keeps the request, the message and the failure kind (`src/homespeaker/brain/tasks.py`, lines 32-45), while tool calls and the limit flag live only in the run (`src/homespeaker/brain/recorder.py`, lines 37-41). So the check of a task settled after a restart gets no tool result (CASE-B35), and it is still told of a limit (CASE-B30), which the message says in its last sentence (`src/homespeaker/brain/service.py`, lines 341-346)
- U5: Assumed: a) a check that a stop cuts off is not made again, and that task's case is lost (the note's default; the run made no pause). Where a crash or a power cut cuts it off, criterion 10 ranks above the default, so the task is noted after the next start. CASE-B16, CASE-B34. If wrong: the cases lack the unanswered tasks whose check a stop cut off
- U6: Assumed: a) a late answer that only says a task was started is checked like any answer (the note's default; the run made no pause). If wrong: the check may keep a case for the message beside the one for the task. CASE-B28
- U7: Assumed: a) a background task's question gets no log line (the note's default; the run made no pause). If wrong: the log does not show what became of tasks. CASE-B22, CASE-B29
- U8: Assumed: a) a service message still gets the hint and only leaves no case (the note's default; the run made no pause). If wrong: pinning a message keeps drawing an unwanted reply. CASE-B27
- U9: Assumed: a) the fixed lines that an issue's text holds are its marker, so issues opened earlier are found (the note's default; the run made no pause). If wrong: an old issue whose text was edited gets a second issue. ISS-B14
- U10: Assumed: a) the stage `brain` and its own kinds stay off the closed lists and an issue names them `other` (the note's default; the run made no pause). If wrong: unlike failures of the brain share one issue that does not say where they happened. ISS-B8

## Changed documents

- `docs/specs/question-cases.spec.md`: CASE-B27 to CASE-B37 and CASE-AC24 to CASE-AC32 added; CASE-B4, B5, B6, B7, B14, B16, B20, B21, B22, CASE-AC5, AC6, AC15, AC18, AC19, the Purpose, `Depends on` and `Does not own` changed
- `docs/specs/brain-service.spec.md`: BSVC-B11 and BSVC-AC9 added; two `Depends on` rows
- `docs/specs/ability-issues.spec.md`: ISS-B14 and ISS-AC13 added; ISS-B8, B9, B10, ISS-AC8 and the Purpose changed
- `docs/specs/case-store.spec.md`: STORE-B11 and STORE-AC11 added

## Decisions

- U2: default taken a) cut-short work is no case
- U3: default taken a) the request line is the question
- U5: default taken a) a check that a stop cuts off loses that task's case; after a crash or a power cut the task is noted, as criterion 10 asks
- U6: default taken a) a late answer about a started task is checked like any answer
- U7: default taken a) no log line for a task
- U8: default taken a) the hint stays
- U9: default taken a) the lines the text already holds are the marker
- U10: default taken a) no stage or kind is added to the closed lists

## Inferred behaviours

- CASE-B35: read in `src/homespeaker/brain/tasks.py` (lines 32-45, 168-187) and `src/homespeaker/brain/recorder.py` (lines 37-41); the criteria do not ask what a check gets after a restart (U4)

## Open questions

- None

## Left to the plan

- The check must not delay the send: the late function awaits its check and `close` drops only the checks of `check_later` (`src/homespeaker/unanswered/notes.py`, lines 87-115), `_settle` sends after its journal step, and `recover_tasks` runs before the socket opens (`src/homespeaker/brain/service.py`, lines 356-389, 586-591)
- A stop must drop the checks without `close` waiting for them as runs or background work (CASE-B16; `src/homespeaker/brain/service.py`, lines 518-539)
- A check that a crash cut off is made after the next start (CASE-B34), so what it is given must outlive the process and the task's row, which is deleted once its message is sent and remembered (`src/homespeaker/brain/service.py`, lines 374-398)
- A stop drops a task's check for good (CASE-B16) and a crash does not (CASE-B34): what marks a task as still to be noted is cleared at a stop and survives a kill
- No second case across a crash (CASE-B34): a case gets a random id and there is no test for a duplicate (`src/homespeaker/unanswered/store.py`, lines 64-66). A changed table version sets kept tasks aside (BTASK-B23), which a new table does not
- A check that every start cuts off is made at every start; no criterion asks for a bound
- With `SPEAKER_CASE_DAYS` 0 at that next start no check is made (CASE-AC23), and what was held for it has no use
- A crash during the check of a message's late result loses that case: the run is kept nowhere (BASK-B13), and no criterion asks for it
- A task kept from before the upgrade whose journal line is written is passed over by the step beside `Journal.record`, and nothing is held to check it
- A task cut short and an answered one look the same in the store (`failed` empty); only the message differs (`src/homespeaker/brain/service.py`, lines 341-354), and a cancelled task is no case (CASE-B32)
- The reply of a cancelled or stopped run names a failure `CancelledError` while its kind is empty (`src/homespeaker/brain/service.py`, lines 429-433): an empty kind is no failure
- A failed late result has no answer: the reply's text is the apology (CASE-B4)
- How the check is told of a limit: a new input of the call and its words in `instructions.md`; a check case has no such field and CEV-B3 asks for none
- Service messages: python-telegram-bot's `filters.StatusUpdate.ALL` (its 22.8 docs) covers them, `WEB_APP_DATA`, `USERS_SHARED` and `WRITE_ACCESS_ALLOWED` among them; `refuse` also writes a `no` line (`src/homespeaker/unanswered/notes.py`, lines 75-85), and a service message is no question
- Issue marker: bodies edited on the web can end lines with CRLF, a body can be empty, the parsed issue has no body field and the test fake stores none; the token's account is the owner's, so a hand-written issue with such a line would be taken as the bot's
- No expected verdict in `evals/case-checks.yaml` changes; cases may be added. The made-up tool result of `refusal-line-not-served` is not what the real tool says (`src/homespeaker/trams/tool.py`, lines 45-56)
- Setup guide: commands through `docker compose --profile gateway exec gateway homespeaker unanswered`; its "The speaker and the bot keep each question" leaves out the brain; the brain's table of settings names neither of the two; the test of STORE-B10 reads only the part `## The Telegram bot`, so those words stay there
- No behaviour asks the brain to delete old cases; the gateway and the bot do (STORE-B4)
- The memory limit of the `brain` service rests on a measurement without a check (BSVC-B2)
- A `pending` reply that the gateway no longer reads, when its turn ends in that instant, could be noted by both programs (CASE-B18); the brain's wait is far shorter than the turn's deadline, so the window is small

## Reach

- `src/homespeaker/unanswered/notes.py` (lines 47-59, 87-115, 249-272): the late function the brain calls, and what drops checks at a stop
- `src/homespeaker/unanswered/check.py` (lines 47-74): the call's input, with no limit
- `src/homespeaker/unanswered/evaluation.py` (lines 57-66, 126-141): the other caller of the check; a check case forbids unknown fields
- `src/homespeaker/unanswered/store.py` (lines 45-83): how a case is written
- `src/homespeaker/unanswered/issues.py` (lines 46-53, 124-170): finds by exact title; bodies already hold the marker lines
- `src/homespeaker/telegram/watch.py` (line 174): the daily run of the issues
- `src/homespeaker/brain/client.py` (lines 52-71): `think` is terminal; a closed connection reaches the caller as a connection failure
- `src/homespeaker/brain/tasks.py` (lines 29-45, 181-213): what is kept of a task and when it ends
- `src/homespeaker/brain/recorder.py` (lines 37-46): tool calls and the limit flag of a run
- `src/homespeaker/gateway/service.py` (lines 84-85, 203-209): how another program builds and closes its notes
- `tests/test_gateway_compose.py` (lines 154-176, 212-218): the services' keys and days; `brain` gets the days now
- `tests/test_unanswered_store.py` (lines 305-319): pins the guide's words about kept questions

## Reading list

- `docs/specs/question-cases.spec.md` (CASE-B4 to B7, B14, B16, B20 to B22, B27 to B37): the behaviours the plan implements
- `docs/specs/brain-service.spec.md` (BSVC-B11): the settings of the service
- `docs/specs/brain-tasks.spec.md` (BTASK-B16, B21, B23): the request line of a task's message, a task's end after a crash and the version of the kept tasks
- `docs/specs/ability-issues.spec.md` (ISS-B8, B9, B10, B14): the marker
- `docs/specs/case-store.spec.md` (STORE-B10, B11): the setup guide's part
- `src/homespeaker/brain/service.py` (lines 132-156, 240-276, 316-475, 518-605): where runs and tasks end, how late results are sent and how a stop goes
- `src/homespeaker/unanswered/notes.py` (lines 61-115, 195-272): noting, the check's thread and `close`
- `src/homespeaker/unanswered/check.py` (lines 23-83): the call, its input and the time limit
- `src/homespeaker/unanswered/instructions.md` (lines 3-49): the instructions that get the tram rules and the limit
- `src/homespeaker/brain/tasks.py` (lines 29-99, 160-230): the table, its version and the states of a task
- `src/homespeaker/telegram/bot.py` (lines 76-97, 143-148): the handlers and the hint for non-text messages
- `src/homespeaker/unanswered/issues.py` (lines 40-55, 112-175): the lookup by title and the bodies
- `docker-compose.yml` (lines 313-320, 399-431): how the other services pass the two settings and what `brain` has
- `docs/setup-guide.md` (lines 158-171, 184-197): the part on kept questions and the brain's settings
- `tests/test_brain_tasks.py` (lines 700-741): how a crash after a task's end is set up
- `tests/test_brain_records.py` (lines 170-230, 277-340): the brain test helpers and the journal of runs
- `tests/fake_claude_brain.py` (lines 208-240): the brain's fake Claude, which the check's call has to be faked beside
- `tests/test_unanswered_issues.py` (lines 40-125): the fake GitHub, which keeps no body
- `tests/test_brain_compose.py` (lines 29-57): the test of the service's definition
- `evals/case-checks.yaml` (lines 136-151): the unknown stop and the bus case
