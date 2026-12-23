# Give the gateway its keys as Compose secrets read from .env

Beside: `docs/adr/phoenix-reads-its-keys-from-secret-files.adr.md`

## Context

The gateway's container needs the Claude key, the speaker's key and, when tracing is on, the two Langfuse keys. The owner asked whether the keys need a secrets manager, as `.env` can be read. An environment variable of a container shows in `docker inspect` and reaches every child process, such as Piper.

## Current state

`.env` holds every value of the stack, is ignored by git and is read by Compose. Measured with Docker Compose 2.39.4 and `python:3.14-slim` on a Mac, on 2026-12-22, with fake keys:

- A secret with an `environment:` source appears as `/run/secrets/<name>`, readable by a user other than root (mode 0444), and in neither the container's environment nor `docker inspect`.
- An empty variable gives an empty file. A variable that is not set stops the start of the service that uses the secret, and of no other service.
- With `read_only: true` Compose refuses such a secret and takes only `file:` sources.

## Forces

- C1 (constraint): no key in the repository, the image, the container's environment or `docker inspect`. Source: the operator, ruling for this task
- C2 (constraint): the same settings work on a developer's Mac with `.env` alone. Source: the operator, ruling for this task
- F1: one place to set a key
- F2: nothing more to run on the Pi
- F3: a leaked key of one program does not expose the others

## Options considered

### Compose secrets from `.env`

How it works: top-level `secrets:` with an `environment:` source, granted to the gateway service only; the settings also read `/run/secrets`.
For: C1, C2, one file (F1), nothing to run (F2), other containers get no key (F3). Against: every name needs a line in `.env`, and the service cannot be `read_only`.

### Compose secrets from one file per key

How it works: as above, with a mode-600 file per key.
For: works with `read_only`. Against: a second place for keys (F1), and the container's user must be able to read the owner's files.

### A secrets manager, such as Vault or Infisical

How it works: a service holds the keys and hands them out against a token.
Set aside: the token would lie on the Pi as `.env` does, and the service takes memory and care (F2).

## Decision

We will use Compose secrets read from `.env`, which stays readable by its owner only.

## Decision rationale

It meets C1 and C2 and gives F1, F2 and F3. The lines that `.env` needs are added by the setup script.

## Consequences

Whoever can read the owner's files or use Docker on the Pi can still read the keys. Docker keeps the secret files in the container's own storage on disk until the container is removed. The keys have a spending limit at the provider, which bounds the damage of a leak.

## Revisit when

- The gateway service should become `read_only`.
- More than one person administers the Pi.
