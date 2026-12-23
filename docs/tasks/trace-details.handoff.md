# Hand-off: trace-details

## Problem

The traces of the brain's runs and of the light agent's turns are flat and leave out the question's source, cached tokens, web searches, cost, the limit mark and the kind of a call, and a run without an answer shows only the cause of its last failed request. The specs now say what each trace shows.

## Gaps closed

- G1: `docs/specs/agent-traces.spec.md` (TRACE-B2, TRACE-B3), for both agents; AGT-B16 stays true as it is
- G2: `docs/specs/brain-records.spec.md` (BREC-B17, BREC-B18)
- G3: `docs/specs/agent-traces.spec.md` (TRACE-B1), for both agents
- G4: `docs/specs/agent-traces.spec.md` (TRACE-B4, with why the cost differs from Phoenix's in its scenarios), `docs/specs/brain-records.spec.md` (BREC-B19); the facts behind the difference are in `docs/research/phoenix-limits-keys-and-cost.rsrch.md` (F20 to F22)
- G5: `docs/specs/brain-records.spec.md` (BREC-B9)
- G6: `docs/specs/brain-records.spec.md` (BREC-B20)
- G7: `docs/specs/brain-records.spec.md` (BREC-B21)
- G8: `docs/specs/agent-traces.spec.md` (TRACE-B5, building), `docs/specs/brain-records.spec.md` (BREC-B22, BREC-B23); for a turn, sending is AGT-B19 and AGT-B25 as they are, and no answer waits for a trace by AGT-B24, TGB-B29, TURN-B38 and TURN-B39
- G9: `docs/specs/brain-records.spec.md` (BREC-B28 to BREC-B16, BREC-B24 to BREC-B27)

## Uncertainties closed

- U1: Assumed: a `voice-check` run counts as terminal, the default of its owner decision, as it is run at a terminal (TRACE-B1). If wrong: one scenario of TRACE-B1, TRACE-AC1 and one value in the code change to voice
- U2: Answered: a researcher's closing request is a closing request too (`docs/specs/brain-limits.spec.md`, line 5 and BLIM-B9, lines 74-81), so BREC-B21 gives it the closing name

## Changed documents

- `docs/specs/agent-traces.spec.md`: new, TRACE-B1 to TRACE-B5 and TRACE-AC1 to TRACE-AC5
- `docs/specs/brain-records.spec.md`: BREC-B9 and BREC-AC8 changed; BREC-B28 to BREC-B27 and BREC-AC21 to BREC-AC20 new; `Depends on` and `Does not own` rows
- `docs/specs/overview.spec.md`: the Purpose names the new spec
- `docs/research/phoenix-limits-keys-and-cost.rsrch.md`: F20 to F22 and conclusion 8, on the difference between the two costs

## Decisions

- U1: default taken a — the trace of a `voice-check` run says terminal
- A turn's entry has no number of web searches: the light agent's records never hold one (triage A2). A run's entry holds it, 0 included (BREC-B19)
- Criterion 3's second half, that a trace names no conversation, chat or account, is BREC-B8 for a run and TGB-B42 for the bot's turns, as they are, and no behaviour repeats them. A spoken, terminal or evaluation turn has none to name: `send_trace` is given no conversation
- The rules that hold for a turn and a run alike are in a spec of their own and not in `docs/specs/text-agent.spec.md`: that file is at 379 of its 400 lines and close to 30 KB, and the rules are not the text agent's alone. `text-agent.spec.md` is unchanged
- The tokens of a model with no held price add nothing to a trace's cost, as `calls_cost` counts them (`src/homespeaker/costs.py`, lines 21-43; `tests/test_costs.py`, lines 88-92); TRACE-B4 says so

## Inferred behaviours

Each states what a run's trace already holds (G9); no criterion asks for it.

- BREC-B28: read in `src/homespeaker/brain/service.py` (lines 63-70, 307-318) and `src/homespeaker/tracing.py` (lines 262-272); the entry's times are tested in `tests/test_tracing.py` (lines 346-372)
- BREC-B29: tested in `tests/test_tracing.py` (lines 346-383, and 429-472 for masking); the answer without the limit sentence is read in `src/homespeaker/brain/service.py` (lines 278-295)
- BREC-B12: read in `src/homespeaker/tracing.py` (lines 253-256)
- BREC-B13: read in `src/homespeaker/brain/recorder.py` (lines 69-104) and `src/homespeaker/tracing.py` (lines 282-302)
- BREC-B24: read in `src/homespeaker/brain/recorder.py` (lines 115-161) and `src/homespeaker/tracing.py` (lines 304-322)
- BREC-B25: read in `src/homespeaker/brain/recorder.py` (lines 44-67, 77-141) and `src/homespeaker/tracing.py` (lines 294-322)
- BREC-B26: read in `src/homespeaker/brain/recorder.py` (lines 54-61, 79-84, 143-161)
- BREC-B27: read in `src/homespeaker/tracing.py` (lines 262-322)
- BREC-B14: read in `src/homespeaker/brain/recorder.py` (lines 44-52, 106-113) and `src/homespeaker/brain/service.py` (line 259); that the entry of a cancelled request is there is tested in `tests/test_brain_records.py` (lines 375-376)
- BREC-B15: refused calls tested in `tests/test_brain_records.py` (lines 379-424); a failed call and one without a result read in `src/homespeaker/brain/recorder.py` (lines 54-61, 127-141)
- BREC-B16: read in `src/homespeaker/brain/recorder.py` (lines 143-195)

## Open questions

- None

## Left to the plan

- U3 (Detail): the kind a run's entry shows when the run has no kind of its own (cancelled, stopped, or a voice question given up as too late, whose reply says `TimeoutError`); the trace call already passes `kind or "CancelledError"` (`src/homespeaker/brain/service.py`, line 259)
- U4 (Detail): the attribute and `metadata` keys and values of source, cost, the run's number of searches and the limit mark; the cache attribute names are fixed by TRACE-AC2
- U5 (Detail): the three names of the model-call entries
- `tracing.py` cannot import `homespeaker.costs` as the modules stand: `costs.py` imports `PRICES` from `agent_evaluation.py`, which imports `tracing` (a cycle)
- `calls_cost` takes no `FailedModelCall`; a call without a reply holds no numbers and adds nothing (triage A3)
- A turn or run without a model call costs 0, as `calls_cost` of no calls
- ALR-B1 says that a call of a model with no held price counts as costing nothing in a month's cost, while `calls_cost` counts its searches. No such call has a search today: the brain asks no such model (BLIM-B22) and the text agent searches nothing
- The recorder is not told which request closes: `limits.py` (lines 355-411) sets `tool_choice` to none and usually appends a message, but none behind an open web use; a summary request carries the metadata `lc_source` = `summarization` (`assistant.py`, lines 209-224). Whether the callback's arguments show either was not checked
- The recorder keys calls by `run_id` and reads no `parent_run_id`; how Deep Agents ties a researcher's runs to its `task` call was not verified (no library source in the workspace). `limits.py` marks the current task in a context variable (lines 253-261, 472-484), which `recorder.py` cannot import (`limits.py` imports the recorder)
- Requests of a run go one at a time (BLIM-B20), so the times of two tasks' entries do not tell them apart
- No record has an id, a parent or a kind (`records.py`, lines 12-47); the light agent builds the same records, so a new field needs a default
- Criterion 8: the limits, the reply and the journal read `recorder.model_calls` (`limits.py` 287-288, `service.py` 175 and 277); requests without a reply and refused calls stay out of it, and it gains no entry
- What the recorder newly keeps must not fail a run: its callbacks run where the request is made (`recorder.py`, line 28)
- What the trace newly works out (cost, names, nesting) belongs inside the guarded build of `tracing.py` (lines 182-193), or TRACE-B5 does not hold for it
- The limit mark is set before the run's answer is read (`limits.py` 437-440, `assistant.py` 275-276): BREC-B20 marks only a run that has an answer
- The brain's source is `run.incoming.source`, but `run.terminal` wins: `homespeaker think` sends `telegram` (`brain/client.py`, lines 52-58). `send_trace` takes no source, so each caller of the light agent has to give one
- The light agent's turn entry keeps the cause of its failed call as AGT-B45 says; only the run's error text changes, though both come from one builder (`tracing.py`, lines 324-328)
- Tests that pin today's form: the turn entry's exact attributes (`tests/test_tracing.py`, lines 139-143, 247), the run's error text (lines 379-380) and the entry name `model-call` of a run (`tests/test_brain_records.py`, lines 365-376, 415-424)
- The tool entries of a run hold the arguments as one text under `input`, not as the object the model gave (`recorder.py`, lines 66, 125, 154); no test pins the form and no behaviour states it. What LangChain puts into that text for a `task` call was not checked
- A message refused as busy starts no run and has no trace (`service.py`, lines 139-140); a crash loses the trace of the runs under way, as BASK-B13 loses their replies
- A stop of the service waits for traces still being sent (`service.py`, lines 380-381)
- The trace and the journal write both run through `asyncio.to_thread` (`service.py`, lines 263 and 309), so many traces waiting on a dead Phoenix at once could hold up a journalled reply, which BREC-B23 does not allow
- Traces stored before the change keep their old form; F20 to F22 hold for Phoenix 23.2.0, the version that `docker-compose.yml` names (TRC-B2)

## Reach

- `src/homespeaker/cli.py` (lines 55-89): `ask` calls `send_trace`
- `src/homespeaker/agent_evaluation.py` (lines 22, 32-35, 50-52): calls `send_trace` for an evaluation and holds the prices that `costs.py` uses
- `src/homespeaker/gateway/turn.py` (lines 197-239): a spoken turn calls `send_trace` with its stage times
- `src/homespeaker/telegram/brain.py` (lines 59-65): the bot calls `send_trace` in a background task
- `src/homespeaker/voice/check.py` (lines 89-102): `voice-check` calls `send_trace`
- `src/homespeaker/brain/client.py` (lines 52-58): sets the terminal flag the source rests on
- `src/homespeaker/brain/messages.py` (lines 20-36): the sources a message can name
- `src/homespeaker/agent.py` (lines 203-209): builds the light agent's model-call records, with input and output only

## Reading list

- `docs/specs/agent-traces.spec.md` (TRACE-B1 to TRACE-B5, TRACE-AC1 to TRACE-AC5): the behaviours both traces share
- `docs/specs/brain-records.spec.md` (BREC-B9 to BREC-B27, BREC-AC8 to BREC-AC20): the behaviours of a run's trace
- `docs/specs/text-agent.spec.md` (lines 168-325, AGT-B15 to AGT-B19, AGT-B46, AGT-B51, AGT-B52): what a turn's trace holds already, which BREC-B13 and BREC-B24 to BREC-B27 link
- `docs/specs/brain-limits.spec.md` (lines 3-5, BLIM-B9, BLIM-B20, BLIM-B25): what a closing request is, one request at a time and the limit sentence
- `docs/specs/question-journal.spec.md` (JRN-B8, JRN-B9): the numbers of a call and how cost is added up
- `docs/research/phoenix-limits-keys-and-cost.rsrch.md` (F18, F20 to F22): the names Phoenix reads and where its costs differ
- `src/homespeaker/tracing.py` (lines 112-330): builds and sends both traces
- `src/homespeaker/brain/recorder.py` (lines 23-195): what a run keeps of its calls
- `src/homespeaker/brain/service.py` (lines 63-98, 165-183, 249-318): where a run ends and is traced
- `src/homespeaker/brain/limits.py` (lines 253-261, 315-492): the closing decision and the research task, to be read and left as they are if possible
- `src/homespeaker/brain/assistant.py` (lines 184-225, 322-376): the summary request and the researcher
- `src/homespeaker/records.py` (lines 12-56): the records both agents fill
- `src/homespeaker/brain/messages.py` (lines 20-36): the sources a message to the brain can name
- `src/homespeaker/brain/client.py` (lines 52-58): the terminal flag of `homespeaker think`
- `src/homespeaker/costs.py` (lines 11-43): the cost of the calls and the import that makes the cycle
- `src/homespeaker/agent_evaluation.py` (lines 22-35, 40-55): the prices and the evaluation's trace
- `src/homespeaker/cli.py` (lines 55-90): the terminal's trace
- `src/homespeaker/gateway/turn.py` (lines 197-239): the spoken turn's trace
- `src/homespeaker/telegram/brain.py` (lines 55-65): the bot's trace
- `src/homespeaker/voice/check.py` (lines 89-102): the trace of `voice-check`
- `tests/test_tracing.py` (lines 100-265, 346-426, 575-599): assertions on both traces
- `tests/test_brain_records.py` (lines 101-182, 327-448): the brain's trace tests
- `tests/test_costs.py` (lines 88-92): pins what a model with no held price costs
- `tests/fake_claude_brain.py` (lines 55-105, 157-181): the fake API that bills searches and cache tokens
