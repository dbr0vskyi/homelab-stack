# Build the brain on Deep Agents with its harness narrowed

## Context

The brain, the home's larger agent, needs a loop of model and tool calls, a memory per conversation that survives a restart, a research sub-agent and limits, and what one message can cost has to be known. The key also serves the speaker's voice agent and has a small monthly spend limit, so one message must not be able to use it up. Deep Agents is given. Open is how much of its harness to keep, and how the limits bound what a message spends.

## Current state

- The light agent runs a loop of its own on Anthropic's library (`src/homespeaker/agent.py`).
- `uv.lock` resolves `deepagents` 0.7.55, `langchain` 1.7.1 and `langchain-anthropic` 1.9.3 beside `pipecat-ai` 1.19.0, so one dependency set holds, as assumption A1 of `docs/adr/python-project-at-the-repository-root.adr.md` asked to check.
- A draft builds the agents for text and for voice with `create_deep_agent`, turns the general-purpose sub-agent off and leaves the library's file tools in both (`src/homespeaker/brain/assistant.py`, lines 70-73 and 199-229).
- Costs are worked out from prices held in the code (`docs/adr/journal-as-files-in-the-shared-data-folder.adr.md`), for one model (`src/homespeaker/agent_evaluation.py`).
- The API has no limit on what a search adds to a request, its limit on a page leaves PDF files whole, and its token count endpoint refuses the web tools (`docs/research/deep-agents-and-claude-api-behaviour.rsrch.md`, F15 and F16).

## Forces

- C1 (constraint): built with Deep Agents on a larger Claude model with the same key. Source: `docs/tasks/smart-agent.task.md`
- C2 (constraint): a question by voice gets tools that look things up and no other. Source: BRAIN-B17 (`docs/specs/brain.spec.md`)
- C3 (constraint): a run that passes a limit ends as a whole. Source: BLIM-B9 (`docs/specs/brain-limits.spec.md`)
- C4 (constraint): one message spends at most about 1 dollar as text and 0.30 by voice, requests under way included. Source: a person's review of the task, stated in BLIM-B12 to BLIM-B20 (`docs/specs/brain-limits.spec.md`)
- F1: little code of our own, in one shape, that an owner learning Python can read
- F2: an ordinary researched answer is not cut off by a limit
- F3: an upgrade of a library does not change what the agent may do without being seen
- F4: the harness's finished parts are used, not rebuilt
- F5: research tasks that work at the same time answer sooner

## Options considered

### Deep Agents as it comes

How it works: `create_deep_agent` with our tools and a researcher, every default kept.
Against: breaks C2, because file tools come with it (`docs/research/deep-agents-and-claude-api-behaviour.rsrch.md`, F6).

### Deep Agents for both agents, narrowed

How it works: `create_deep_agent` builds both; a harness profile turns the general-purpose sub-agent off and hides the file tools; a summarization middleware of our own name-for-name lowers the threshold; middleware of our own applies the limits.
For: one way of building (F1), summaries, sub-agents and caching kept (F4). Against: a tool a new version adds would reach the voice agent unless it is hidden too (F3).

### Deep Agents for text, LangChain's `create_agent` for voice

How it works: the text agent as above; the voice agent is built one layer down, with only the middleware it names.
For: nothing reaches the voice agent that was not put there (F3). Against: two ways of building an agent to read and to keep in step (F1).

## Decision

We will build both agents with `create_deep_agent`, narrowed, and fix these settings:

- The general-purpose sub-agent is off and the file tools are hidden from every agent; a test pins the tool names each agent is offered.
- Web search and page reading are declared with `allowed_callers` `["direct"]` and the page caps of BLIM-B18 and BLIM-B19.
- Every model request asks for `block_binding.prefix_mismatch_behavior` `drop_block`, allows the output of BLIM-B16 or BLIM-B17 and caches with the 5-minute lifetime.
- Middleware of our own counts model requests, continuations and summaries included, counts what a request would send before it is sent, adds up what the run has spent, lets one request of a run be under way at a time and ends a run at any limit.

## Decision rationale

| Force | How it is met |
|---|---|
| C1 | Deep Agents, the same key |
| C2 | the file tools are hidden, and a test pins the tool list |
| C3 | our own middleware ends the run; the library's call limit does not see every request (research note, F14) |
| C4 | the same middleware, the bounds of a request and one request at a time; the figure rests on A1 and A4 to A6 and does not hold when a PDF is read |
| F1 | one constructor; the middleware of our own is the added code |
| F2 | met, see the estimate under Consequences |
| F3 | partly given up for F1; the version bound in `pyproject.toml` and the pinned tool list catch a change |
| F4 | kept |
| F5 | given up for C4: three research requests under way could cost 3 × 0.38 = 1.15 dollars by themselves |

## Consequences

The most one message can spend is its spending limit and one request more. At the prices of `docs/research/claude-sonnet-5-6-prices.rsrch.md`, with all input at the cache write price:

| | Text message | Voice question |
|---|---|---|
| Spending limit (BLIM-B12, BLIM-B13), dollars | 0.60 | 0.06 |
| Largest request, input tokens sent (BLIM-B14, BLIM-B15) | 50,000 | 16,000 |
| Added by 4 searches of 10,000 tokens (A4) | 40,000 | 40,000 |
| Added by 3 page reads (BLIM-B18, BLIM-B19) | 15,000 | 7,500 |
| That input at 2.50 per million, dollars | 0.263 | 0.159 |
| Output (BLIM-B16, BLIM-B17) at 10 per million | 0.080 | 0.040 |
| 4 searches (BLIM-B5) at 0.01 | 0.040 | 0.040 |
| Most: the limit and one such request | 0.98 | 0.30 |

The figure rests on the held prices, on one request of a run at a time (BLIM-B20), on no PDF being read and on A1 and A4 to A6. The limits on requests, tasks and time (BLIM-B1 to BLIM-B8) stand beside it.

An ordinary researched answer fits: two requests of the answering model (10,000 input and 1,000 output tokens each) and one research task (30,000 input, 2,000 output, 2 searches) cost about 0.19 dollars, and with three such tasks about 0.42. A voice question is answered in the request that searches, or in two when a tool of the home comes first; one whose model searches and then asks for a tool ends at the limit. Research tasks' requests go one after another, so three tasks take longer, within the 300 seconds of BLIM-B7. An edited instructions file or an upgrade costs the earlier thinking of each conversation.

## Risks

- A new version adds a tool or a middleware to an agent. Limited by: `deepagents<0.8` in `pyproject.toml`. Noticed by: the test that pins the tool names.
- `drop_block` hides a mistake that changes the prefix on every request, which the provider warns of. Limited by: the only changes meant are edited instructions and upgrades. Noticed by: cache write tokens in the journal that do not fall after a conversation's first requests.
- Text from the web steers a text conversation into putting its content into a search. Limited by: the voice agent holds nothing private, pages are read only at addresses already present, and web text is named as data (BRAIN-B14). Noticed by: the searches in the trace (BREC-B6).
- A PDF that is read is not cut: one of 500 kB adds about 125,000 tokens, 0.31 dollars, to a request. Limited by: 3 page reads (BLIM-B6), and the spending limit stops the next request. Noticed by: a journal entry above 1 dollar as text or 0.30 by voice.

## Assumptions

- A1: the provider bills what the web tools add to a request once, or reads it again at the cache-read price, and not the whole request at the input price for each use. Check: compare the billed input of a request that searched with what it read. If wrong: a request with 4 searches and 3 page reads is billed up to 8 times its input, and one message up to about 2.80 dollars as text and 1.40 by voice.
- A2: a tool hidden by the profile is not missed: no instruction of the harness makes the model call it. Check: read what a fake model is sent. If wrong: a request is spent on a tool that is not there.
- A3: a conversation that was summarized is answered by the real API. Check: a manual run with a key past the summarization threshold. If wrong: long conversations fail or lose their summary.
- A4: one search adds at most 10,000 input tokens. Check: the input counts of journal entries with searches. If wrong: each further 10,000 tokens cost 0.025 dollars.
- A5: the count made before a request is sent, without the web tools' definitions, is within a few thousand tokens of what is billed. Check: compare the counted and the billed input of one request. If wrong: each further 4,000 tokens cost 0.01 dollars.
- A6: a request that fails, is retried or times out is not billed. Check: the Console's usage against the journal. If wrong: each of the up to 2 retries of a request can cost as much as the request, uncounted.

## Revisit when

A text message's journal entry adds up to more than 1 dollar.
A voice question's journal entry adds up to more than 0.30 dollars.
The version bound of `deepagents` in `pyproject.toml` is raised.
