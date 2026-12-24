# Development checks

## Purpose

The development checks decide whether a change may be merged. `make check` runs the checks of the Python and shell code on a developer's machine, `make firmware-check` checks the speaker's firmware configuration, CI runs both on every pull request, with the merge check of evaluation scores, and a secret scan stops a password, key or token from reaching the public repository. Hooks before a commit and a push, the command `make text-check` and CI keep personal details out of it.

## Depends on

- `personal-details.spec.md`: what counts as a personal detail, the word list, the allowed values and what a report says
- `evaluation-scores.spec.md`: the merge check of the scores
- `speaker-setup.spec.md`: the pinned ESPHome version and the example secrets file
- `owner-alerts.spec.md`: the hour from which the bot tells its daily messages
- Outside: uv, which installs the Python tools and ESPHome at the versions in their lock files
- Outside: ESPHome, which validates the firmware configuration
- Outside: gitleaks, the secret scanner
- Outside: pre-commit, which runs hooks before each commit
- Outside: git, which runs hooks before it makes a commit and before it pushes
- Outside: GitHub Actions
- Outside: GitHub, whose private email address a refusal names
- Outside: Dependabot, which signs off the messages of its commits with an email address

## Does not own

- What counts as a personal detail, which values are allowed and what a report says: `personal-details.spec.md`

## Behaviours

### DEV-B1 One command runs the code checks

WHEN a developer runs `make check` THE checks SHALL run the linter, the format check, the type check, the shell syntax check and the tests, and exit with a non-zero code when any of them fails.

- GIVEN a Python file with an unused import WHEN `make check` runs THEN it exits non-zero
- GIVEN a clean tree WHEN `make check` runs THEN it exits 0

### DEV-B2 The type check is strict

WHEN the type check runs THE checks SHALL fail on any function in `src/` or `tests/` that has a parameter or return value without a type annotation.

- GIVEN a function in `src/` with an unannotated parameter WHEN the type check runs THEN it fails

### DEV-B3 Shell scripts must parse

WHEN the shell syntax check runs THE checks SHALL fail when any `.sh` file under `scripts/` or `config/` does not parse in bash.

- GIVEN a script with an unclosed `if` WHEN the shell syntax check runs THEN it fails and names the file

### DEV-B4 A commit with a secret is refused

WHEN a developer commits staged changes that contain a secret and the pre-commit hooks are installed THE pre-commit hook SHALL refuse the commit.

- GIVEN a staged file holding a string in the shape of an API key WHEN `git commit` runs THEN the commit is refused and the secret's value is redacted in the output
- GIVEN a staged `.env.example` holding only placeholders WHEN `git commit` runs THEN the commit is made

### DEV-B5 CI runs the same checks

WHEN a pull request is opened or updated, or a commit is pushed to `main`, THE CI SHALL run every check of `make check` and of `make firmware-check`, and fail the run when any of them fails.

- GIVEN a pull request whose tests fail WHEN CI runs THEN the run fails
- GIVEN a pull request whose firmware configuration is rejected WHEN CI runs THEN the run fails

### DEV-B6 CI scans the whole history for secrets

WHEN CI runs THE CI SHALL scan every commit of the branch for secrets and fail the run when one is found.

- GIVEN a branch where an earlier commit added an API key and a later one removed it WHEN CI runs THEN the run fails

### DEV-B7 Tests make no network call

WHEN the tests run THE checks SHALL fail any test that opens a network connection.

- GIVEN a test that opens a socket to a remote host WHEN the tests run THEN that test fails

### DEV-B8 The checks need no sound device and no speech model

WHEN `make check` runs on a computer with no sound device and no downloaded speech model THE checks SHALL exit 0 for a clean tree.

- GIVEN a computer with no sound device and no model file WHEN `make check` runs on a clean tree THEN it exits 0

### DEV-B9 Tests with real speech models are left out unless asked for

WHEN the tests run without being asked for the tests marked as using real speech models THE checks SHALL leave those tests out.

- GIVEN a test marked as using real speech models WHEN `make check` runs THEN that test does not run
- GIVEN the same test WHEN a developer asks for the marked tests THEN it runs

### DEV-B10 The firmware check validates the speaker's configuration

WHEN a developer runs `make firmware-check` THE checks SHALL validate the speaker's firmware configuration with the pinned ESPHome (SPS-B1) and the example secrets (SPS-B5), compiling nothing, and exit with a non-zero code when it is rejected.

- GIVEN a configuration with an option that ESPHome does not know WHEN `make firmware-check` runs THEN it exits non-zero
- GIVEN a clone with no secrets file of its own WHEN `make firmware-check` runs THEN it exits 0
- GIVEN a configuration that ESPHome accepts and cannot compile WHEN `make firmware-check` runs THEN it exits 0

### DEV-B11 The time of day changes no result of the bot's tests

WHEN the tests of the Telegram bot and of the questions that got no useful answer run THE checks SHALL pass or fail each of those tests the same at every time of day.

- GIVEN a clean tree WHEN those tests run before the hour from which the bot tells its daily messages (TGB-B9, ALR-B5) and again after it THEN they pass both times
- GIVEN a test of the bot that is not about what the bot tells on its own WHEN it runs after the hour of the bot's daily messages THEN it gets the messages that it gets before that hour

### DEV-B12 CI runs the merge check of scores

WHEN a pull request is opened or updated THE CI SHALL run the merge check of evaluation scores against the pull request's base branch, with no key (SCORE-B9), and fail the run when the check fails.

- GIVEN a pull request that edits a prompt that a score was taken for and brings no new score WHEN CI runs THEN the run fails
- GIVEN a pull request that touches nothing a score was taken for WHEN CI runs THEN the merge check passes

### DEV-B13 A commit with a personal detail is refused

WHEN `git commit` or `git merge` makes a commit with the hooks installed and an added line, the name of an added or renamed file or the commit's message holds a personal detail of `personal-details.spec.md` THE hooks SHALL refuse the commit.

- GIVEN a listed word only in a line that the commit removes WHEN `git commit` runs THEN the commit is made
- GIVEN a renamed file whose new name holds a listed word WHEN `git commit` runs THEN the commit is refused
- GIVEN an added binary file whose bytes hold a listed word and whose name holds none WHEN `git commit` runs THEN the commit is made

### DEV-B14 A commit under a personal address is refused

WHEN `git commit` or `git merge` makes a commit with the hooks installed and its author's or committer's email address is one that the check reports as an email address (PERS-B6) THE hooks SHALL refuse the commit.

- GIVEN `user.email` is an address at `users.noreply.github.com` WHEN `git commit` runs on a change without a personal detail THEN the commit is made
- GIVEN `git commit --author` names an address at a domain that is not allowed (PERS-B6) WHEN it runs THEN the commit is refused

### DEV-B15 A refused address says how to set GitHub's private one

WHEN the hooks refuse an author's or committer's email address THE hooks SHALL say to turn on GitHub's private email address and to set that address, at `users.noreply.github.com`, with `git config user.email`.

- GIVEN a commit refused for its author's address WHEN its output is read THEN it names `git config user.email` and `users.noreply.github.com`

### DEV-B16 A push of a new commit with a personal detail is refused

WHEN `git push` runs with the hooks installed and a commit that the remote does not have holds a personal detail in an added line, the name of an added or renamed file or its message, or has an author's or committer's email address that the check reports (PERS-B6), THE hooks SHALL refuse the push.

- GIVEN one new commit adds a listed word and a later commit of the same push removes it WHEN `git push` runs THEN the push is refused
- GIVEN a commit with a listed word that the remote has, and a new commit on it without one WHEN `git push` runs THEN the push is not refused
- GIVEN a push of two branches of which only the second brings a commit with a listed word, made by `git cherry-pick`, WHEN `git push` runs THEN the push is refused

### DEV-B17 A push of a branch name with a personal detail is refused

WHEN `git push` runs with the hooks installed and the name under which a branch is pushed holds a personal detail THE hooks SHALL refuse the push.

- GIVEN a new branch name that holds a listed word, on commits that the remote has, WHEN it is pushed THEN the push is refused
- GIVEN a local branch whose name holds a listed word, pushed under a name without one, WHEN `git push` runs THEN the push is not refused for the name

### DEV-B18 One command checks a text

WHEN `make text-check` reads a text that holds a personal detail, from the file that `FILE` names on the command line of `make` or else from standard input, THE command SHALL exit with a non-zero code.

- GIVEN a file `body.md` that holds a listed word WHEN `make text-check FILE=body.md` runs THEN it exits non-zero
- GIVEN a text without a personal detail on standard input WHEN `make text-check` runs THEN it exits 0
- GIVEN `FILE` is set only in the environment, to a file without a personal detail, WHEN `make text-check` reads a listed word from standard input THEN it exits non-zero

### DEV-B19 CI fails a pull request whose commits hold a personal shape

WHEN CI runs for a pull request and a commit that it brings holds, in an added line, the name of an added or renamed file or its message, a value of a personal shape that `.allowed-shapes` does not allow (PERS-B10), THE CI SHALL fail the run.

- GIVEN a pull request in which one commit adds an email address that is not allowed and a later one removes it WHEN CI runs THEN the run fails
- GIVEN the base branch holds such an address in an older commit and the pull request's commits add none WHEN CI runs THEN this check passes
- GIVEN a commit that adds only a word of a household's word list WHEN CI runs, which has no list, THEN this check passes

### DEV-B20 The check of a commit takes under two seconds

WHEN a commit that adds at most 1,000 lines is checked with a word list of at most 200 entries on a developer's machine THE hooks SHALL finish the check for personal details in under 2 seconds, not counting the start of pre-commit.

- GIVEN a commit that adds 1,000 lines and a list of 200 entries WHEN its check is timed THEN it takes under 2 seconds

### DEV-B21 Tracked files hold no personal shape beyond the allowed ones

WHEN the tracked files of the repository are checked for personal shapes THE repository SHALL hold in them no value of a personal shape that `.allowed-shapes` does not allow (PERS-B10).

- GIVEN each tracked file and no word list WHEN `make text-check` reads it THEN it exits 0

### DEV-B22 The setup guide says how to use the check for personal details

WHEN `docs/setup-guide.md` is read THE repository SHALL say in it how to install the hooks for commits and for pushes, how to write the word list, and that the text of a pull request, an issue or a comment is checked with `make text-check` before it is posted.

- GIVEN a new clone WHEN the guide's commands that install the hooks have run THEN both a commit and a push are checked for personal details

### DEV-B23 CLAUDE.md names the text command and its rule

WHEN `CLAUDE.md` is read THE repository SHALL name `make text-check` in it and say that the text of a pull request, an issue or a comment is checked with it before it is posted.

- GIVEN `CLAUDE.md` WHEN its rules are read THEN one of them names `make text-check` for such texts

### DEV-B24 A file's attributes hide no added line

WHEN a commit that is checked adds lines to a file that holds no NUL byte THE check for personal details SHALL search those lines, whatever `.gitattributes` says of the file.

- GIVEN `.gitattributes` marks a file of text as `binary` WHEN `git commit` adds a listed word to it THEN the commit is refused
- GIVEN an added file that holds a NUL byte, with a listed word among its bytes and none in its name, WHEN `git commit` runs THEN the commit is made

### DEV-B25 Another hook of the same kind runs first

WHEN a commit or a push is checked and the clone's hooks folder holds `commit-msg.local` or `pre-push.local`, a hook of the same kind, THE hook SHALL run that file first, with the arguments and the input that git gave, and refuse the commit or push when that file fails or is not executable.

- GIVEN a `pre-push.local` that exits non-zero WHEN a push without a personal detail runs THEN it is refused
- GIVEN a `pre-push.local` that reads its whole input and exits 0 WHEN a pushed commit holds a listed word THEN the push is refused
- GIVEN a `pre-push.local` WHEN the hooks are installed again THEN the file is as it was

## Acceptance criteria

- DEV-AC1 (DEV-B1): `make check` exits 0 on the branch, and exits non-zero after an unused import is added to a file in `src/`
- DEV-AC2 (DEV-B2): The type checker's configuration requires annotations on every function in `src/` and `tests/`
- DEV-AC3 (DEV-B3): The shell syntax check reports and fails on a `.sh` file with a syntax error
- DEV-AC4 (DEV-B4): The pre-commit configuration runs gitleaks on staged changes with redacted output
- DEV-AC5 (DEV-B5): The CI workflow runs on pull requests and on pushes to `main`, and runs `make check` and `make firmware-check`
- DEV-AC6 (DEV-B6): The CI workflow checks out the full history and runs gitleaks over it
- DEV-AC7 (DEV-B7): A test that opens a socket fails with a blocked-network error
- DEV-AC8 (DEV-B8): The tests of `make check` pass with no sound device and no speech model file
- DEV-AC9 (DEV-B9): A test marked as using real speech models does not run with `make check` and runs when the marked tests are asked for
- DEV-AC10 (DEV-B10): `make firmware-check` exits 0 in a clone without a secrets file of its own, compiles nothing, and exits non-zero after an unknown option is added to the configuration
- DEV-AC11 (DEV-B11): The tests of the Telegram bot and of the questions that got no useful answer all pass with the clock set before the hour of the bot's daily messages (TGB-B9, ALR-B5), and all pass with it set after that hour
- DEV-AC12 (DEV-B12): The CI workflow runs the merge check on every pull request with the base branch fetched and no secret given to it
- DEV-AC13 (DEV-B13): In a clone with the hooks installed, `git commit` is refused for a listed word in an added line, in the name of an added file, in the new name of a renamed file and in the message, and is made when the word stands only in a removed line
- DEV-AC14 (DEV-B14): `git commit` is refused when the author's address is one that PERS-B6 reports, and when the committer's address is one
- DEV-AC15 (DEV-B15): The refusal of an address names `git config user.email` and `users.noreply.github.com`
- DEV-AC16 (DEV-B16): `git push` is refused for a word that one new commit adds and a later one removes, and for a new commit whose author's or committer's address PERS-B6 reports, and is not refused for a commit that the remote has
- DEV-AC17 (DEV-B17): A push of a new branch name that holds a listed word is refused, with new commits and without them
- DEV-AC18 (DEV-B18): `make text-check` exits non-zero for a listed word and for a shape value, from a file and from standard input, and 0 for a text with neither
- DEV-AC19 (DEV-B19): With no word list, the CI workflow fails a pull request whose commits add a shape value in a line, a file name or a message, and passes one whose commits add none
- DEV-AC20 (DEV-B20): The check of a commit of 1,000 added lines with a list of 200 entries takes under 2 seconds, the start of pre-commit not counted
- DEV-AC21 (DEV-B21): The check of every tracked file for personal shapes, with no word list, reports nothing
- DEV-AC22 (DEV-B19): `.allowed-shapes` holds the address of the sign-off that Dependabot writes into its commit messages, and CI's shape check passes a message that holds that sign-off (PERS-B10)
- DEV-AC23 (DEV-B22): The setup guide gives the commands that install the commit and push hooks, the form of the word list and the rule to check the text of a pull request, an issue or a comment with `make text-check` first
- DEV-AC24 (DEV-B23): `CLAUDE.md` names `make text-check` and that rule
- DEV-AC25 (DEV-B24): `git commit` is refused for a listed word added to a file that `.gitattributes` marks `-diff` or `binary`, and is made when the word stands only among the bytes of a file that holds a NUL byte
- DEV-AC26 (DEV-B25): With a `pre-push.local` that takes git's lines and passes, a push is still refused for a listed word and a clean one is made; with one that fails or is not executable a clean push is refused; and a second installation leaves the file unchanged
