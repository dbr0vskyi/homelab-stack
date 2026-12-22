# The Python project lives at the repository root in a src layout

Beside: `docs/adr/esphome-in-its-own-uv-project.adr.md`

## Context

The voice gateway, its agents, tools and evals are one Python project. It needs a place in a repository that also holds Docker and shell infrastructure.

## Current state

Nothing exists yet. The only Python today is the thermal exporter in `config/thermal-exporter/`, which builds its own container.

## Forces

- C1 (constraint): the repository is public and holds no secret or personal data. Source: owner, project thread 2026-12-19
- F1: tools (CI, pre-commit, editors, the temperspec engine's commands) work with least setup from the root
- F2: Python code stays apart from the infrastructure files
- F3: tests import the installed package, not files next to them, so packaging mistakes show up early

## Options considered

### Root `pyproject.toml`, code in `src/homespeaker/`

How it works: one uv project at the root; the package under `src/`, tests under `tests/`, evals later under `evals/`.
For: every tool finds it from the root (F1); `src/` keeps code apart and forces an install before import (F2, F3).

### Project in a subfolder such as `gateway/`

How it works: `gateway/pyproject.toml` with its own `src/` and `tests/`.
For: strongest separation (F2). Against: CI, pre-commit and the engine's commands need `cd gateway` everywhere (F1).

### Flat layout, package folder at the root

How it works: `homespeaker/` next to `scripts/` and `config/`.
Against: tests can import the folder without installing it, hiding packaging errors (F3).

## Decision

We will put a root `pyproject.toml` and the package in `src/homespeaker/`.

## Decision rationale

F1 and F3 are met, F2 by the `src/` folder. C1 holds: the layout adds only code. The name `homespeaker` is unlikely to collide with an installed package, unlike `speaker` or `gateway`.

## Consequences

Future services (gateway, background agent) are modules of one package with one lock file. A container for the gateway builds from the root.

## Risks

None known.

## Assumptions

- A1: the gateway and the background agent can share one dependency set. Check: when Deep Agents is added, compare its pins with Pipecat's. If wrong: split into a uv workspace with two members.

## Revisit when

Two parts of the project need conflicting versions of one dependency.
