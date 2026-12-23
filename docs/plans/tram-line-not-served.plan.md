---
task: tram-line-not-served
complexity: simple
status: planned
specs: [docs/specs/tram-departures.spec.md, docs/specs/tram-departures-tool.spec.md, docs/specs/agent-evaluation.spec.md]
---

# Plan: say when a line never stops at a stop, and what leaves there instead

## 0. Hand-off

- Triage note: `docs/tasks/tram-line-not-served.triage.md`; discovery's hand-off: `docs/tasks/tram-line-not-served.handoff.md`
- Specs read: `docs/specs/tram-departures.spec.md`, `docs/specs/tram-departures-tool.spec.md`, `docs/specs/agent-evaluation.spec.md`, `docs/specs/tram-timetable.spec.md`, `docs/specs/overview.spec.md` and, of `docs/specs/text-agent.spec.md`, AGT-B6, AGT-B8, AGT-B9 and AGT-B42; also the research note `docs/research/line-never-stops-tool-message.rsrch.md` and the opening findings of `docs/research/gtfs-service-days-and-live-updates.rsrch.md`
- Why this design: the departure board already reads the feed once and builds departures trip by trip, so it builds those of every line and picks the asked line's out of them afterwards. The other lines' departures then come from the same query and are, by construction, what a call without a line gives. Only when the asked line has no departure does the board ask the cached timetable whether the line stops there at all.
- Files opened beyond the reading list: `src/homespeaker/trams/stops.py` (whether the platforms of a stop can write its name differently), `src/homespeaker/tools.py` (the description is the docstring, line breaks included), `tests/test_trams_board.py` beyond the listed lines (its `World` and the comparison of a whole `DepartureBoard`), `tests/test_agent_evaluation.py` and `tests/test_trams_speed.py` by search only (whether they ask for a line), `README.md` (whether the change makes it false), `tempergraph.commands.json` (the allowed commands).
- Signature changes: `DepartureBoard` gains a last field with a default. The tests that build it by position (`tests/test_trams_tool.py`) and by keyword (`tests/test_trams_board.py`) stay valid. The private `_calls_to_list` loses its `line` parameter, and no test names it.
- Left to the plan, settled:
  - U1, the words when no tram leaves: row 2.3 gives the text (R3).
  - U2, a trip whose service runs on no date: it does not make its line stop there, because TRAM-B44 counts calls on a date the timetable covers. The lookup therefore asks for the services' dates (R1, rows 1.3 and 1.4).
  - U3, an empty or blank line: no special case. It is a line no trip has (TRAM-B43, TRAM-B44), so R1 and R3 cover it, and the command still prints its no-departure line (R6).
  - U4, the golden case `none-line`: the fixed board keeps the line's own departures empty, so the existing assertion that the case has no departure holds. Row 3.1 adds what the tool now gives for it (R8).
  - The closest stop with no tram at all: the instruction keeps its words, because criterion 5 keeps what is said today about the used stop. TTOOL-B6 governs the message, which announces nothing (R3).
  - TRAM-B31: the lookup runs only when a line is given and none of its departures is listed, and it reads stop times through the index by stop. A call with a line now processes the same trips as a call without one.
  - The cached copy: no table changes, so `SCHEMA` stays as it is.
  - The same question twice or at once: nothing new is kept between calls (TRAM-B42), so it needs no row.
- Reach, checked: `src/homespeaker/cli.py`, `src/homespeaker/agent.py` and `src/homespeaker/agent_evaluation.py` need no change. `evals/golden.yaml` gets no row.
- The previous review's notes on the wording of two specs concern no behaviour this change makes false, so they get no row.

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 2, AC 7 | The Python function says that a line never stops at a stop exactly when no trip of the line calls at any platform of it on any date the timetable covers, a last call included, with the line compared without case and outer spaces, and names the stop as the timetable writes it | TRAM-B43, TRAM-B44, TRAM-AC56, TRAM-AC57 |
| R2 | AC 1, AC 6 | When it says so, its result holds, apart from the line's own departures, those of every line as a call without a line gives them, from the same query | TRAM-B45, TRAM-AC58 |
| R3 | AC 1, AC 4, AC 5 | For such a line the tool gives the other lines' departures and the message that the line never stops there, or the message that names no tram when none leaves, and beside it what it says today about a clearly closest stop | TTOOL-B2, TTOOL-B4, TTOOL-B5, TTOOL-B6, TTOOL-AC7, TTOOL-AC8, TTOOL-AC9 |
| R4 | AC 2, AC 3 | For a line that stops at the stop the tool's result is as today, with departures or with none, and holds no departure of another line | AGT-B28, AGT-B33, AGT-AC27, AGT-AC32, TTOOL-AC12 |
| R5 | AC 6, AC 9 | One call of the tool fetches the live feed once at most, and the log line about the feed names no stop, line or question | TTOOL-B7, TTOOL-AC10, AGT-B39, AGT-AC38 |
| R6 | AC 8 | `homespeaker trams next` prints the same as today for every stop and line | TRAM-B7, TRAM-B20, TRAM-AC10 |
| R7 | AC 1 | The tool's description says what the result holds when a line never stops at the stop | TTOOL-B8, TTOOL-AC11 |
| R8 | AC 10 | With the evaluation's fixed trams, a line with no departure among a stop's is answered as one that never stops there, and `evals/golden.yaml` is unchanged | AEV-B19, AEV-AC23, AEV-B13 |

## 2. Phases

### Phase 1: The departure board

Goal: the Python function tells a line that never stops at a stop apart from one with no departure, and then gives the other lines' departures, while the command prints what it printed.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 1.1 | test | R1, R2 | `tests/test_trams_board.py` | TRAM-AC56, TRAM-AC57, TRAM-AC58 | Import `LineNeverStops` from `homespeaker.trams`. Give `World.timetable` a `calendar` argument that defaults to `CALENDAR`. Add tests, with the comment `# TRAM-AC56, TRAM-AC57, TRAM-AC58, AC 2, AC 7`, asked on the Tuesday of `NOW`. (a) `departures` is `()` and `line_never_stops` is `None` for: line `2` on the `weekend` service; line `3` on a service that only `calendar_dates` adds, on `20270105`; line `5` whose only trip leaves at 12:00; line `8` whose only trip ends at `a1`; line `N1` with a trip at 12:00, asked as ` n1 `. (b) With lines `4` (live) and `10` leaving `Rondo Mogilskie`, asked as `rondo mogilskie`: `departures` is `()` and `line_never_stops` equals `LineNeverStops("Rondo Mogilskie", next_departures("Rondo Mogilskie").departures)` for line `9` that calls only at `b` and `d`; for `99` that no trip has; for `05` while there is a line `5`; for line `7` on a service that no calendar file runs; and for line `6` on a service of the one weekday Tuesday from `20261222` to `20261222` that `calendar_dates` removes on that date. (c) With no departure of any line, a line that never stops there gives `other_departures == ()`. (d) `line_never_stops` is `None` with no line given and with a line that has a departure | | |
| 1.2 | test | R6 | `tests/test_trams_cli.py` | TRAM-AC10 | Make `test_a_line_can_be_picked` take the stop as a parameter too, with the comment `# TRAM-AC10, AC 8`. Keep its two cases and add: `Łagiewniki` with line `14`, which never stops there while line 6 leaves, prints only `NO_DEPARTURE`; `Bronowice` with line `14`, whose trip ends there, prints only `NO_DEPARTURE`; `Rondo Mogilskie` with ` 6 ` prints the line 6 departure | | The command prints for a line that never stops at the stop only the no-departure line, not the other lines' trams, and prints the same as before for every other line |
| 1.3 | code | R1 | `src/homespeaker/trams/timetable.py` | | Add two methods to `Timetable`, with no change to the tables or to `SCHEMA`. `lines_at(stop_ids) -> list[tuple[str, str]]`: the distinct `(line, service_id)` of the trips that call at any of the platforms, last calls included, on any service. `runs_on_some_date(service_ids) -> bool`: true when `calendar_dates` adds one of the services on a date it does not also remove (an `EXCEPT` query), or when a `calendar` row of one of them has a `1` in `weekdays` and a date from `start_date` to `end_date` (read with `date.fromisoformat`) on such a weekday that `calendar_dates` does not remove for it. Skip a row with no `1` without walking its dates. Pass lists as one JSON parameter, as `calls_at` does | | |
| 1.4 | code | R1, R2, R6 | `src/homespeaker/trams/board.py` | | Add the frozen dataclass `LineNeverStops` with `stop_name: str` and `other_departures: tuple[Departure, ...]`, and give `DepartureBoard` the last field `line_never_stops: LineNeverStops \| None = None`. Add `line_key(line) -> str` (`line.strip().casefold()`) as the one comparison of line numbers. `_calls_to_list` drops its `line` parameter, so `next_departures` builds and sorts the departures of every line, after its one `fetch_live`. When a line is given, `departures` becomes those whose `line_key` equals the asked one's. When that is empty, take the services of `timetable.lines_at(platforms)` for the lines with that `line_key`; when `runs_on_some_date` of them is false, set `line_never_stops` to `LineNeverStops(min(names[p] for p in platforms), <the departures of every line>)`. The docstring says what `line_never_stops` holds | | |
| 1.5 | code | R2 | `src/homespeaker/trams/__init__.py` | | Import `LineNeverStops` from the board and add it to `__all__` | | |

### Phase 2: The tool

Goal: the model is told that the line does not stop there and which trams leave instead.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 2.1 | test | R3, R5, R7 | `tests/test_trams_tool.py` | TTOOL-AC7, TTOOL-AC8, TTOOL-AC9, TTOOL-AC10, TTOOL-AC11, AGT-AC38 | Add tests for line `50`, which no trip of `World` has, with the two message texts of row 2.3 written out in the test, and with the comment `# TTOOL-AC7, TTOOL-AC8, TTOOL-AC9, TTOOL-AC10, AGT-AC38, AC 1, AC 4, AC 5, AC 6, AC 9`. `Rondo Mogilskie`: the result equals the result for the stop with no line plus `message`, the text with departures. `Wawel`: `departures` is `[]` and the message is the text with no tram, which holds no `which tram leaves next`. `Rondo Mogilska` and `Vavel`: the message of each kind names `Rondo Mogilskie` or `Wawel`, beside `name_asked_for`, `stop_used` and `instruction`. Each call, also one for line `6` and one for `Rondo Mogilska` with line `6`, adds exactly 1 to `world.web.requests.count(LIVE_URL)`. For the call with `Rondo Mogilskie` and `50` the one log line of `homespeaker.trams.tool` matches in full `Live tram feed used: download \d\.\d\d s, parsing \d\.\d\d s, age 0 s`. Add a test with the comment `# TTOOL-AC11, AC 1`: the description of `tram_departures` in the request a model call makes, its whitespace normalized, holds the sentence of TTOOL-B8 | | |
| 2.2 | test | R4 | `tests/test_trams_tool.py` | TTOOL-AC12, AGT-AC32, AGT-AC27 | Add to `World` the routes and trips of three lines, and the calendar `("weekend", "0000011", "20260101", "20271231")`, leaving every existing expectation true: line `22`, `weekend`, stop `0` at 10:06 to stop `1`; line `24`, `daily`, stop `0` at 14:00 to stop `1`; line `26`, `daily`, stop `6` at 10:05 to its last call at stop `0` at 10:20. In `test_no_departure_is_said_in_words` replace the line `50` case with one each for `22`, `24` and `26` at `Rondo Mogilskie`: `departures` is `[]`, the message is `No tram of line N leaves this stop in the next 60 minutes.` and there is no `later_departures` or `last_departure`. Comment `# TTOOL-AC12, AGT-AC32, AC 2`. Add a test with the comment `# AGT-AC27, AC 3, AC 7`: `Rondo Mogilskie` with ` 6 ` gives the departure of line `6` only and no `message` | | A line that stops at the stop gets the same result as before, with departures or with none, and no departure of another line |
| 2.3 | code | R3, R4, R5, R7 | `src/homespeaker/trams/tool.py` | | Add the constant `NEVER_STOPS`, formatted with `line` and `stop`: `Line {line} never stops at {stop}, and the line may have been misheard. These are the next trams of the other lines there. Say in one short sentence that line {line} does not stop there, and in another which tram leaves next, with its line, headsign and minutes.` Add `NEVER_STOPS_NO_TRAM`: `Line {line} never stops at {stop}, and the line may have been misheard. No tram leaves that stop in the next 60 minutes.` When `board.line_never_stops` is set, take its `other_departures` as the departures that fill `departures`, `later_departures` and `last_departure` as without a line, and set `message` to `NEVER_STOPS`, or to `NEVER_STOPS_NO_TRAM` when there are none, with the line as asked and its `stop_name`. Otherwise the result and its messages stay as they are, and so do `INSTRUCTION`, the one call of `departures` that reads the feed and the log line. Add to the docstring the sentence `When a line never stops at the stop, the result's message says so and the departures are those of the other lines.` | | |

### Phase 3: The fixed trams of the evaluation

Goal: an evaluation gives the tool the same two cases.
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 3.1 | test | R8 | `tests/test_golden_cases.py` | AEV-AC23 | Add a test with the comment `# AEV-AC23, AC 10` over `tram_departures_tool(fixed_trams.fixed_departures)`: `Rondo Mogilskie` with line `6` gives the departures of lines `4`, `10` and `4` and the message of `NEVER_STOPS` for line 6 and that stop, written out in the test; `Kopiec Wandy` with line `6` gives no departure and the message of `NEVER_STOPS_NO_TRAM`; `Rondo Mogilskie` with ` 10 ` gives the departure of line `10` only and no `message`. The existing tests of the cases, with `none-line` among those without departure, stay as they are | | |
| 3.2 | code | R8 | `src/homespeaker/fixed_trams.py` | | `fixed_departures` builds the departures of every line of the stop first. With a line given, `departures` holds those of that line, compared as today, and when there is none, `line_never_stops` is `LineNeverStops(name, <the departures of every line>)`. With no line the board is as today. The docstring says that a line with no fixed departure at a stop counts as one that never stops there | | |

## 3. Verification

- `uv run pytest tests/test_trams_board.py tests/test_trams_cli.py`
- `uv run pytest tests/test_trams_tool.py tests/test_golden_cases.py`
- `make check`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_trams_tool.py` | `uv run pytest tests/test_trams_tool.py tests/test_golden_cases.py` |
| AC 2 | `tests/test_trams_tool.py` | `uv run pytest tests/test_trams_tool.py tests/test_golden_cases.py` |
| AC 3 | `tests/test_trams_tool.py` | `uv run pytest tests/test_trams_tool.py tests/test_golden_cases.py` |
| AC 4 | `tests/test_trams_tool.py` | `uv run pytest tests/test_trams_tool.py tests/test_golden_cases.py` |
| AC 5 | `tests/test_trams_tool.py` | `uv run pytest tests/test_trams_tool.py tests/test_golden_cases.py` |
| AC 6 | `tests/test_trams_tool.py` | `uv run pytest tests/test_trams_tool.py tests/test_golden_cases.py` |
| AC 7 | `tests/test_trams_board.py` | `uv run pytest tests/test_trams_board.py tests/test_trams_cli.py` |
| AC 8 | `tests/test_trams_cli.py` | `uv run pytest tests/test_trams_board.py tests/test_trams_cli.py` |
| AC 9 | `tests/test_trams_tool.py` | `uv run pytest tests/test_trams_tool.py tests/test_golden_cases.py` |
| AC 10 | `tests/test_golden_cases.py` | `uv run pytest tests/test_trams_tool.py tests/test_golden_cases.py` |

## 4. Docs to update

- None. The specs and the research note that quotes the measured figures already state the behaviour as it will be, and `README.md` says nothing that the change makes false.
