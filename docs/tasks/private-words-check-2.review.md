# Review: private-words-check-2

## Findings

1. `src/homespeaker/personal_details/words.py:65` not blocking: only a leading `*` is a mark, so an entry written `zorvex*` or `*zorvex*` keeps the trailing `*` as a literal character, does not match `zorvex` in a text, and raises no error or warning. The person who wrote it gets no protection for that word and is not told. Refusing such an entry, or a sentence in the setup guide that says a trailing `*` is literal, would close this.
2. `src/homespeaker/personal_details/__main__.py:97` not blocking: only names under `refs/heads/` and the commits are checked on a push. A pushed tag's name, and an annotated tag's message and tagger address, are published unchecked. The criteria name only commits and branch names, but the setup guide and the overview read as if a push publishes nothing personal.
3. `.allowed-shapes:5` not blocking: the committer address GitHub puts on commits made in its web interface (`noreply` at `github.com`) is not allowed. A push that brings such commits to a remote that lacks them (a fork behind its upstream, or a new remote) would be refused for commits that are already published and cannot be changed, until a line is added here.
4. `tests/test_personal_hooks.py:674` not blocking: the four shapes without any list are tried only through `make text-check`. No test has a commit or a push refused for a shape while there is no list, which criterion 6 asks of all three checks, and no push test puts a shape in an added line.

## Examined


1. `src/homespeaker/personal_details/__main__.py:79` the commit mode searches the staged added lines, added and renamed names and the message; `tests/test_personal_hooks.py:165` has real `git commit` refused for a line, a two-line phrase, a name and a message
2. `src/homespeaker/personal_details/__main__.py:89` the push mode searches every pushed branch name and each commit new to the remote; `tests/test_personal_hooks.py:792` covers a word that a later commit removes, and `tests/test_personal_hooks.py:921` the branch name with and without new commits
3. `Makefile:35` `text-check` reads the file given on the command line of make, else standard input; `tests/test_personal_hooks.py:632` covers both, with a word, a shape and a clean text
4. `src/homespeaker/personal_details/words.py:62` entries and texts are folded for case and diacritics, phrase parts are joined by the separator class, and whole-word lookarounds are dropped only for a leading `*`
5. `src/homespeaker/personal_details/report.py:48` a path with a finding is replaced by the file's number; branch names are reported by number, and `__main__.py` turns unexpected errors into the exception's type only
6. `src/homespeaker/personal_details/shapes.py:109` the four shapes are searched with or without a list, with the allowed domains, placeholders and user names as the criterion describes; see finding 4 for what the tests leave out
7. `src/homespeaker/personal_details/report.py:86` author and committer addresses are checked for the email shape and the refusal carries the advice on GitHub's private address; `tests/test_personal_hooks.py:593` covers commits and `tests/test_personal_hooks.py:946` pushes
8. `src/homespeaker/personal_details/words.py:109` a list inside any work tree of the repository that git does not ignore is refused; the default path, the variable and the `#` comments are read at `words.py:134` and below
9. `src/homespeaker/personal_details/report.py:115` one line says only shapes were checked and where the list belongs; `tests/test_personal_hooks.py:484` has a clean commit made with no list and with an empty one
10. `src/homespeaker/personal_details/words.py:134` a list that cannot be read or is not UTF-8, and an entry with no letter or digit, raise without repeating the entry; `tests/test_personal_details.py:163` checks the line number
11. `src/homespeaker/personal_details/shapes.py:109` `.allowed-shapes` removes exact shape values only, and the word search does not read it; `tests/test_personal_details.py:477` shows a listed word still reported
12. `.github/workflows/ci.yml:48` the step runs the `range` mode from the base branch to the pull request's head, after a checkout with full history; `tests/test_dev_checks.py:241` covers a line, a file name and a message
13. `tests/test_dev_checks.py:283` every tracked file and the list of paths are checked with no word list; my own searches for addresses, home paths, hardware addresses and `.ts.net` names outside the task notes, plans and lock files showed only allowed or placeholder values. The test was not run
14. `docs/setup-guide.md:59` the guide says how to install the hooks, write the list and check texts before posting; `CLAUDE.md:31` names `make text-check` and the rule
15. `tests/test_personal_hooks.py:727` times the installed `commit-msg` hook on 1,000 added lines with 200 entries against the 2 second limit. The test was not run
16. `Makefile:6` `check` runs lint, format check, types, shell syntax and tests; `tests/test_dev_checks.py:363` runs it with tests only collected. No command was run in this review, so the result of `make check` is not confirmed
