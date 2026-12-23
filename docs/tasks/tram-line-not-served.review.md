# Review: tram-line-not-served

## Findings

1. `src/homespeaker/fixed_trams.py:81` not blocking: the fixed data cannot produce the case of criterion 2, a line that stops there with no departure in the next 60 minutes, because every line with no fixed departure counts as one that never stops. An evaluation therefore cannot measure that case. Criterion 10 does not name its "two cases"; it is read here as criteria 1 and 4, and if it means criteria 1 and 2 the second one is missing.
2. `src/homespeaker/trams/timetable.py:176` not blocking: `start_date`, `end_date` and the weekday flags are stored unchecked (`timetable.py:393-400`) and were only compared as text until now. A `calendar.txt` row with an empty or non-date start or end makes `date.fromisoformat` raise, and an empty weekday flag can make `weekdays[day.weekday()]` raise `IndexError`. The tool call and `trams next --line` would then fail where they reported no departure before. This needs a feed that breaks the GTFS format.

## Examined


1. `src/homespeaker/trams/tool.py:113` for a line that never stops, the result's departures are those of every line, and lines 116-118 set the message with the line and the stop's name. `tests/test_trams_tool.py:483` compares the result with the no-line result plus the message. `criteria.md` does not hold "the message above", so the text was compared with TTOOL-B5 only.
2. `src/homespeaker/trams/board.py:148` "never stops" is set only when no service of the line at the stop runs on any date, and `lines_at` counts a trip's last call. `tests/test_trams_tool.py:455` covers other dates, a later tram and trips that end there; `tests/test_trams_board.py:193` covers the same in the board.
3. `src/homespeaker/trams/board.py:151` the result keeps only the asked line's departures, in the same order as before. `tests/test_trams_tool.py:465` shows the result without a message.
4. `src/homespeaker/trams/tool.py:117` with no other departure the message is `NEVER_STOPS_NO_TRAM`, which says both and announces no tram. `tests/test_trams_tool.py:503` proves it.
5. `src/homespeaker/trams/tool.py:94` the closest stop goes through the same message path and keeps the name asked for, the stop used and the instruction. `tests/test_trams_tool.py:520` covers both messages.
6. `src/homespeaker/trams/board.py:100` there is one `fetch_live` for each answer, and a misheard name raises at line 96, before any fetch. `tests/test_trams_tool.py:474` counts the requests.
7. `src/homespeaker/trams/board.py:62` `line_key` strips and casefolds, as the old comparison did. `tests/test_trams_board.py:175` and `tests/test_trams_board.py:215` cover case, spaces and a leading zero.
8. `src/homespeaker/cli.py:286` the command prints only `board.departures`, which stay the asked line's. `tests/test_trams_cli.py:100` covers a line that never stops and one whose trip ends there. See finding 2 for a malformed feed.
9. `src/homespeaker/trams/tool.py:104` the log line is unchanged and takes only the live feed report. `tests/test_trams_tool.py:483` matches the whole line by pattern.
10. `src/homespeaker/fixed_trams.py:81` the fixed data set "never stops", with the stop's other departures or with none. `tests/test_golden_cases.py:208` proves both, and `evals/golden.yaml` is not in the file list. See finding 1.
