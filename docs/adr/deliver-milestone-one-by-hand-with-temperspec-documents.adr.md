# Deliver milestone 1 by hand, following temperspec's documents

## Context

The owner asked for spec-driven development with temperspec. temperspec is both a set of document rules (`.claude/rules/temperspec/`) and a tempergraph workflow that runs triage, plan, code and review as separate Claude Code sessions.

## Current state

The rule files and templates are installed in `.claude/rules/temperspec/` and `docs/templates/`. The repository had no spec before this change.

## Forces

- C1 (constraint): specs come before code, and the owner reviews a pull request. Source: owner, project thread 2026-12-19
- C2 (constraint): Tempergraph on the Pi is not disturbed. Source: owner, project thread 2026-12-19
- F1: the owner learns from each choice explained as it is made
- F2: independent review catches what the author misses
- F3: cost and time of the change

## Options considered

### Write the specs and decision records by hand, then the code

How it works: one session writes specs and decision records to temperspec's rules, commits them first, then writes tests and code, and finishes with temperspec's `review` skill as an independent check.
For: each choice is written with its reason as it is made (F1); cheap (F3). Against: the review is a skill, not the engine's gated review (F2).

### Start a full temperspec run

How it works: `tempergraph run temperspec` with the milestone's criteria; the engine opens a draft pull request.
For: gated review by a reader that never saw the plan (F2). Against: most of milestone 1 is deletion and tool configuration, not behaviour, and the run spends many sessions on it (F3); its choices arrive in task notes rather than in conversation (F1).

## Decision

We will write the specs and decision records by hand, then the code, and run the `review` skill before the pull request.

## Decision rationale

F1 and F3 decide it for a scaffolding milestone. C1 holds: specs were committed before code. C2 holds: the run happens on the Mac. F2 is partly met by the review skill.

## Consequences

`tempergraph.commands.json` is written so later engine runs can use the repository's commands.

## Risks

None known.

## Assumptions

None.

## Revisit when

Milestone 2 starts: its trams tool has real behaviour, and a full temperspec run suits it.
