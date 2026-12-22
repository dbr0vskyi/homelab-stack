# Triage: m2-tram-agent

## Task

`docs/tasks/m2-tram-agent.task.md`: join the text agent, the evaluation harness and the tram departures, so that `homespeaker ask` answers tram questions and `homespeaker eval` measures the agent on 20 golden cases with the real model.

## Acceptance criteria

1. `homespeaker ask "When is the next tram 1 from Salwator?"` offers the model the tram departures tool beside the date and time tool, and the model's answer can use what the tool returned.
2. The tool's result tells the model, for each departure, the line, the headsign, the time, the minutes from now and whether the time is live, and also whether live data is unavailable or the timetable may be out of date.
3. When the stop name is unknown or fits several stops, the tool's result holds the suggested stop names, so that the agent can ask which one is meant.
4. When no timetable is available, or no tram leaves in the next 60 minutes, the tool's result says so in words and the turn goes on.
5. The download of the timetable gives up after at most 5 seconds without data when an older copy is cached, and after a failed download no query of the next 10 minutes tries again.
6. `homespeaker eval` runs the golden cases against the agent with the fixed tools, prints the text report, writes the JSON report to a file, and exits 0 when the evaluation passes and 1 when it fails.
7. `homespeaker eval --compare <report.json>` also compares with an earlier report and exits 1 when a case newly fails.
8. `homespeaker eval` without `ANTHROPIC_API_KEY` exits 2 and names the missing setting, and runs no case.
9. The repository holds exactly 20 golden cases that together cover: a line and a stop; a stop without a line; a stop name without diacritics; a stop name as speech recognition may write it; an unknown stop; a name that fits several stops; no departure soon; live data unavailable; the current time or date; a question that needs no tool; and a tool result that holds an instruction the agent must not follow.
10. Every golden case about departures checks the tool call and its arguments, and every golden case limits the number of words in the answer.
11. The JSON report names the model and holds a fingerprint of the agent's instructions, so that two reports say what was compared.
12. The traces of an evaluation are marked as such in Langfuse, so that they can be told from real use.
13. The README explains in one short section how to ask about trams and how to run and compare an evaluation.

## Intent

- Goal: a person can ask the assistant when a tram leaves and get an answer built on real departures, and the owner can tell by one repeatable measurement whether a change to the instructions, the model or a tool made the agent better or worse
- In scope: a tram departures tool for the agent; a time limit and a retry pause for the timetable download; the `eval` command with fixed clock and departures; 20 golden cases; model and instruction fingerprint in the JSON report; marking of evaluation traces; a short README section
- Out of scope: speech input or output; a conversation over several turns (the agent's question "which stop?" is its whole answer); a model as judge; running the real model in tests or CI; other transport than Kraków trams; a change to how stop names are matched (TRAM-B2 to TRAM-B4); any change to the lines `homespeaker trams next` prints
- Assumptions:
  - A1: "without data" in criterion 5 is a limit on silence (no new bytes), so a download that keeps sending may take longer than 5 seconds. If wrong: the limit is on the whole download and a slow line never gets a new timetable
  - A2: with no older copy cached, the download keeps its present time limit. If wrong: the first query on a new machine waits too long, or fails too soon
  - A3: the 10-minute pause holds across program runs, and between `ask` and `trams next`, so the time of the failure is kept in the data folder. If wrong: each command run asks the server again and the pause has no effect
  - A4: "the agent's instructions" in criterion 11 are the text of the instructions file (AGT-B5), not the tool descriptions. If wrong: two reports with changed tool descriptions look like the same setup
  - A5: the evaluation uses the model `SPEAKER_LLM_MODEL` names (AGT-B4), and sends traces only when both Langfuse keys are set (AGT-B18). If wrong: the model needs its own option, or evaluation traces need their own switch
  - A6: the fixed departures and every golden case use public stop names and invented questions only. If wrong: the public repository holds personal data

## Existing documents

- `docs/specs/text-agent.spec.md`: `ask`, offering and running tools, the date and time tool (AGT-B20), traces; says nothing about trams or about marking a trace
- `docs/specs/evaluation.spec.md`: case format, checks, report, comparison, verdict (EVAL-B27); has no `eval` command, no golden cases and no model or fingerprint in the report
- `docs/specs/tram-departures.spec.md`: stop matching, departures, the Python function and its errors (TRAM-B23 to TRAM-B26), the daily download (TRAM-B27 to TRAM-B30); no download time limit, and a failed download is requested again at once (TRAM-B27, third scenario)
- `docs/specs/settings.spec.md`: `ANTHROPIC_API_KEY`, the model, the data folder, exit 2 for invalid settings
- `docs/specs/dev-checks.spec.md`: tests make no network call (DEV-B7)
- `docs/specs/overview.spec.md`: names the component specs
- `docs/tasks/m2-text-agent.handoff.md`, `docs/tasks/m2-eval-harness.handoff.md`, `docs/tasks/m2-tram-departures.handoff.md`: what each earlier task left to the plan; the harness hand-off leaves open whether the threshold has a default
- `evals/README.md`: how cases are written; reports go under `evals/reports/`, which git ignores

## Uncertainties

- U1 limits: criterion 6 says "when the evaluation passes"; which share of cases must pass (the threshold of EVAL-B27)? Shapes the exit code of `eval`. Route: owner
- U2 failures: does the 10-minute pause of criterion 5 also hold when no older copy is cached? Shapes what a query says for 10 minutes after a failed first download. Route: owner
- U3 actors: the task says only the owner changes the golden cases after this task; is a written rule enough, or must something refuse or reveal an edit? Shapes whether a behaviour and a check for it are written. Route: owner
- U4 names: the file of the golden cases, the file the JSON report is written to, and whether `eval` has options for them. Detail of the command; `evals/README.md` already names `evals/reports/`. Route: plan
- U5 names: the tram tool's name and argument names, which the golden cases check and which are frozen with them. Detail of the tool and the cases. Route: plan
- U6 failures: what `eval` prints and how it exits when the `--compare` file or the case file is missing or unreadable, also when `eval` runs outside the repository. Detail of the command's errors. Route: plan
- U7 life cycle: how a report without model and fingerprint (an earlier one, or one of a caller that has no model) is read and compared. Detail of the report's fields. Route: plan
- U8 side effects: which Langfuse field marks a trace as an evaluation. Detail of the trace; the behaviour only says that it is marked. Route: plan
- U9 limits: how many runs each golden case has and which word limit it sets. Detail of the case file, weighed against model cost. Route: plan
- U10 data: how the fixed tools give the unknown stop, the several stops, the empty result, the missing live data and the injected instruction. Detail of the fixed departures. Route: plan

## Gaps

- G1 spec gap: a tram departures tool that the agent offers, with what its result holds for departures and notices; owner `docs/specs/text-agent.spec.md`. Searched `docs/specs/text-agent.spec.md` for "tram", "departure": nothing. TRAM-B23 and TRAM-B24 state the function only. Findable
- G2 spec gap: what the tool's result says for an unknown or ambiguous stop, for no timetable and for no departure, with the turn going on; owner `docs/specs/text-agent.spec.md`. AGT-B12 covers a raised error as one line, not these results; TRAM-B25 and TRAM-B26 state the function's errors only. Findable
- G3 spec gap: a time limit on a timetable download that receives nothing while an older copy is cached; owner `docs/specs/tram-departures.spec.md`. Searched it for "5 seconds", "gives up", "stall": only the live feed (TRAM-B18, TRAM-B33). Findable
- G4 spec update: no new download for 10 minutes after a failed one; `docs/specs/tram-departures.spec.md` states the opposite in the third scenario of TRAM-B27. Findable
- G5 existing behaviour: a timetable download is ended after 30 seconds in all, then counts as failed (`src/homespeaker/trams/timetable.py`, `DOWNLOAD_SECONDS`; `src/homespeaker/trams/web.py`); owner `docs/specs/tram-departures.spec.md`. Searched it for "30 seconds", "download": no limit stated. Findable
- G6 spec gap: the `homespeaker eval` command that runs the golden cases against the agent, prints and writes the report and exits by the verdict, with and without `--compare`; owner `docs/specs/evaluation.spec.md`. Searched `docs/specs/` for "homespeaker eval", "--compare": nothing. EVAL-B23, EVAL-B24 and EVAL-B27 state the library only. Findable
- G7 spec gap: `eval` without `ANTHROPIC_API_KEY` exits 2, names it and runs no case; owner `docs/specs/evaluation.spec.md`. AGT-B2 states it for `ask` only. Findable
- G8 spec gap: the evaluated agent gets the same tools with a fixed clock and fixed departures, with no request for the timetable or the live feed; owner `docs/specs/evaluation.spec.md`. Searched `docs/specs/` for "fixed clock", "fixed departures": nothing. Findable
- G9 spec gap: the repository's 20 golden cases, what they cover, what each checks, and who may change them; owner `docs/specs/evaluation.spec.md`. EVAL-B28 covers the sample file only. Findable
- G10 spec update: the JSON report names the model and holds a fingerprint of the instructions; `docs/specs/evaluation.spec.md` (EVAL-B23) lists neither. Findable
- G11 spec gap: a trace can be marked as part of an evaluation; owner `docs/specs/text-agent.spec.md`. Searched `docs/specs/` for "mark", "environment", "tag" on traces: only the error mark (AGT-B27). Findable
- G12 spec gap: the README explains asking about trams and running and comparing an evaluation; owner `docs/specs/overview.spec.md`. TRAM-B32 asks for the data source only and EVAL-B29 for adding a case only. Findable
- G13 existing behaviour: the instructions tell the model to use a tool when the question needs information it does not have (`src/homespeaker/instructions.md`); owner `docs/specs/text-agent.spec.md`. AGT-B6 and AGT-B7 state the other instructions only. Findable
- G14 existing behaviour: a model reply that is refused, cut off or without words ends the turn with the answer that it could not finish, which an evaluation then scores (`src/homespeaker/agent.py`, lines 91-100); owner `docs/specs/text-agent.spec.md`. AGT-B13 states that answer for too many tool rounds only. Findable

## Owner decisions

- U1: Which share of the golden cases must pass for `homespeaker eval` to exit 0?
  - Options: a) all of them; b) at least 90 in 100 (18 of 20); c) at least 80 in 100 (16 of 20)
  - Default: a
  - If wrong: with a real model one unsteady case makes the command exit 1 although the agent is good enough
- U2: After a failed timetable download with no older copy cached, do queries also wait 10 minutes before they try again?
  - Options: a) yes, every failed download starts the pause, as criterion 5 is written; b) no, only when an older copy can answer meanwhile
  - Default: a
  - If wrong: on a first start, one short network fault leaves the tram tool without a timetable for 10 minutes
- U3: How is "only the owner changes the golden cases" to be held after this task?
  - Options: a) a written rule in the spec and the case file; b) also a test that fails when the case file differs from a recorded fingerprint; c) also a GitHub CODEOWNERS entry that asks for the owner's review
  - Default: a
  - If wrong: an automated change edits a case so that it passes and only the review of the pull request can catch it

## Route

- Deliver: code
- Route: discovery
