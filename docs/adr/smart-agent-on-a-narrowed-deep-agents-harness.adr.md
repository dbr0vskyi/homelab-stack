# Build the brain on Deep Agents with its harness narrowed

Beside: `docs/adr/brain-runs-background-tasks-itself.adr.md`

## Context

The brain, the home's larger agent, needs a loop of model and tool calls, a memory per conversation that survives a restart, a research sub-agent and limits, and what one message can cost has to be known. The key also serves the speaker's voice agent and has a small monthly spend limit, so one message must not be able to use it up. Deep Agents is given, and `docs/specs/brain-limits.spec.md` sets the limits of a message. Open is how much of the harness to keep.

## Current state

- The light agent runs a loop of its own on Anthropic's library (`src/homespeaker/agent.py`).
- `uv.lock` resolves `deepagents` 0.7.55, `langchain` 1.7.1 and `langchain-anthropic` 1.9.3 beside `pipecat-ai` 1.19.0, so one dependency set holds, as assumption A1 of `docs/adr/python-project-at-the-repository-root.adr.md` asked to check.
- The brain builds its agents with `create_deep_agent`, with the general-purpose sub-agent off and the library's file tools hidden (`src/homespeaker/brain/assistant.py`).
- Costs are worked out from prices held in the code (`docs/adr/journal-as-files-in-the-shared-data-folder.adr.md`), for both default models, cache prices included (`src/homespeaker/agent_evaluation.py`).
- The API has no limit on what a search adds to a request, its limit on a page leaves PDF files whole, and its token count endpoint refuses the web tools (`docs/research/deep-agents-and-claude-api-behaviour.rsrch.md`, F15 and F16).
- By default the harness moves a large result or message into a file and points the model to `read_file` (finding F17 of that note).

## Forces

- C1 (constraint): built with Deep Agents on a larger Claude model with the same key. Source: `docs/tasks/smart-agent.task.md`
- C2 (constraint): a question by voice gets tools that look things up and no other. Source: BRAIN-B17 (`docs/specs/brain.spec.md`)
- C3 (constraint): the last request that the limits allow answers from what the run has. Source: BLIM-B9 (`docs/specs/brain-limits.spec.md`)
- C4 (constraint): one message spends at most about 1 dollar as text and 0.30 by voice, requests under way included. Source: a direction of the agents that operate this run, for the sake of the API key's monthly spending limit, probably about 10 dollars and shared with the speaker's voice agent; stated in BLIM-B12 to BLIM-B20 (`docs/specs/brain-limits.spec.md`)
- F1: little code of our own, in one shape, that an owner learning Python can read
- F2: an upgrade of a library does not change what the agent may do without being seen
- F3: the harness's finished parts are used, not rebuilt
- F4: a simple question costs little

## Options considered

### Deep Agents as it comes

How it works: `create_deep_agent` with our tools and a researcher, every default kept.
Against: breaks C2, because file tools come with it (finding F6 of the research note), and every request pays for them (F4).

### Deep Agents for both agents, narrowed

How it works: `create_deep_agent` builds both; a harness profile turns the general-purpose sub-agent off and hides the file tools; a summarization middleware of the same name lowers the threshold; middleware of our own applies the limits.
For: one way of building (F1), summaries, sub-agents and caching kept (F3), no file tools to pay for (F4). Against: a tool a new version adds would reach the voice agent unless it is hidden too (F2).

### Deep Agents for text, LangChain's `create_agent` for voice

How it works: the text agent as above; the voice agent is built one layer down, with only the middleware it names.
For: nothing reaches the voice agent that was not put there (F2), no file tools there (F4). Against: two ways of building an agent to read and keep in step (F1).

## Decision

We will build both agents with `create_deep_agent`, narrowed, and fix these settings:

- The general-purpose sub-agent is off and the file tools are hidden from every agent; a test pins the tool names each agent is offered. Our instructions and tool descriptions stay short.
- The moving of large results and messages into files is turned off.
- Web search and page reading are declared with `allowed_callers` `["direct"]` and the page caps of BLIM-B18 and BLIM-B19.
- Every model request asks for `block_binding.prefix_mismatch_behavior` `drop_block`, allows the output of BLIM-B16 or BLIM-B17 and carries a cache marker with the 5-minute lifetime.
- Middleware of our own counts model requests, continuations and summaries included, counts what a request would send before it is sent, adds up what the run has spent, keeps enough of every limit for a closing request, and lets one request of a run be under way at a time.

## Decision rationale

| Force | How it is met |
|---|---|
| C1 | Deep Agents, the same key |
| C2 | the file tools are hidden, and a test pins the tool list |
| C3 | our own middleware sends the closing request; the library's call limit does not see every request (finding F14 of the research note) |
| C4 | the same middleware works out the most a request can cost before it is sent, one request at a time; the figures, 1.06 and 0.34 dollars, rest on A1 and A4 to A6 and do not hold when a PDF is read |
| F1 | one constructor; the middleware of our own is the added code |
| F2 | partly given up for F1; the version bound in `pyproject.toml` and the pinned tool list catch a change |
| F3 | kept |
| F4 | the file tools, more than half of the draft's first request, are offered to no agent (A7) |

## Consequences

The most one message can spend is 1.06 dollars as text and 0.34 by voice, by the way the limit works (BLIM-B12, BLIM-B13): a request that may use tools is sent only when, at the most it can cost, the closing requests after it still fit. The run then answers from what it has instead of ending with its money spent. The largest cases, at the prices of `docs/research/claude-sonnet-5-6-prices.rsrch.md`, all input written to the cache at 2.50 per million:

| | Researcher's request | Voice question's first request |
|---|---|---|
| Input tokens sent | 50,000 | 16,000 |
| Added by searches of 10,000 tokens (A4) | 4: 40,000 | 2: 20,000 |
| Added by page reads (BLIM-B18, BLIM-B19) | 3: 75,000 | 2: 5,000 |
| That input, dollars | 0.413 | 0.103 |
| Output (BLIM-B16, BLIM-B17) at 10 per million | 0.080 | 0.040 |
| Searches at 0.01 | 0.040 | 0.020 |
| Read again between its tool uses, at most | 0.11 | 0.03 |
| This request | 0.64 | 0.19 |
| Its closing request, everything above sent again and written anew | 0.47 | 0.14 |
| Together | 1.11, and the answering model's closing request | 0.33 |

With a researcher model dearer than Haiku, such as the one priced here, a first research request after a long chat can be a closing one, so that the 1.06 dollars hold.

A closing request keeps the tool list and forbids calls with `tool_choice` of type `none`. The thinking blocks stay valid, but the cache of the messages does not (finding F19 of the research note), so it is counted at the write price.

A request that uses tools 7 times makes up to 8 passes; each later one reads what came before from the cache at 0.10 per million and writes the output before it at 2.50 (finding F10 of the price note).

What questions cost, all input written to the cache:

- A simple one in a new conversation: about 0.01 dollars, about 0.02 with a tool of the home (A7).
- A researched one, two requests of 10,000 input tokens and a research task of 30,000 with 2 searches: about 0.19 dollars, with three such tasks about 0.42.
- Not the ordinary case, a long conversation of 35,000 input tokens a request: two requests without research cost about 0.20 dollars.

At the search size of A4, a voice question that searches twice and then asks for a tool of the home has spent about 0.09 dollars and is answered with that tool's result. A voice question gets 2 searches and 2 page reads, fewer than a research task, so that this holds. Research tasks' requests go one after another, so three tasks take longer, within the 300 seconds of BLIM-B7: three research requests under way could cost 3 × 0.64 = 1.92 dollars by themselves. An edited instructions file or an upgrade costs the earlier thinking of each conversation.

## Risks

- A new version adds a tool or a middleware to an agent. Limited by: `deepagents<0.8` in `pyproject.toml`. Noticed by: the test that pins the tool names.
- `drop_block` hides a mistake that changes the prefix on every request, which the provider warns of. Limited by: the only changes meant are edited instructions and upgrades. Noticed by: cache write tokens in the journal that do not fall after a conversation's first requests.
- Text from the web steers a text conversation into putting its content into a search or an address. Limited by: the voice agent holds nothing private, and web text is named as data (BRAIN-B14). Not limited: the answering model may write an address into a research task, and the researcher can open it, so what the address holds reaches that site. Noticed by: the searches in the trace (BREC-B6).
- A PDF that is read is not cut to the page limit: one of 500 kB adds about 125,000 tokens. With 3 of them in one research request a text message can cost up to about 2.10 dollars, and with 2 in one voice question up to about 1.10: the figures above, the PDFs' tokens beyond the page limit at the write price (0.75 and 0.61 dollars) and their reading again within the request (0.26 and 0.10). A larger PDF costs more. Limited by: 3 page reads (BLIM-B6), and the spending limit stops the next request. Noticed by: a journal entry above the largest cost.

## Assumptions

- A1: the provider bills a request's own tool uses as its documentation says, reading what came before from the cache. Checked in part: a real message whose research request searched twice and read 3 pages reported 61,549 input tokens, 27,673 of them read from the cache; the bill itself was not compared. If wrong: each use bills the whole request as input again, and one message up to about 3.80 dollars as text and 1.40 by voice.
- A2: a hidden tool is not missed, though a summary names a file with the older messages (finding F18 of the research note). Check: read what a fake model is sent after a summary. If wrong: a request is spent on a tool that is not there.
- A3: a summarized conversation is answered by the real API. Checked with a lowered threshold: three summaries in a row were answered, and words from before the first were still known.
- A4: one search adds at most 10,000 input tokens. Check: journal entries with searches. If wrong: each further 10,000 cost 0.025 dollars.
- A5: the count made before a request, without the web tools' definitions, is within a few thousand tokens of the bill. Check: one request's count and bill. If wrong: each further 4,000 cost 0.01 dollars.
- A6: a request that fails, is retried or times out is not billed. Check: the Console's usage against the journal. If wrong: each of up to 2 retries can cost as much as its request, uncounted.
- A7: with the file tools hidden a first request is about 1,500 tokens as text and 800 by voice: the draft's, measured without the API, is 14,181 and 11,621 characters, 8,642 of them the file tools. Check: count one with the token count endpoint. If wrong: each further 4,000 tokens add 0.01 dollars to a simple question.

## Revisit when

A text message's journal entry adds up to more than 1.06 dollars.
A voice question's journal entry adds up to more than 0.34 dollars.
The version bound of `deepagents` in `pyproject.toml` is raised.
