# Keep the traces on the Pi in Arize Phoenix, in place of Langfuse

Beside: `docs/adr/phoenix-reads-its-keys-from-secret-files.adr.md`
Beside: `docs/adr/gateway-bounds-its-own-memory.adr.md`

## Context

Each question the agent answers can be sent as a trace to Langfuse, a service on the internet, and nobody has set its keys. The owner decided that traces stay at home, on the Pi that also runs the speaker and Tempergraph (`docs/tasks/phoenix-tracing.task.md`). The tool that keeps them, and how its memory is held down on a Pi that does not enforce a limit, have to be settled before the service is written.

## Current state

A trace is built from a turn's record and sent to Langfuse over OpenTelemetry's HTTP protocol when both Langfuse keys are set (`src/homespeaker/tracing.py`, lines 35 to 76; AGT-B15, AGT-B18). `ask`, the evaluation, the gateway, the Telegram bot and `voice-check` call the one function that sends it (`src/homespeaker/cli.py`, line 87; `src/homespeaker/agent_evaluation.py`, lines 43 to 45; `src/homespeaker/gateway/turn.py`, lines 207 to 215; `src/homespeaker/telegram/brain.py`, lines 59 to 62; `src/homespeaker/voice/check.py`, line 102). The stack has no service that keeps traces (`docker-compose.yml`). The journal keeps each question's tokens and failure and no words (JRN-B1 to JRN-B3). The Pi boots with `cgroup_disable=memory`, so a declared memory limit is not held (`docs/adr/gateway-bounds-its-own-memory.adr.md`). What Phoenix 23.2.0 bounds, keeps and prices by itself is in `docs/research/phoenix-limits-keys-and-cost.rsrch.md`.

## Forces

- C1 (constraint): traces stay on the Pi, not with a service outside the home. Source: the owner, as `docs/tasks/phoenix-tracing.task.md` records it
- C2 (constraint): the service declares a memory limit of 1 GB, and the tool's own settings bound what it holds in memory where it has such settings. Source: `docs/tasks/phoenix-tracing.task.md`, criterion 8
- F1: few services and little memory on a Pi that runs the speaker and Tempergraph
- F2: the owner sees each turn's calls, times and cost
- F3: the programs keep sending OpenTelemetry over HTTP, so little code changes
- F4: little to keep up: updates, data, keys and backups

## Options considered

### Arize Phoenix in the stack

How it works: one container with its data in SQLite takes OpenTelemetry over HTTP, shows each turn and works out a model call's cost from the model's name and tokens.
For: C1, C2 as far as its settings reach, one service that idles at about 480 MB (F1), F2, the protocol the programs speak (F3). Against: a service, a database and its keys to keep (F4).

### Langfuse in the stack

How it works: Langfuse is run on the Pi and the programs keep sending to its address.
For: C1, F2, and the code that exists (F3). Against: it needs six services, ClickHouse among them (F1, F4).

### Langfuse on the internet, as now

How it works: nothing changes but that the owner sets the keys.
Set aside: it breaks C1.

### No tracing tool

How it works: tracing is removed, and the journal and the logs are what the owner reads.
For: C1, nothing to run or to keep (F1, F4). Against: no calls, no times and no words of a turn (F2), and code to remove (F3).

## Decision

We will keep the traces in Arize Phoenix 23.2.0, run by the stack as one container, in place of Langfuse. Its memory is held down by its own settings, with at most 2,000 spans waiting to be written, no MCP server and no sandbox, beside a declared limit of 1 GB.

## Decision rationale

C1 is met: the data is on the Pi. C2 is met as far as Phoenix has settings, and what has none is listed below. F1 is met by one service, against six for Langfuse; a journal alone would need none, and is given up for F2, which it cannot give. F3 is met: the programs send the same protocol with other attribute names. F4 is given up in part: there is one more service, one more volume and three keys.

## Consequences

`PHOENIX_URL` and `PHOENIX_API_KEY` take the place of the three Langfuse settings (CFG-B2). The service is stated in `docs/specs/trace-store.spec.md`, and what a trace holds and how it is sent in `docs/specs/text-agent.spec.md`. A trace is deleted at a weekly run, so it can be kept for up to a week longer than its 30 days (F3 of the research note).

Left unbounded in memory, or not known to be bounded (F5 and F6 of the research note):

- the body of a request with traces, also after decompression, which is read whole into memory;
- the bytes of the spans that wait, as the bound counts spans, and one accepted request can pass it;
- what the web pages' queries, the weekly deletion and Phoenix's in-memory caches take.

## Risks

- What is unbounded takes memory that the speaker or Tempergraph needs. Limited by: a home sends few and small traces, and the service can be stopped alone. Noticed by: the Pi's memory metrics of the monitoring profile.
- On a Docker Engine older than 28.0.0, hosts on the local network reach a port published on the Pi's loopback address. Limited by: Phoenix asks for a login or a key. Noticed by: the version that `docker version` prints on the Pi.
- The database's files stay at their largest size after traces are deleted, as SQLite reuses freed pages in place. Limited by: the bound on stored data. Noticed by: the size of the volume.

## Assumptions

- A1: a span is about 50 KiB at most, as Phoenix estimates, so 2,000 waiting spans stay near 100 MB. Check: watch Phoenix's memory during an evaluation. If wrong: the bound is lowered.
- A2: Phoenix stays within 1 GB on the Pi's processor, having idled at about 480 MB on a test machine (`docs/tasks/phoenix-tracing.task.md`). Check: the Pi's metrics after a week of use. If wrong: less memory is left for Tempergraph, or another tool is needed.

## Revisit when

- Phoenix is killed or restarted for lack of memory on the Pi.
- A Phoenix release has a setting that bounds the size of a request or the memory of its queries.
- The Pi boots without `cgroup_disable=memory`.
