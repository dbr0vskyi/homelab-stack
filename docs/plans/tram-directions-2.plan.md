---
task: tram-directions-2
complexity: complex
status: in-progress
specs: [docs/specs/tram-departures.spec.md, docs/specs/tram-departures-tool.spec.md, docs/specs/text-agent-instructions.spec.md, docs/specs/agent-evaluation.spec.md]
---

# Plan: every answer about trams says where they go

## 0. Hand-off

- Triage note: `docs/tasks/tram-directions-2.triage.md`; discovery's hand-off: `docs/tasks/tram-directions-2.handoff.md`; the task, with the exact texts: `docs/tasks/tram-directions.task.md`.
- Specs read: the four in the front matter.
- Why this design: the board already holds the calls of yesterday's, today's and tomorrow's services, so it computes the directions and hands them on as one new field. The tool only counts them and words the result, and the fixed data write them down, because they hold no timetable.
- Complexity: `complex`. The 4 source files, 5 test files and 4 specs of this change come to about 212,000 bytes, over the 200,000 of a `simple` plan. Phase 2 has the largest reading set.
- Files opened beyond the reading list: `tempergraph.commands.json` and `Makefile` (the commands; `make check` does not run `eval-check`), `src/homespeaker/trams/__init__.py` (exports), `README.md`, `docs/adr/` and `docs/research/` by search (no document there is made false and no decision record bears on the design), `tests/test_agent_evaluation.py` lines 870 to 901 (it copies a board with `replace`, which a new field does not break), and earlier plans in `docs/plans/` (how the size of the reading set was measured).

Design of the board (`src/homespeaker/trams/board.py`):

- `DepartureBoard` gets `directions: tuple[str, ...] = ()` as its last field, so every construction by position stays valid. It sits on the board also for a line that never stops there; `LineNeverStops` does not change.
- `next_departures` fills it only when the result holds no departure, the other lines' departures of a never-stopping line counted (TRAM-B46). The trips are limited to the line asked for unless there is none or it never stops there (TRAM-B44, as computed today).
- First step: the calls already loaded (all 3 days, trips that end at the stop removed), kept when their service is active today or tomorrow. No further query (TRAM-B31).
- Only when that leaves no trip: the services of `timetable.lines_at(platforms)` (of the line, when limited to one), each kept when `timetable.runs_on_some_date([service])`, and their calls through `_calls_to_list`. `timetable.py` does not change. A service with trips and no date does not count.
- Order: by the number of trips, most first, then `fold` of `trams/stops.py`, then the headsign as written, so that two headsigns that differ only in case or diacritics are both given in a fixed order.
- A headsign that is empty or only spaces is no direction and is left out. Whether to go to other dates is decided by the trips, not by their headsigns (TRAM-B48).
- A call with neither a departure nor an arrival time still counts: its trip calls at the stop and ends elsewhere (TRAM-B47). No code of its own.
- The docstring of `next_departures` says what `directions` holds. The board gives all directions; the limit of three belongs to the tool.

Design of the tool, the fixed data and the prompt:

- `src/homespeaker/trams/tool.py`: constants for the limit (3) and the two added sentences. With directions, the sentence is added after a space to the message already set (both texts of AGT-B33, and that of TTOOL-B6), also beside a stop taken in place of the name asked for. The list `directions` is added for 1 to 3 only. The docstring of the inner `tram_departures` stays word for word, `by line` included, although AGT-B29 groups by line and headsign. Everything else in the result stays, the instruction of TTOOL-B2 beside an empty list included.
- `src/homespeaker/fixed_trams.py`: a mapping from stop name to directions beside `_STOPS`, holding only `Kopiec Wandy` with `Dworzec Towarowy`, then `Pleszów` (criterion 10; no spec records the two names), passed to the board it builds. No departure changes.
- `src/homespeaker/instructions.md`: the quoted paragraph of section 3 of the task file, without the `> ` mark, as one line between the line ending `never repeat a time from an earlier answer.` and the line beginning `You do not know which stops there are.`, with no blank line.

For the rows (the expand step):

- Each new or changed test carries the spec's criterion id and `AC <n>` in a comment directly above its `def`, below any decorator. Test data uses invented or well-known public stop names, and no test touches the network.
- Two tests pass at the base commit and need `Guard` text: the whole description of the tool (TTOOL-AC15, criterion 8; beside `tests/test_trams_tool.py` lines 446 to 454 and 564 to 579) and `trams next` printing only its no-departure line for a stop that has directions (TRAM-AC65, `tests/test_trams_cli.py`).
- Board tests (`tests/test_trams_board.py`): TRAM-AC59 to TRAM-AC64, with the scenarios of TRAM-B46 to TRAM-B49, an empty headsign, and no directions beside a departure (criterion 5). `test_a_day_without_service_is_an_empty_board` stays true: its service runs on no date.
- Tool tests: TTOOL-AC16 to TTOOL-AC19, with 1, 3, 4 and no directions. Exact assertions of `tests/test_trams_tool.py` that gain the first added sentence: `Wawel`, lines `22` and `24` in `test_no_departure_is_said_in_words` (line `26` stays), the stop taken for `Vavel`, and `NEVER_STOPS_AT_WAWEL`. In that file's timetable `Wawel` has the direction `Bronowice`, and lines `22` and `24` have `Wawel`.
- Fixed data tests (`tests/test_golden_cases.py`): AEV-AC48; the message for `Kopiec Wandy` and line `6` gains the first added sentence; `PUBLIC_HEADSIGNS` gains the two names and the public-names test reads the directions too (AEV-B17); the departures of every stop are pinned to today's (criterion 10), in one test with the directions of every stop, with a line and without, so that it asserts all of AEV-AC48 and fails without the fixed directions.
- Prompt test (`tests/test_agent.py`): the list of the whole prompt in `test_every_model_call_carries_the_whole_prompt` gains the paragraph (AGT-AC67 to AGT-AC70, AGT-AC63).

Left as it is:

- `trams/timetable.py`, `trams/__init__.py`, `cli.py`, `agent.py`, `agent_evaluation.py`, `tools.py`, `prompts.py`, `voice/stages.py`: they read or pass on the board, the tool or the prompt and need no change.
- `brain/`, `telegram/`, `tracing.py`, `tests/test_trams_speed.py`, the firmware and every file under `evals/` (task limits). The smart agent gets the new result through the shared tool. `homespeaker eval-check` fails on the branch until the operator evaluates (SCORE-B11), as the task expects.
- Unknown stop and missing timetable raise as before, so they carry no directions (TRAM-B25, TRAM-B26). Nothing new is kept between calls (TRAM-B42).

## 1. Requirements

| Req | Criteria | Statement | Spec ids |
|---|---|---|---|
| R1 | AC 1 | With no departure and no line, `next_departures` gives the headsigns of the trips that leave the stop on a service of today or tomorrow, each once, the one of the most trips first (a trip counted once), equal ones alphabetically without regard to case or Polish diacritics; a trip ending at the stop or with an empty headsign adds none, and the live feed changes none | TRAM-B46, TRAM-B47, TRAM-B48, TRAM-B49, TRAM-AC59, TRAM-AC60, TRAM-AC61, TRAM-AC62, TRAM-AC64 |
| R2 | AC 2 | For a line that stops at the stop and has no departure, it gives that line's headsigns only, also while other lines leave | TRAM-B46, TRAM-B47, TRAM-AC59, TRAM-AC60 |
| R3 | AC 3 | For a line that never stops at the stop, it gives every line's headsigns when no tram leaves, and none when one does | TRAM-B45, TRAM-B46, TRAM-B47, TRAM-AC59, TRAM-AC60 |
| R4 | AC 4 | When no such trip of today's or tomorrow's services leaves the stop, it gives the headsigns of those whose service runs on another covered date; with none, no directions | TRAM-B48, TRAM-AC62, TRAM-AC63 |
| R5 | AC 5 | With a departure to tell of it gives no directions, and `homespeaker trams next` prints what it prints today, within its time limit | TRAM-B20, TRAM-B31, TRAM-B46, TRAM-AC59, TRAM-AC65 |
| R6 | AC 6 | With no departure and 1 to 3 directions, the tool's result holds them in order in `directions`, and its message ends, after a space, with `Say so for the directions given, which are where such trams run at other times.`, with no line, a line that stops there and one that never does | TTOOL-B15, TTOOL-B16, AGT-B33, TTOOL-AC16, AGT-AC32 |
| R7 | AC 7 | With more than 3 directions the result holds no `directions` and its message ends, after a space, with `That holds for every direction, so say 'in any direction'.`; with no direction, or with a departure, the result is what it is today | TTOOL-B15, TTOOL-B17, TTOOL-B6, AGT-B33, TTOOL-AC17, TTOOL-AC18, TTOOL-AC19 |
| R8 | AC 8 | The tool's description is what it is today, word for word | TTOOL-B8, TTOOL-B10, TTOOL-B11, TTOOL-B12, TTOOL-B13, TTOOL-B14, TTOOL-AC15 |
| R9 | AC 9 | Every model call of the voice agent carries the new paragraph, word for word, on one line at the named place; no other line of the prompt changes | AGT-B68, AGT-B69, AGT-B70, AGT-B71, AGT-B64, AGT-AC63, AGT-AC67, AGT-AC68, AGT-AC69, AGT-AC70 |
| R10 | AC 10 | In an evaluation `Kopiec Wandy` gives the directions `Dworzec Towarowy` and `Pleszów` and no departure, worded as R6, with a line and without; every other stop's fixed departures are unchanged and a stop with a departure gives no directions | AEV-B42, AEV-B19, AEV-AC23, AEV-AC48 |

## 2. Phases

### Phase 1: The departure board gives directions

Goal: `next_departures` gives the directions of R1 to R4 when it has no departure, and none otherwise, while `homespeaker trams next` prints what it prints today (R5).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 1.1 | test | R1, R2, R3, R5 | `tests/test_trams_board.py` | TRAM-AC59 | New test, labelled `TRAM-AC59, AC 1, AC 2, AC 3, AC 5`: `next_departures(...).directions` is not empty for a stop with no departure and no line, for a line that stops there with no departure while another line leaves in 5 minutes, and for a line that never stops there when none leaves; it is `()` for a stop with a departure, for a line with a departure, and for a line that never stops there while another line leaves | ✓ 2026-12-24 | |
| 1.2 | test | R1, R2, R3 | `tests/test_trams_board.py` | TRAM-AC60 | New test, labelled `TRAM-AC60, AC 1, AC 2, AC 3`, over trips with invented headsigns of two lines, one trip of which ends at the stop with a headsign of its own, none leaving within 60 minutes: with no line and with a line that never stops there the directions are the headsigns of every line, with a line that stops there those of that line only (also while the other line leaves soon), and the headsign of the ending trip is never given | ✓ 2026-12-24 | |
| 1.3 | test | R1 | `tests/test_trams_board.py` | TRAM-AC61 | New test, labelled `TRAM-AC61, AC 1`: with trips more than 60 minutes away, a live feed that cancels one trip and marks the platform of the stop as skipped for another leaves `directions` holding the headsigns of both | ✓ 2026-12-24 | |
| 1.4 | test | R1, R4 | `tests/test_trams_board.py` | TRAM-AC62 | New test, labelled `TRAM-AC62, AC 1, AC 4`, on Tuesday `NOW` with services added by `calendar_dates` for one date each: a headsign that runs only tomorrow is given; those that run only yesterday or only on a later date are not, while a trip of today or tomorrow leaves the stop; with no such trip the headsigns of the other dates are given, also for a weekend line asked for by name; and while a trip of today with an empty headsign leaves the stop, no headsign of another date is given | ✓ 2026-12-24 | |
| 1.5 | test | R4 | `tests/test_trams_board.py` | TRAM-AC63 | New test, labelled `TRAM-AC63, AC 4`: `directions` is `()` for a line whose every trip at the stop ends there, and for a stop whose only trip runs on a service with no date the timetable covers | ✓ 2026-12-24 | |
| 1.6 | test | R1 | `tests/test_trams_board.py` | TRAM-AC64 | New test, labelled `TRAM-AC64, AC 1`: each headsign is given once, the one of the most trips first; one trip to `Bronowice` that runs today and tomorrow comes after two trips to `Kurdwanów` that run only tomorrow; equally many are ordered `Łagiewniki`, `Mistrzejowice`; two headsigns that differ only in case are both given, ordered as written; a headsign that is empty or only spaces is left out | ✓ 2026-12-24 | |
| 1.7 | test | R5 | `tests/test_trams_cli.py` | TRAM-AC65 | New test, labelled `TRAM-AC65, AC 5`: run `trams next` for a stop of `World` more than 60 minutes before the next departure of its trips (the clock and the live feed set so), and assert that the output lines are `[NO_DEPARTURE]` alone, with no headsign, and the exit code is 0 | ✓ 2026-12-24 | `trams next` prints only its no-departure line, also for a stop that has directions |
| 1.8 | code | R1, R2, R3, R5 | `src/homespeaker/trams/board.py` | | Add `directions: tuple[str, ...] = ()` as the last field of `DepartureBoard`. In `next_departures`, only when no departure is in the result (those of `line_never_stops.other_departures` counted), take from the calls already loaded one call per trip whose service is active today or tomorrow, limited to the line asked for (by `line_key`) unless there is none or it never stops there, with no further query. A new private helper makes the directions from them: each headsign once, those empty or only spaces left out, ordered by number of trips (most first), then `fold` of `homespeaker.trams.stops`, then the headsign as written. Say in the docstring of `next_departures` what `directions` holds. `LineNeverStops` does not change; constructions of `DepartureBoard` by position in the tests stay valid | ✓ 2026-12-24 | |
| 1.9 | code | R4 | `src/homespeaker/trams/board.py` | | When the calls of today and tomorrow leave no trip (decided by the trips, not by their headsigns), take the services of `timetable.lines_at(platforms)`, of the line when limited to one, keep each for which `timetable.runs_on_some_date([service])` holds, load their calls through `_calls_to_list` and make the directions from one call per trip with the helper of row 1.8; `timetable.py` does not change | ✓ 2026-12-24 | |

### Phase 2: The tool's result and the evaluation's fixed data

Goal: the tram tool passes on up to three directions or sums them up, with its description unchanged, also from the fixed data of an evaluation (R6, R7, R8, R10).
Weight: heavy (large-context)

| Row | Kind | Req | File | Proves | Change | Completed | Guard |
|---|---|---|---|---|---|---|---|
| 2.1 | test | R6 | `tests/test_trams_tool.py` | TTOOL-AC16 | New test, labelled `TTOOL-AC16, AC 6`, with a board of the test's own that has no departure and 1 or 3 directions, for no line, for a line that stops there (`line_never_stops` unset) and for one that never does: `directions` holds them as a list in the board's order, and `message` is today's message, a space and `Say so for the directions given, which are where such trams run at other times.` | ✓ 2026-12-24 | |
| 2.2 | test | R6 | `tests/test_trams_tool.py` | AGT-AC32 | Add a constant for that sentence. In `test_no_departure_is_said_in_words` (label gains `AC 6`) the messages for `Wawel` and for lines `22` and `24` gain it after a space, and the result holds `directions` of `["Bronowice"]` for `Wawel` and `["Wawel"]` for lines `22` and `24`; line `26` keeps its message and holds no `directions`. The message of `test_a_closest_stop_with_no_tram_is_named_and_logged_without_names` and the constant `NEVER_STOPS_AT_WAWEL` gain the sentence too | ✓ 2026-12-24 | |
| 2.3 | test | R7 | `tests/test_trams_tool.py` | TTOOL-AC17 | New test, labelled `TTOOL-AC17, AC 7`, with a board of the test's own that has no departure and 4 directions, for no line and for a line that never stops there: the result has no `directions` key and `message` is today's message, a space and `That holds for every direction, so say 'in any direction'.` | ✓ 2026-12-24 | |
| 2.4 | test | R7 | `tests/test_trams_tool.py` | TTOOL-AC18 | New test, labelled `TTOOL-AC18, AC 7`: with no departure and no direction (line `26` at `Rondo Mogilskie`, and a board of the test's own for a line that never stops there) the result has no `directions` key and `message` is exactly that of AGT-B33 or TTOOL-B6 | ✓ 2026-12-24 | A result with no departure and no direction is the same as before |
| 2.5 | test | R7 | `tests/test_trams_tool.py` | TTOOL-AC19 | New test, labelled `TTOOL-AC19, AC 7`: for a stop with departures, for a line with departures and for line `50`, which gets the other lines' departures, the result has no `directions` key and no `message` holds either added sentence | ✓ 2026-12-24 | A result with a departure holds no directions and no added sentence |
| 2.6 | test | R8 | `tests/test_trams_tool.py` | TTOOL-AC15 | New test, labelled `TTOOL-AC15, AC 8`: the description of `tram_departures` offered in a model call, each run of spaces and line breaks read as one space, equals the texts of TTOOL-B11, TTOOL-B12, TTOOL-B13, TTOOL-B14 and TTOOL-B8 joined by single spaces | ✓ 2026-12-24 | The whole description of the tram tool stays word for word |
| 2.7 | code | R6, R7, R8 | `src/homespeaker/trams/tool.py` | | Add constants for the limit of 3 directions and the two added sentences. When `board.directions` is not empty, append to the message already set, after a space, the sentence of TTOOL-B16 for up to 3 directions and put them in `result["directions"]` as a list, or the sentence of TTOOL-B17 for more and put no list; this covers both messages of AGT-B33 and `NEVER_STOPS_NO_TRAM`, also beside a stop taken in place of the name asked for. Everything else in the result stays, and the docstring of the inner `tram_departures` stays word for word | ✓ 2026-12-24 | |
| 2.8 | test | R10 | `tests/test_golden_cases.py` | AEV-AC48 | New test, labelled `AEV-AC48, AC 10`, through `tram_departures_tool(fixed_trams.fixed_departures)`: `Kopiec Wandy`, asked with no line and with line `6`, gives no departure, `directions` of `["Dworzec Towarowy", "Pleszów"]` and a message that ends with the sentence of TTOOL-B16; `Rondo Mogilskie`, asked with no line and with line `6`, gives no `directions` | ✓ 2026-12-24 | |
| 2.9 | test | R10 | `tests/test_golden_cases.py` | AEV-AC23 | In `test_a_line_with_no_fixed_departure_at_a_stop_never_stops_there` (label gains `AC 10`) the message for `Kopiec Wandy` and line `6` gains, after a space, `Say so for the directions given, which are where such trams run at other times.` | ✓ 2026-12-24 | |
| 2.10 | test | R10 | `tests/test_golden_cases.py` | AEV-AC20 | Add `Dworzec Towarowy` and `Pleszów` to `PUBLIC_HEADSIGNS`, and make `test_the_fixed_data_holds_only_public_names` read the `directions` of every stop's board along with the headsigns of its departures (AEV-B17) | ✓ 2026-12-24 | |
| 2.11 | test | R10 | `tests/test_golden_cases.py` | AEV-AC48 | `test_the_fixed_departures_of_every_stop_are_unchanged`, labelled `AEV-AC48, AC 10`, asserts two things. First, the line, headsign, minutes and live mark of the departures of every stop of `PUBLIC_STOPS` equal a copy of today's `_STOPS` written out in the test, `Kopiec Wandy` empty and the invented headsign as it is. Second, every stop of `PUBLIC_STOPS` is asked through `tram_departures_tool(fixed_trams.fixed_departures)` with no line and with line `6`, which no fixed departure has: `Kopiec Wandy` gives `departures` of `[]` and `directions` of `["Dworzec Towarowy", "Pleszów"]`, and the result of every other stop has no `directions` key | ✓ 2026-12-24 | |
| 2.12 | code | R10 | `src/homespeaker/fixed_trams.py` | | Beside `_STOPS` add a mapping from stop name to directions that holds only `Kopiec Wandy` with `Dworzec Towarowy`, then `Pleszów`, and pass the directions of the stop (`()` for any other) to the `DepartureBoard` that `fixed_departures` builds, with a line and without; no departure changes | ✓ 2026-12-24 | |

### Phase 3: The prompt asks for directions

Goal: every model call of the voice agent carries the new paragraph at its place (R9).
Weight: light

| Row | Kind | Req | File | Proves | Change | Completed |
|---|---|---|---|---|---|---|
| 3.1 | test | R9 | `tests/test_agent.py` | AGT-AC67 | In `test_every_model_call_carries_the_whole_prompt`, add to `expected` the paragraph of section 3 of `docs/tasks/tram-directions.task.md`, without the `> ` mark, as one item between the item that ends `never repeat a time from an earlier answer.` and the one that begins `You do not know which stops there are.`; the label comment directly above the `def` gains `AGT-AC67, AGT-AC68, AGT-AC69, AGT-AC70, AC 9` beside `AGT-AC63` | ✓ 2026-12-24 |
| 3.2 | code | R9 | `src/homespeaker/instructions.md` | | Insert that paragraph, word for word and without the `> ` mark, as one line between the line that ends `never repeat a time from an earlier answer.` and the line that begins `You do not know which stops there are.`, with no blank line; no other line changes | ✓ 2026-12-24 |

## 3. Verification

- `uv run pytest`
- `make check`

| Criterion | Test | Command |
|---|---|---|
| AC 1 | `tests/test_trams_board.py` | `uv run pytest` |
| AC 2 | `tests/test_trams_board.py` | `uv run pytest` |
| AC 3 | `tests/test_trams_board.py` | `uv run pytest` |
| AC 4 | `tests/test_trams_board.py` | `uv run pytest` |
| AC 5 | `tests/test_trams_cli.py` | `uv run pytest` |
| AC 6 | `tests/test_trams_tool.py` | `uv run pytest` |
| AC 7 | `tests/test_trams_tool.py` | `uv run pytest` |
| AC 8 | `tests/test_trams_tool.py` | `uv run pytest` |
| AC 9 | `tests/test_agent.py` | `uv run pytest` |
| AC 10 | `tests/test_golden_cases.py` | `uv run pytest` |

## 4. Docs to update

- None. The four specs already state the new behaviour, and the README, the decision records and the research notes say nothing that this change makes false.
