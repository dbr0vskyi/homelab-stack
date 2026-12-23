# Review: journal-lock

## Findings

1. `src/homespeaker/brain/service.py:585` not blocking: the task's message is sent only after `record` returns, so a journal held locked now delays it by up to `LOCK_WAIT_SECONDS` (5 s), although BTASK-B26 says the message is left without waiting for the journal. The loops at lines 506-526 (recovery) and 819-820 (stop) settle one ending after another, so there the delay adds up for each unjournalled task and at a stop can pass the 45 s grace period. The new test with a held lock has one task and a wait of 0.1 s, so it shows neither
2. `src/homespeaker/unanswered/notes.py:207` not blocking: `record` runs in the check's thread before the verdict is returned, inside the `CHECK_SECONDS` limit. With the journal held locked, a reply that arrives less than 5 s before that limit is now dropped as a failed check
3. `docs/adr/journal-as-files-in-the-shared-data-folder.adr.md:24` not blocking: the record gives "one append per line is safe for two writers" as the reason files are enough. Whole and separate lines now also depend on an exclusive lock with a bounded wait, which no decision record or spec mentions

## Examined


1. `tests/test_journal.py:286` the test holds the lock with half a line written, waits until the writer is refused the lock, then completes the line and asserts two lines, the first one unchanged, and both entries read; `src/homespeaker/journal.py:193` takes the lock before the look at the file's end, as the criterion needs
2. `src/homespeaker/journal.py:197` a last byte that is not a newline gets one before the new line, now under the lock; `tests/test_journal.py:185` writes a torn line with no lock held and reads the next entry back
