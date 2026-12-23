# Run background tasks as runs of the brain's own

Beside: `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md`

## Context

A chat is to hand long work to the background and go on talking (`docs/specs/brain-tasks.spec.md`). Deep Agents, which the brain is built on, has asynchronous sub-agents for this, so it has to be decided whether they do the work or the brain does it itself.

## Current state

- The brain builds its agents with `create_deep_agent`, and its one sub-agent, the researcher, runs inside its message's run (`src/homespeaker/brain/assistant.py`).
- Each message is a run of its own, an asyncio task of the service, which waits for its place, asks the agent and ends in one method that makes its journal entry, trace and late message (`src/homespeaker/brain/service.py`).
- Each run gets limits and a record of calls of its own (`src/homespeaker/brain/limits.py`, `src/homespeaker/brain/recorder.py`).
- Asynchronous sub-agents start their work on an Agent Protocol server, and in a process without one a call fails (`docs/research/deep-agents-and-claude-api-behaviour.rsrch.md`, F20 to F22).
- The project locks `deepagents` 0.7.55 and no `langgraph-api` (`uv.lock`).
- The service takes messages over its Unix socket only, with no port listening (BSVC-B3).

## Forces

- C1 (constraint): the `brain` service listens on no port and publishes none. Source: BSVC-B3 (`docs/specs/brain-service.spec.md`)
- C2 (constraint): each task has limits of its own, its cost is journalled once, it is a trace of its own, and a stop tells its chat. Source: criteria 8, 9 and 12 of `docs/tasks/background-tasks.task.md`
- F1: little code of our own, that an owner learning Python can read
- F2: the harness's finished parts are used, not rebuilt
- F3: the memory the Pi has to give

## Options considered

### Asynchronous sub-agents with no server

How it works: an `AsyncSubAgent` with no `url`, as the documentation shows for graphs of one deployment.
Against: breaks C2: with no LangGraph API server in the process no task starts (F22 of the research note).

### Asynchronous sub-agents on an Agent Protocol server

How it works: a LangGraph API server hosts the brain's graphs, or a further service of the stack speaks the protocol, and the text model gets the five tools of the harness.
For: starting, checking and cancelling a task are the harness's own tools (F2), with less code to write for them (F1). Against: a server to add, which has to listen (C1, assumption A1) and takes memory of the Pi (F3); the limits, journal, trace, outbox and notice at a stop would have to work inside its runs (F1).

### The brain's own runs

How it works: the service runs each background task as a run built like a message's, with limits, a record of calls and a trace of its own, and offers the text model tools of its own to start, list and cancel tasks.
For: one process and no port (C1, F3); limits, journal, trace and stop are handled where a message's already are (C2). Against: keeping, listing and cancelling tasks is our code (F1, F2).

## Decision

We will run each background task as a run of the brain's own, in the service's process, and not use Deep Agents' asynchronous sub-agents.

## Decision rationale

| Force | How it is met |
|---|---|
| C1 | no server is added and nothing listens |
| C2 | a task's run is built and ended like a message's, with limits, records and a stop of its own |
| F1 | partly given up: the tools and the list of tasks are ours, but no second service has to be read or run |
| F2 | given up for starting and cancelling; the graph and the researcher stay the harness's |
| F3 | met: one process |

## Consequences

The tasks share the service's process: they end when it stops, and what must survive that, so that a chat can be told and a task's cost counted, is kept by the brain. A running task takes no further instructions, which the harness's `update_async_task` would give. The service's memory grows with the tasks at work, which the limit of `docker-compose.yml` has to cover (BSVC-B2).

## Risks

- A task started from inside a tool call takes over the context of the run that started it, so that run's callbacks could record the task's calls too. Limited by: a task's run is started in a context of its own, with limits and a record of its own. Noticed by: a test or a journal in which the starting message's reply or entry holds a task's calls.

## Assumptions

- A1: an Agent Protocol server for the brain would have to listen on a port. Check: whether the LangGraph API server can serve on a Unix socket alone. If wrong: C1 does not speak against that option, and it is weighed on F1 to F3.
- A2: the sources read describe the locked versions; no asynchronous sub-agent was run. Check: start one with no `url` in the brain's environment. If wrong: the harness's tools could serve, and the brain's own code for tasks would not be needed.

## Revisit when

The version bound of `deepagents` in `pyproject.toml` is raised.
`uv.lock` holds a package named `langgraph-api`.
