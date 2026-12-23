# How do the Claude API and Deep Agents behave where the brain depends on them?

## Problem statement

The brain, the home's larger agent, keeps a conversation's memory, shortens it, hands research to a sub-agent, uses web tools that Anthropic runs and works on long tasks in the background. Unknown: what the API and the libraries do by default in each of these places, and in what they write to logs and traces. The limits, the privacy rules and the choice of how to build the agent rest on it.

## Sources consulted

| Source | Type | Where |
|---|---|---|
| Preserved thinking, prefix checks | docs | https://platform.claude.com/docs/en/build-with-claude/preserved-thinking/prefix-checks |
| Web search tool | docs | https://platform.claude.com/docs/en/agents-and-tools/tool-use/web-search-tool |
| Web fetch tool | docs | https://platform.claude.com/docs/en/agents-and-tools/tool-use/web-fetch-tool |
| Server tools | docs | https://platform.claude.com/docs/en/agents-and-tools/tool-use/server-tools |
| deepagents 0.7.55: `graph.py`, `middleware/summarization.py`, `middleware/filesystem.py`, `profiles/harness/harness_profiles.py` | code | https://github.com/langchain-ai/deepagents/tree/deepagents==0.7.55/libs/deepagents/deepagents |
| langchain-anthropic 1.9.3, pause turn middleware | code | https://github.com/langchain-ai/langchain/blob/langchain-anthropic==1.9.3/libs/partners/anthropic/langchain_anthropic/middleware/pause_turn.py |
| langsmith 0.18.2, tracing switch (`utils.py`) | code | `langsmith/utils.py` of the installed package, at the version `uv.lock` pins |
| langchain 1.7.1, model and tool call limits | code | https://github.com/langchain-ai/langchain/tree/langchain==1.7.1/libs/langchain_v1/langchain/agents/middleware |
| aiosqlite 0.22.1 | code | https://github.com/omnilib/aiosqlite/blob/v0.22.1/aiosqlite/core.py |
| LangGraph SQLite checkpointer 3.2.0 | code | https://github.com/langchain-ai/langgraph/blob/checkpointsqlite==3.2.0/libs/checkpoint-sqlite/langgraph/checkpoint/sqlite/aio.py |
| Token counting | docs | https://platform.claude.com/docs/en/build-with-claude/token-counting |
| Deep Agents, async subagents | docs | https://docs.langchain.com/oss/python/deepagents/async-subagents |
| deepagents 0.7.55: `middleware/async_subagents.py` | code | https://github.com/langchain-ai/deepagents/blob/deepagents==0.7.55/libs/deepagents/deepagents/middleware/async_subagents.py |
| langgraph-sdk 0.4.17: `_async/client.py` | code | https://github.com/langchain-ai/langgraph/blob/sdk==0.4.17/libs/sdk-py/langgraph_sdk/_async/client.py |
| httpx 0.28.1: `_transports/asgi.py` | code | https://github.com/encode/httpx/blob/0.28.1/httpx/_transports/asgi.py |
| What the project locks | code | `uv.lock` |
| A trial of page reads against the API | other | reported to this note, 2026-12-23 |
| langchain-anthropic 1.9.3, chat model (`chat_models.py`) | code | https://github.com/langchain-ai/langchain/blob/langchain-anthropic==1.9.3/libs/partners/anthropic/langchain_anthropic/chat_models.py |
| A run of the installed langchain-anthropic 1.9.3 | other | reported to this note, 2026-12-23 |
| A trial of `url_sources` against the API, `claude-haiku-5-5` | other | reported to this note, 2026-12-23 |

## Key findings

### F1 A changed prefix fails a request that holds thinking blocks `supported`

Claude Sonnet 5.6 binds its thinking blocks to the system prompt, the tools and every earlier message. A request in which any of them changed is answered 400 by default.

### F2 `drop_block` removes the blocks that no longer match `supported`

With the beta header `thinking-binding-controls-2026-08-01`, a request may set `thinking.block_binding.prefix_mismatch_behavior` to `drop_block`. It is set per request, and a block that stopped matching stays so on every later request. A change of model, effort, output limit or cache markers is no mismatch. The page warns that dropping can cost more, and against sending it on every conversation to hide errors.

### F3 Deep Agents shortens a conversation only at 85 percent of the context window `supported`

By default it summarizes at 0.85 and keeps 0.10 of the model's context window. The summary is a model request of its own. It leaves bound thinking blocks out of the messages it keeps. The stored messages are not rewritten: the summary is held beside them.

### F4 A summarization middleware of the same name replaces the built-in one `supported`

`create_deep_agent` puts a middleware of the caller's in the place of its own of the same name, so `SummarizationMiddleware` with another trigger changes the threshold.

### F5 Deep Agents adds a general-purpose sub-agent unless a profile turns it off `supported`

A `HarnessProfile` registered for a provider or model can disable it. The registration holds for the whole process.

### F6 Every Deep Agent and sub-agent gets file tools `supported`

`ls`, `read_file`, `write_file`, `edit_file`, `delete`, `glob` and `grep`, over files kept in the agent's state. The middleware cannot be excluded; a profile's `excluded_tools` hides tools.
### F7 The web tools run through code execution unless called directly `confirmed`

From version `20260209` on, `web_search` and `web_fetch` default `allowed_callers` to code execution, which the API then provisions; `["direct"]` calls them without it.

### F8 The use limit of a web tool counts over a whole turn `confirmed`

The web search and web fetch pages: `max_uses` limits the uses in a single turn, and a request continues a turn when it resumes after `pause_turn` or when its last message holds only tool results. A use over the limit is an error block `max_uses_exceeded` inside a successful response, and the model goes on.

### F9 A paused turn needs a further request `confirmed`

A response with `stop_reason` `pause_turn` is sent back unchanged. `AnthropicPauseTurnMiddleware` does so up to 5 times, each a request of its own.

### F10 LangSmith tracing follows the first switch that is set `supported`

The order is `LANGSMITH_TRACING_V2`, `LANGCHAIN_TRACING_V2`, `LANGSMITH_TRACING`, `LANGCHAIN_TRACING`, and only `true` turns it on. Setting a later switch to `false` leaves an earlier one in force, so an inherited `LANGSMITH_TRACING_V2=true` traces unless that switch is set to `false` itself.

### F11 A DEBUG log of the SQLite driver shows query parameters `inferred`

`aiosqlite` logs each queued call with its bound arguments at DEBUG, on the logger `aiosqlite`. The LangGraph checkpointer passes the thread id, and the stored content, as such arguments. A conversation's name used as thread id would be in those lines.

### F12 The checkpointer keeps every checkpoint `supported`

Rows go only with `adelete_thread`, which removes a whole thread.

### F13 Page reading only reads addresses already in the conversation `supported`

The model cannot build an address of its own to fetch. The page still warns of data leaving when an agent reads untrusted content next to private data.

### F14 The library's call limits count steps of the agent, not requests `inferred`

`ModelCallLimitMiddleware` counts around the model step (`before_model`, `after_model`), so the further requests of F3 and F9, made inside that step, are not counted. `ToolCallLimitMiddleware` by default blocks a tool use over the limit and lets the model go on; with `error` it ends the run.

### F15 The token count endpoint refuses web tools `supported`

It answers `invalid_request_error` to a request with a server tool such as web search or web fetch. Its count is an estimate that "might differ by a small amount" from what is billed, and it is free, with rate limits of its own.

### F16 Only a page of text can be cut `supported`

Web fetch's `max_content_tokens` truncates text, approximately; "The limit applies to text content, not to binary content such as PDFs." The same page gives about 2,500 tokens for an average web page and about 125,000 for a 500 kB PDF. Web search has no parameter for the size of what a search adds, only for the number of searches and the domains.

### F17 Large results and messages are moved into files `supported`

By default the file middleware writes a tool result above 20,000 tokens, or a human message above 50,000, counted at 4 characters a token, to a file and gives the model a preview that points to `read_file`. A limit set to `None` turns this off (`middleware/filesystem.py`).

### F18 A summary names the file that holds the older messages `supported`

The summarization middleware writes the messages it summarizes to `/conversation_history/<generated id>.md`, not named after the thread, and the summary message tells the model that the history was saved there (`middleware/summarization.py`).

### F19 A request can forbid tools without losing the thinking before it `supported`

The tool use with prompt caching page (https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-use-with-prompt-caching): changing `tool_choice` "leaves thinking blocks valid, even when it invalidates the cache", and it invalidates the messages cache. In langchain-anthropic 1.9.3, `ChatAnthropic.bind_tools` takes the string `none` for the name of a tool and, with thinking on, drops the setting with a warning, so tools stay allowed; the dictionary `{"type": "none"}` is passed on as it is. Tried against the API on 2026-12-23 with `claude-sonnet-5-6`, after a reply that held an open `web_search` call beside a call to a tool of ours: with only that tool's result behind the reply and `tool_choice` of type `none`, the API ran the search and answered with `end_turn`. With a text block behind the result, tools forbidden or not, it refused the request with status 400: "tool use with id … was found without a corresponding `web_search_tool_result` block".

### F20 Asynchronous sub-agents start their work on an Agent Protocol server `confirmed`

The documentation: "Async subagents run on any server that implements the Agent Protocol, such as LangSmith Agent Server or a self-hosted Agent Protocol server." In 0.7.55 the middleware creates a thread and a run there through the LangGraph SDK, naming the sub-agent's `graph_id` as the assistant, and gives the model five tools: `start_async_task`, `check_async_task`, `update_async_task`, `cancel_async_task` and `list_async_tasks` (`middleware/async_subagents.py`).

### F21 Without a `url` the client looks for the LangGraph API server in its own process `supported`

The documentation says that a sub-agent without a `url` is reached over ASGI in the same process, with both graphs registered in one `langgraph.json`. In langgraph-sdk 0.4.17, `get_client` then imports the app from `langgraph_api.server`; when that fails, it logs at DEBUG and keeps a transport with no app, for a server to set later (`_async/client.py`).

### F22 In a process with no such server a call fails `inferred`

`uv.lock` locks no `langgraph-api`, so the import of F21 fails in `homespeaker brain`, and httpx 0.28.1 then calls the missing app (`await self.app(scope, receive, send)`, `_transports/asgi.py`), which cannot succeed. Read in the sources, not run.

### F23 A page read that fails counts against the use limit `supported`

The web fetch page: "Failed fetches count against the limit." The reads of earlier requests of the same turn count too (F8). A read that the API refuses for its address is such a failed read: the answer stays successful and holds an error block, `url_not_in_prior_context` among its codes. The page names no setting that leaves a failed read out of the count.

### F24 A page is read only at an address that the conversation holds, called with its scheme `supported`

The web fetch page: addresses in user messages, in results of the program's own tools and in earlier search and page results can be read, those only in the system prompt or the model's own output cannot, and a call whose scheme is not HTTP or HTTPS is refused. A trial against the API, reported to this note and not repeated for it: with `www.example.org/page` in the user message, a read of `https://www.example.org/page` was accepted, a call with an address without `https://` was refused, and so was an address that the conversation did not hold.

### F25 A sub-agent may name a model of its own, and its summarizer uses it `supported`

In `graph.py` of deepagents 0.7.55 a sub-agent's model is `spec.get("model", model)`, and the middleware every sub-agent starts with holds `create_summarization_middleware(subagent_model, backend)`.

### F26 The library passes a web tool's declaration on as it is `confirmed`

In langchain-anthropic 1.9.3, `bind_tools` leaves a tool of the API's own, one whose `type` begins with a prefix of `_BUILTIN_TOOL_PREFIXES` (`web_fetch_` among them), as the dictionary it was given. A run of the installed library agreed: `bind_tools` and the request payload kept a `web_fetch_20260318` dictionary with `url_sources` and `allowed_domains` unchanged.

### F27 `url_sources` names where page reading may take an address from `confirmed`

The web fetch page: `url_sources` has the keys `user_input` (`all` or `none`), `client_tool_results` and `server_tool_results` (`all`, `none`, `only` or `except`), each `all` when it is not set, and it goes with `web_fetch_20250910`, `20260209`, `20260309` and `20260318`. A read of an address that stands only in an excluded source is refused with `url_not_in_prior_context`. Both models that the brain's settings use by default, `claude-sonnet-5-6` and `claude-haiku-5-5`, are in the page's list of supported models. In the trial, under `{"user_input": {"type": "none"}}` an address of the user message was refused with that code, and an address that a search of the same request found was opened.

### F28 `allowed_domains` keeps page reading to named hosts and their subdomains `supported`

The server tools page: an entry is a domain without a scheme; it includes the subdomains; a subdomain as entry covers only itself; web fetch matches the domain alone, so an entry with a path never matches; a domain takes no wildcard; `allowed_domains` and `blocked_domains` cannot stand together; an entry in a wrong form fails the request with 400; the list must lie within the organisation's own. The page advises ASCII entries, against look-alike characters.

### F29 A paused reply is continued with the same tools `supported`

The server tools page: a request that continues after `pause_turn` must include the same tools.

### F30 The two pages say nothing of some forms of an address `supported`

The web fetch page and the server tools page say nothing of what `allowed_domains` does with a redirect from an allowed host to another, with a port, a user part, capital letters or an internationalised name, how many entries it takes, or what an empty list does.

### F31 A summary is held as a user message of the library's own `supported`

`middleware/summarization.py` of deepagents 0.7.55 leaves `state["messages"]` as it is and holds beside it, in `_summarization_event`, the index up to which it summarized and the summary. The summary is a `HumanMessage` marked `lc_source: summarization`.

## Conclusions

1. Without `drop_block`, or without removing earlier thinking, an edited instructions file or a changed tool list fails every later message of a conversation (F1, F2). The library's own summary already leaves the kept thinking out (F3).
2. The agent needs a summarization threshold of its own (F3, F4).
3. The general-purpose sub-agent has to be turned off, and the file tools hidden wherever only look-up tools are allowed (F5, F6).
4. The web tools have to be declared with `allowed_callers` `["direct"]`; their limits hold for a turn, and a run that must end at a limit has to notice the error block itself (F7, F8).
5. A limit on model requests has to count continuation and summary requests itself, and a limit that must end the run has to be set to do so (F3, F9, F14).
6. Keeping LangSmith off means setting all four switches, `LANGSMITH_TRACING_V2` above all (F10).
7. The driver's logger has to stay above DEBUG, or the stored key must not be the conversation's name (F11).
8. What a request sends can be bounded before it is sent, by an estimate that leaves out the web tools' definitions, and a page of text can be cut; what a search adds, and a PDF, have no bound of their own (F15, F16).
9. With the file tools hidden, the moving of large results and messages into files has to be turned off, or the model is pointed to a tool it does not have (F6, F17). A summary still names a file the model cannot open (F18).
10. At the locked versions, Deep Agents' asynchronous sub-agents do not work in the brain's process as it is: they need a server that speaks the Agent Protocol, either the LangGraph API server that hosts the process or one reached by a `url` (F20 to F22).
11. A refused page read uses up one of the reads of its turn, so the number of reads bounds the refused ones too, and only the model's instructions can prevent the refusals (F23, F24).
12. A sub-agent can be given a model of its own, and a summary that Deep Agents makes for it asks that model (F25).
13. A request can close page reading to the addresses of user messages, or keep it to named hosts, without code of the brain's that reads the pages' addresses: both are keys of the tool's declaration, which the library passes on (F26 to F28).
14. The declaration that a task's first request holds has to stand in its continuations (F29).
15. In a conversation's memory a user message is not always the person's, since a summary is one, and the person's summarized messages are still held as they were (F31, F3).

## Open questions

- Whether `url_sources` and `allowed_domains` in one declaration hold as each does alone was not tried against the API.
- What page reading does with a redirect from an allowed host to another one is not stated and was not tried (F30).
- Whether a call with `http://` is accepted like one with `https://` was not tried (F24).
- Summarizing a conversation with `drop_block` was not tried against the real API. It needs a key.
- The per-turn count of F8 was not tried against the real API.
- What an Agent Protocol server would add to the memory of the Pi, and whether one can serve with no listening port, was not tried.
