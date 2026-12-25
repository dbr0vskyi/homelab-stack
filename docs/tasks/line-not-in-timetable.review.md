# Review: line-not-in-timetable

## Findings

1. `docs/specs/tram-departures-tool.spec.md:120` not blocking: TTOOL-B5 now says "the stop's name as S" where it said "the timetable's name of the stop as S". The new words can also be read as the name asked for, and the behaviour did not change in this respect. TTOOL-AC7 and the code still use the timetable's name, so the earlier words could stay.
2. `tests/test_trams_tool.py:730` not blocking: the test replaces the expected message with the message it got (`"message": absent["message"]`), and the word-for-word test at line 716 asks only for `rondo mogilskie` and `Wawel`. So no test proves the absent line's message for a clearly closest stop, that is that it names the stop used and not the name asked for (second GIVEN of ABSENT-B3). The `Rondo Mogilska` and `Vavel` cases would still pass if the message were the "never stops" one.
3. `tests/test_trams_tool.py:716` not blocking: the only absent-line case with no tram is `Wawel`, which has directions. The first GIVEN of ABSENT-B4 (no departure and no direction, the message is that text and nothing else) has no test.
4. `tests/test_trams_board.py:349` not blocking: the test asserts no departure and no `line_absent`, but not that `line_never_stops` is set. The third GIVEN of ABSENT-B1 says the result is that of a line that never stops at the stop, and the test would pass without that.

## Examined


1. `src/homespeaker/trams/tool.py:146` an absent line gets `ABSENT` or `ABSENT_NO_TRAM` by whether other lines have a departure, with the line, the timetable's stop name and both dates; both texts match ABSENT-B3 and ABSENT-B4 word for word, and `src/homespeaker/trams/board.py:203` looks for the line in every trip and takes the dates from the calendar (with a calendar of removed dates only there is no date to give and the earlier message stays, as ABSENT-B1 says); tested at `tests/test_trams_tool.py:716` and `tests/test_trams_board.py:282`
2. `src/homespeaker/trams/board.py:180` `line_absent` is set only for a line that never stops at the stop and runs on no date at any stop, so a line that runs elsewhere, on other dates or later keeps the earlier message; tested at `tests/test_trams_tool.py:749`
3. `src/homespeaker/trams/tool.py:137` departures, later departures, stop, flags, the closest-stop fields and directions are built the same way for an absent line as for one that never stops there; tested at `tests/test_trams_tool.py:730`
4. `src/homespeaker/fixed_trams.py:69` the fixed lines are those of the fixed departures and line 6, any other line is absent with 9 March 2026 and 7 June 2026; the lines asked for in `evals/golden.yaml:177` and the other case files searched are among the fixed ones; tested at `tests/test_golden_cases.py:319`

## Earlier review

1. `src/homespeaker/trams/board.py:209` not blocking: for a calendar that holds only removed dates no trip runs on any date the timetable covers, yet `line_absent` stays unset and the call is answered as "never stops there". ABSENT-B1 (`docs/specs/absent-tram-line.spec.md:22` onwards) states no such exception, although `tests/test_trams_board.py:346` fixes this behaviour. There are no dates to give in that case, so the spec could say so. Such a feed is a degenerate input.
