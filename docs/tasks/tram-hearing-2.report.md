# Code report: tram-hearing-2

## Rows

| Row | Status | Note |
|---|---|---|
| AC 1 | done | `tests/test_second_hearing.py::test_words_of_ending_alone_are_heard_once` |
| AC 2 | done | `tests/test_second_hearing.py::test_the_gateway_and_voice_check_hear_a_tram_question_twice` |
| AC 3 | done | `tests/test_second_hearing.py::test_the_busy_stops_come_from_the_cached_timetable` |
| AC 4 | done | `tests/test_second_hearing.py::test_the_second_text_counts_only_with_a_tram_word` |
| AC 5 | done | `tests/test_second_hearing.py::test_a_second_hearing_that_fails_or_is_late_is_given_up` |
| AC 6 | done | `tests/test_second_hearing.py::test_the_gateway_and_voice_check_hear_a_tram_question_twice` |
| AC 7 | done | `tests/test_whisper_program.py::test_a_recording_asked_twice_is_read_once` |
| AC 8 | done | `tests/test_second_hearing.py::test_the_texts_are_logged_at_debug_only` |
| AC 9 | done | `tests/test_place_names.py::test_the_repositorys_places_are_given_to_speech_to_text_as_hints` |
| AC 10 | done | `tests/test_trams_tool.py::test_a_text_that_stands_inside_a_word_is_compared_by_likeness` |
| AC 11 | done | `tests/test_trams_tool.py::test_a_result_with_departures_names_its_stop` |
| AC 12 | done | `tests/test_agent.py::test_every_model_call_carries_the_whole_prompt` |
| AC 13 | done | `tests/test_golden_cases.py::test_every_result_over_the_fixed_departures_names_its_stop` |

## Verification

The plan's commands are `uv run pytest` and `make check`, run through the preview of the gate's checks; the gate's own run is the evidence. The first preview that finished showed one failure in each command: the case `meant` of `test_a_line_that_quotes_nothing_waits_with_its_follow_up_turn` (1 failed, 3639 passed, 1 deselected). After the fix listed under Deviations, `tests/test_second_hearing.py` run ten times over in one command gave 350 passed, and the preview was run again. The latest test runs of the phases:

- Phase 1: `tests/test_trams_stops.py`: 38 passed
- Phase 2: `tests/test_trams_tool.py`: 67 passed; `tests/test_trams_board.py`, `tests/test_trams_timetable.py`, `tests/test_golden_cases.py`: 177 passed
- Phase 3: `tests/test_whisper_program.py`, `tests/test_speech_to_text.py`: 32 passed
- Phase 4: `tests/test_second_hearing.py`: the CFG-AC8 test failed first on the loading line of the replacing process, then 35 passed; lint, format check and types clean
- Phase 5: `tests/test_agent.py`, `tests/test_place_names.py`: 37 passed

## Deviations

- Phase 1: the pattern of the design is compiled once and searched for in each name, instead of one `re.search` call per name; the behaviour is the same
- Phase 2: the test that one copy of the timetable is queried once edits the cached database and keeps its inode, time and size, instead of counting calls
- Phase 2, row 2.4: its mark had been cleared after later edits to `tests/test_trams_tool.py`. The test and the four `stop_name=` arguments were already in the file, so the row was checked and marked again with no change, and no test was seen to fail first
- Phase 3, row 3.5: the change only relabels the marker test from `# FUP-AC13, AC 8` to `# AC 8`; the test was not seen to fail first, as the marker code was already there
- Phase 3, row 3.9: its change was already in `src/homespeaker/voice/speech_to_text.py`, so the row was checked and marked again with no edit
- Phase 4: each hearing goes through a helper, `_hear`, which sends the request and waits for the marker line
- Row 4.26, after its mark: its test read the log as soon as the device saw the follow-up turn end, which can be before the gateway has written or dropped the held lines, so it failed by timing in the full suite. It now also reads after the gateway has closed, which waits for every turn to settle. No assertion was changed and no product code
- Beside the rows: one test in `tests/test_trams_tool.py` for AC 10, as the tests of rows 1.1 and 1.2 call `find_stop` with a stop list that the system reads from the timetable. The code was already there, so this test was not seen to fail first
- Beside the rows: the test of the gateway and `voice-check` in `tests/test_second_hearing.py` asserts the whole second hint from the cached timetable and also carries HEAR-AC6 and AC 2
- Beside the rows: `test_a_result_without_departures_names_no_stop` in `tests/test_trams_tool.py` does not carry TTOOL-AC20, which the test before it proves

## Specs read beside the plan's

Searched `docs/specs/` for what the changed source files give to the outside. Read the matching behaviours in `agent-cases`, `agent-traces`, `brain-client`, `case-check`, `overview`, `question-journal`, `question-cases`, `question-recording`, `speaker-setup` (SPS-B22, SPS-B23), `text-agent` and `voice-hand-over`; none of these is made false by this change.
