# Triage: smart-agent-suites

## Task

`docs/tasks/smart-agent-suites.task.md`, with the standing decisions added to the run's request. Four evaluation suites (`chat`, `background`, `researcher`, `voice-research`) with 36 owner-approved cases for the smart agent's five prompts, on the shared base of `docs/tasks/eval-scores.task.md`. The cases are listed under "The approved cases" in the task file, with their must-pass marks; their numbers are used below only to point at them.

Standing decisions of the run, which change no criterion: the 36 cases, their questions, meaning and must-pass marks do not change, and how a case is checked in code is the run's choice; the run makes no real model call and no real web request; the measured costs of criterion 10 cannot be known, so the README gets the place for them, says that they are not measured, and the code report names this as the open part of criterion 10, with no number estimated; the run owns the changes in `src/homespeaker/brain/` that the criteria need and nothing else there, and no prompt text changes; `main` is not merged; the numbers of a clear drop, the score files and the merge check stay as `docs/specs/evaluation-scores.spec.md` has them, apart from what criterion 13 adds; the questions and expectations of `evals/golden.yaml` and `evals/misheard.yaml` do not change.

## Acceptance criteria

1. `homespeaker eval chat`, `background`, `researcher` and `voice-research` each run their suite against the smart agent's own code with the prompts, models and limits it uses in service, and give the shared report.
2. Without the new options, the smart agent sends the same requests as before this change.
3. An evaluation reaches neither the running service, its data folder, the outbox, the journal nor Telegram, and asks ZTP Kraków and Open-Meteo nothing.
4. A case can state what must be stored after its run: reminders with their time or a range of times and a text, how many there are, and which background tasks were started, cancelled or left.
5. A case can give the tasks and reminders that exist before it, and the report of the stand-in researcher, also one that found nothing.
6. No state of a run is seen by another run.
7. In `chat` and `background` the web is never asked, and a case can require that the researcher was or was not given a task.
8. For `voice-research` a case can check the spoken part and the full answer separately, and every case checks the spoken part's length and that it holds no link or symbol.
9. Every answer of every suite is checked for Markdown signs and for the sentence of an unfinished run, without repeating that in each case.
10. The cost in the report includes web searches and cached input, as the journal counts them, and the README gives the measured cost of one full run of each suite.
11. Each of the five prompts is measured by at least one suite, and a test fails when a new prompt has none.
12. The four case files hold the 36 approved cases, each with what a correct run is and with must-pass where the list says MUST, and a test counts them.
13. A report in which a run ended because the model could not be asked, as in an outage or with a refused key, cannot be accepted as a score of any suite, also not as its first. The message says to evaluate again.
14. A test that runs without a key and a network goes through each new suite with a fake model, so that a broken suite is noticed before money is spent.

## Intent

- Goal: a change to a prompt, model or tool of the smart agent that makes its answers worse, or breaks a safety or honesty case, is seen before it is merged, and a failure points at the prompt at fault
- In scope: the four suites and their case files; what a case can give before a run and require after it; the checks made on every answer; running the smart agent's own code on fixed data, fresh state and (in `chat` and `background`) a stand-in researcher; cost with searches and cached input; refusing a score from a run that could not ask the model; the README
- Out of scope: changing a prompt because a case fails (the report lists such cases); the judge; `src/homespeaker/agent.py`, `trams/`, `voice/`, `gateway/`, `telegram/`; a real evaluation or a committed score in this run; changing the numbers of a clear drop or the golden and misheard cases
- Assumptions:
  - A1: "what a correct run is" (criterion 12) is carried in the case file by each case's expectations together with its notes for a judge (`judge`). If wrong: the four case files gain another field and are written again
  - A2: the stand-in takes the place of the researcher only; the answering model is offered the same tools and instructions as in service. If wrong: `chat` and `background` measure something other than the service, and their cases and scores are redone
  - A3: criteria 9, 10 and 13 change the shared base, so what of them applies to `voice-agent` and `misheard` too (13 says "any suite") does not change their cases; `evals/scores/` holds no score yet, so no accepted score turns stale. If wrong: those two suites need a new real evaluation

## Existing documents

- `docs/specs/evaluation.spec.md`: the case format, kinds of expectation, runs, further runs and the cost limit; nothing on state before or after a run or on checks for a whole suite
- `docs/specs/evaluation-report.spec.md`: report shape, fingerprints, scores per expectation, cost from input and output tokens
- `docs/specs/evaluation-scores.spec.md`: accepting a score and the merge check
- `docs/specs/agent-evaluation.spec.md`: `homespeaker eval` for the text agent only, the measured prompts `voice-agent` and `spoken-lines`, fixed clock, trams and weather
- `docs/specs/brain.spec.md`, `docs/specs/brain-tasks.spec.md`, `docs/specs/brain-limits.spec.md`, `docs/specs/reminders.spec.md`, `docs/specs/brain-web-addresses.spec.md`: what the smart agent does in service
- `docs/specs/brain-service.spec.md`: only the service loads LangChain and Deep Agents (BSVC-B9)
- `docs/specs/prompts.spec.md`: the seven prompts and their names (PRM-B2)
- `docs/specs/question-journal.spec.md`: what the journal counts as cost (JRN-B9)
- `docs/adr/merge-check-runs-no-model.adr.md`, `docs/adr/only-clear-drops-block-a-merge.adr.md`, `docs/adr/smart-agent-on-a-narrowed-deep-agents-harness.adr.md`: no criterion contradicts them
- `docs/tasks/eval-scores.task.md`: the shared base this task builds on

## Uncertainties

- U1 terms: what counts as a Markdown sign, a link, a symbol, a word of the spoken part (BRAIN-B20 says 25) and "the sentence of an unfinished run" (criteria 8 and 9)? The code has several such sentences: the service's "could not finish", "could not answer" and "a limit was reached" replies and the memory note "(This message was not finished.)"; some are added by the service and not by the agent (`src/homespeaker/brain/service.py`, `reply_parts.py`, `web_addresses.py`). Shapes what every answer is checked for and what of a reply is checked. Route: code
- U2 failures: which endings of a run count as "the model could not be asked" (criterion 13): refused key, connection, time-out, rate limit, overload, another status; also when only a research task's or a summary's request failed and an answer still came; and how a run that ended at one of the agent's own limits differs. Shapes what the report records and what is refused. Route: code
- U3 existing behaviour: how is the researcher measured alone: asked directly and not through the answering model, with which task text and date, which research limits and which page-reading setting (a fresh chat's, BADDR-B1, or closed)? In service it only runs inside a message's or a task's run (`assistant.py`, `limits.py`). Shapes what the `researcher` suite gives and measures. Route: code
- U4 limits: what does a run that raised or stopped at a limit cost in the report and towards the 2 dollar limit (today it states no tokens and adds nothing, EVAL-B40), and does that limit suit suites of this size with two models and searches? Shapes the cost behaviours. Route: code
- U5 side effects: is each run of the new suites traced to the project of evaluations, as the voice agent's are (AEV-B11)? Criterion 3 does not name Phoenix. Shapes a behaviour on tracing. Route: docs
- U6 scope: in criterion 11, is `answer-check` (measured by `homespeaker case-eval`, not by a suite) exempt, and is a "new prompt" any further prompt file of the package? Shapes what the test fails on. Route: docs
- U7 data: for each new suite, which prompts, models and tool definitions does its report record, so that its score turns stale when they change (the stand-in researcher, the `task` tool's description, the web tools, lines that code adds)? Shapes SCORE-B11 for these suites. Route: code
- U8 names: how does a case name what it requires or gives: a stored reminder's text and time range (ends included or not), a task whose name the model chose, and the address of the page that cannot be opened (case 31)? Detail of the case format. Route: plan

## Gaps

- G1 spec gap: evaluating the smart agent: its four suites on its own code, models and limits, fixed clock and data, a stand-in researcher with no web in `chat` and `background`, fresh temporary state per run, no real task worked on, nothing of the running home reached, and the run with a fake model (criteria 1, 2, 3, 6, 7, 14). No spec owns it; `agent-evaluation.spec.md` is the text agent's. Searched `docs/specs/` and `.tempergraph/capabilities.md` for "evaluation", "stand-in", "suite": only the text agent's and the check's. Findable
- G2 spec gap: the case files of the smart agent's suites: the 36 approved cases, their must-pass marks, what a correct run is, only the owner changes them, no personal data, and what the README says of them and of their cost (criteria 10, 12). Owner is the capability of G1; AEV-B12 to AEV-B17 state the like for the golden cases only. Findable
- G3 spec update: a case gives what exists before its run and the stand-in's report, and requires stored reminders and tasks, a task given or not to the researcher, and the spoken part and full answer each (criteria 4, 5, 7, 8). `docs/specs/evaluation.spec.md` owns the case format; EVAL-B2 and EVAL-B13 have none of it. Findable
- G4 spec update: checks that a suite makes on every answer without a case stating them, and how they appear as failures and scores (criteria 8, 9). `docs/specs/evaluation.spec.md` (EVAL-B15 passes a run on its case's expectations alone) and `docs/specs/evaluation-report.spec.md` (EREP-B10). Findable
- G5 spec update: cost with web searches and cached input, each call at its own model, a suite with more than one model and a model without a price (criterion 10). `docs/specs/evaluation-report.spec.md` (EVAL-B32, EVAL-B36 count input and output only), with EVAL-B40, AEV-B18 and AEV-B35; the journal's counting is JRN-B9. Findable
- G6 spec update: what `homespeaker eval` states and measures for a suite of the smart agent, and which names a suite's `prompts` may hold, with every prompt measured (criteria 1, 11). `docs/specs/agent-evaluation.spec.md` (AEV-B1, AEV-B8, AEV-B22, AEV-B29, AEV-B30, AEV-B39 allow the text agent's only). Findable
- G7 spec update: a report with a run whose model could not be asked is not accepted (criterion 13). `docs/specs/evaluation-scores.spec.md` owns accepting; `docs/specs/evaluation-report.spec.md` what a failed run records (EREP-B13 keeps the error text alone). Findable
- G8 spec update: `homespeaker eval` and the merge check need the smart agent's code and tools, while BSVC-B9 and BSVC-AC6 say no command but `brain` loads LangChain or Deep Agents (criteria 1, 14). `docs/specs/brain-service.spec.md`. Findable
- G9 existing behaviour: a voice answer is split into the spoken part and the full answer by the service, after the agent has answered, so an evaluation has to split it the same way (criterion 8). `docs/specs/brain.spec.md`. Covered by BRAIN-B21 and BRAIN-AC15

## Owner decisions

None

## Route

- Deliver: code
- Route: discovery
