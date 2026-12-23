# The researcher gets a model of its own

The smart agent (`src/homespeaker/brain/`) plans and answers with the model of `SPEAKER_BRAIN_MODEL`, and its researcher uses the same one. The researcher causes most of the cost of a researched message, because everything it finds is read as input. This task gives the researcher its own setting, with Claude Haiku 5.5 as the default. Planning, answering and summaries stay with `SPEAKER_BRAIN_MODEL`.

What a measurement showed (5 neutral questions, each once with either model as the researcher, everything else the same):

| | Sonnet 5.6 | Haiku 5.5 |
|---|---|---|
| Cost of all 5 | $0.74 | $0.25 |
| Of which search fees | $0.16 | $0.17 |
| Seconds for all 5 | 92 | 103 |
| Searches | 16 | 17 |
| Pages opened | 5 | 1 |
| Wrong facts | 0 | 0 |
| Quotations that are not the page's words | 2 | 0 |
| Missing parts | 1 | 1 |

Five questions show the difference in cost, not a small difference in quality. Haiku opened fewer pages and relied on search excerpts.

With either model, page reads were lost. The API refuses an address that has not appeared in the conversation (`url_not_in_prior_context`), and each refused read used up one of the 3 allowed.

Starting points, to be verified and not decisions:

- Anthropic's documentation lists Haiku 5.5 for the web search and page reading tools, adaptive thinking and the effort levels. In the measurement it took the brain's present settings unchanged.
- A sub-agent of Deep Agents can carry its own `model`.
- `RunRecorder` writes the model of the settings into every call, and `RunLimits` works with one price for a whole run. Both are wrong once a run has two models.
- Haiku 5.5 costs five times as much for a request whose prompt is above 100,000 tokens: per million tokens 0.50 dollars input, 2.50 output, 0.05 cache read, 0.625 and 1.00 cache writes. The largest count of the measurement was 92,035, so this will happen. `PRICES` holds one price for each model.
- Anthropic's documentation says that failed page reads count against `max_uses`, over all requests of a turn. The brain therefore cannot give a refused read back within a request, and a higher `max_uses` would allow more pages than intended. Unless a simple way is found, the number stays, the researcher's instructions prevent the refusals, and the spec says that a refused read counts.
- An address in a user message can be opened when it is written in full. In a trial `https://…` was opened, also in brackets or before a full stop, and the same address without `https://` was refused. The task that the planning model writes is the researcher's user message, so it matters how an address is written there.
- BRAIN-B1 and BRAIN-AC3 say that the researcher uses the model of `SPEAKER_BRAIN_MODEL`.

Out of scope: the models of planning, answering, summaries and spoken questions, the numbers of the limits, the researcher's instructions beyond criteria 8 and 9, and any change in `src/homespeaker/agent.py`, `trams/`, `voice/`, `gateway/` or `telegram/`.

Other changes to the same files are under way beside this one. In `src/homespeaker/brain/recorder.py` only the model's name of each call changes. `_trace`, `_finish` and `_settle` of `src/homespeaker/brain/service.py` and `src/homespeaker/tracing.py` are not changed.

In a test, an overlap or an order that is asserted is forced, never left to timing. A criterion's mark stands in the comment line directly above `def test_`.

Tests never touch the network. The repository is public, so tests and examples hold no real name, account number, place of the home or message.

Acceptance criteria:

1. A setting names the researcher's model. Its default is `claude-haiku-5-5`, and `.env.example` explains it.
2. Every request of the researcher, its continuations and its closing request included, names that model. Every other request of the brain names the model of `SPEAKER_BRAIN_MODEL`.
3. With the setting on the value of `SPEAKER_BRAIN_MODEL`, the brain sends the same requests as before this change.
4. Each model call, a failed one included, is recorded under the model that was asked, in the journal and in the trace.
5. The cost of a call is worked out with the price of its own model. A Haiku 5.5 call with more than 100,000 input tokens, cached ones included, is counted at the higher prices, wherever the repository adds up costs.
6. The limits work out what a request can cost with the price of the model it goes to, and with the higher price where its prompt may pass 100,000 tokens. The most a text message or a background task can cost stays at most 1.06 dollars.
7. When either setting names a model without a held price, a message gets the failed reply that it gets today for `SPEAKER_BRAIN_MODEL`, and no model request is sent.
8. The researcher's instructions say to open only an address that a search result or the task has given, always written in full with `https://` or `http://`, never made up and its path unchanged, and to search first when none was given. A page read that the API refuses because its address has not appeared does not use up one of the allowed page reads; where the API's own count makes that impossible within reason, the spec says that it counts. In both cases the refused reads of a research task are bounded, and they do not end the run.
9. The researcher's instructions say to open the page when a figure, a date or a quotation matters and the search excerpt does not show it.
