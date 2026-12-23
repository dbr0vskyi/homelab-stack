# Triage: researcher-model

## Task

Source: `docs/tasks/researcher-model.task.md`. The brain's researcher gets a model setting of its own, `claude-haiku-5-5` by default, with costs, limits and records right for a run with two models, and instructions that avoid refused page reads.

## Acceptance criteria

1. A setting names the researcher's model. Its default is `claude-haiku-5-5`, and `.env.example` explains it.
2. Every request of the researcher, its continuations and its closing request included, names that model. Every other request of the brain names the model of `SPEAKER_BRAIN_MODEL`.
3. With the setting on the value of `SPEAKER_BRAIN_MODEL`, the brain sends the same requests as before this change.
4. Each model call, a failed one included, is recorded under the model that was asked, in the journal and in the trace.
5. The cost of a call is worked out with the price of its own model. A Haiku 5.5 call with more than 100,000 input tokens, cached ones included, is counted at the higher prices, wherever the repository adds up costs.
6. The limits work out what a request can cost with the price of the model it goes to, and with the higher price where its prompt may pass 100,000 tokens. The most a text message or a background task can cost stays at most 1.06 dollars.
7. When either setting names a model without a held price, a message gets the failed reply that it gets today for `SPEAKER_BRAIN_MODEL`, and no model request is sent.
8. The researcher's instructions say to open only addresses that a search result or the task has already given, written in full as they stand there. A page read that the API refuses because its address has not appeared does not use up one of the allowed page reads; where the API's own count makes that impossible within reason, the spec says that it counts. In both cases the refused reads of a research task are bounded, and they do not end the run.
9. The researcher's instructions say to open the page when a figure, a date or a quotation matters and the search excerpt does not show it.

## Intent

- Goal: a researched message costs much less, with no loss of correct answers, while what is spent is still counted and limited correctly.
- In scope: a setting for the researcher's model that reaches the `brain` service; records, cost sums and limits for a run with two models, with the higher Haiku 5.5 prices above 100,000 input tokens; the two changes to the researcher's instructions (criteria 8 and 9). The task also binds the later steps: in `src/homespeaker/brain/recorder.py` only the model's name of each call changes; `_trace`, `_finish` and `_settle` of `src/homespeaker/brain/service.py` and `src/homespeaker/tracing.py` are not changed; an asserted overlap or order is forced in a test; a criterion's mark stands in the comment line directly above `def test_`; tests use no network and no real data.
- Out of scope: the models of planning, answering, summaries and spoken questions; the numbers of the limits; the researcher's instructions beyond criteria 8 and 9; any change in `src/homespeaker/agent.py`, `trams/`, `voice/`, `gateway/` or `telegram/` (but see U1); a new measurement of answer quality.
- Assumptions:
  - A1: Haiku 5.5 takes the brain's present request settings (web tools, adaptive thinking, block binding, effort) unchanged, as the task's measurement saw. If wrong: every researched message fails on the default, and the researcher needs request settings of its own.
  - A2: criteria 8 and 9 change the researcher only. The voice model and the planning model keep their instructions, including how the planning model writes an address into a research task. If wrong: an address written without `https://` in a task is still refused, and a further instruction has to be added.
  - A3: "input tokens" of criterion 5 is the count the API reports for the whole call, cached ones included, also when the call made several passes through web tools. If wrong: some calls are counted at the higher prices although the provider bills them at the lower ones (the sum is too high, never too low).
  - A4: the cost that Phoenix shows in a trace is Phoenix's own, from its own price list, and is not a place where "the repository adds up costs". If wrong: `src/homespeaker/tracing.py` would have to send costs, which the task forbids changing.

## Existing documents

- `docs/specs/brain.spec.md`: BRAIN-B1 and BRAIN-AC3 say every request, research included, names `SPEAKER_BRAIN_MODEL`; BRAIN-B9, B10 and B12 cover the researcher.
- `docs/specs/brain-limits.spec.md`: requests, page reads (BLIM-B6, AC5), spending (BLIM-B12, B13, B30, B32; AC9, AC21), a model without a price (BLIM-B22, AC15).
- `docs/specs/brain-records.spec.md`: the recorded counts of a call (BREC-B3), the trace (BREC-B6), journal entries (BREC-B4, B10).
- `docs/specs/question-journal.spec.md`: what an entry holds (JRN-B1, B8), how cost is added up (JRN-B9), held prices (JRN-B10).
- `docs/specs/settings.spec.md`: the settings and their defaults (CFG-B2).
- `docs/specs/owner-alerts.spec.md`: the month's cost alert (TGB-B10, ALR-B1).
- `docs/specs/agent-evaluation.spec.md`: the cost in the evaluation report (AEV-B18); `docs/specs/evaluation.spec.md`: EVAL-B32.
- `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md`: the most a request can cost is worked out before it is sent, one request at a time; its bound of about 1 dollar (C4) agrees with criterion 6. Its worked figures are for one Sonnet 5.6 price. No criterion contradicts its decision.
- `docs/adr/journal-as-files-in-the-shared-data-folder.adr.md`: cost is worked out from prices held in the code.
- `docs/research/deep-agents-and-claude-api-behaviour.rsrch.md`: `max_uses` limits the uses in one turn and a use over it is an error block; says nothing about reads refused for their address.
- `docs/research/phoenix-limits-keys-and-cost.rsrch.md` (F12): Haiku 5.5 costs five times as much above 100,000 prompt tokens.
- `docs/research/claude-sonnet-5-6-prices.rsrch.md`: the prices of Sonnet 5.6.

## Uncertainties

- U1 scope: criterion 5 asks for the higher prices "wherever the repository adds up costs", and the month's spending alert adds up its own in `src/homespeaker/telegram/watch.py` (`cost`, lines 239-246), in a folder the task puts out of scope. May that sum change? Shapes whether the alert's cost behaviour is rewritten or stays wrong for long Haiku calls. Route: owner
- U2 names: what is the new setting called? Shapes CFG-B2, BRAIN-B1 and BLIM-B22, and the owner's `.env` depends on it. Route: owner
- U3 terms: criterion 3 asks for "the same requests as before this change", while criteria 8 and 9 change the text of the researcher's instructions, which each of its requests holds. Is the text excepted? Shapes how the unchanged-requests behaviour is worded and tested. Route: owner
- U4 dependencies: does the API count a page read refused with `url_not_in_prior_context` against `max_uses`, over all requests of a turn, and is there a simple way to give it back? Shapes which of the two results of criterion 8 BLIM-B6 states. Route: source
- U5 limits: how do the limits tell that a prompt "may pass 100,000 tokens"? A research request at its largest estimate (50,000 counted, 4 searches of 10,000, 3 pages of 5,000) is 105,000, and its closing request adds more. Detail of the estimate. Route: plan

## Gaps

- G1 spec update: which model each request of the brain names, the researcher having its own. `docs/specs/brain.spec.md` (BRAIN-B1, BRAIN-AC3) says all name `SPEAKER_BRAIN_MODEL`. Findable
- G2 spec update: the setting for the researcher's model and its default. `docs/specs/settings.spec.md` (CFG-B2) owns settings and does not list it. It also has to reach `.env.example`, the `brain` service's environment in `docker-compose.yml` and the table of `docs/setup-guide.md`. Findable
- G3 spec update: the model under which a model call is recorded, answered or failed, in journal and trace. `docs/specs/brain-records.spec.md` (BREC-B3, BREC-B6) states the counts and the entries, not the model; JRN-B8 says an entry holds "its model" and says nothing of failed calls or the trace. Findable
- G4 spec update: prices that depend on a call's input tokens. `docs/specs/question-journal.spec.md` (JRN-B9, JRN-B10) states one price per model; JRN-AC11 speaks of "both default models". Searched `docs/specs/` for "price", "100,000": no tier. Findable
- G5 spec update: the higher prices in the month's spending alert. `docs/specs/owner-alerts.spec.md` (TGB-B10, ALR-B1) states a cost from the journal's tokens, with no price rule. Findable
- G6 existing behaviour: the month's alert prices every input token, cached ones included, at the input price and counts no web search (`src/homespeaker/telegram/watch.py`, lines 239-246), unlike JRN-B9. `docs/specs/owner-alerts.spec.md` owns it; searched it for "cache", "search", "price": nothing states this. Findable
- G7 spec update: the higher prices in the evaluation report, which prices summed tokens and not single calls (`src/homespeaker/evaluation/report.py`, lines 85-101). `docs/specs/agent-evaluation.spec.md` (AEV-B18) and `docs/specs/evaluation.spec.md` (EVAL-B32) state a cost with no tier. Findable
- G8 spec update: the most a request can cost, with the price of the model it goes to and the higher price of a long prompt, in a run with two models. `docs/specs/brain-limits.spec.md` (BLIM-B12, BLIM-B13, BLIM-B30) states the bound and names no model's price. Findable
- G9 spec update: a researcher's model without a held price. `docs/specs/brain-limits.spec.md` (BLIM-B22, BLIM-AC15) names only `SPEAKER_BRAIN_MODEL`. Findable
- G10 spec update: page reads refused for their address: whether they count, and their bound. `docs/specs/brain-limits.spec.md` (BLIM-B6, BLIM-AC5) states the number of reads and that a refused use does not end the run. Findable
- G11 spec gap: which addresses the researcher is told to open and how they are written. Belongs to `docs/specs/brain.spec.md`. Searched `docs/specs/` for "researcher", "page read": nothing on addresses. Findable
- G12 existing behaviour: when the researcher is told to open a page. Its instructions say to read a page in full only when the search result is not enough (`src/homespeaker/brain/researcher_instructions.md`, line 5); no spec states it. Belongs to `docs/specs/brain.spec.md`; searched `docs/specs/` for "page read", "researcher": nothing. Findable

## Owner decisions

- U1: Criterion 5 asks for the higher prices everywhere costs are added up, but the month's spending alert adds them up inside `telegram/`, which the task says not to change. What should happen?
  - Options: a) change only that sum in `telegram/watch.py`, so that it picks the higher prices for a long call, and count cache and searches as it does now; b) change that sum to use the shared one of `homespeaker.costs`, which also starts to count cache prices and searches; c) leave `telegram/` untouched, and the spec says that the alert counts long calls at the lower prices
  - Default: a
  - If wrong: either a folder that had to stay untouched conflicts with other work, or the alert stays less exact than the journal's sum
- U2: What is the setting for the researcher's model called?
  - Options: a) `SPEAKER_RESEARCHER_MODEL`; b) `SPEAKER_BRAIN_RESEARCHER_MODEL`
  - Default: a
  - If wrong: the setting is renamed in the code, the specs, `.env.example`, the compose file and the owner's `.env`
- U3: With both models equal, may the researcher's requests differ from before in the text of its instructions (criteria 8 and 9)?
  - Options: a) yes, everything else in every request is the same; b) no, the new instructions are sent only when the two models differ
  - Default: a
  - If wrong: the instructions have to be chosen by model, and the unchanged-requests test is rewritten

## Route

- Deliver: code
- Route: discovery
