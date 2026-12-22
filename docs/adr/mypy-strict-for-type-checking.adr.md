# Check types with mypy in strict mode

## Context

The project uses type hints everywhere, so a checker must run in `make check` and CI (`dev-checks.spec.md`, DEV-B2). The owner is learning Python, so the checker's messages and documentation matter as much as its speed.

## Current state

Nothing exists yet.

## Forces

- C1 (constraint): one command runs every check (DEV-B1)
- F1: maturity and documentation for a learner
- F2: support for pydantic, which settings and tool schemas use
- F3: speed

## Options considered

### mypy, strict

How it works: `mypy --strict` over `src/` and `tests/` with the pydantic plugin.
For: the reference checker with the most documentation and answers (F1); an official pydantic plugin (F2). Against: slower (F3), which does not matter at this size.

### ty

How it works: Astral's checker, stable since 1.0 on 2026-12-01.
For: much faster, same family as uv and ruff (F3). Against: a few weeks stable and fewer resources to learn from (F1); no pydantic plugin (F2).

### Pyright

How it works: Microsoft's checker, used by VS Code's Pylance.
For: fast and strict. Against: a Node.js tool in a Python toolchain, and the same job as the editor already does.

## Decision

We will use mypy in strict mode with the pydantic plugin.

## Decision rationale

F1 and F2 decide it. F3 is given up because the project is small. C1 holds: `make check` runs it.

## Consequences

Every function carries annotations. Third-party packages without types need stubs or a per-module override, written in `pyproject.toml`.

## Risks

None known.

## Assumptions

- A1: ty will gain pydantic support and more strict rules over 2027. Check: ty release notes. If wrong: nothing; mypy stays.

## Revisit when

ty ships pydantic support.
