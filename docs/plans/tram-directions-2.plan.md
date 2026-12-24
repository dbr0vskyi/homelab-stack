---
task: tram-directions-2
complexity: complex
status: planned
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
- Fixed data tests (`tests/test_golden_cases.py`): AEV-AC48; the message for `Kopiec Wandy` and line `6` gains the first added sentence; `PUBLIC_HEADSIGNS` gains the two names and the public-names test reads the directions too (AEV-B17); the departures of every stop are pinned to today's (criterion 10).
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

### Phase 2: The tool's result and the evaluation's fixed data

Goal: the tram tool passes on up to three directions or sums them up, with its description unchanged, also from the fixed data of an evaluation (R6, R7, R8, R10).
Weight: heavy (large-context)

### Phase 3: The prompt asks for directions

Goal: every model call of the voice agent carries the new paragraph at its place (R9).
Weight: light

## 3. Verification

- `uv run pytest`
- `make check`

## 4. Docs to update

- None. The four specs already state the new behaviour, and the README, the decision records and the research notes say nothing that this change makes false.
