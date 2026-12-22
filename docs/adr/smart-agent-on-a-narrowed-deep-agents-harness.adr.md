# Build the brain on Deep Agents with its harness narrowed

## Context

The brain, the home's larger agent, needs a loop of model and tool calls, a memory per conversation that survives a restart, a research sub-agent and limits, and what one message can cost has to be known. Deep Agents is given. Open is how much of its harness to keep, and what the limits then allow to be spent.

## Current state

- The light agent runs a loop of its own on Anthropic's library (`src/homespeaker/agent.py`).
- `uv.lock` resolves `deepagents` 0.7.55, `langchain` 1.7.1 and `langchain-anthropic` 1.9.3 beside `pipecat-ai` 1.19.0, so one dependency set holds, as assumption A1 of `docs/adr/python-project-at-the-repository-root.adr.md` asked to check.
- A draft builds the agents for text and for voice with `create_deep_agent`, turns the general-purpose sub-agent off and leaves the library's file tools in both (`src/homespeaker/brain/assistant.py`, lines 70-73 and 199-229).
- Costs are worked out from prices held in the code (`docs/adr/journal-as-files-in-the-shared-data-folder.adr.md`), for one model (`src/homespeaker/agent_evaluation.py`).

## Forces

- C1 (constraint): built with Deep Agents on a larger Claude model with the same key. Source: `docs/tasks/smart-agent.task.md`
- C2 (constraint): a question by voice gets tools that look things up and no other. Source: BRAIN-B17 (`docs/specs/brain.spec.md`)
- C3 (constraint): a run that passes a limit ends as a whole. Source: BLIM-B9 (`docs/specs/brain-limits.spec.md`)
- F1: little code of our own, in one shape, that an owner learning Python can read
- F2: a low, known most that one message can cost
- F3: an upgrade of a library does not change what the agent may do without being seen
- F4: the harness's finished parts are used, not rebuilt

## Options considered

### Deep Agents as it comes

How it works: `create_deep_agent` with our tools and a researcher, every default kept.
Against: breaks C2, because file tools come with it (`docs/research/deep-agents-and-claude-api-behaviour.rsrch.md`, F6).

### Deep Agents for both agents, narrowed

How it works: `create_deep_agent` builds both; a harness profile turns the general-purpose sub-agent off and hides the file tools; a summarization middleware of our own name-for-name lowers the threshold; middleware of our own counts model requests and ends a run at any limit.
For: one way of building (F1), summaries, sub-agents and caching kept (F4). Against: a tool a new version adds would reach the voice agent unless it is hidden too (F3).

### Deep Agents for text, LangChain's `create_agent` for voice

How it works: the text agent as above; the voice agent is built one layer down, with only the middleware it names.
For: nothing reaches the voice agent that was not put there (F3). Against: two ways of building an agent to read and to keep in step (F1).

## Decision

We will build both agents with `create_deep_agent`, narrowed, and fix these settings:

- The general-purpose sub-agent is off and the file tools are hidden from every agent; a test pins the tool names each agent is offered.
- Web search and page reading are declared with `allowed_callers` `["direct"]`.
- Every model request asks for `block_binding.prefix_mismatch_behavior` `drop_block`, asks for at most 16,000 output tokens and caches with the 5-minute lifetime.
- The limits are counted on model requests, continuations and summaries included, by middleware of our own.

## Decision rationale

| Force | How it is met |
|---|---|
| C1 | Deep Agents, the same key |
| C2 | the file tools are hidden, and a test pins the tool list |
| C3 | our own middleware ends the run; the library's call limit does not see every request (research note, F14) |
| F1 | one constructor; the middleware of our own is the added code |
| F2 | request count, output cap and cache lifetime bound the figure below; the input of a request stays bounded only by the model's context window, a cost given up to keep limits the task names |
| F3 | partly given up for F1; the version bound in `pyproject.toml` and the pinned tool list catch a change |
| F4 | kept |

## Consequences

The most that the limits allow, at the prices of `docs/research/claude-sonnet-5-6-prices.rsrch.md`, with every request reading a full context window of 1,000,000 tokens at the cache write price (2.50 dollars per million) and writing 16,000 output tokens (10 dollars per million):

| | One text message | One voice question |
|---|---|---|
| Model requests (BLIM-B1 to BLIM-B4) | 12 + 3 × 6 = 30 | 5 |
| Input | 30 × 2.50 = 75.00 | 5 × 2.50 = 12.50 |
| Output | 30 × 0.16 = 4.80 | 5 × 0.16 = 0.80 |
| Web searches, 0.01 each (BLIM-B5) | 3 × 4 = 12: 0.12 | 4: 0.04 |
| Most, in dollars | 79.92 | 13.34 |

For scale, an answer of two requests that each cache 35,000 input tokens and write 1,000 output tokens costs about 0.20 dollars. The ceiling is high because the limits bound requests, not their length. An edited instructions file or an upgrade costs the earlier thinking of each conversation.

## Risks

- A new version adds a tool or a middleware to an agent. Limited by: `deepagents<0.8` in `pyproject.toml`. Noticed by: the test that pins the tool names.
- `drop_block` hides a mistake that changes the prefix on every request, which the provider warns of. Limited by: the only changes meant are edited instructions and upgrades. Noticed by: cache write tokens in the journal that do not fall after a conversation's first requests.
- Text from the web steers a text conversation into putting its content into a search. Limited by: the voice agent holds nothing private, pages are read only at addresses already present, and web text is named as data (BRAIN-B14). Noticed by: the searches in the trace (BREC-B6).

## Assumptions

- A1: a request is billed for at most one context window of input, also when the provider runs web tools inside it. Check: compare the billed input of a request that searched with what it read. If wrong: each web tool use may read the context once more, at most 52.50 dollars more for a text message and 17.50 for a voice question.
- A2: a tool hidden by the profile is not missed: no instruction of the harness makes the model call it. Check: read what a fake model is sent. If wrong: a request is spent on a tool that is not there.
- A3: a conversation that was summarized is answered by the real API. Check: a manual run with a key past the summarization threshold. If wrong: long conversations fail or lose their summary.

## Revisit when

A message's journal entry adds up to more than 2 dollars.
The version bound of `deepagents` in `pyproject.toml` is raised.
