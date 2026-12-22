# The gateway has a CPU slice of its own

## Context

A spoken question needs several seconds of all the Pi's cores, and the person waits for it. Tempergraph runs keep those cores busy for hours. With both on the Pi, an answer started about 11 seconds after the question, against 3 to 4 with the gateway on a Mac.

## Current state

Docker on the Pi uses systemd's control groups, version 2. The kernel shares busy cores first between the top-level slices, all at weight 100. The gateway's container was in `system.slice` and the runs are in `user.slice`. Measured on 2026-12-22 while the gateway turned speech into text: the gateway used 100 to 170 % of a core, the runs 215 to 290 %, of 400 %. `cpu_shares: 2048` in `docker-compose.yml` ranked the gateway only inside `system.slice`.

## Forces

- C1 (constraint): nothing about the Tempergraph runs or Tailscale is changed. Source: the owner
- F1: a spoken answer starts soon
- F2: the runs keep going at a useful speed
- F3: little to set up on the Pi outside this repository

## Options considered

### Leave the shares as they are

How it works: `cpu_shares` stays, and only the speech work is made lighter.
For: nothing to set up (F3), the runs lose nothing (F2). Against: the gateway gets at most half of the cores (F1).

### A top-level slice with a high weight

How it works: a systemd unit `speaker.slice` with `CPUWeight=1000`, and `cgroup_parent: speaker.slice` on the service.
For: about 83 % of busy cores by calculation (F1), and only while it works (F2). Against: one file to install as root (F3).

### Cores of its own

How it works: `cpuset` gives the gateway two cores, and the runs are kept off them.
Against: breaks C1, and the two cores idle between questions (F2).

### A lower weight for the runs

How it works: the runs start with a small `CPUWeight` or a high `nice` value.
Against: breaks C1, and `nice` does not rank programs in different control groups.

## Decision

We will run the gateway in a top-level slice, `speaker.slice`, with ten times the default weight.

## Decision rationale

C1 is met: the runs and Tailscale are not touched. F1 is met as far as sharing can. F2 is met by how weights work: an idle gateway takes nothing. F3 is given up for one small file, and without it the stack still starts.

## Consequences

The runs slow down for the seconds in which the speaker listens and answers. The speech work itself is as heavy as before, so making it lighter still helps.

## Risks

- A test of a run that times its work fails during an answer. Limited by: the short time an answer takes. Noticed by: the run's own report.
- A fault that keeps the gateway busy takes most of the processor. Limited by: one turn at a time and its time limits (`docs/specs/voice-turn.spec.md`). Noticed by: the Pi's processor metrics of the monitoring profile.

## Assumptions

- A1: Docker on the Pi uses the systemd control group driver. Check: `docker info --format '{{.CgroupDriver}}'`. If wrong: the weight in the unit has no effect.

## Revisit when

- Tempergraph runs move to another machine.
- The gateway gets the processor first and an answer is still slow to start.
