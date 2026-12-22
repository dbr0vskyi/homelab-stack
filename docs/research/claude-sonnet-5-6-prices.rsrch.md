# What does a call of Claude Sonnet 5.6 cost?

## Problem statement

The brain, the home's larger agent, answers with `claude-sonnet-5-6`. Unknown: the price of each thing such a call is billed for, and whether LangChain's token counts can be priced as they arrive. The held price, the sum that spending alerts add up and the largest cost of one message rest on it.

## Sources consulted

| Source | Type | Where |
|---|---|---|
| Anthropic pricing | docs | https://platform.claude.com/docs/en/about-claude/pricing |
| Web search tool | docs | https://platform.claude.com/docs/en/agents-and-tools/tool-use/web-search-tool |
| Web fetch tool | docs | https://platform.claude.com/docs/en/agents-and-tools/tool-use/web-fetch-tool |
| Tool use with prompt caching | docs | https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-use-with-prompt-caching |
| langchain-anthropic 1.9.3, chat model | code | https://github.com/langchain-ai/langchain/blob/langchain-anthropic==1.9.3/libs/partners/anthropic/langchain_anthropic/chat_models.py |
| langchain-anthropic 1.9.3, prompt caching middleware | code | https://github.com/langchain-ai/langchain/blob/langchain-anthropic==1.9.3/libs/partners/anthropic/langchain_anthropic/middleware/prompt_caching.py |
| Price list and cost sum of the repository | code | `src/homespeaker/agent_evaluation.py`, `src/homespeaker/costs.py`, `src/homespeaker/telegram/watch.py` |

## Key findings

### F1 Token prices of Claude Sonnet 5.6 `supported`

US dollars per million tokens: input 2.00, output 10.00. The full 1M-token context window has this price; there is no higher price for long input.

### F2 Prompt cache prices `supported`

US dollars per million tokens: written to a cache kept for 5 minutes 2.50, written to a cache kept for 1 hour 4.00, read from the cache 0.10.

### F3 A web search costs 0.01 US dollars `confirmed`

The pricing page and the web search tool page both state 10 dollars per 1,000 searches. The tool page: "A web search that fails with an error is not billed", and "Search results count as input tokens, both while Claude keeps searching within a turn and in later conversation turns". The response counts searches in `usage.server_tool_use.web_search_requests`.

### F4 A page fetch has no price of its own `confirmed`

The pricing page and the web fetch tool page: fetched content is billed as tokens only.

### F5 LangChain's input count includes the cached tokens `supported`

`_create_usage_metadata` adds the tokens read from and written to the cache to `input_tokens`, with the comment that Anthropic's own `input_tokens` leaves them out.

### F6 Cache writes can arrive under either of two sets of keys `supported`

When the API reports cache writes per lifetime, `input_token_details` holds them under `ephemeral_5m_input_tokens` and `ephemeral_1h_input_tokens` and sets `cache_creation` to 0. Otherwise `cache_creation` holds them. Cache reads are under `cache_read`.

### F7 The number of searches is not in LangChain's usage count `inferred`

`usage_metadata` has no field for server tool use. The model result's `llm_output` holds the response as the API sent it, with its `usage`, where the count of F3 is.

### F8 The prompt caching middleware writes 5-minute entries by default `supported`

`AnthropicPromptCachingMiddleware` has the lifetime `5m` unless it is given `1h`.

### F9 The repository prices both default models, cache prices included `supported`

`PRICES` in `src/homespeaker/agent_evaluation.py` holds `claude-sonnet-5-6` and `claude-haiku-5-5`, each with input, output, cache read and both cache write prices. The sum in `src/homespeaker/costs.py` counts each of them and the searches. The spending alert's own sum, `cost` in `src/homespeaker/telegram/watch.py`, adds up input and output tokens only.

### F10 A request with a cache marker reads its own tool results from the cache `supported`

"When your request has prompt caching enabled and Claude uses a server tool", the API "automatically places a cache breakpoint on the server tool result before running the next iteration", so later iterations of the same request "read the growing prefix from cache instead of reprocessing it". The written result has the 5-minute lifetime. "Requests without prompt caching do not receive the automatic breakpoint."

## Conclusions

1. A call of `claude-sonnet-5-6` is billed per million tokens at 2.00 for input neither read from nor written to the cache, 10.00 for output, 0.10 for cache reads, and 2.50 or 4.00 for cache writes by their lifetime, plus 0.01 dollars for each successful web search (F1 to F4).
2. A cost computed from LangChain's `input_tokens` must take the cache reads and writes out of it before the rest is priced as input, or they are counted twice (F5).
3. The cache writes of a call are the sum of `cache_creation` and the two per-lifetime keys (F6).
4. The number of searches has to be read from the raw usage of each response (F7).
5. A held price of a model that caches needs its cache prices, and a sum of its cost needs the cache counts and the searches (F9).
6. A request that offers web tools has to carry a cache marker: its later iterations then pay the cache-read price for what they read again (F10).

## Open questions

- Whether the billed counts of a real request that searches agree with F10: its cache reads should hold what was read before each search. It needs a key.
