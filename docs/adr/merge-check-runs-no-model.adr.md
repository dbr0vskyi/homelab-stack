# The merge check runs no model and reads committed score files

## Context

A pull request that makes a measured prompt clearly worse, or breaks a safety or honesty case, has to be seen and stopped. Measuring a prompt asks the real model, which needs the Claude API key and costs money, and the repository is public. So where the evidence for a merge comes from has to be decided before the check is built.

## Current state

`homespeaker eval` asks the real model with the key of the environment or `.env` (AEV-B2, `src/homespeaker/cli.py`). It writes its report under `evals/reports/`, which git ignores (`src/homespeaker/agent_evaluation.py`, `.gitignore:86-87`). CI runs `make check`, `make firmware-check`, on pull requests the merge check (`homespeaker eval-check`), and gitleaks with a read-only token and is given no Claude key (`.github/workflows/ci.yml`). Two reports are compared only where `homespeaker eval --compare` runs (AEV-B9). No job of CI reads a report (`.github/workflows/ci.yml`).

## Forces

- C1 (constraint): the merge check needs no key and makes no request. Source: `docs/tasks/eval-scores.task.md`, acceptance criterion 12
- C2 (constraint): nothing committed holds a secret, personal data or what was said in a run. Source: `CLAUDE.md` and `docs/tasks/eval-scores.task.md`, acceptance criterion 11
- F1: a key kept in GitHub has to be guarded against a workflow of a public repository leaking it
- F2: each evaluation costs money and time, and a check in CI would pay it on every push
- F3: the evidence for a merge should be hard to get wrong or to forge
- F4: a change to something measured that was never measured again should be seen

## Options considered

### The author commits a score file, and CI checks it

How it works: the author evaluates on their own computer and accepts the report as a small file of fingerprints, models and counts; CI compares that file with the repository and with the base branch.
For: no key in GitHub and no request (C1, F1), no model cost in CI (F2), a changed prompt, tool, model or case no longer agrees with the fingerprints (F4). Against: whoever can write to the repository can write a false file (F3).

### CI runs the evaluation with a key stored in GitHub

How it works: a workflow runs `homespeaker eval` for each pull request with the key as a secret.
Against: breaks C1.

### No check in CI

How it works: the author runs `homespeaker eval --compare` and reports the outcome in the pull request.
For: no key, no request and no cost in CI (C1, F1, F2). Against: nothing stops a change that was not measured, or one whose report the author misread (F3, F4).

## Decision

We will commit a score file for each suite and have CI check the files with no model and no key (`evaluation-scores.spec.md`, DEV-B12).

## Decision rationale

C1 is met, because the check reads files and git only. C2 is met, because a score file holds fingerprints, names of models and cases and counts, and no words of a run. F1 and F2 are met: CI holds no key and pays for no run. F4 is met, because the check compares the score's fingerprints with the repository. F3 is given up in part: a writer of the repository can forge a score. The only writer is the owner, and a changed score file shows in the diff of the pull request, so this is accepted.

## Consequences

A change to a prompt, a tool definition, a model's default or a case of a suite that has a score cannot be merged until an evaluation was made and accepted on a computer that has the key. A suite with no score file here and on the base branch passes, so the check guards a suite only from its first accepted score on. Score files change with such pull requests. CI needs the base branch beside the pull request.

## Risks

- A false or careless score is committed. Limited by: the fingerprints and models of the file have to agree with the repository, and only the owner merges. Noticed by: a later evaluation of the main branch that differs from its score file.
- The model behind a name changes its behaviour while nothing in the repository does, so a score no longer describes it. Limited by: a new score at the next change to anything measured. Noticed by: an evaluation of an unchanged repository that differs from its score file.

## Assumptions

- A1: only the owner can write to the repository. Check: its list of collaborators. If wrong: another writer can commit a forged score and merge past the check
- A2: a model's name pins its behaviour well enough for a score to mean something between two changes. Check: evaluate an unchanged suite again after some weeks. If wrong: the check guards against changes in the repository only

## Revisit when

A second account gets write access to the repository, or a pull request from a fork changes a measured prompt.
