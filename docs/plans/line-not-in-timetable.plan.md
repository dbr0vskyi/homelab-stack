---
task: line-not-in-timetable
complexity: complex
status: completed
specs: [docs/specs/absent-tram-line.spec.md, docs/specs/tram-departures-tool.spec.md, docs/specs/agent-evaluation.spec.md, docs/specs/tram-departures.spec.md]
---

# Plan: say when a tram line is in no part of the timetable

## 0. Hand-off

- Triage note: `docs/tasks/line-not-in-timetable.triage.md`
- Hand-off: `docs/tasks/line-not-in-timetable.handoff.md`
- Specs read: `docs/specs/absent-tram-line.spec.md`, `docs/specs/tram-departures-tool.spec.md`, `docs/specs/agent-evaluation.spec.md`, `docs/specs/tram-departures.spec.md` (the ids of the reading list), `docs/specs/overview.spec.md`
- Opened beyond the reading list: `src/homespeaker/trams/__init__.py` (named under Reach, re-exports the result types), `tests/fake_feeds.py` (how a test gives calendar rows) and `docs/specs/overview.spec.md` (the note of the previous review).
- Complexity: `complex` for one sign, the bytes of the files and specs that the rows name (209,990 as the plan check measured them, over 200,000). Phase 1 has the largest reading set.
- Why this design: the board gets a field of its own, `line_absent`, that holds the two dates and stands beside `line_never_stops`, because an absent line also never stops at the stop. `LineNeverStops` and the positional arguments of `DepartureBoard` stay as they are, so no test that compares or builds them changes. The timetable is asked about the whole line only after the line was found to never stop at the stop.
- Note of the previous review: the two `Depends on` rows of `docs/specs/overview.spec.md` (settings, dev-checks) were there before this run, and this plan edits no spec.

Points left to the plan:

- U1, a calendar with no start date, end date or added date: no tram runs on any date, and there is no A or B to write in the messages of ABSENT-B3 and ABSENT-B4. The function leaves `line_absent` unset there, so the call is answered as for a line that never stops at the stop, as today, and does not fail. This is the one input for which the code does not say what ABSENT-B1 says; it needs no requirement, rows 1.1 to 1.3 cover that the call does not fail.
- U2, the names: `DepartureBoard.line_absent`, a `LineAbsent(first_date, last_date)` or `None`. The dates are given for an absent line only (R1).
- The timetable is asked about the whole line only when the line never stops at the stop: R1, rows 1.1 and 1.3.
- A line whose last trips ran before today on a date that the calendar covers is not absent: R1, since any covered date counts (`Timetable.runs_on_some_date`).
- A blank `line` is absent, with an empty N: R1 and R2, with no code of its own.
- A bus number is absent too, and the wording stays word for word: R2.
- A timetable replaced in the middle of a call: no row. Each query of a call opens the file anew, as today, and no spec says more.
- Tests carry their ids, directly above the `def` line and below any decorator: rows 1.1, 2.1, 2.2, 3.1 and 3.2.

Reach: `src/homespeaker/agent.py`, `src/homespeaker/brain/assistant.py`, `src/homespeaker/brain/evaluation.py` and `src/homespeaker/agent_evaluation.py` use the same tool or the same fixed departures and need no row. `src/homespeaker/cli.py` does not read the new field, so the output of `homespeaker trams next` stays. `tests/test_trams_board.py` compares `LineNeverStops`, which does not change.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | The Python function says, only for a line of which no trip runs on any covered date at any stop, that the line is absent, and gives the first and the last date that the calendar covers | ABSENT-B1, ABSENT-B2, ABSENT-AC1, ABSENT-AC2 |
| R2 | AC 1 | For an absent line the tool's message is the text of ABSENT-B3 when a tram of another line leaves the stop in the next 60 minutes and that of ABSENT-B4 when none does | ABSENT-B3, ABSENT-B4, ABSENT-AC3 |
| R3 | AC 2 | A line that runs only at other stops gets today's messages, and a line that stops at the stop on other dates or at other times gets what it gets today | TTOOL-B5, TTOOL-B6, AGT-B33, ABSENT-AC4, TTOOL-AC7, TTOOL-AC8, TTOOL-AC9 |
| R4 | AC 3 | Apart from the message, the result for an absent line is that for a line that never stops at the stop, also for a clearly closest stop and with directions | ABSENT-B5, ABSENT-AC5, TTOOL-AC16, TTOOL-AC18 |
| R5 | AC 4 | The fixed departures of an evaluation hold line `6` and the lines of their departures; every other line is absent from a timetable that covers 9 March 2026 to 7 June 2026, and no other result changes | AEV-B19, AEV-B43, AEV-AC23, AEV-AC50 |

## 2. Phases

### Phase 1: The departure board says that a line is absent

Goal: `next_departures` says for an absent line that it is absent and which dates the timetable covers.
Weight: heavy (large-context)

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 1.1 | test | R1 | `tests/test_trams_board.py` | ABSENT-AC1, ABSENT-AC2 | New tests, labelled `ABSENT-AC1, AC 1` and `ABSENT-AC2, AC 1`. Absent: a number that no trip has, a line whose service runs on no date and one whose only date is removed. `line_absent` is `None` for a line that runs only at other stops, for one that runs on one added date at another stop, for one that stops at the stop asked for and with no line. The dates: the earliest start date and an added date after every end date; a removed date earlier or later than all of them counts for neither; an earlier copy that answers after a failed download gives its dates. With `Timetable.all_lines` replaced by a function that raises, calls with no line, with a line that has a departure and with a line that stops there later still answer. With a calendar that holds only removed dates, a call with a line returns a board and raises nothing | ✓ 2026-12-24 |
| 1.2 | code | R1 | `src/homespeaker/trams/timetable.py` | | Add to `Timetable` the method `all_lines() -> list[tuple[str, str]]`, the distinct `(line, service_id)` of every trip, and the method `dates_covered() -> tuple[date, date] \| None`, the earliest and latest of all `start_date` and `end_date` of `calendar` and all dates of `calendar_dates` with `exception_type = 1`, in one `UNION ALL` query with `min` and `max`; `None` when there is no such date. No table changes, so `SCHEMA` stays | ✓ 2026-12-24 |
| 1.3 | code | R1 | `src/homespeaker/trams/board.py` | | Add the frozen dataclass `LineAbsent(first_date: date, last_date: date)` and the field `line_absent: LineAbsent \| None = None` of `DepartureBoard`, after `directions` and before the keyword-only `stop_name` (no test builds the board with more than its first three fields by position, so none changes). A small helper takes the timetable and the line's `line_key`, collects the services of that line from `all_lines()` and, when `runs_on_some_date` says none of them runs, returns `LineAbsent` from `dates_covered()`, or `None` when that gives no dates. `next_departures` calls it only where it sets `never_stops`, and passes the result on. Its docstring describes `line_absent` | ✓ 2026-12-24 |
| 1.4 | code | R1 | `src/homespeaker/trams/__init__.py` | | Import `LineAbsent` from the board and list it in `__all__`, as the other types of the result are | ✓ 2026-12-24 |

### Phase 2: The tool's two messages

Goal: the tram departures tool gives the message of ABSENT-B3 or ABSENT-B4 for an absent line, and everything else as today.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 2.1 | test | R2, R4 | `tests/test_trams_tool.py` | ABSENT-AC3, ABSENT-AC5 | New tests over `World` for line `9`, which no trip has, labelled `ABSENT-AC3, AC 1` and `ABSENT-AC5, AC 3`. The expected texts are written out in full in the test, with the dates `1 January 2026` and `31 December 2027`: with other trams at `rondo mogilskie` the text of ABSENT-B3, and at `Wawel` that of ABSENT-B4 followed by the sentence about directions. The result for line `9` equals that for line `50` but for `message`: with other trams, with no tram and its directions, and for the clearly closest stops `Rondo Mogilska` and `Vavel` | ✓ 2026-12-24 | |
| 2.2 | test | R3, R4 | `tests/test_trams_tool.py` | ABSENT-AC4, TTOOL-AC7, TTOOL-AC8, TTOOL-AC9, TTOOL-AC16, TTOOL-AC18 | `World` gains route and line `50` with one daily trip from stop `2` to stop `3`, so the tests of line `50` are about a line that runs only at other stops; its comments say so. A test labelled `ABSENT-AC4, AC 2` checks that neither the message of ABSENT-B3 nor that of ABSENT-B4 is given for line `50`, for line `22` (other dates) and for line `24` (later than 60 minutes). The labels of TTOOL-AC7, TTOOL-AC8 and TTOOL-AC9 move from inside the function to directly above `def`, and TTOOL-AC16 and TTOOL-AC18 stay there | ✓ 2026-12-24 | The messages and results of a line that runs only at other stops, or stops there on other dates or later, stay word for word |
| 2.3 | code | R2, R3, R4 | `src/homespeaker/trams/tool.py` | | Add the constants `ABSENT` and `ABSENT_NO_TRAM`, the texts of ABSENT-B3 and ABSENT-B4 word for word with `{line}`, `{stop}`, `{first}` and `{last}`. Where `never_stops` is set and `board.line_absent` is not `None`, choose between them by whether departures are given, and write each date as `f"{day.day} {day:%B} {day.year}"` in a small helper. Otherwise the message is as today. The sentence about directions is appended as today; the tool's docstring and every other field stay | ✓ 2026-12-24 | |

### Phase 3: The fixed data of an evaluation

Goal: the fixed departures say which lines are in them, and every other line is absent.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 3.1 | test | R5 | `tests/test_golden_cases.py` | AEV-AC50 | New test labelled `AEV-AC50, AC 4` over the tool with the fixed departures: line `9` at `Rondo Mogilskie` gives the text of ABSENT-B3 and at `Kopiec Wandy` that of ABSENT-B4 with the sentence about directions, both with `9 March 2026` and `7 June 2026`; but for `message` each result equals that of line `6` at the same stop | ✓ 2026-12-24 | |
| 3.2 | test | R3, R5 | `tests/test_golden_cases.py` | AEV-AC23 | The test of AEV-AC23 also asks `Rondo Mogilskie` for line `50`, which a fixed departure of another stop has, and expects the message of a line that never stops there, with the departures of lines `4`, `10` and `4`; its label becomes `AEV-AC23, AC 4`. The tests of the unchanged departures and results stay as they are | ✓ 2026-12-24 | Line `6` and every line of a fixed departure are answered as today |
| 3.3 | code | R5 | `src/homespeaker/fixed_trams.py` | | Add a `frozenset` of the `line_key` of every line of `_STOPS` and of `6`, and a `LineAbsent` of `date(2026, 3, 9)` and `date(2026, 6, 7)`. `fixed_departures` sets `line_absent` to it when a line is asked for whose `line_key` is not in the set; `line_never_stops` is set as today. The docstring says which lines the fixed data hold | ✓ 2026-12-24 | |

## 3. Verification

- `uv run pytest tests/test_trams_board.py tests/test_trams_tool.py tests/test_golden_cases.py`
- `uv run pytest`
- `make check`

The whole suite runs every test file that carries an id of a spec this run edits. `tests/test_trams_speed.py` can fail when the machine is busy.

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_trams_tool.py` | `uv run pytest tests/test_trams_board.py tests/test_trams_tool.py tests/test_golden_cases.py` |
| AC 2 | `tests/test_trams_tool.py` | `uv run pytest tests/test_trams_board.py tests/test_trams_tool.py tests/test_golden_cases.py` |
| AC 3 | `tests/test_trams_tool.py` | `uv run pytest tests/test_trams_board.py tests/test_trams_tool.py tests/test_golden_cases.py` |
| AC 4 | `tests/test_golden_cases.py` | `uv run pytest tests/test_trams_board.py tests/test_trams_tool.py tests/test_golden_cases.py` |

## 4. Docs to update

- None: the specs of this change are already written, and no other document states what the change alters.
