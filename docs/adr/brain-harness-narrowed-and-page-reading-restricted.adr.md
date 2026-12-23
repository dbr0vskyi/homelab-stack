# Build the brain on Deep Agents, its harness and its page reading narrowed

Beside: `docs/adr/brain-runs-background-tasks-itself.adr.md`

## Context

The brain, the home's larger agent, needs a loop of model and tool calls, a memory per conversation that survives a restart, a research sub-agent and limits, and what one message can cost has to be known: its key also serves the voice agent and has a small monthly spend limit. Deep Agents is given, and `docs/specs/brain-limits.spec.md` sets the limits of a message. Open is how much of the harness to keep, and how to stop a web page that steers a model from having words of a conversation put into an address and opened. This record replaces [`docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md`](smart-agent-on-a-narrowed-deep-agents-harness.adr.md), whose settings are restated here.

## Current state

- The light agent runs a loop of its own on Anthropic's library (`src/homespeaker/agent.py`).
- `uv.lock` holds `deepagents` 0.7.55, `langchain` 1.7.1 and `langchain-anthropic` 1.9.3 beside `pipecat-ai` 1.19.0, so the gateway and the brain share one dependency set.
- The brain builds its agents with `create_deep_agent`, the general-purpose sub-agent off, the file tools hidden and a long chat summarized from 30,000 tokens (`src/homespeaker/brain/assistant.py`), where the library waits for 85 percent of the context window (`docs/research/deep-agents-and-claude-api-behaviour.rsrch.md`, F3).
- By default the harness moves a large result or message into a file and points the model to `read_file` (`docs/research/deep-agents-and-claude-api-behaviour.rsrch.md`, F17).
- Costs are worked out from prices held in the code, for both default models, cache prices included (`src/homespeaker/agent_evaluation.py`).
- Before this decision, page reading was declared with nothing about addresses (`src/homespeaker/brain/assistant.py`), so it opened an address of any user message, a research task's text included (`docs/research/deep-agents-and-claude-api-behaviour.rsrch.md`, F24).
- The API can refuse the addresses of user messages or keep page reading to named hosts, and the library passes both settings on (`docs/research/deep-agents-and-claude-api-behaviour.rsrch.md`, F26 to F28).
- The API has no limit on what a search adds, leaves PDF files whole and refuses to count tokens with the web tools (`docs/research/deep-agents-and-claude-api-behaviour.rsrch.md`, F15 and F16).

## Forces

- C1 (constraint): built with Deep Agents on a larger Claude model with the same key. Source: `docs/tasks/smart-agent.task.md`
- C2 (constraint): a question by voice gets tools that look things up and no other. Source: BRAIN-B17 (`docs/specs/brain.spec.md`)
- C3 (constraint): the last request that the limits allow answers from what the run has. Source: BLIM-B9 (`docs/specs/brain-limits.spec.md`)
- C4 (constraint): one message spends at most about 1 dollar as text and 0.30 by voice, requests under way included. Source: BLIM-B12 to BLIM-B20 (`docs/specs/brain-limits.spec.md`), set for the key's monthly spend limit, probably about 10 dollars
- C5 (constraint): once a model was sent text of the web, page reading opens no address that only its task or a user message holds, save at a host the person wrote. Source: `docs/tasks/safe-addresses-and-client-limit.task.md`
- F1: little code of our own, in one shape, that an owner learning Python can read
- F2: an upgrade of a library does not change what the agent may do without being seen
- F3: the harness's finished parts are used, not rebuilt
- F4: a simple question costs little
- F5: a page at an address that the person sent stays readable

## Options considered

### Deep Agents narrowed, page reading restricted at the API

How it works: `create_deep_agent` builds both agents; a harness profile turns the general-purpose sub-agent off and hides the file tools, a summarization middleware of the same name lowers the threshold, middleware of our own applies the limits, and the declaration of page reading is chosen for each research task and voice question.
For: one way of building (F1), summaries, sub-agents and caching kept (F3), no file tools to pay for (F4), the API itself holds C5, the person's hosts stay open (F5). Against: a tool that a new version adds would reach the voice agent unless it is hidden too (F2).

### The same, page reading bound by instructions only

How it works: the researcher is told to read only an address that a search or the task gave.
Breaks C5: a model that obeys a page need not obey that instruction.

### The same, with a page reading tool of our own

How it works: the brain fetches pages itself and checks each address first.
For: every rule on an address is ours (F5). Against: fetching, reading and cutting pages become our code (F1, F3), and every site read learns the home's network address.

### Deep Agents as it comes

How it works: `create_deep_agent` with our tools and a researcher, every default kept.
Breaks C2: file tools come with it, and every request pays for them.

### Deep Agents for text, LangChain's `create_agent` for voice

How it works: the voice agent is built one layer down, with only the middleware it names.
For: nothing reaches the voice agent that was not put there (F2), no file tools there (F4). Against: two ways of building an agent to keep in step (F1).

## Decision

We will build both agents with `create_deep_agent`, narrowed, and restrict page reading at the API:

- The general-purpose sub-agent is off and the file tools are hidden from every agent; a test pins the tool names each agent is offered. Our instructions and tool descriptions stay short.
- The moving of large results and messages into files is turned off.
- Web search and page reading are declared with `allowed_callers` `["direct"]` and the page caps of BLIM-B18 and BLIM-B19.
- Page reading is declared with `url_sources` or `allowed_domains` as `docs/specs/brain-web-addresses.spec.md` says. A filter of our own would have to know every form that the API reads.
- Every model request asks for `block_binding.prefix_mismatch_behavior` `drop_block`, allows the output of BLIM-B16 or BLIM-B17 and carries a cache marker with the 5-minute lifetime.
- Middleware of our own counts model requests, continuations and summaries included, counts what a request would send before it is sent, adds up what the run has spent, keeps enough of every limit for a closing request, and lets one request of a run be under way at a time.

## Decision rationale

| Force | How it is met |
|---|---|
| C1 | Deep Agents, the same key |
| C2 | the file tools are hidden, and a test pins the tool list |
| C3 | our own middleware sends the closing request; the library's call limit does not see every request (F14 of the research note) |
| C4 | the middleware works out the most a request can cost before it is sent, one request at a time; 1.06 and 0.34 dollars rest on A1 and A4 to A6, and do not hold with a PDF read |
| C5 | the API refuses the addresses of user messages, or keeps page reading to the person's hosts |
| F1 | one constructor; the middleware and the choice of the declaration are the added code |
| F2 | partly given up for F1; the version bound in `pyproject.toml` and the pinned tool list catch a change |
| F3 | kept |
| F4 | the file tools, more than half of a first request with them, are offered to no agent (A7) |
| F5 | met for a research task that names the host, given up by voice |

## Consequences

A message spends at most 1.06 dollars as text and 0.34 by voice (BLIM-B12, BLIM-B13): a request that may use tools is sent only when, at the most it can cost, the closing requests after it still fit, so a run answers from what it has instead of ending with its money spent. At the prices of `docs/research/claude-sonnet-5-6-prices.rsrch.md`, a research request costs at most 0.64 dollars (50,000 input tokens, 4 searches, 3 page reads) and its closing request 0.47; a voice question's first request (16,000 tokens, 2 searches, 2 page reads) 0.19 and its closing request 0.14. With a researcher model dearer than Haiku, a first research request after a long chat can be a closing one.

A closing request keeps the tool list, forbids calls with `tool_choice` `none` and is counted at the cache write price (F19 of the research note). Within a request each further use of a tool reads what came before from the cache (F10 of the price note). A voice question gets fewer searches and page reads than a research task, so that after two searches it can still use a tool of the home. Research requests go one after another, as three at once could cost 1.92 dollars, so three tasks take longer, within BLIM-B7. An edited instructions file or an upgrade costs each conversation its earlier thinking. A simple question costs about 0.01 dollars, a researched one about 0.19, and two requests of a long chat without research about 0.20.

After text of the web, a page that no search finds is not read unless the person wrote its host. A background task carries the hosts of its chat with it, in memory only.

## Risks

- A new version adds a tool or a middleware to an agent. Limited by: `deepagents<0.8` in `pyproject.toml`. Noticed by: the test that pins the tool names.
- `drop_block` hides a mistake that changes the prefix on every request, which the provider warns of. Limited by: only edited instructions and upgrades are meant to change it. Noticed by: cache write tokens in the journal that do not fall after a conversation's first requests.
- Text from the web steers a model into sending words of a conversation out. Limited by: page reading as `docs/specs/brain-web-addresses.spec.md` says, nothing private for the voice agent, and web text named as data (BRAIN-B14). Stays open: which of a hostile page's many links are opened, at most 3 in a task (BLIM-B6), which tells their owner a little; a link in an answer or a task result, which can carry words of the chat when the person opens it; a preview of that link that Telegram fetches by itself, which this decision does not prevent, as only the bot can, by turning link previews off; text from elsewhere that the person pastes; a search query, which goes to the search provider; what the weather and tram services answer, which does not count as text of the web; a redirect from the person's host to another; and the subdomains of that host, which on a shared host are anyone's. Noticed by: the searches and page reads in the trace (BREC-B6).
- A model that a setting names does not take the parameters on addresses, and its requests fail. Limited by: both default models take them (F27 of the research note); no fallback is built, so nothing is opened. Noticed by: failed research in the journal.
- A PDF that is read is not cut to the page limit (one of 500 kB adds about 125,000 tokens), so that a text message can cost up to about 2.10 dollars and a voice question 1.10, a larger one more. Limited by: 3 page reads (BLIM-B6), and the spending limit stops the next request. Noticed by: a journal entry above the largest cost.

## Assumptions

- A1: the provider bills a request's own tool uses as documented, reading what came before from the cache. Check: compare a bill; checked in part, a message whose research searched twice and read 3 pages reported 27,673 of 61,549 input tokens as cache reads. If wrong: each use bills the whole request again, and a message costs up to about 3.80 dollars as text and 1.40 by voice.
- A2: a hidden tool is not missed, though a summary names a file (F18 of the research note). Check: read what a fake model is sent after a summary. If wrong: a request is spent on a tool that is not there.
- A3: the real API answers a summarized conversation. Check: checked with a lowered threshold, three summaries in a row were answered and words from before the first were still known. If wrong: a long chat gets no answer.
- A4: one search adds at most 10,000 input tokens. Check: journal entries with searches. If wrong: each further 10,000 cost 0.025 dollars.
- A5: the count before a request, without the web tools' definitions, is within a few thousand tokens of the bill. Check: one request's count and bill. If wrong: each further 4,000 cost 0.01 dollars.
- A6: a request that fails, is retried or times out is not billed. Check: the Console's usage against the journal. If wrong: each of up to 2 retries can cost as much as its request, uncounted.
- A7: with the file tools hidden a first request is about 1,500 tokens as text and 800 by voice (a draft's, measured without the API: 14,181 and 11,621 characters, 8,642 of them the file tools). Check: the token count endpoint. If wrong: each further 4,000 add 0.01 dollars to a simple question.
- A8: `allowed_domains` keeps page reading to the named hosts as documented, and `url_sources` holds with `claude-sonnet-5-6` as in the trial with `claude-haiku-5-5`. Check: a trial of each against the API. If wrong: a steered model opens an address that holds words of the conversation.

## Revisit when

A text message's journal entry adds up to more than 1.06 dollars.
A voice question's journal entry adds up to more than 0.34 dollars.
The version bound of `deepagents` in `pyproject.toml` is raised.
A trace shows a page read at an address that `docs/specs/brain-web-addresses.spec.md` keeps page reading from opening.
