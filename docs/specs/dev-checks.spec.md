# Development checks

## Purpose

The development checks decide whether a change may be merged. `make check` runs the checks of the Python and shell code on a developer's machine, `make firmware-check` checks the speaker's firmware configuration, CI runs both on every pull request, with the merge check of evaluation scores, and a secret scan stops a password, key or token from reaching the public repository.

## Depends on

- `evaluation-scores.spec.md`: the merge check of the scores
- `speaker-setup.spec.md`: the pinned ESPHome version and the example secrets file
- `owner-alerts.spec.md`: the hour from which the bot tells its daily messages
- Outside: uv, which installs the Python tools and ESPHome at the versions in their lock files
- Outside: ESPHome, which validates the firmware configuration
- Outside: gitleaks, the secret scanner
- Outside: pre-commit, which runs hooks before each commit
- Outside: GitHub Actions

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
