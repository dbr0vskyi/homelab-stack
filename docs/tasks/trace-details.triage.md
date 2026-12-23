# Triage: trace-details

## Task

Source: `docs/tasks/trace-details.task.md`. Make the Phoenix traces of the brain's runs and of the light agent's turns show what was done: nesting of research sub-agents, the question's source, cached tokens, web searches, cost, errors and the kind of each model call.

## Acceptance criteria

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

## Intent

- Goal: the owner can read in Phoenix what a run or turn of an agent did, what it used and cost, where it was asked and how it ended, without reading logs or the journal
- In scope: what a trace holds, for the brain (`docs/specs/brain-records.spec.md`) and the light agent (`docs/specs/text-agent.spec.md`); what the recorder keeps so that the trace can show it
- Out of scope: sessions that group the traces of a conversation; a change to what the journal, the spending alerts or the limits count; a web search price or a changed cost inside Phoenix; new record numbers for the light agent (it gets no caching or web search); criteria 2, 5 and 6 for the light agent; tracing the check of unanswered questions (CASE-B25); a change to Phoenix's service
- Assumptions:
  - A1: in `service.py` only `_trace` and what it calls change, `recorder.py` changes stay small, and `assistant.py` and `limits.py` are left alone unless a criterion cannot be met otherwise, as another run changes them. If wrong: the two runs conflict when merged
  - A2: cached tokens and web searches that are zero in the light agent's records are not shown as anything new, which is what "as far as its records hold the numbers" means. If wrong: the light agent's records must be extended and more code and behaviours change
  - A3: a failed model call has no token numbers, so it shows none and adds nothing to the cost. If wrong: the trace's cost is not `calls_cost` of the calls and criterion 4 is restated

## Existing documents

- `docs/specs/brain-records.spec.md`: one trace per run (BREC-B5), an entry for each model request and tool call (BREC-B6), no conversation name (BREC-B8), a run without an answer is an error with the cause of its last failed request (BREC-B9). Says nothing of nesting, source, cached tokens, cost or call names
- `docs/specs/text-agent.spec.md`: what a turn's trace holds and how it is sent (AGT-B15 to AGT-B19, AGT-B23 to AGT-B27, AGT-B36, AGT-B37, AGT-B45 to AGT-B52). Says nothing of source, cached tokens, searches or cost
- `docs/specs/brain-limits.spec.md`: the research task, the closing request (also a researcher's) and the answer at a limit (BLIM-B9, BLIM-B25)
- `docs/specs/question-journal.spec.md`: how the cost of calls is added up (JRN-B8, JRN-B9)
- `docs/specs/telegram-bot.spec.md`: a trace of the bot's question names no account or conversation (TGB-B42)
- `docs/specs/voice-turn.spec.md`: when a spoken turn and a `voice-check` run are traced (TURN-B21, TURN-B38, TURN-B39)
- `docs/specs/agent-evaluation.spec.md`: each evaluation run is traced in the evaluations' project (AEV-B11)
- `docs/specs/trace-store.spec.md`: the Phoenix service; what a trace holds is not its own
- `docs/adr/phoenix-replaces-langfuse.adr.md`: traces stay on the Pi in Phoenix 23.2.0; no criterion contradicts it
- `docs/research/phoenix-limits-keys-and-cost.rsrch.md`: how Phoenix works out a cost (F18)
- `docs/tasks/phoenix-tracing.task.md`: left cached tokens, web searches, sessions and nested agents to a later task

## Uncertainties

- U1 actors: which source does a `homespeaker voice-check` run have, which is started in a terminal and answers a recorded spoken question? Shapes the source behaviour of the light agent's trace. Route: owner
- U2 terms: does "the closing call at a limit" (criterion 6) include a researcher's closing request, which the brain limits also call a closing request? Shapes which calls get the closing name. Route: docs
- U3 failures: which kind of failure does the run's entry show when the run's own kind is empty (cancelled, stopped, or a voice question given up as too late, whose reply says `TimeoutError`)? Detail of the failure text. Route: plan
- U4 names: under which attribute and `metadata` keys, and with which values, do source, cost, web searches and the limit mark appear? Detail, as Phoenix shows and filters any `metadata` key. Route: plan
- U5 names: what are the names of the ordinary, summary and closing call entries? Detail, any three distinct names meet criterion 6. Route: plan

## Gaps

- G1 spec update: cached tokens and web searches on a model call's entry, brain and light agent. AGT-B16 (`docs/specs/text-agent.spec.md`) states input, output and total tokens only; searched `docs/specs/` for "cache_read", "cached", "searches" in trace behaviours: nothing. Findable
- G2 spec gap: nesting of a research sub-agent's calls below its `task` entry. `docs/specs/brain-records.spec.md` (BREC-B6) states one entry per call, not where it lies; searched for "below", "research": no placement rule. Findable
- G3 spec gap: the source of a question in its trace, brain and light agent; the mechanism is owned by the trace behaviours of `docs/specs/text-agent.spec.md` and `docs/specs/brain-records.spec.md`. Searched `docs/specs/` for "source", "came from" near "trace": nothing (TGB-B42 and BREC-B8 state only what a trace leaves out). Findable
- G4 spec gap: cost and web searches on the run's or turn's entry, and why the cost can differ from Phoenix's. Searched the two specs for "cost": only AGT-B16's cost that Phoenix works out. Findable
- G5 spec update: how a run without an answer shows. BREC-B9 (`docs/specs/brain-records.spec.md`) marks it with the cause of the last failed model request, not with stage and kind, and says nothing of a cancelled or stopped run's kind. Findable
- G6 spec gap: marking a run that answered at a limit, in `docs/specs/brain-records.spec.md`. BLIM-B25 states the reply's sentence only; searched brain-records for "limit": no mark. Findable
- G7 spec gap: names that tell summary and closing calls from ordinary ones, in `docs/specs/brain-records.spec.md`. Searched `docs/specs/` for "summar", "closing" near "trace": nothing. Findable
- G8 spec update: a trace that cannot be built or sent delays no answer and fails no run. AGT-B19, AGT-B25 (`docs/specs/text-agent.spec.md`) state delivery and waiting for the light agent, not building; `docs/specs/brain-records.spec.md` states neither for a run. Findable
- G9 existing behaviour: what a brain run's trace already holds (`src/homespeaker/tracing.py`, `src/homespeaker/brain/recorder.py`): question and answer on the run's entry, keys masked, project `homespeaker`, entry kinds, times, model name and tokens, tool arguments and results (search and page results as titles and addresses), "no result" and "not run" calls as errors, an error entry for a failed request. Searched `docs/specs/brain-records.spec.md` for "question", "answer", "token", "kind", "key": only BREC-B6, BREC-B8 and BREC-B9 touch it. Owner `docs/specs/brain-records.spec.md`. Findable

## Owner decisions

- U1: Which source does the trace of a `homespeaker voice-check` run show?
  - Options: a) terminal, as it is run at a terminal; b) voice, as the question was spoken
  - Default: a
  - If wrong: filtering traces by voice leaves out the `voice-check` runs, or filtering by terminal holds them unexpectedly; one value and one scenario change

## Route

- Deliver: code
- Route: discovery
