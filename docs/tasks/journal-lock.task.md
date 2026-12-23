# Two programs that write to the journal at once leave no empty line in it

`tests/test_journal.py::test_two_processes_can_write_at_once` fails now and then, also in CI on `main`. `Journal._append` in `src/homespeaker/journal.py` looks at the last byte of the file and then writes. While another process is in the middle of its write, that byte is not yet the end of a line, so the journal takes the other's line for a torn one and puts an empty line in front of its own. No entry is lost, but the file gets a line that is no entry.

**Chosen:** the journal takes an exclusive `fcntl.flock` on the file's descriptor after it has opened the file, and holds it over the look at the last byte and the write. Closing the descriptor releases it. The gateway, the bot and the smart agent write from containers of their own to one volume, so a lock inside a process is not enough.

A torn line, which a full disk or a power cut left, is still ended first. The comment that says why lines never mix names the lock.

The specs stay as they are: JRN-B5 and JRN-AC5 in `docs/specs/question-journal.spec.md` already ask for whole and separate entries. Change them only if a sentence about this is not true.

## Not part of this

- Locks for reading the journal or for deleting old months.
- Any change to `tests/test_journal.py::test_two_processes_can_write_at_once`. It is right and stays as it is.

## Acceptance criteria

1. An entry that is added while another program holds the lock and has written only a part of its line is written after that line is complete, and the file then holds the two lines and no empty one. The test forces this overlap and does not wait for it to happen by chance.
2. A line that was torn before, with nobody holding the lock, is ended before the next entry, and that entry can be read.
