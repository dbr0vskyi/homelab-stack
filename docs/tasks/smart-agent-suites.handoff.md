# Hand-off: smart-agent-suites

## Problem

`homespeaker eval` measures the text agent only, so a change to one of the brain's five prompts, its models or tools is not measured. Four suites with 36 owner-approved cases are to run the brain's own code on fixed data and fresh state, with a stand-in researcher for `chat` and `background`, on the shared report, score and merge check.

## Gaps closed

- G1: `docs/specs/brain-evaluation.spec.md` (BEV-B1 to BEV-B14, BEV-B16 to BEV-B19, BEV-B25)
- G2: `docs/specs/brain-evaluation.spec.md` (BEV-B26 to BEV-B31), one spec with G1 as the triage row says; of what a README says, criteria 10 and 12 ask only the cost (BEV-B31), and the rest of its text is left to the plan
- G3: `docs/specs/evaluation-state.spec.md` (EVST-B1 to EVST-B11) and `docs/specs/evaluation.spec.md` (EVAL-B2, EVAL-B13, EVAL-B43, EVAL-B44)
- G4: `docs/specs/evaluation.spec.md` (EVAL-B15, EVAL-B45, EVAL-B46), `docs/specs/evaluation-report.spec.md` (EVAL-B20, EREP-B10, EREP-B11), BEV-B23, BEV-B24
- G5: `docs/specs/evaluation-report.spec.md` (EVAL-B32, EREP-B17, EREP-B18), BEV-B13, BEV-B15
- G6: `docs/specs/agent-evaluation.spec.md` (AEV-B1, AEV-B8, AEV-B22, AEV-B29, AEV-B30, AEV-B39), `docs/specs/evaluation-report.spec.md` (EREP-B5), BEV-B1, BEV-B20 to BEV-B22, BEV-B32
- G7: `docs/specs/evaluation-scores.spec.md` (SCORE-B27) and `docs/specs/evaluation-report.spec.md` (EREP-B19)
- G8: `docs/specs/brain-service.spec.md` (BSVC-B9)
- G9: covered by BRAIN-B21 and BRAIN-AC15, no new document; BEV-B11 links it, and the limit's sentence is BLIM-B25

## Uncertainties closed

- U1: Assumed: the signs and sentences of EVAL-B45 and EVAL-B46 and the link, symbol and word of BEV-B23 and BEV-B24. Read: the brain's prompts, `src/homespeaker/brain/service.py` (lines 71-85), `src/homespeaker/brain/web_addresses.py` (lines 22-25), `src/homespeaker/agent.py` (line 49), `evals/golden.yaml` (line 7). If wrong: the checks change and scores are taken again
- U2: Assumed: "the model could not be asked" is any failed model request that ends a run (refused key, connection, time-out, rate limit, overload, other error status) or time running out while a request waits; not a limit of the agent, a refusal, a wordless answer or a failure the run goes on from (EREP-B19). If wrong: a report is refused or accepted wrongly
- U3: Assumed: the researcher is asked directly, with the fixed date and the question, one research task's limits and page reading open (BEV-B6, BEV-B7). Read: `src/homespeaker/brain/assistant.py` (lines 354-399), BRAIN-B10, BADDR-B1. If wrong: the `researcher` suite is redone
- U4: Assumed: a failed run's answered calls are counted and count toward the limit (EREP-B18); today such a run costs nothing (`src/homespeaker/evaluation/runner.py`, lines 41-77). The 2 dollar limit and its options stay (AEV-B34, AEV-B36). If wrong: a large suite stops early and needs `--limit`
- U5: Assumed: runs of the brain's suites are not traced (BEV-B19), which changes the least: the brain's service sends traces, not the agent (`src/homespeaker/brain/service.py`, lines 755-785). If wrong: one behaviour changes and tracing is added
- U6: Assumed: `answer-check` is exempt, as `homespeaker case-eval` measures it (CEV-B3), and a new prompt is any further prompt of the package (BEV-B32; PRM-B3). If wrong: the test of BEV-B32 changes
- U7: Assumed: a suite records its prompts, the models it asks, the instructions and every tool a request offers (BEV-B20 to BEV-B22), a tool that the Claude API runs by its declaration (EREP-B5); the report of the stand-in enters through the cases fingerprint; lines that code adds are not recorded. If wrong: a score turns stale too often or not at all

## Changed documents

- `docs/specs/brain-evaluation.spec.md`: new
- `docs/specs/evaluation-state.spec.md`: new, split off the case format because `evaluation.spec.md` is near its size limit
- `docs/specs/evaluation.spec.md`: EVAL-B2, B13, B15, B28 (scenario), B40 (scenario), B43 to B46, AC2, AC45 to AC48
- `docs/specs/evaluation-report.spec.md`: EVAL-B20, B32, EREP-B5, B9, B10, B11, B17 to B19, EREP-AC5, AC16 to AC18
- `docs/specs/evaluation-scores.spec.md`: SCORE-B1, B27, AC25
- `docs/specs/agent-evaluation.spec.md`: AEV-B1, B5, B8, B11, B18, B20, B22, B29, B30, B31, B35, B36, B39, the criteria of those that spoke of every run, and its rows of dependencies
- `docs/specs/brain-service.spec.md`: BSVC-B9, BSVC-AC6
- `docs/specs/overview.spec.md`: names the two new specs

## Decisions

- No decision record and no research note: no gap asked for one
- The standing decisions hold: no prompt text changes, no real model or web request, costs written as not measured, score files and clear-drop numbers unchanged apart from SCORE-B27
- The harness gets the general parts (state, part of answer, checks of every answer, failed runs' cost, unasked model); what is the brain's stays in `brain-evaluation.spec.md`
- AEV-B5 is the one rule, for every suite, that nothing is asked of ZTP Kraków or Open-Meteo; it names these two alone, since a brain suite searches the web through the Claude API. BEV-B19 holds only that nothing is traced. What holds only for a turn of the text agent (AEV-B8, B11, B18, B20, B22, B29, B30, B31, B35) says so
- Criterion 2 needs no behaviour: the brain's behaviours (BRAIN and BLIM specs) do not change, so without the new options its requests must stay as they are

## Inferred behaviours

- EVAL-B43 (`not_matches`): from the approved cases 11 and 30, "gives no hours"
- EVST-B5 (`at_least`, `at_most`): from the approved cases 18 and 23
- EVST-B10, EVST-B11: neighbouring spec EVAL-B13 and EVAL-B20
- EREP-B5 (a tool that the provider runs): `src/homespeaker/brain/assistant.py` (lines 124-137) and `src/homespeaker/evaluation/fingerprints.py` (lines 26-29)
- EREP-B18: `src/homespeaker/evaluation/runner.py` (lines 41-77) and JRN-B2, the journal counting failed turns
- BEV-B2: neighbouring spec AEV-B39
- BEV-B11 (the limit's sentence): BLIM-B25; BEV-B12 (a web result): BREC-B16; BEV-B15: BLIM-B22; BEV-B19 (LangSmith): BREC-B7
- BEV-B29, BEV-B30: neighbouring specs AEV-B16, AEV-B17

## Open questions

- None

## Left to the plan

- U8: how a case names a stored time, a task and the unopenable page of case 31; EVST-B1, B3 and B8 settle the kinds
- The stand-in must keep the `task` tool's name and description, so that the answering model sees what it sees in service
- The brain records each call's arguments as one `input` text (`src/homespeaker/brain/recorder.py`, lines 113, 224 and 260), and a reply passes that on (`src/homespeaker/brain/reply_parts.py`, lines 44-46); BEV-B12 needs them by name, and no criterion asks to change what a reply holds
- A request can add `url_sources` to the declaration of page reading (`src/homespeaker/brain/web_addresses.py`, lines 262-269): which declaration the tools fingerprint takes (EREP-B5)
- The lone researcher needs a research task's state: without one `src/homespeaker/brain/limits.py` (lines 369-554) refuses page reads and uses the answering model's counters
- The time and money a lone researcher may use: BEV-B7 names the limits of a task, and in service time and money are bounded for the whole message (BLIM-B7, BLIM-B12)
- What `evals/README.md` and the root README say of the four suites beyond the cost: that there are six suites, how each is run and that only the owner changes their cases
- Given tasks are added to and begun in the task store; `begin` and `halt` for a run mark tasks without working on them
- `eval-check` must build the brain's tools with no key, no request and no write to the home's data folder
- `keep_langsmith_off` in the evaluation; chat memory with the time marks of BRAIN-B34
- A case that gives `earlier`, `report` or reminders to a suite where they do not apply: refuse or ignore
- How many runs each case gets (3 by default, EVAL-B14), so that a clear drop has enough
- The message for an unreadable prompt names `voice-agent` only (`src/homespeaker/cli.py`, lines 339-345)
- A top-level brain import in `agent_evaluation.py` would be a cycle and would load LangChain into the bot (BSVC-B9)
- Docs and tests to update with the code: `evals/sample.yaml` (every kind, EVAL-B28), `evals/README.md` ("two suites", the kinds table), the root README's evaluation section and cost placeholder, `tests/test_eval_suites.py` (lines 96-102), `tests/test_eval_report.py` (lines 262-285), `tests/test_brain_client.py` (lines 366-409)

## Reach

- `src/homespeaker/cli.py` (lines 128-345): `eval`, `eval-accept` and `eval-check`
- `src/homespeaker/agent_evaluation.py` (lines 41-155): measured prompt names, prices, fixed tools and the answer function
- `src/homespeaker/evaluation/runner.py` (lines 41-77): makes each run and turns an error into a failed run
- `src/homespeaker/evaluation/interface.py` (lines 1-44): what the function under test returns
- `src/homespeaker/evaluation/cases.py` (lines 129-156): the case fields, unknown ones refused
- `src/homespeaker/evaluation/checks.py` (lines 70-106): checks each expectation
- `src/homespeaker/evaluation/report.py` (lines 153-164): the cost of a run
- `src/homespeaker/evaluation/fingerprints.py` (lines 1-29): the cases fingerprint covers every field
- `src/homespeaker/evaluation/scores.py` (lines 166-265): accepting, which reads no run error today
- `src/homespeaker/evaluation/merge_check.py` (lines 60-71): computes the current fingerprints
- `src/homespeaker/brain/assistant.py` (lines 124-137, 234-295, 337-440, 465-473): the parts a suite runs, their tools and the LangSmith switch
- `src/homespeaker/brain/limits.py` (lines 369-554): counters, refusals and the `task` call
- `src/homespeaker/brain/tasks.py` (lines 167-417): task store and the chat's task tools
- `src/homespeaker/brain/reminders.py` (lines 119-173): reminder tools and store
- `src/homespeaker/brain/recorder.py` (lines 1-296): what a run records
- `src/homespeaker/brain/service.py` (lines 340-377, 719-785): price refusal, how a reply is made of an answer, traces
- `src/homespeaker/costs.py` (lines 21-47): the journal's cost of calls
- `src/homespeaker/fixed_trams.py` (lines 1-89): the fixed departures
- `src/homespeaker/fixed_weather.py` (lines 1-65): the fixed weather
- `src/homespeaker/telegram/bot.py` (line 30): imports `agent_evaluation`

## Reading list

- `docs/specs/brain-evaluation.spec.md` (BEV-B1 to BEV-B32): what the four suites do and hold
- `docs/specs/evaluation-state.spec.md` (EVST-B1 to EVST-B11): the new case fields and expectations
- `docs/specs/evaluation.spec.md` (EVAL-B2, B4, B5, B13, B15, B43 to B46): the new kinds and checks, and how texts and arguments are compared
- `docs/specs/evaluation-report.spec.md` (EVAL-B32, EREP-B5, B17 to B19): cost, the tools fingerprint and the mark on a run
- `docs/specs/evaluation-scores.spec.md` (SCORE-B27): the refusal
- `docs/specs/agent-evaluation.spec.md` (AEV-B1, B5, B35, B36, B39): the command, what it does not request, the limit and the names
- `docs/tasks/smart-agent-suites.task.md` (lines 27-77): the 36 cases to write
- `src/homespeaker/agent_evaluation.py` (lines 41-155): how a suite is measured today
- `src/homespeaker/cli.py` (lines 128-345): where the suites are picked, priced and checked
- `src/homespeaker/evaluation/cases.py` (lines 26-160): the expectation kinds and case fields to extend
- `src/homespeaker/evaluation/checks.py` (lines 25-106): how each expectation is checked, arguments by exact name
- `src/homespeaker/evaluation/runner.py` (lines 27-77): the scores of a run, and where a failed run loses its tokens
- `src/homespeaker/evaluation/interface.py` (lines 10-44): the result type that gains the spoken part and state
- `src/homespeaker/evaluation/report.py` (lines 80-97, 153-238): what a run holds and how its cost is worked out
- `src/homespeaker/evaluation/scores.py` (lines 166-265): accepting, where the refusal belongs
- `src/homespeaker/evaluation/fingerprints.py` (lines 15-29): what the cases and tools fingerprints hash
- `src/homespeaker/brain/assistant.py` (lines 124-137, 234-295, 337-440): the entry points a run calls
- `src/homespeaker/brain/limits.py` (lines 369-554): the trap for a lone researcher
- `src/homespeaker/brain/recorder.py` (lines 105-296): the model calls and tool calls of a run, arguments as one text
- `src/homespeaker/brain/tasks.py` (lines 167-417): the task store and the chat's task tools a run needs
- `src/homespeaker/brain/reminders.py` (lines 119-173): the reminder store a run is given and read from
- `src/homespeaker/brain/service.py` (lines 719-743): the split of spoken part and answer to share
- `src/homespeaker/costs.py` (lines 21-47): the journal's counting of cost (EREP-B17)
- `src/homespeaker/prompts.py` (lines 22-32): the registry of prompts that the test of BEV-B32 walks
- `evals/misheard.yaml` (lines 1-30): the form of a suite's file
