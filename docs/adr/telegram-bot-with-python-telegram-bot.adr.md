# Build the Telegram bot with python-telegram-bot, asking for messages

## Context

The home's agent needs a way to reach its people outside the home, and they need one to reach it. The owner chose a Telegram bot. Later steps add buttons for confirmations and deliveries of research results.

## Current state

`src/homespeaker/agent.py` answers one question per call. The voice gateway accepts no connection from the network (GATE-B3). No program of the repository talks to Telegram.

## Forces

- C1 (constraint): no public port. Source: `CLAUDE.md`, rule on remote access
- C2 (constraint): the token appears in no log. Source: CFG-B5
- F1: retries, back-off and Telegram's rate limits are handled by tested code
- F2: buttons and other kinds of messages are ready for the next steps
- F3: few dependencies
- F4: readable for someone who learns Python

## Options considered

### python-telegram-bot, long polling

How it works: the library asks Telegram for messages with requests that stay open, and calls a handler for each.
For: C1, F1, F2, well documented and typed (F4). Against: one more dependency, and `httpx` with it (F3).

### Requests written by hand

How it works: about 100 lines around `getUpdates` and `sendMessage`.
For: F3. Against: retries, limits and, later, buttons are ours to write and test (F1, F2).

### A webhook

How it works: Telegram sends each message to an address of ours.
Set aside: breaks C1.

## Decision

We will use python-telegram-bot with long polling.

## Decision rationale

C1 is met by polling and C2 by `redaction.redacted_logs`, since the library's address holds the token. F1, F2 and F4 outweigh F3: the library brings only `httpx`.

## Consequences

Only one program can poll with a token: a second one, such as `--list-accounts` beside a running bot, gets an error. A message arrives with no delay, as the request stays open.

## Risks

- A log line of the library shows the token. Limited by: `redacted_logs`, which masks every line. Noticed by: the test of TGB-AC11

## Assumptions

- A1: Telegram stays reachable from the Pi. Check: the bot's log. If wrong: no chat and no alerts

## Revisit when

- A message kind that is needed is missing from the library.
