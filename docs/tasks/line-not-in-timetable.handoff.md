# Hand-off: line-not-in-timetable

## Problem

The tram tool gives one message for a line that does not stop at a stop, also when no tram of that line runs anywhere, so the person thinks that they were misheard or have the wrong stop. The tool must say when the current timetable has no such line, with the dates it covers, and the fixed data of an evaluation must say which lines they hold.

## Gaps closed

- G1: `docs/specs/absent-tram-line.spec.md` (ABSENT-B1, ABSENT-B2): when a line is absent from the timetable, and the first and last date that the calendar covers, as the Python function says them
- G2: `docs/specs/absent-tram-line.spec.md` (ABSENT-B3, ABSENT-B4, ABSENT-B5): the two messages word for word, and that nothing but the message differs
- G3: `docs/specs/tram-departures-tool.spec.md` (TTOOL-B5, TTOOL-B6, one TTOOL-B16 scenario, TTOOL-AC7, TTOOL-AC8, TTOOL-AC9, TTOOL-AC18): the old messages hold only for a line that is not absent
- G4: `docs/specs/agent-evaluation.spec.md` (AEV-B19, AEV-AC23 narrowed to line `6` and the lines of the fixed departures; AEV-B43, AEV-AC50 new for every other line, with the dates 9 March 2026 and 7 June 2026)

## Changed documents

- `docs/specs/absent-tram-line.spec.md`: new
- `docs/specs/tram-departures-tool.spec.md`: the lines of G3 and the `Depends on` and `Does not own` rows. To stay within 500 characters, the sentence of TTOOL-B5 now says "the stop's name" for S; its message is unchanged, and TTOOL-AC7 still asks for the name as the timetable writes it
- `docs/specs/agent-evaluation.spec.md`: the lines of G4 and a `Depends on` row
- `docs/specs/overview.spec.md`: the new spec named in the Purpose (A4 of the triage note)

## Decisions

- The triage note lists no owner decision
- A line is absent when no trip of it runs on any date that the timetable covers, at any stop; the two dates are the earliest and latest of all start dates, end dates and added dates (stated by the task)
- TRAM-B43 to TRAM-B47, AGT-B33, TTOOL-B4, TTOOL-B8 and TTOOL-B15 hold for an absent line too, because it also never stops at the stop; `tram-departures.spec.md` is not edited
- `brain-evaluation.spec.md` names the fixed data as "AEV-B4, AEV-B19" and is not edited: AEV-B43 is part of the same fixed data, so its sentence stays true

## Inferred behaviours

- ABSENT-B1: from the task's text (`docs/tasks/line-not-in-timetable.task.md`, lines 6 and 12) and the Intent of the triage note, not from a numbered criterion; built on TRAM-B44 and TRAM-B8
- ABSENT-B2: the same, with the dates as line 6 of the task defines them

## Open questions

- None

## Left to the plan

- A and B for a calendar with no start date, end date or added date, only removed dates, in which every line is absent (U1)
- The names by which `next_departures` gives whether the line is absent and the two dates, and whether the dates are set on other calls too (U2)
- The timetable is asked about the whole line only when the line never stops at the stop, so every other call reads what it reads today (the task's Limits). `lines_at` looks only at given platforms, so this needs a query over the whole timetable
- A line whose last trips ran on a date before today that the calendar still covers is not absent, by the task's definition, and gets the never-stops message
- A blank `line` is a number that no trip has, so it gets the absent message with an empty N, as it gets the never-stops message with an empty N now
- A bus number asked of the tram tool is absent too, and the task's wording says "current timetable", not "tram timetable". The wording is to be kept word for word; no criterion asks about buses
- A new timetable that replaces the file in the middle of a call can give the presence and the dates from the newer copy, since each query opens the file anew
- Tests with their ids, as the task's Limits ask: ABSENT-AC1 to ABSENT-AC5, AEV-AC23, AEV-AC50, TTOOL-AC7, TTOOL-AC8, TTOOL-AC9, TTOOL-AC16, TTOOL-AC18

## Reach

- `src/homespeaker/agent.py` (lines 94-110): builds the tram tool over `next_departures` or the departures an evaluation passes
- `src/homespeaker/brain/assistant.py` (lines 260, 501-505): the smart agent builds its tools with the same function, so it gets the new messages with no change under `brain/` (A1 of the triage note holds)
- `src/homespeaker/brain/evaluation.py` (lines 163-167): the brain's evaluation passes the fixed departures
- `src/homespeaker/agent_evaluation.py` (lines 99-103): the text agent's evaluation passes the fixed departures
- `src/homespeaker/cli.py` (line 749): `homespeaker trams next` calls the same function; its output stays
- `src/homespeaker/trams/__init__.py` (lines 6-16): re-exports the types of the function's result
- `tests/test_trams_tool.py` (lines 50-60, 526-594, 630-676, 685-693): uses line `50` as a line that never stops; no trip of the fake timetable has it, so under the new rules it is absent
- `tests/test_trams_board.py` (lines 211-245): compares `LineNeverStops` by equality, partly for lines that are absent ("no trip", "no date", "only date removed")
- `tests/test_golden_cases.py` (lines 209-305): calls the fixed departures with line `6` and pins its messages

## Reading list

- `docs/tasks/line-not-in-timetable.task.md` (lines 1-37): the two messages word for word and the Limits on what may not change
- `docs/tasks/line-not-in-timetable.triage.md` (criteria 1-4, A1-A4, U1, U2): the criteria and assumptions the plan answers to
- `docs/specs/absent-tram-line.spec.md` (ABSENT-B1 to ABSENT-B5, ABSENT-AC1 to ABSENT-AC5): the behaviours to build
- `docs/specs/tram-departures-tool.spec.md` (TTOOL-B5, TTOOL-B6, TTOOL-B16, TTOOL-AC7 to TTOOL-AC9, TTOOL-AC16, TTOOL-AC18): the reworded rules of the old messages
- `docs/specs/agent-evaluation.spec.md` (AEV-B19, AEV-B43, AEV-AC23, AEV-AC50): which lines the fixed data hold
- `docs/specs/tram-departures.spec.md` (TRAM-B8, TRAM-B43 to TRAM-B47, TRAM-B51): the unchanged rules the new ones build on
- `src/homespeaker/trams/board.py` (lines 39-62, 75-106, 153-184): the result types, the docstring and the place where "never stops" is decided
- `src/homespeaker/trams/timetable.py` (lines 43, 65-75, 144-199, 230-233): the calendar tables that hold the dates, `lines_at` and `runs_on_some_date`
- `src/homespeaker/trams/tool.py` (lines 51-62, 116-146): the never-stops messages and where one is chosen
- `src/homespeaker/fixed_trams.py` (lines 13-17, 62-97): the fixed data, which must say which lines they hold and their dates
- `tests/test_trams_tool.py` (lines 40-104, 505-600, 630-710): the fake timetable and the tests of the old messages
- `tests/test_trams_board.py` (lines 46-100, 189-255): the fake timetable with calendar rows and the tests of "never stops"
- `tests/test_golden_cases.py` (lines 209-305): the tests of the fixed data
