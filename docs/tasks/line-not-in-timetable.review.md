# Review: line-not-in-timetable

## Findings

1. `src/homespeaker/trams/board.py:209` not blocking: for a calendar that holds only removed dates no trip runs on any date the timetable covers, yet `line_absent` stays unset and the call is answered as "never stops there". ABSENT-B1 (`docs/specs/absent-tram-line.spec.md:22` onwards) states no such exception, although `tests/test_trams_board.py:346` fixes this behaviour. There are no dates to give in that case, so the spec could say so. Such a feed is a degenerate input.

## Examined


1. `src/homespeaker/trams/board.py:203` a line is absent when no service of any of its trips runs on any covered date; `src/homespeaker/trams/tool.py:147` picks the first message when other lines' departures exist and the second when none do, with the line, the stop name and the two dates. Proven by `tests/test_trams_tool.py:716` and `tests/test_trams_board.py:280` and `:298`; the one exception is finding 1
2. `src/homespeaker/trams/board.py:178` absence is looked for only after the line was found to never stop at the stop, and a line that runs on some date gets `None`, so `src/homespeaker/trams/tool.py:156` keeps the earlier messages. Proven by `tests/test_trams_tool.py:749` and `tests/test_trams_board.py:280`
3. `src/homespeaker/trams/tool.py:146` only the message branch reads `line_absent`; departures, stop name, notices, directions and the closest-stop fields are built as for a line that never stops there. Proven by `tests/test_trams_tool.py:730`
4. `src/homespeaker/fixed_trams.py:104` a line that is neither 6 nor a line of a fixed departure is absent, with 9 March 2026 and 7 June 2026; the lines named in the calls expected by `evals/` are all lines of the fixed data or 6 (`evals/golden.yaml:177`). Proven by `tests/test_golden_cases.py:317`
