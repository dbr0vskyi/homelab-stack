# Hand-off: journal-lock

## Problem

A writer of the journal looks at the file's last byte and then writes, and nothing holds another writer back meanwhile (`src/homespeaker/journal.py`, lines 180-193), so it can take another's half-written line for a torn one and put an empty line before its own. The task has each writer hold an exclusive `fcntl.flock` over the look and the write, and a line that was torn before is still ended first.

## Gaps closed

- G1: `docs/specs/question-journal.spec.md` (JRN-B5, JRN-AC5), not changed: it already asks that entries of two writers stay whole and apart. No behaviour says that no empty line is left (AC 1); by triage A1 such a line is a fault of the code against AC 1, and JRN-B5 stays as worded
- G2: `docs/specs/question-journal.spec.md`, not changed, because the task changes the specs only where a sentence about this is not true (`docs/tasks/journal-lock.task.md`, line 9), and none is. Ending a torn line is part of what gives JRN-B2 and JRN-B3 their one more entry of a question (AC 2): an entry run onto a torn line is skipped when read. The code does it (`src/homespeaker/journal.py`, lines 184-188, and 150-154 for the skipped line) and a test asserts it (`tests/test_journal.py`, lines 182-190). No behaviour names a torn line (see Open questions)

## Changed documents

- None

## Decisions

- The specs stay as they are (stated by the task)
- The lock gets no decision record, and `docs/adr/journal-as-files-in-the-shared-data-folder.adr.md` stays as it is (the task chose the lock; triage A2)

## Open questions

- Should `docs/specs/question-journal.spec.md` state that a torn line is ended first? Options: a) no, the specs stay as the task says; b) yes, as a new behaviour "WHEN an entry is added after a line that was cut off THE journal SHALL write the entry on a line of its own", with its criterion. Until answered: a

## Left to the plan

- U1, how long a writer waits for a lock that is not released: the task names no limit. A bounded wait that gives up is a write that failed: one warning (TGB-B13) and the entry lost, except a background task's, which is tried again (BREC-B31)
- Without a bound, what is sent after a journal write waits with it: a task's message, which BTASK-B26 has left without waiting for a journal that cannot be written, and the late result of BASK-B4 (`src/homespeaker/brain/service.py`, lines 573-601 and 643-664)
- A check journals its call before it returns its verdict, so a wait for the lock counts against the check's 30 seconds (`src/homespeaker/unanswered/notes.py`, lines 158-220; CASE-B13)
- The other writes wait in threads of `asyncio.to_thread`, which the gateway's agent turn uses too (`src/homespeaker/voice/stages.py`, lines 78-89): writes that never return could in time hold up spoken turns (JRN-B7), and a stop waits for such a thread (`src/homespeaker/unanswered/notes.py`, lines 161-162)
- Taking the lock can fail: today an `OSError` of a write makes `record` return `False` with one warning (`src/homespeaker/journal.py`, lines 118-123). No criterion says whether a writer then goes on without the lock
- The lock holds back only programs that take it: while an upgrade leaves one container on the earlier code, an empty line can still appear (`docker-compose.yml`, lines 297-445, three services in containers of their own)
- The month's size is looked at before the file is opened (`src/homespeaker/journal.py`, lines 175-182): two writers at the limit can both pass it, and one entry then goes into a file already over the size of JRN-B6. The task's lock covers the look at the last byte and the write only
- The docstring of `src/homespeaker/journal.py` (lines 1-9) names two writing processes; three write
- No spec criterion names a torn line, so the proof of AC 2 is a test that carries `AC 2`. `tests/test_journal.py::test_an_entry_after_a_torn_line_is_read_whole` asserts the result and carries only `BREC-B31`

## Reach

- `src/homespeaker/brain/service.py` (lines 573-586, 647-656): writes the entry of a background task and of a run through `Journal.record`
- `src/homespeaker/gateway/turn.py` (lines 313-323): writes a turn's entry through it
- `src/homespeaker/telegram/bot.py` (lines 133-143): writes a question's entry through it
- `src/homespeaker/unanswered/notes.py` (lines 206-219): writes a check's entry through it, in a thread of its own
- `src/homespeaker/telegram/watch.py` (lines 142-155): reads the files that the writers lock, and takes no lock
- `docker-compose.yml` (lines 334-336, 390-393, 435-438): the gateway, the bot and the brain mount the one volume that holds the journal

## Reading list

- `src/homespeaker/journal.py` (lines 1-31, 78-131, 171-194): the write that takes the lock, its comment, and what `record` does with an error
- `tests/test_journal.py` (lines 32-42, 167-190, 268-280): the helpers, the tests of a short and of a torn line, and the two-writer test that stays as it is
- `docs/specs/question-journal.spec.md` (JRN-B5, JRN-B6, JRN-B7, TGB-B13, JRN-AC5): the behaviours the change keeps
- `docs/specs/brain-tasks.spec.md` (BTASK-B26): a journal that takes nothing holds back no task's message
- `src/homespeaker/brain/service.py` (lines 563-601, 635-664): the two writes that come before a message is sent
- `src/homespeaker/unanswered/notes.py` (lines 158-220): a check's write inside its time limit
