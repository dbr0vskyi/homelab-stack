# Hand-off: tram-answers-and-hint

## Problem

The change is built, with its specs, decision record and tests. Criterion 3 is only partly shown: the triage note finds no test that asks the tool for a name of a place that is no stop but is like some stop names, with none clearly closest (TTOOL-AC2).

## Gaps closed

- G1: TRAM-B33 sends the next request when no usable feed has arrived 0.4 seconds after the latest one, up to 3 in all; TRAM-B38 has the first usable feed within 3 seconds used, whichever request brought it.
- G2: TRAM-B39 sends the next request 0.3 seconds after a failure that leaves none unanswered, or when TRAM-B33 has it due if that comes first.
- G3: TRAM-B40 defines how likeness is measured, and TRAM-B41 makes a name similar at a likeness of 0.7 or more.
- G4: TTOOL-B1 gives the departures of a stop at 0.8 or more and 0.1 ahead, for a name of at least 4 letters that no stop name contains; for the other case TTOOL-AC2 also names AGT-B31, which gives stop names and no departures.
- G5: TTOOL-B3 has the result say that no stop in the current timetable has the name or a similar one, that the timetable holds only stops trams serve now and that no other name is to be tried.
- G6: TURN-B34 gives the hint as `When is the next tram? Tram 8 leaves A, B, C.` with every place name; TURN-AC35 covers the single name.
- G7: TURN-B35 lists the names of `SPEAKER_PLACE_NAMES` first and then the repository's list, each in its order; TURN-B36 hints a repeated name once, and TURN-B37 gives no hint without a name.
- G8: TURN-B34 puts no place name in the question and every one in the list; the decision record on the hint gives the reason and the remaining risk.
- G9: TRAM-B3 selects the stop by its whole name, or else the only stop whose name contains the text.
- G10: TRAM-B4 has `homespeaker trams next` exit with code 2 for a name that selects no stop and print up to 5 stop names, or say that no stop has a similar name.
- G11: AGT-B39 logs one line with nothing of the stop, line or question whenever the tool answers for a stop, so also for the closest one.

## Changed documents

- None

## Decisions

- None

## Open questions

- None

## Left to the plan

- Which names of places that are no stop, and which stop names beside them, the test of criterion 3 uses: each like some stop name, none clearly closest (U3).
- Whether the "between two" case also shows a lead above 0 and below 0.1 (U4).

## Reading list

- `docs/specs/tram-departures-tool.spec.md` (TTOOL-B1, AGT-B31, TTOOL-B3, TTOOL-AC2): the rules and the criterion the missing test proves.
- `tests/test_trams_tool.py` (lines 264-269, 327-372): the `Hogwarts` case, the `tool_over` helper and the cases that give stop names, where the new case belongs.
- `src/homespeaker/trams/tool.py` (lines 20-27, 103-125): the thresholds, the choice of the closest stop and the result with stop names.
- `src/homespeaker/trams/stops.py` (lines 10-13, 40-51, 54-88): how likeness is computed, needed to pick test names that fall where wanted.
- `docs/specs/tram-departures.spec.md` (TRAM-B40, TRAM-B41): the measure of likeness and the 0.7 bound of a similar name.
- `docs/tasks/tram-answers-and-hint.task.md` (lines 11, 34, 44): criterion 3, and the place names that did reach a clearly closest stop and so cannot serve as its example.
