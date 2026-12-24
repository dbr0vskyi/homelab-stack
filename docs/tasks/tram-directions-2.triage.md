# Triage: tram-directions-2

## Task

`docs/tasks/tram-directions.task.md`: every tram named in a spoken answer comes with where it goes, and an answer that no tram leaves says for which directions that holds. The departure board, the tram tool's result, the voice agent's prompt and the fixed departures of an evaluation change. The task file holds the exact wording of the two added sentences (section 2) and of the new prompt paragraph (section 3), which the criteria below call "above".

## Acceptance criteria

1. For a stop with no departure in the next 60 minutes and no line given, `next_departures` gives the headsigns of the trips that leave the stop on a service of today or tomorrow, each once, the one of the most trips first and equal ones in alphabetical order; a trip that ends at the stop adds none.
2. For a line that stops at the stop and has no departure in that time, it gives the headsigns of that line's trips only, also while other lines leave.
3. For a line that never stops at the stop, it gives the headsigns of every line's trips there when no tram leaves in that time, and none when one does.
4. When no trip of today's and tomorrow's services leaves the stop, of the line asked for if it stops there, it gives the headsigns of those whose service runs on another date the timetable covers; when there are none either, it gives no directions.
5. When there is a departure to tell of, it gives no directions, and the command `homespeaker trams next` prints what it prints today.
6. With no departure and one to three directions, the tool's result holds them in `directions` and its message ends with the first added sentence above; this holds with no line, with a line that stops there and with one that never does.
7. With no departure and more than three directions, the tool's result holds no `directions` and its message ends with the second added sentence above; with no directions, the result is what it is today.
8. The tool's description is what it is today.
9. Every model call of the voice agent carries the new paragraph of the prompt, word for word and at the place named, and the rest of the prompt is unchanged.
10. In an evaluation, `Kopiec Wandy` gives the directions `Dworzec Towarowy` and `Pleszów` and no departure, and the fixed departures of every other stop are what they are today.

## Intent

- Goal: a person who hears an answer about trams knows which way each named tram goes, and, when told that none leaves, knows which directions that covers, without the answer becoming too long to be spoken.
- In scope: directions from the departure board, the tool's result, one paragraph of the voice agent's prompt and the fixed departures of an evaluation, as follows.
  - `next_departures` gives directions, from the timetable alone, when it has no departure to tell of.
  - The tool's result with no departure: with 1 to 3 directions it holds `directions` and its message gains ` Say so for the directions given, which are where such trams run at other times.`; with more than 3 it holds none and the message gains ` That holds for every direction, so say 'in any direction'.`; with none it is as today.
  - One new paragraph in `src/homespeaker/instructions.md`, on one line, between the line that ends `and never repeat a time from an earlier answer.` and the line that begins `You do not know which stops there are.`, word for word as in section 3 of the task file.
  - `src/homespeaker/fixed_trams.py` gives directions as `next_departures` would.
- Out of scope: the items below, which the task leaves as they are.
  - The first tram after the next 60 minutes.
  - Any file under `evals/`, cases and accepted scores alike. `homespeaker eval-check` fails on the run's branch until the operator evaluates with the real model; the task says this is expected.
  - `src/homespeaker/brain/`, `src/homespeaker/telegram/`, `src/homespeaker/tracing.py`, `tests/test_trams_speed.py` and the firmware. The smart agent gets the new tool result through the shared tool; its prompts stay.
  - The tool's description, and what `homespeaker trams next` prints.
  - Measuring what the model says; tests prove only what the instructions, the function and the result hold. No new dependency.
- Assumptions: None

## Existing documents

- `docs/specs/tram-departures.spec.md`: the departures of the next 60 minutes, what the function returns (TRAM-B23, TRAM-B24), a line that never stops there (TRAM-B44, TRAM-B45), trips that end at the stop (TRAM-B11), the command's output (TRAM-B19 to TRAM-B22) and the query time (TRAM-B31). States nothing about directions
- `docs/specs/tram-departures-tool.spec.md`: the tool's result, the result with no departure (AGT-B33, TTOOL-B6) and one sentence of the description (TTOOL-B8). States nothing about directions
- `docs/specs/text-agent-instructions.spec.md`: what the prompt asks of the model. AGT-B64 and AGT-AC63 say its line comes right after the line of AGT-B42, which is where the task puts the new paragraph
- `docs/specs/agent-evaluation.spec.md`: the fixed data of an evaluation (AEV-B4) and a line with no fixed departure (AEV-B19). States nothing about directions
- `docs/specs/agent-cases.spec.md`: the fixed data hold public names only (AEV-B17)
- `docs/specs/brain-evaluation.spec.md`: the brain's evaluation uses the same fixed data (BEV-B14)
- `docs/specs/evaluation-scores.spec.md`: a score that no longer fits the prompt fails the merge check (SCORE-B11)
- `docs/research/line-never-stops-tool-message.rsrch.md`: named by the search for trams; concerns the message for a line that never stops there

## Uncertainties

- U1 data: "the one of the most trips first": is a trip of the timetable counted once, or once for each of today and tomorrow on which its service runs? Shapes the order of the directions. Route: docs
- U2 names: what is the field of the function's result that holds the directions called, and where does it sit for a line that never stops there? Detail of the record. Route: plan
- U3 failures: what becomes of a trip whose headsign in the timetable is empty? Detail of an edge case. Route: plan

## Gaps

- G1 spec gap: the directions a stop's trams go to when there is no departure to tell of (which trips, which dates, the fallback to other dates, each once, their order, none when there is a departure). Owner: `tram-departures.spec.md`. Searched `docs/specs/` for "direction", "headsign", "towards": headsigns only as facts of a departure. Findable
- G2 spec update: the tool's result with no departure does not hold directions or the added sentences (up to 3 given, more than 3 summed up, none as today). Owner: `tram-departures-tool.spec.md` (AGT-B33, TTOOL-B6 state the result without them; the exact words of today's messages of AGT-B33 are only in `src/homespeaker/trams/tool.py`). Searched it for "direction": nothing. Findable
- G3 spec update: the instruction to say where each tram goes, for which directions none leaves, to name one tram for "the next tram" and to keep to a named direction. Owner: `text-agent-instructions.spec.md`. Searched it for "tram", "direction", "towards": only AGT-B42, AGT-B61 and AGT-B64 speak of trams. Findable
- G4 spec update: the place of the line about unknown stops. AGT-B64 and AGT-AC63 put it right after the line of AGT-B42; criterion 9 puts the new paragraph between the two, so both are reworded (the criterion outranks the spec). `tests/test_agent.py` (around line 448) holds the same order. Owner: `text-agent-instructions.spec.md`. Findable
- G5 spec update: the directions that an evaluation's fixed data give for a stop with no departure. Owner: `agent-evaluation.spec.md` (AEV-B4, AEV-B19 say nothing of directions). Searched `docs/specs/` for "Kopiec", "direction": nothing about directions of fixed data. Findable
- G6 existing behaviour: what the tool's description tells the model, which criterion 8 keeps as it is and the task changes nowhere. Owner: `tram-departures-tool.spec.md`, where TTOOL-B8 states one sentence of it only; the whole text is the docstring in `src/homespeaker/trams/tool.py` (lines 74-93). Findable

## Owner decisions

None

## Route

- Deliver: code
- Route: discovery
