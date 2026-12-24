# Which commits and refs do git's hooks and pre-commit give a check?

## Problem statement

A check of what a commit and a push publish has to run at git's hooks. Unknown: at which events git runs a hook that can still refuse, and whether pre-commit's push stage hands a check every ref of a push. It blocks the refusal of a commit and of a push that hold personal details (gaps G3 and G4 of private-words-check-2).

## Sources consulted

| Source | Type | Where |
|---|---|---|
| git's hook manual | docs | https://git-scm.com/docs/githooks |
| git's commit sequencer, v2.50.0 | code | https://raw.githubusercontent.com/git/git/v2.50.0/sequencer.c |
| pre-commit's manual | docs | https://pre-commit.com/ |
| pre-commit's hook entry, v4.7.0 | code | https://raw.githubusercontent.com/pre-commit/pre-commit/v4.7.0/pre_commit/commands/hook_impl.py |
| The repository's hook configuration | code | `.pre-commit-config.yaml` |
| The locked pre-commit version | code | `uv.lock` |

## Key findings

### F1 git gives the push hook one line for each pushed ref `supported`

git's `pre-push` hook reads on standard input one line for each ref: local ref, local object, remote ref, remote object. A ref that the remote does not have yet has an all-zero remote object, and a deletion has an all-zero local object (hook manual, `pre-push`).

### F2 pre-commit 4.7.0 hands its push hooks one ref only `supported`

`_pre_push_ns` goes through those lines, skips deletions and returns at the first ref that brings a commit the remote lacks. The refs after it are never seen. The locked version is 4.7.0 (`uv.lock`, lines 1556-1557).

### F3 A push that brings no new commit runs no hook of the configuration `supported`

For a ref whose commits the remote has, `_pre_push_ns` goes on to the next line, and when no line qualifies `hook_impl` runs none of the configured hooks. A new branch name on commits the remote has is such a push. Before that, `_run_legacy` runs a hook kept as `pre-push.legacy`, if there is one, with the whole standard input.

### F4 pre-commit skips a hook with no matching file and hides the output of a passing one `supported`

A hook runs without a matching file only with `always_run`, and its output is printed when it passes only with `verbose` (pre-commit's manual).

### F5 `git commit` and `git merge` run hooks that can refuse `supported`

`git commit` runs `pre-commit` and `commit-msg`. A `git merge` that needs no help runs `pre-merge-commit` and `commit-msg`, not `pre-commit`; a merge stopped by conflicts and committed by hand runs `pre-commit`. `--no-verify` skips these hooks (hook manual). `pre-commit install` installs only the `pre-commit` hook unless `default_install_hook_types` names others (pre-commit's manual).

### F6 cherry-pick, revert and rebase make most of their commits without those hooks `supported`

In v2.50.0, `try_to_commit` makes a picked or reverted commit and runs neither `pre-commit` nor `commit-msg`. Where the sequencer starts `git commit` instead, `run_git_commit` adds `-n` unless the step is the `reword` of an interactive rebase; `git rebase --continue` is such a path. The exception: `git cherry-pick --continue` and `git revert --continue` after a conflict start `git commit` without `-n`, so the hooks run (`continue_single_pick`).

## Conclusions

1. A push check run by pre-commit's push stage can check neither a second branch of one push nor a new branch name on commits the remote has. A check that must see every pushed ref has to read what git writes to the push hook itself, as a git hook of its own or one that pre-commit keeps as `pre-push.legacy` (F1, F2, F3).
2. At commit time a hook can refuse what `git commit` and `git merge` make. A commit that a cherry-pick, revert or rebase makes without the hooks can only be refused when it is pushed (F5, F6).
3. A check run through pre-commit that must print a line when it passes, or run for a change with no file, needs `verbose` or `always_run` (F4).

## Open questions

- Whether other git versions run these hooks differently for cherry-pick, revert and rebase: only the v2.50.0 source was read, in parts.
