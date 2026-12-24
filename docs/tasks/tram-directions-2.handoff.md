# Hand-off: tram-directions-2

## Problem

A spoken answer about trams often leaves out where a tram goes, and an answer that no tram leaves never says for which directions. The departure board has to give a stop's directions when it has no departure to give, the tool has to pass up to three of them on with a fixed sentence (more than three as "any direction"), the voice agent's prompt has to ask for directions in answers, and the fixed data of an evaluation have to give directions for a stop without departures.

## Gaps closed

- G1: `docs/specs/tram-departures.spec.md` (TRAM-B46 to TRAM-B49, TRAM-AC59 to TRAM-AC65)
- G2: `docs/specs/tram-departures-tool.spec.md` (TTOOL-B15 to TTOOL-B17 are new; AGT-B33 now states its two messages; TTOOL-AC16 to TTOOL-AC19, AGT-AC32)
- G3: `docs/specs/text-agent-instructions.spec.md` (AGT-B68 to AGT-B71, AGT-AC67 to AGT-AC70: one behaviour for each sentence of the new paragraph)
- G4: `docs/specs/text-agent-instructions.spec.md` (AGT-B64 and AGT-AC63 now put their line after that of AGT-B68)
- G5: `docs/specs/agent-evaluation.spec.md` (AEV-B42, AEV-AC48; one scenario of AEV-B19)
- G6: `docs/specs/tram-departures-tool.spec.md` (TTOOL-B10 to TTOOL-B14, TTOOL-AC15; TTOOL-B8 is unchanged and is the last part of the description)

## Uncertainties closed

- U1: Assumed: a trip of the timetable is counted once, on however many of today's and tomorrow's dates its service runs. No file states a count per date; the task orders "the headsigns of the timetable's trips" by the most trips (`docs/tasks/tram-directions.task.md`, lines 11-13). If wrong: the order of the directions differs where one headsign's trips run on both dates and another's on one, and TRAM-B49, its second scenario, TRAM-AC64 and its test change. Which directions are given, and the limit of three, do not change.

## Changed documents

- `docs/specs/tram-departures.spec.md`: TRAM-B46 to TRAM-B49 and TRAM-AC59 to TRAM-AC65 are new; a row under Does not own
- `docs/specs/tram-departures-tool.spec.md`: TTOOL-B10 to TTOOL-B17 and TTOOL-AC15 to TTOOL-AC19 are new; AGT-B33 and AGT-AC32 changed; rows under Depends on and Does not own changed
- `docs/specs/text-agent-instructions.spec.md`: AGT-B68 to AGT-B71 and AGT-AC67 to AGT-AC70 are new; AGT-B64 and AGT-AC63 changed; a row under Does not own
- `docs/specs/agent-evaluation.spec.md`: AEV-B42 and AEV-AC48 are new; a scenario of AEV-B19 and a row under Depends on changed

## Decisions

- None of the owner's: the triage note lists no owner decision.
- "Alphabetical order" (TRAM-B49) disregards letter case and Polish diacritics, as stop names of equal match share are ordered today (`src/homespeaker/trams/stops.py`, lines 145-146). The task names no collation. If wrong: headsigns that begin with `Ł`, `Ś` or `Ż` sort after `Z`, and TRAM-B49, its third scenario and TRAM-AC64 change.
- No decision record and no research note: the task states the design and its measured figures.

## Inferred behaviours

- TTOOL-B10 to TTOOL-B14: the tool's description as it is today, extracted from the docstring in `src/homespeaker/trams/tool.py` (lines 74-93), which reaches the model through `inspect.getdoc` (`src/homespeaker/tools.py`, lines 32-35): read. Tested in part (`tests/test_trams_tool.py`, lines 446-454). Criterion 8 asks only that the description not change. The text says `later_departures` is "by line", while the tool groups it by line and headsign (`tool.py`, lines 165-180); the spec keeps the words as they are.
- AGT-B33: the words of its two messages, tested in `tests/test_trams_tool.py` (lines 467-494) and read in `src/homespeaker/trams/tool.py` (lines 127-133).
- TRAM-B47, "whatever the live feed holds" (TRAM-AC61): from section 1 of the task ("nothing comes from the live feed"), not from a criterion.

## Open questions

- None

## Left to the plan

- The name of the field of the function's result that holds the directions, and where it sits for a line that never stops there (U2). TRAM-B46 asks for them in both cases.
- A trip whose headsign in the timetable is empty (U3). TRAM-B47 and TRAM-B49 as written would give an empty direction.
- A call at the stop that has neither a departure nor an arrival time: departures skip it (`src/homespeaker/trams/board.py`, lines 111-117), while TRAM-B47 takes every trip that calls at the stop and ends elsewhere.
- Two headsigns that differ only in case or Polish diacritics: both are given (TRAM-B49) and their order is open.
- The board already holds the calls of yesterday's, today's and tomorrow's services (`board.py`, lines 102-107), so the first step needs no query; calls of services that run only yesterday must be left out (TRAM-B48). The fallback needs the services that run on some date: `runs_on_some_date` gives one yes or no for a whole set (`src/homespeaker/trams/timetable.py`, lines 142-182), and a service with trips and no date must not count.
- TRAM-B31 stays: whatever `next_departures` computes, `homespeaker trams next` pays for too.
- "Stops there" is that of TRAM-B44, a last call included, so a line whose trips all end at the stop gets no direction (TRAM-AC63).
- The fixed data hold no timetable, so the directions of a stop without departures are written there: for `Kopiec Wandy` they are `Dworzec Towarowy`, then `Pleszów` (criterion 10), and no departure of any stop changes.
- `tests/test_golden_cases.py`: its list of public headsigns holds neither new name and its test reads departures only (lines 103-112 and 343-362), while the directions are headsigns of the fixed data too (AEV-B17). Its exact message for `Kopiec Wandy` and line `6` gains the sentence of TTOOL-B16 (lines 227-230).
- Exact assertions of `tests/test_trams_tool.py` that gain that sentence, since each of these cases has one direction in that file's timetable: `Wawel` and lines `22` and `24` (lines 467-494; line `26` ends at the stop and stays), the stop taken for `Vavel` (lines 317-330) and `NEVER_STOPS_AT_WAWEL` (lines 53-56, used at 535-561).
- A stop taken in place of the name asked for, with no departure: the result still carries the instruction "These are the departures of the stop with the closest name" (`tool.py`, lines 29-33) beside an empty list. The task keeps everything else in the result.
- The smart agent and the brain's evaluation get the new result through the shared tool; their prompts stay. `homespeaker eval-check` fails on the branch until the operator evaluates (SCORE-B11), which the task expects.
- Empty and repeated use: an unknown stop or a missing timetable raise as before (TRAM-B25, TRAM-B26), so there are no directions; nothing new is kept between calls, so two calls at once share only the cached timetable (TRAM-B42).

## Reach

- `src/homespeaker/trams/timetable.py` (lines 127-197): `lines_at`, `runs_on_some_date` and `calls_at`, which the board reads
- `src/homespeaker/trams/__init__.py` (lines 6-16): exports the board's records and `next_departures`
- `src/homespeaker/cli.py` (line 701): calls `next_departures` for `trams next`, whose output stays
- `src/homespeaker/agent.py` (lines 94-107): hands the tool `next_departures`, or the function it is given
- `src/homespeaker/brain/assistant.py` (lines 260 and 502): gives the brain the same tool
- `src/homespeaker/voice/stages.py` (line 84): builds the tools of a spoken turn
- `src/homespeaker/agent_evaluation.py` (lines 100-102): gives the tool `fixed_departures`
- `src/homespeaker/brain/evaluation.py` (line 165): gives the brain's evaluation `fixed_departures`
- `src/homespeaker/tools.py` (lines 29-57): sends the tool's docstring as its description
- `src/homespeaker/prompts.py` (line 25): the prompt `voice-agent` is `instructions.md`

## Reading list

- `docs/specs/tram-departures.spec.md` (TRAM-B11, TRAM-B20, TRAM-B31, TRAM-B43 to TRAM-B49, TRAM-AC59 to TRAM-AC65): the directions rules and the command that stays
- `docs/specs/tram-departures-tool.spec.md` (AGT-B33, TTOOL-B6, TTOOL-B8, TTOOL-B10 to TTOOL-B17, AGT-AC32, TTOOL-AC15 to TTOOL-AC19): the messages, the `directions` list and the description that stays
- `docs/specs/text-agent-instructions.spec.md` (AGT-B42, AGT-B64, AGT-B68 to AGT-B71, AGT-AC63, AGT-AC67 to AGT-AC70): the words of the paragraph and its place
- `docs/specs/agent-evaluation.spec.md` (AEV-B19, AEV-B42, AEV-AC23, AEV-AC48): the fixed directions
- `docs/tasks/tram-directions.task.md` (lines 9-16, 18-28, 34, 51-53, 55-65 and 67-78): the rules, the two sentences, the paragraph, the fixed data, the limits (where a test's label comment goes) and the criteria
- `src/homespeaker/trams/board.py` (lines 24-54, 67-158 and 161-173): the result's records, the dates it loads and the filter that drops trips ending at the stop
- `src/homespeaker/trams/timetable.py` (lines 43-77 and 127-197): the tables, their indexes and the reads the directions can build on
- `src/homespeaker/trams/tool.py` (lines 29-62, 74-93 and 111-134): the fixed texts, the description and where the result is built
- `src/homespeaker/instructions.md` (lines 16-17): the two lines that the new paragraph goes between
- `src/homespeaker/fixed_trams.py` (lines 24-90): the fixed departures and the board they build
- `src/homespeaker/trams/stops.py` (lines 66-71): `fold`, the comparison without case and Polish diacritics
- `tests/test_trams_board.py` (lines 37-104, 187-253, 273-279 and 329-345): the test world and the neighbouring cases
- `tests/test_trams_tool.py` (lines 32-56, 71-125, 317-330, 446-454, 467-494 and 535-580): the exact messages that change and the description tests
- `tests/test_trams_cli.py` (lines 32-107 and 182-207): the command's output tests, for the line it prints with no departure
- `tests/test_agent.py` (lines 383-395 and 417-472): the list of the whole prompt, line by line
- `tests/test_golden_cases.py` (lines 89-113, 207-232 and 343-362): the tests of the fixed data
- `tests/fake_feeds.py` (lines 25-66): builds the fake timetable, calendar dates included
