# Traces show what the smart agent did: nesting, source, cached tokens, searches and cost

Traces go to Phoenix (`docs/tasks/phoenix-tracing.task.md`). The brain's runs reach it through `tracing.send_run_trace`, called from `BrainService._trace`, with what `src/homespeaker/brain/recorder.py` recorded; the light agent's turns go through `tracing.send_trace`. A trace is flat today and leaves out numbers that the records already hold (`ModelCall`: cached tokens, web searches; `homespeaker.costs.calls_cost`: cost). Change the specs first: `docs/specs/brain-records.spec.md` for the brain, `docs/specs/text-agent.spec.md` for the light agent.

Another run changes `service.py`, `assistant.py` and `limits.py` of the brain at the same time. In `service.py` change only `_trace` and what it calls, leave `assistant.py` and `limits.py` alone unless a criterion cannot be met otherwise, and keep the changes to `recorder.py` small.

Facts about Phoenix 23.2.0: it works out the cost of a call itself, from `llm.model_name` and the token counts, and ignores a cost that is sent. It reads `llm.token_count.prompt_details.cache_read` and `llm.token_count.prompt_details.cache_write` as parts of `llm.token_count.prompt`. It knows no price for a web search. It shows the attribute `metadata`, a JSON object, on any entry, and can filter by it.

The repository is public: no real question, name, place, address or account number in any file. Tests never touch the network.

Acceptance criteria:

1. Each model call in a trace shows its cached tokens, read and written, as parts of its input tokens, and its number of web searches when there were any.
2. The model calls and tool calls of a research sub-agent are below the `task` entry that started them, also when two research tasks run at the same time. Everything else stays below the run.
3. Each trace says where the question came from: voice, Telegram, terminal or evaluation. Nothing in it names a conversation, a chat or an account.
4. The run's own entry holds its cost in US dollars, equal to `homespeaker.costs.calls_cost` of its calls, and its number of web searches. The spec says why this can differ from the cost that Phoenix shows.
5. A run that failed, was cancelled or was cut short is shown as an error on its own entry, with the stage and the kind of the failure and no word of the question. A run that answered at a limit is marked so, and is not an error.
6. A call that summarises the conversation and the closing call at a limit can be told from the ordinary calls by their names.
7. The light agent's traces have criteria 1, 3 and 4 too, as far as its records hold the numbers.
8. The recorded lists that the journal, the spending alerts and the limits read hold the same calls as before.
9. A trace that cannot be built or sent still delays no answer and fails no run.
10. `make check` passes.
