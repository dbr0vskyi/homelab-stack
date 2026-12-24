# Review: private-words-check-2

## Findings

1. `scripts/personal-details-hook.sh:17` blocking: failure. The hook takes the folder `src/homespeaker/personal_details` as proof that the package is there. After a commit on a branch with the package, Python leaves an ignored `__pycache__/` in that folder, and git keeps the folder when the same work tree switches to a branch without the package. The hook then runs `python -m homespeaker.personal_details`, finds no `__main__`, and refuses every commit and push instead of running the copy beside the hooks. Test for `__main__.py` instead. `test_a_work_tree_without_the_package_is_checked` removes empty folders only, so it does not cover this case.
2. `src/homespeaker/personal_details/words.py:112` blocking: missing result (criterion 8, PERS-B19). `git worktree list --porcelain -z` exists only from git 2.36. On an older git (Ubuntu 22.04 ships 2.34) it exits non-zero, which this line reads as "not in a repository". A word list inside the clone that git does not ignore is then accepted without a word, instead of being refused.
3. `src/homespeaker/personal_details/command.py:84` blocking: wrong result. `ps` gives the command line without its quoting, so the words of a `-m` message are read as options. `git commit -m "fix the --amend path"` sets `amend`, and the check compares the index with the parents of `HEAD` instead of `HEAD`. It can then refuse the commit for lines that `HEAD` already holds. It also misses a line that `HEAD` removed and this commit puts back. The same message on `git merge` makes `_parents` ignore the merged head. A message that holds `--cleanup` changes which comment lines are read.
4. `src/homespeaker/personal_details/shapes.py:40` blocking: missing result (criterion 6, PERS-B9). The look-behind drops every path that follows a letter, digit, `_`, `.`, `~` or `-`. An absolute home path glued to a compiler or Docker flag (`-I` or `-L` directly before `/Users/<name>/...`, common in pasted build logs), or in a `vscode://file/Users/<name>/...` link, is not reported.
5. `.pre-commit-config.yaml:2` not blocking: the comment still says to install the hooks with `uv run pre-commit install`, which leaves out the commit-message and push checks. It should name `make hooks`.

## Examined


1. `src/homespeaker/personal_details/__main__.py:79` the commit mode searches the staged names and lines, the message and both addresses; `tests/test_personal_hooks.py:162` covers added lines, added names and the message (see finding 3)
2. `src/homespeaker/personal_details/__main__.py:89` the push mode searches every pushed branch name and each commit the remote lacks; `tests/test_personal_hooks.py:672` covers a word that a later commit removes
3. `src/homespeaker/personal_details/__main__.py:128` the text mode reads a file or standard input, and `main` returns 1 on a finding; `tests/test_personal_hooks.py:523` covers both inputs
4. `src/homespeaker/personal_details/words.py:62` folding, phrase separators, word boundaries and the `*` mark; `tests/test_personal_details.py:226` covers the separators
5. `src/homespeaker/personal_details/report.py:106` the output is built from kinds and places only, and errors show their type only; `tests/test_personal_details.py:411` checks that nothing found is repeated
6. `src/homespeaker/personal_details/shapes.py:29` the four shape patterns and their allowed values; `tests/test_personal_hooks.py:565` covers each shape without a list (see finding 4)
7. `src/homespeaker/personal_details/report.py:86` author and committer addresses are refused for the email shape, with the advice on the private address; `tests/test_personal_hooks.py:484` covers the commit and line 824 the push
8. `src/homespeaker/personal_details/words.py:109` the refusal of an unignored list inside a work tree; `tests/test_personal_details.py:179` covers it (see finding 2)
9. `src/homespeaker/personal_details/report.py:115` the one-line notice with the default path and the variable; `tests/test_personal_hooks.py:375` covers a clean commit with no list and with an empty list
10. `src/homespeaker/personal_details/words.py:133` unreadable lists and unusable entries raise with a line number where there is one; `tests/test_personal_details.py:148` covers the line number
11. `src/homespeaker/personal_details/shapes.py:61` allow lines filter shape values only, never listed words; `tests/test_personal_details.py:400` covers a listed word on an allow line
12. `.github/workflows/ci.yml:48` CI runs the range check on the pull request's own commits with full history fetched; `tests/test_dev_checks.py:241` covers lines, names and messages
13. `tests/test_dev_checks.py:283` the test checks every tracked file and path with no list; a search of the tree for the shapes showed the made-up addresses that `.allowed-shapes` lists and allowed values. The test was not run here
14. `CLAUDE.md:31` the rule names `make text-check`; the part "Personal details" of `docs/setup-guide.md` gives `make hooks`, the form of the list and the rule for pull request and issue texts
15. `tests/test_personal_hooks.py:607` the installed hook is timed on 1,000 added lines with 200 entries. The test was not run here
16. `Makefile:6` `check` runs lint, format check, types, shell syntax and tests; `tests/test_dev_checks.py:341` covers the parts. `make check` was not run here, as this step has no shell
