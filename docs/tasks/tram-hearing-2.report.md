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

The plan's commands are `uv run pytest` and `make check`. They are run once, after this report, and the gate's own run is the evidence. The test runs before that:

- Phase 1: `tests/test_trams_stops.py`: the new tests failed first, then 38 passed
- Phase 2: `tests/test_trams_board.py`, `tests/test_trams_timetable.py`, `tests/test_trams_tool.py`, `tests/test_golden_cases.py`: 243 passed
- Phase 3: `tests/test_whisper_program.py`, `tests/test_speech_to_text.py`: 32 passed
- Phase 4: `tests/test_second_hearing.py`: failed first on the missing `names` argument, then 32 passed; 64 passed with the two files of phase 3; lint, format check and types clean
- Phase 5: `tests/test_agent.py`, `tests/test_place_names.py`: 2 expected failures before the change, then 37 passed
- After the phases, for the two test changes under Deviations: `tests/test_trams_tool.py` and `tests/test_second_hearing.py` gave 98 passed and 1 failed (the first wording of the new assertion), then `tests/test_trams_tool.py` gave 67 passed

## Deviations

- Phase 1: the pattern of the design is compiled once and searched for in each name, instead of one `re.search` call per name; the behaviour is the same
- Phase 2: the test that one copy of the timetable is queried once edits the cached database and keeps its inode, time and size, instead of counting calls
- Phase 4: each hearing goes through a helper, `_hear`, which sends the request and waits for the marker line
- Phase 4: lines the process writes before the transcriber's first recording are logged in the reader's own context. A process that replaces a failed one loads in the context of the latest request, so its `DEBUG` loading lines wait, and are dropped, with that request's follow-up turn
- After the phases: added one test to `tests/test_trams_tool.py` for AC 10, as the tests of rows 1.1 and 1.2 call `find_stop` with a stop list that the system reads from the timetable. The code was already there, so this test was not seen to fail first
- After the phases: the test of the gateway and `voice-check` in `tests/test_second_hearing.py` now asserts the whole second hint from the cached timetable and also carries HEAR-AC6 and AC 2

## Specs read beside the plan's

Searched `docs/specs/` for what the changed source files give to the outside. Read the matching behaviours in `agent-cases`, `agent-traces`, `case-check`, `overview`, `question-journal`, `question-cases`, `question-recording`, `speaker-setup` (SPS-B22, SPS-B23), `text-agent` and `voice-hand-over`; none is made false by this change.
