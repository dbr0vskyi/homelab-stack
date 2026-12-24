# Keep the private word list in the user's home folder, outside every clone

## Context

A check for personal details (`personal-details.spec.md`) needs the household's private words: a name, a place, an account number, a private address. The repository is public, so they cannot be written in it, not even in the check (`docs/tasks/private-words-check.task.md`). Work happens in many git worktrees and in short-lived cloud containers, so where the list lives decides which of them are checked.

## Current state

No hook reads a list of private words: the configuration holds the secret scan, general file checks and ruff (`.pre-commit-config.yaml`, lines 5-40). The secret scan stops keys and tokens, not names or addresses (DEV-B4, DEV-B6). git ignores every folder named `private` (`.gitignore`, lines 83-84). Personal facts and recordings already live outside the repository (`README.md`, lines 137-139).

## Forces

- C1 (constraint): nothing private of the household enters the public repository, through the check either. Source: `CLAUDE.md` and `docs/tasks/private-words-check.task.md`
- C2 (constraint): no new service and no new dependency. Source: `docs/tasks/private-words-check.task.md`
- F1: one list serves every worktree and clone of a machine
- F2: a short-lived cloud container can be given the list
- F3: the list cannot reach a commit by accident
- F4: little to set up on each machine

## Options considered

### One file in the home folder, with a variable that names another

How it works: the check reads one file of the user's, outside every clone, or the file that an environment variable names (PERS-B1, PERS-B19).
For: one file serves every worktree and clone (F1); a container's setup writes the file or sets the variable (F2); a file outside a clone is never staged (F3). Against: each machine and container needs the file put there once (F4).

### A file in each clone that git ignores

How it works: the list has a fixed path inside the repository, under a folder that `.gitignore` names.
For: found without a variable, beside the code that reads it. Against: a new worktree or container starts without it, so each one needs a copy (F1, F2, F4); a forced `git add` or a changed ignore rule publishes it (F3).

### Hashes of the words committed to the repository

How it works: the repository holds salted hashes, and the check compares the hashes of a text's words with them.
Against: breaks C1, because a name or a place is short and comes from a small set, so it can be guessed from its hash.

### The list as a secret of the CI service

How it works: GitHub Actions holds the list and CI checks each pull request against it.
Against: breaks C1, because CI sees a word only after the push has published it.

## Decision

We will keep the list in one file in the user's home folder, `~/.config/homelab/private-words.txt`, outside every clone, and let the environment variable `PRIVATE_WORDS_FILE` name another file.

## Decision rationale

C1 is met: the words are never written in the repository, and a list inside it that git does not ignore is refused (PERS-B19). C2 holds: a text file needs no service and no package. F1 and F3 are met by one file outside every clone. F2 is met where the container's setup provides the file or the variable; without it only shapes are checked, and the check says so (PERS-B15). F4 is given up in part: each machine needs the file once, which is less than a copy in every worktree.

## Consequences

- Every worktree of a machine is checked against the same list.
- git neither versions nor backs up the list; the owner keeps it.
- CI has no list, so it checks the personal shapes only.
- Somebody without a list can contribute, with the shapes checked only.

## Risks

- A machine or container commits without the list and a private word is published. Limited by: CI's check of the shapes (DEV-B19). Noticed by: the line that says only shapes were checked (PERS-B15).
- The list is copied into a clone for convenience and then committed. Limited by: the refusal of a list that git does not ignore (PERS-B19). Noticed by: that refusal.

## Assumptions

- A1: the setup of a cloud container can put a file in the home folder or set a variable. Check: set one up and commit from it. If wrong: commits made there are checked for shapes only.
- A2: the list is never given to CI, not even as a repository secret. Check: read `.github/workflows/ci.yml` when it changes. If wrong: a listed word could appear in a public log, and the output rules have to hold there too.

## Revisit when

A listed word is found in a commit of the public repository.
A second person needs the same list on a machine of their own.
