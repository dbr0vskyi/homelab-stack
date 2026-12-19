# Scan for secrets with gitleaks before commit and in CI

## Context

The repository is public and will soon sit next to real API keys on the Pi. A leaked key costs money and must be rotated (`dev-checks.spec.md`, DEV-B4 and DEV-B6).

## Current state

`.gitignore` ignores `.env`, keys and certificates. Nothing scans commits.

## Forces

- C1 (constraint): no secret or personal data in the public repository. Source: owner, project thread 2026-12-19
- C2 (constraint): no paid service. Source: owner, "keep subscriptions minimal"
- F1: catch a secret before it leaves the machine
- F2: catch a secret even when the local hook was skipped
- F3: few tools to install

## Options considered

### gitleaks in pre-commit and in CI

How it works: the gitleaks pre-commit hook scans staged changes; a CI job scans the full history with the official action, free for personal accounts.
For: F1 and F2 both; open source (C2); pre-commit builds gitleaks itself, so nothing else to install (F3).

### GitHub secret scanning and push protection only

How it works: enable the repository settings; GitHub blocks pushes with known key patterns.
For: no tool at all (F3). Against: only after the commit exists locally (F1), and only for partner patterns. It is worth turning on as well, but it is a repository setting the owner changes.

### detect-secrets

How it works: Yelp's scanner with a baseline file of accepted findings.
Against: the baseline file must be kept in sync, and its CI story is a script to write (F3).

## Decision

We will run gitleaks as a pre-commit hook and over the full history in CI.

## Decision rationale

F1 by the hook, F2 by CI, F3 by pre-commit's own install. C1 is enforced twice; C2 holds. Push protection is recommended to the owner as a third layer.

## Consequences

A false positive needs an entry in `.gitleaks.toml` or a `gitleaks:allow` comment, reviewed like code.

## Risks

- A secret in a format gitleaks does not know. Limited by: keys live only in `.env` on the Pi, which git ignores. Noticed by: GitHub push protection, if enabled.

## Assumptions

- A1: the account stays personal, so the action needs no licence. Check: the action's README. If wrong: run the gitleaks binary in CI instead.

## Revisit when

The repository moves to a GitHub organization.
