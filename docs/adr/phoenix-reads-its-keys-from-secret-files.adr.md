# Give Phoenix its keys as secret files that a start-up step reads

Beside: `docs/adr/gateway-keys-as-compose-secrets.adr.md`
Beside: `docs/adr/phoenix-replaces-langfuse.adr.md`

## Context

Phoenix, which keeps the traces (`docs/adr/phoenix-replaces-langfuse.adr.md`), needs a secret that signs its logins, an admin secret and a first password. The stack gives keys to its programs as secret files, out of a container's environment and `docker inspect`, and Phoenix is to follow that rule as far as its image allows (`docs/tasks/phoenix-tracing.task.md`, criterion 11). Phoenix's image does not read such files, so how the keys reach it has to be settled.

## Current state

Keys reach the gateway and the bot as Compose secrets with an `environment:` source, from `.env` (`docker-compose.yml`, lines 336 to 349). `scripts/setup.sh` adds an empty line to `.env` for each secret name that it lists by hand (`scripts/lib/services.sh`, lines 59 to 72). Phoenix reads its three values from environment variables only, and wants at least 32 characters with a digit and a lower case letter in each of its two secrets, which must differ (`docs/research/phoenix-limits-keys-and-cost.rsrch.md`, F7). Its image holds no shell and has Python as its entry point (`docs/research/phoenix-limits-keys-and-cost.rsrch.md`, F8). With its login on, the value of `PHOENIX_ADMIN_SECRET` is accepted as a key, with admin rights (`docs/research/phoenix-limits-keys-and-cost.rsrch.md`, F11).

## Forces

- C1 (constraint): no key in the repository or the image. Source: `docs/adr/gateway-keys-as-compose-secrets.adr.md`
- C2 (constraint): the gateway, the bot and the evaluation get only `PHOENIX_API_KEY`, the services of the stack as a Compose secret. Source: `docs/tasks/phoenix-tracing.task.md`, criterion 11
- C3 (constraint): Phoenix follows the rule of the gateway's keys as far as its image allows, and a difference is recorded. Source: `docs/tasks/phoenix-tracing.task.md`, criterion 11
- C4 (constraint): setup writes a random `PHOENIX_API_KEY`, which Phoenix can accept only as its admin secret. Source: `docs/tasks/phoenix-tracing.task.md`, criterion 11
- F1: no key in the container's configured environment or in `docker inspect`
- F2: little of our own to keep right at each upgrade of Phoenix
- F3: one place, `.env`, for every key
- F4: no step by hand between setup and the first trace

## Options considered

### Secret files read by a Python start-up step

How it works: the service gets the three values as Compose secrets, and its command is a short Python program that reads the files into its environment and then replaces itself with Phoenix's server.
For: C1, C2, C3, C4, F1, F3, F4. Against: the step depends on the image's Python and on the name of Phoenix's server module (F2).

### An image of our own on top of Phoenix's

How it works: a Dockerfile adds a script that reads the secret files and starts the server.
For: C1 to C4, F1, F3, F4. Against: an image to build on the Pi and to build again at each upgrade (F2).

### Environment variables from `.env`

How it works: `docker-compose.yml` puts the three values in the service's `environment:`.
Set aside: it breaks C3, as the image's Python can read files, and the values would show in `docker inspect`.

### A key that the owner makes in Phoenix's pages

How it works: after the first sign-in the owner makes a key for the programs and puts it in `.env`.
Set aside: it breaks C4.

## Decision

We will give Phoenix `PHOENIX_SECRET`, the value of `PHOENIX_API_KEY` as its admin secret, and the first admin password as Compose secrets with an `environment:` source. It is started by a few lines of Python that read these files into its environment before its server starts.

## Decision rationale

C1 is met: the values are in `.env` alone. C2 and C4 are met: the programs get the one key, which Phoenix takes without one made by hand. C3 is met as far as the image allows, and the difference is below. F1, F3 and F4 are met. F2 is given up a little: the start-up step is a few lines, less to keep than an image of our own.

## Consequences

This differs from the record of the gateway's keys in one way: the three values are in the environment of Phoenix's own process, where a process that Phoenix starts would inherit them and a user with the same rights on the Pi can read them. The container's configured environment and `docker inspect` hold none. The service's start command is this repository's and not the image's. The programs that send traces hold a key with admin rights over Phoenix.

## Risks

- An upgrade of the image moves Python or renames the server's module, and Phoenix does not start. Limited by: a pinned version that Watchtower leaves alone. Noticed by: the service's health check.
- An empty first password would make Phoenix take `admin` (F7 of the research note). Limited by: setup fills every empty value. Noticed by: the sign-in with the value of `.env` is refused.
- A program's key leaks and gives admin rights over the traces. Limited by: Phoenix is on the Pi's loopback address and the tailnet only, and keys are masked in what `homespeaker` writes (CFG-B5). Noticed by: a user or a project in Phoenix that the owner did not make.

## Assumptions

- A1: a key with admin rights is acceptable for the programs of a Pi that one person administers. Check: the owner reads this record. If wrong: a second key is made in Phoenix's pages and the setup steps change.
- A2: the image's Python runs a program given as the service's command, and that program can replace itself with the server. Check: start the service once. If wrong: an image of our own is needed.

## Revisit when

- A Phoenix release reads its secrets from files.
- More than one person administers the Pi.
