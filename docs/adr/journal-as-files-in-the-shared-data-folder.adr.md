# Keep the journal as monthly files in the shared data folder

## Context

The Telegram bot tells about errors and spending, also of spoken questions, which another process answers: the voice gateway.

## Current state

A turn's tokens and failure are in `src/homespeaker/records.py` and go to Phoenix, an optional service on the Pi, when `PHOENIX_API_KEY` is set (AGT-B15). A failure is also one log line. Nothing that always runs on the Pi keeps either in a form a program can read. The gateway keeps its models and the tram timetable in the volume `homelab_gateway_data` (GATE-B19).

## Forces

- C1 (constraint): a question is never delayed or broken by it. Source: the gateway's maintainer, for this task
- C2 (constraint): no words, accounts or names in it. Source: TURN-B20 and the owner's privacy rule
- F1: works without another service
- F2: two processes write at the same time
- F3: later features can query it

## Options considered

### One file of JSON lines per month

How it works: each process appends one line per question to `journal/<year>-<month>.jsonl` in the data folder.
For: F1, one append per line, under a lock on the file (`flock`), is safe for two writers (F2), readable with any tool. Against: queries read a whole month (F3).

### The stack's Postgres

How it works: a table of questions.
For: F2, F3. Against: the gateway would need the database, its password and a driver, and nothing of `homespeaker` uses it yet (F1).

### Langfuse or Claude's usage reports

How it works: the bot asks the provider for errors and costs.
For: nothing to store. Against: Langfuse is optional, and usage reports need an administrator's key (F1).

## Decision

We will keep one file of JSON lines per month in the data folder that both services mount.

## Decision rationale

It meets C1, since writing happens in a thread and an error is only logged, and C2, since an entry has no field for words. F1 and F2 are met. F3 is given up for now: a month is a few hundred lines.

## Consequences

The bot and the gateway share a volume, and with it the tram timetable. The cost is worked out from the prices in the code, so a model without one there is not counted.

## Risks

- A runaway program fills the disk. Limited by: 5 MB per file and 3 months. Noticed by: the warning in the log

## Assumptions

- A1: the prices in the code are current. Check: the Claude Console's costs. If wrong: an alert comes early or late

## Revisit when

- The assistant's memory brings Postgres into `homespeaker`.
