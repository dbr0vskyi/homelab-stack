# Hand-off: tram-line-not-served

## Problem

The tram departures tool answers for a line that never stops at a stop as it does for a line with no tram in the next hour, so the person believes their line comes later and hears of no other tram. The departure board has to tell the two apart and give the other lines' departures from the same query, and the tool has to say so in a fixed message.

## Gaps closed

- G1: `docs/specs/tram-departures.spec.md` (TRAM-B44: when a line never stops there, on any date, the last call of a trip included; TRAM-B45: the other lines' departures in the same result)
- G2: `docs/specs/tram-departures-tool.spec.md` (TTOOL-B4 to TTOOL-B6 and TTOOL-B8; AGT-B28, TTOOL-B1 and AGT-B33 changed); the measured figures of the message are in `docs/research/line-never-stops-tool-message.rsrch.md`
- G3: `docs/specs/tram-departures-tool.spec.md` (TTOOL-B7)
- G4: `docs/specs/tram-departures.spec.md` (TRAM-B43)
- G5: `docs/specs/agent-evaluation.spec.md` (AEV-B19)
- G6: no new behaviour: `docs/specs/tram-departures.spec.md` TRAM-B7 and TRAM-AC10 have the command list only the asked line's departures, and TRAM-B45 gives the others to the Python function alone
- G7: no new behaviour: `docs/specs/tram-departures-tool.spec.md` AGT-B39 and AGT-AC38 keep the stop, the line and the question out of the log line

## Changed documents

- `docs/specs/tram-departures.spec.md`: TRAM-B43 to TRAM-B45 and TRAM-AC56 to TRAM-AC58 are new; TRAM-B27, B28, B29, B34, B35, B36 and B42 and their criteria moved out, because the spec had no room left under 30 KB; rows under Depends on and Does not own changed (TRAM-B37 links TRAM-B29 and TRAM-B36, which moved)
- `docs/specs/tram-timetable.spec.md`: new; holds the moved behaviours and criteria, with their ids and their text unchanged
- `docs/specs/overview.spec.md`: the Purpose names the new spec
- `docs/specs/tram-departures-tool.spec.md`: AGT-B28, TTOOL-B1, AGT-B33, AGT-AC27, AGT-AC32 and TTOOL-AC1 changed; TTOOL-B4 to TTOOL-B8 and TTOOL-AC7 to TTOOL-AC12 are new; rows under Depends on and Does not own changed
- `docs/specs/agent-evaluation.spec.md`: AEV-B19 and AEV-AC23 are new; a row under Depends on
- `docs/research/line-never-stops-tool-message.rsrch.md`: new

## Decisions

- None: the triage note lists no owner decision. Its assumptions are written as rules: A1 is TTOOL-B8, A2 is in TRAM-B44 and TTOOL-B5, A3 is TTOOL-B7, and A4 is "the timetable" of TRAM-B44 (the copy that answers) beside the notice of AGT-B30.

## Inferred behaviours

- TRAM-B43: extracted from the code, tested in `tests/test_trams_board.py` (lines 163-177: outer spaces, case, leading zeros) and read in `src/homespeaker/trams/board.py` (lines 129-140); criterion 7 asks for case and spaces, not for the leading zero
- TTOOL-B8: asked by no criterion; assumption A1 of the triage note, the sentence of the try (`docs/tasks/tram-line-not-served.task.md`, line 21)

## Open questions

- None

## Left to the plan

- The words of the message when no tram of any line leaves (U1). TTOOL-B6 fixes what it says.
- A trip whose service runs on no date of the timetable (U2). TRAM-B44 says "on any date that the timetable covers", and the built copy keeps every trip and call whatever its service (`src/homespeaker/trams/timetable.py`, lines 289-309), so the plan settles whether the lookup has to ask for the service's dates.
- A line given as an empty or blank text (U3). By TRAM-B43 and TRAM-B44 as written it is a line no trip has, so the tool would answer with TTOOL-B5 or TTOOL-B6 naming an empty line; today it says "No tram of line  leaves this stop in the next 60 minutes." (`src/homespeaker/trams/tool.py`, lines 98-104). The plan keeps that reading or says why not; the command passes `--line` straight to the board (`src/homespeaker/cli.py`, line 270) and must print the same.
- The golden case `none-line` (U4). `tests/test_golden_cases.py` (lines 168-177) counts it as having no departure, which stays true of a fixed board that keeps the other lines apart from the line's own (TRAM-B45), while the tool's result for it now holds other lines' trams. The case, `evals/golden.yaml` and `none-kopiec` as the case with no departure (AEV-B13) stay.
- A clearly closest stop, a line that never stops there and no tram at all: today's instruction begins "These are the departures of the stop with the closest name" (`src/homespeaker/trams/tool.py`, lines 29-33) and is given beside an empty list too. Criterion 5 keeps what is said today about the used stop; criterion 4 has the result announce no tram it does not hold. TTOOL-B6 asks that of the message only, so the plan keeps the instruction's words or says why not.
- TRAM-B31: if the query itself looks up whether the line stops there, `homespeaker trams next` pays for it and must still end within 500 milliseconds; stop times have an index by stop (`src/homespeaker/trams/timetable.py`, lines 73-77).
- The lookup needs only what the cached copy already holds (`src/homespeaker/trams/timetable.py`, lines 43-59). If the plan changes its tables, `SCHEMA` (lines 37-38) has to be raised, after which an older copy no longer counts as one that can answer.
- The same question asked twice, or two at once: nothing new is kept between calls, and they share only the cached copy (TRAM-B42).

## Reach

- `src/homespeaker/cli.py` (lines 265-297 and 337): calls `next_departures` with `--line` and prints every record of `departures`
- `src/homespeaker/agent.py` (lines 67-83): hands the tool `next_departures`, or the function an evaluation passes
- `src/homespeaker/agent_evaluation.py` (lines 34-38): hands the agent `fixed_departures`
- `tests/test_golden_cases.py` (lines 150-204 and 314-334): calls `fixed_departures`, and the tool over it, and reads `departures`

## Reading list

- `docs/specs/tram-departures.spec.md` (TRAM-B7, TRAM-B11, TRAM-B23, TRAM-B31, TRAM-B43 to TRAM-B45, TRAM-AC56 to TRAM-AC58): what the board takes as a line, when a line never stops and what comes with it
- `docs/specs/tram-departures-tool.spec.md` (AGT-B28 to AGT-B33, AGT-B39, TTOOL-B1, TTOOL-B2, TTOOL-B4 to TTOOL-B8 and their criteria): the tool's results, its description and its one fetch
- `docs/specs/agent-evaluation.spec.md` (AEV-B13, AEV-B19, AEV-AC23): the rule for the fixed trams
- `docs/research/line-never-stops-tool-message.rsrch.md` (F1 to F4): the figures to quote, as from a try made before the change was built
- `docs/tasks/tram-line-not-served.task.md` (lines 25-33 and 35-46): where the change stays, and the criteria
- `src/homespeaker/trams/board.py` (lines 24-44, 52-122 and 125-140): the records, the one feed fetch of a query (line 82) and the filter that drops trips ending at the stop before it filters by line
- `src/homespeaker/trams/timetable.py` (lines 106-159 and 289-309): the reads, none of which tells a stop's lines over all services, and what the built copy keeps
- `src/homespeaker/trams/tool.py` (lines 29-33 and 49-107): the instruction, the description, the closest stop and the message
- `src/homespeaker/fixed_trams.py` (lines 23-80): the fixed departures and their own line comparison, which strips the asked text only
- `src/homespeaker/trams/__init__.py` (lines 6-16): what the package exports
- `src/homespeaker/cli.py` (lines 265-297): the output that stays
- `tests/test_trams_tool.py` (lines 56-100, 288-305 and 391-429): the test world, the description test and the no-departure assertion for line 50, a line no trip of that world has
- `tests/test_trams_board.py` (lines 163-177 and 464-472): the line comparison and the unknown stop
- `tests/test_trams_cli.py` (lines 82-104): the command's lines, line 50 among them
- `tests/test_golden_cases.py` (lines 150-204): what the fixed data has to give each case
- `tests/fake_feeds.py` (lines 30-60, 92-100 and 175-200): the fake timetable and feed, and the recorded requests
- `evals/golden.yaml` (lines 157-176): `none-kopiec` and `none-line`, unchanged
