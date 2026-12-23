# Triage: journal-lock

## Task

Source: `docs/tasks/journal-lock.task.md`. Two programs that add to the journal at once must not leave an empty line in it; the chosen means is an exclusive `fcntl.flock` on the journal file's descriptor.

## Acceptance criteria

1. An entry that is added while another program holds the lock and has written only a part of its line is written after that line is complete, and the file then holds the two lines and no empty one. The test forces this overlap and does not wait for it to happen by chance.
2. A line that was torn before, with nobody holding the lock, is ended before the next entry, and that entry can be read.

## Intent

- Goal: the journal that several containers write to holds no line that is no entry because of two writes meeting, and `tests/test_journal.py::test_two_processes_can_write_at_once` stops failing now and then
- In scope: an exclusive `fcntl.flock` on the file's descriptor, taken after the file is opened, held over the look at the last byte and the write, and released by closing the descriptor; the comment that says why lines never mix names the lock; a test that forces the overlap of criterion 1; a torn line is still ended first
- Out of scope: locks for reading the journal or for deleting old months; any change to `test_two_processes_can_write_at_once`; repairing empty lines that a journal already holds; a change to the specs, which the task allows only where a sentence about this is not true
- Assumptions:
  - A1: an empty line left by two writers is a fault of the code against the task's criterion 1, and JRN-B5 and JRN-AC5 stay true as worded, as the task says. If wrong: JRN-B5 is reworded and gets a scenario
  - A2: the accepted record `docs/adr/journal-as-files-in-the-shared-data-folder.adr.md` stays as it is, and the lock, which the task has chosen, needs no record of its own. If wrong: a short record is added beside it

## Existing documents

- `docs/specs/question-journal.spec.md`: JRN-B5 and JRN-AC5 (two writers keep every entry whole and apart), JRN-B6 (size of a month), TGB-B13 (a journal that cannot be written logs one warning), JRN-B7 (a write holds up nothing else). States nothing about a torn line
- `docs/specs/brain-records.spec.md`: BREC-B31 and BREC-AC24 (a task's entry that cannot be written is tried again). States nothing about the line that a failed write leaves
- `docs/adr/journal-as-files-in-the-shared-data-folder.adr.md`: one file of JSON lines per month, which two processes append to; says one append per line is safe for two writers. No criterion contradicts it

## Uncertainties

- U1 failures: how long does a writer wait for a lock that another program does not release, for example one that is suspended during its write? Detail of how the lock is taken; the task names an exclusive lock and no time limit. Route: plan

## Gaps

- G1 spec update: entries of programs that write at the same time stay whole and apart. Owner spec `docs/specs/question-journal.spec.md`, which states it; the task says no change is needed. Findable. Covered by JRN-B5 and JRN-AC5
- G2 existing behaviour: a line that was left torn is ended before the next entry, so that the next entry can be read (criterion 2). The code does it (`Journal._append` in `src/homespeaker/journal.py`) and `tests/test_journal.py::test_an_entry_after_a_torn_line_is_read_whole` asserts it. Owner spec: `docs/specs/question-journal.spec.md`. Searched `docs/specs/` for "torn", "written only in part", "line cut", and read the journal spec: no behaviour states it. The task says the specs stay as they are unless a sentence about this is not true, so a later step weighs that before it adds a behaviour. Findable

## Owner decisions

None

## Route

- Deliver: code
- Route: discovery
