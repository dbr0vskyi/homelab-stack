# The gateway bounds its own memory and also declares a limit

Beside: `docs/adr/phoenix-replaces-langfuse.adr.md`

## Context

The gateway holds speech models on a Pi that also runs Tempergraph, and the task asks for a memory limit on its service (`docs/specs/voice-gateway.spec.md`, GATE-B15). On this Pi a declared limit does not hold.

## Current state

The monitoring services declare limits under `deploy.resources.limits` (`docker-compose.yml`). The project rules ask for a memory limit on every new service (`CLAUDE.md`).

## Forces

- C1 (constraint): the service declares a memory limit. Source: `docs/tasks/m4-voice-gateway.task.md`
- C2 (constraint): no option relies on the kernel to hold the limit, as the Pi boots with `cgroup_disable=memory`. Source: the operator, ruling for this task
- F1: Tempergraph keeps the memory it needs
- F2: simple code
- F3: no change to the Pi outside this repository

## Options considered

### Declare the limit and rely on it

How it works: the Compose service sets `deploy.resources.limits`, and the program holds what it likes.
Set aside: it breaks C2.

### Bound the memory in the program and declare the limit

How it works: the program loads one copy of each model, serves one spoken turn at a time and ends a recording at 15 seconds, and the service declares a limit.
For: C1 and C2 are met, Tempergraph is protected (F1) and nothing changes on the Pi (F3). Against: the bounds are code to keep right (F2).

### Enable the memory cgroup on the Pi

How it works: the owner removes `cgroup_disable=memory` from the boot line and restarts the Pi, so that Docker holds the limit.
For: a limit the kernel holds (F1). Against: it changes the host that runs Tempergraph (F3), and the program still has to stay inside the limit (F2).

## Decision

We will bound the memory in the program and also declare the limit.

## Decision rationale

C1 and C2 are met. F1 is met by the bounds, F3 by changing no host setting. F2 is given up for them, and they are few: one model each, one turn, one bounded recording (`docs/specs/voice-turn.spec.md`, TURN-B3 and TURN-B14; `docs/specs/voice-gateway.spec.md`, GATE-B9).

## Consequences

The declared limit documents the intent and takes effect on a host with the memory cgroup. A leak in a library is not stopped by Docker on this Pi.

## Risks

- A leak takes memory from Tempergraph. Limited by: one copy of each model and short turns. Noticed by: the Pi's memory metrics of the monitoring profile.

## Assumptions

- A1: the Pi still boots with `cgroup_disable=memory`. Check: read the boot line on the Pi. If wrong: the limit is enforced too, at no cost.

## Revisit when

- The Pi boots without `cgroup_disable=memory`.
- The gateway's memory use on the Pi grows from one day to the next.
