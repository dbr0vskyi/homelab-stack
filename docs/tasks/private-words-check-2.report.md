# Code report: private-words-check-2

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_personal_hooks.py::test_a_commit_with_a_listed_word_is_refused` |
| AC 2 | done | `tests/test_personal_hooks.py::test_a_push_of_a_word_that_a_later_commit_removes_is_refused` |
| AC 3 | done | `tests/test_personal_hooks.py::test_make_text_check` |
| AC 4 | done | `tests/test_personal_hooks.py::test_make_text_check_finds_a_word_however_it_is_written` |
| AC 5 | done | `tests/test_personal_hooks.py::test_a_refusal_names_the_places_and_repeats_nothing` |
| AC 6 | done | `tests/test_personal_hooks.py::test_make_text_check_refuses_each_shape_without_a_list` |
| AC 7 | done | `tests/test_personal_hooks.py::test_a_commit_under_a_refused_address_is_refused` |
| AC 8 | done | `tests/test_personal_hooks.py::test_make_text_check_reads_the_named_list_and_none_that_git_would_take` |
| AC 9 | done | `tests/test_personal_hooks.py::test_without_a_list_a_clean_commit_is_made_and_says_so` |
| AC 10 | done | `tests/test_personal_hooks.py::test_an_unusable_entry_stops_the_commit_and_names_its_line` |
| AC 11 | done | `tests/test_personal_hooks.py::test_an_allowed_value_passes_at_commit` |
| AC 12 | done | `tests/test_dev_checks.py::test_a_pull_request_that_adds_a_shape_fails` |
| AC 13 | done | `tests/test_dev_checks.py::test_the_tracked_files_hold_no_shape_beyond_the_allowed_ones` |
| AC 14 | done | `tests/test_personal_hooks.py::test_the_guides_command_has_commits_and_pushes_checked` |
| AC 15 | done | `tests/test_personal_hooks.py::test_the_check_of_a_commit_takes_under_two_seconds` |
| AC 16 | done | `tests/test_dev_checks.py::test_make_check_passes_and_fails_on_an_unused_import` |

## Verification

The final run of the plan's commands comes after this report. These are the earlier runs, as each session saw them:

- Phase 1: `tests/test_personal_details.py`, 121 passed (it failed first at collection, the package missing).
- Phase 2: `tests/test_personal_hooks.py`, 43 passed (it failed first on the missing `__main__` module).
- Phase 3: `tests/test_personal_hooks.py` and `tests/test_dev_checks.py` together, 87 passed. After a one-line format fix, only the `without_the_package` tests were run again, 2 passed.
- Phase 4: `tests/test_dev_checks.py`, 27 passed.
- Join, after the test changes below: `uv run pytest tests/test_personal_hooks.py tests/test_dev_checks.py`, 103 passed, with one warning from `pytest-socket` in the test that checks the network is blocked.
- After the review's findings: the assertion for the new address advice failed first (6 tests of a refused address). Then `uv run pytest tests/test_personal_details.py tests/test_personal_hooks.py tests/test_dev_checks.py`, 225 passed, with the same `pytest-socket` warning.
- After the independent review's four blocking findings: 14 of the new or changed tests failed first, 2 of them through a mistake in the test itself, which was then moved into a test of its own. Then `uv run pytest tests/test_personal_details.py tests/test_personal_hooks.py tests/test_dev_checks.py`, 244 passed, with the same `pytest-socket` warning. `uv run mypy` and `uv run ruff check` were clean, and `uv run ruff format --check` was clean after one line was joined in a test.
- After the six faults of the send-back: the new tests failed first. Against the old patterns, the run of 100,000 letters broke the 10 second limit; a file marked `-diff` or `binary` was committed; without `ps` the check exited 2; an exported `FILE` let a listed word through; and the hook configuration did not name `make hooks`.
- Then `uv run pytest tests/test_personal_details.py tests/test_personal_hooks.py tests/test_dev_checks.py`: 257 passed, 1 failed (the hook configuration's comment), with the same `pytest-socket` warning. `uv run ruff check` and `uv run ruff format --check` were clean. `uv run mypy` reported one unreachable line in `command.py`; after the fix it was clean, and the 18 hook tests that read the committing command or time it passed again.
- After the operator's feedback: the new `a+` case of the timing test failed first, taking about 35 seconds against its 10 second limit. After the fix, `uv run pytest tests/test_personal_details.py` passed, 142 tests, and `uv run ruff check` and `uv run ruff format --check` were clean.
- After the gate's finding on test ids: `uv run pytest tests/test_personal_details.py tests/test_personal_hooks.py tests/test_dev_checks.py`, 260 passed, with the same `pytest-socket` warning. The new test of `make check` passed on its first run, because the Makefile already did what it checks. `uv run ruff format --check` was clean.
- After the gate's finding on PERS-AC18: `uv run pytest tests/test_personal_details.py tests/test_personal_hooks.py`, 231 passed, and `uv run ruff format --check` was clean. Only test ids and one argument list changed.
- The session ran on macOS. The Linux branch of `command.py` ran only against a made-up `/proc` in a test; CI is its first run on a real one.
- The test of an unreadable list now puts a folder in the list's place. It was not run as root.
- The new CI step has not run on GitHub.

## Specs checked outside the plan's front matter

`docs/specs/overview.spec.md` (its behaviours) and `docs/specs/settings.spec.md` (where a setting is read from). A search of the other specs for the new commands, files, variable and hooks found nothing. No spec is made false.

## Deviations

- Gate's finding on test ids: criterion ids came off tests that would still pass without the criterion's result, among them a commit that is only made and a push that only passes. Those tests keep a behaviour id, or the criterion id that states what they assert.
- The finding asked to drop `DEV-AC1` and `AC 16` from the test of row 4.4 or to cite DEV-B1. Row 4.4 has to prove both in `tests/test_dev_checks.py`, so that test now cites DEV-B1 and a second test carries the two ids. It runs `make check` on the branch, with the tests collected and not run, and on a copy with an unused import.
- In the same visit, the `AC` comments above multi-line `parametrize` decorators moved above `def` in `tests/test_personal_details.py` and `tests/test_personal_hooks.py`, so that each id is read with its own test.
- The test of a remote that cannot be listed now names it with a listed word, so that it asserts what PERS-AC14 states.
- Gate's finding on PERS-AC18: the test of a used `*a7` entry now carries PERS-B18, not PERS-AC18, which the test of a punctuation-only line proves. Two tests with the same fault, which the earlier review had noted, lost their criterion id too: the one that names each shape in a given text (now PERS-B13, not PERS-AC13 and AC 5) and the Linux `/proc` one (now DEV-B13, not DEV-AC13). In the test of a wrong argument, the case `commit` held no word that could be repeated, so it is now `range zorvex`.
- Join: tests added to `tests/test_personal_hooks.py` that the plan's rows do not list, because AC 4, AC 6, AC 8, AC 9 and AC 10 were proved only by tests that call the package's functions. They go through `make text-check` or `git commit`. `test_an_allowed_value_passes_at_commit` also asserts now that an allow line cannot allow a listed word (the second half of AC 11).
- After the first gate: in `tests/test_personal_hooks.py` and `tests/test_dev_checks.py`, the `AC` comments of seven tests with a multi-line `parametrize` moved from above the decorators to above `def`, because the gate did not read them as carried. No test code changed.
- After the review: the advice for a refused address in `report.py` now says to turn on GitHub's private email address before it names `git config user.email` (DEV-B15), and `assert_address_refusal` checks that it does.
- After the review: criterion ids were taken off tests that did not assert their criterion (AC 14 on four hook tests, AC 10 on the list-in-the-clone test, which now carries AC 8, PERS-AC14 and AC 5 on the test of an address and listed words, PERS-AC12 on the refused merge message, which now carries DEV-AC13). Rows 2.1 and 3.1 name AC 14 in `Proves`; in their file it is now carried by one new test, which runs `make hooks` as the setup guide says and then has a commit and a push refused.
- After the review: the tests of a first commit, an amended root commit and a merge message now also assert why the commit is refused.
- Join: the test of the tracked files in `tests/test_dev_checks.py` (row 4.1) now checks them through the `text` mode, not through the function that finds shapes.
- Phase 2: with `core.commentChar=auto` no comment line is dropped from a message, which only widens what is checked. The plan did not spell this out.
- Phase 2: `scripts/install-hooks.sh` refuses a foreign hook before it runs `pre-commit install`. The plan did not give the order.
- Phase 3: the function that reads a staged file became `file_at` in `changes.py`, which takes a revision and a path and serves the index, the pushed tips and the head of a range.
- Phase 4: the tests of rows 4.2 and 4.3 search the text of the documents, as those rows require, although a test that only searches a document's text is otherwise not written.
- Phase 4: the test of row 4.4 passed on its first run, because earlier phases had built what it checks.
- Phase 4: the four values that row 4.1 reported were all made-up addresses in `tests/test_brain_web_addresses.py` and are allowed in `.allowed-shapes`.
- Independent review, finding 1: the hook runs the package of the work tree only when `__main__.py` is in it, not when the folder is, because git keeps a folder with compiled files on a branch without the package. The hook tests' repository now holds an empty `__main__.py`.
- Independent review, finding 2: `words.py` lists the work trees without `-z`, which git has only from 2.36.
- Independent review, finding 3: section 0 of the plan reads the committing command's arguments from `ps` and says a word of a message that looks like an option only widens what is checked. That is wrong: it could refuse lines that `HEAD` holds and miss a line put back. `command.py` now takes the list of arguments from the system (`/proc` on Linux, the `sysctl` call of macOS through `ctypes`), skips the values of options and reads an alias with `shlex`. `ps` still finds the parent processes.
- Independent review, finding 4: a home folder path glued to a flag or to a link other than `http` and `https` is now reported. Section 0 of the plan drops every path that follows a letter or `-`.
- Send-back, fault 5, fixed by the operator: the code step was not allowed to edit `.pre-commit-config.yaml`, so the operator changed its comment to name `make hooks`. No row of the plan names this file, and section 0 of the plan says it does not change. Its test, `tests/test_dev_checks.py::test_the_hook_configuration_says_to_install_with_make_hooks`, searches the comment's text, because the send-back asks for a test of each fault.
- Send-back, fault 1: `shapes.py` searches from the `@` and from the `.ts.net` ending backwards, with the same findings.
- Operator's feedback: the home folder pattern was quadratic too. The scheme of a link now has at most 40 characters in it, so a path in a link with a longer scheme and no `+` in its last 40 characters is no longer reported. The flag has no limit: its letters are read once, and a limit would only drop findings.
- Send-back, fault 2: `make text-check` ignores a `FILE` from the environment; DEV-B18 says so. Its scenario of a shape value without a list gave way to the new one, which keeps three scenarios; DEV-AC18 still covers a shape value.
- Send-back, fault 3: plan section 0 says `ps` walks the parent processes; on Linux `/proc` does now.
- Send-back, fault 4: row 1.3 says "a list with no read right"; the test uses a folder in the list's place, which root cannot read either.
- Send-back, fault 6: new behaviour DEV-B24 and criterion DEV-AC25 in `dev-checks.spec.md`. Binary now means "holds a NUL byte", wherever it stands. So a file whose first NUL byte comes after its first 8,000 bytes, which git calls text and the check searched before, is no longer searched.
