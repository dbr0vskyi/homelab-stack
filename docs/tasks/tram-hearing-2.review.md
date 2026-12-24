# Review: tram-hearing-2

## Findings

1. `src/homespeaker/voice/speech_to_text.py:198` not blocking: the second hint is bounded by a count of names (25), not by its length. As far as I know faster-whisper (its source is not in the repository), it keeps only the last 223 tokens of `initial_prompt`. Up to 25 long Polish stop names could then push out the start of the hint, which holds the example question and the household's place names. The tests of the second hearing use a fake engine, so they would not show this; a token count of a long real hint would settle it.
2. `src/homespeaker/voice/speech_to_text.py:305` not blocking: `_context` stays set to the last request's context after the request ends. After a follow-up turn that was not meant for the speaker, any DEBUG line that the idle process writes (for example while it crashes) is logged in that dropped context and lost until the next request or a new process, although it is no line of that turn's hearing (CFG-B8).
3. `tests/test_second_hearing.py:540` not blocking: in the "both hearings" case the transcriber is not started before the turn, so the traced span also holds the time to load the process. With 0.5 s of first hearing, a load of 0.5 s or more reaches the asserted 1.0 s without the second hearing, so the case says less than it seems to about HEAR-AC10.

## Examined


1. `src/homespeaker/voice/speech_to_text.py:180` a second hearing is skipped for a text with no tram word (whole words, casefolded, `voice/words.py`) or of words of ending only; a text of sound labels alone is already "". The test at `tests/test_second_hearing.py:224` covers the ten words, upper case, near words and empty text.
2. `src/homespeaker/voice/speech_to_text.py:196` the first names keep their order, then up to 20 busy names not among them, at most 25 in all; 25 or more first names give no second hearing. `busiest_stops` in `trams/board.py` sums platforms by folded name and sorts by calls, then alphabet.
3. `src/homespeaker/trams/timetable.py:281` `cached` only reads the file and never downloads; with no usable copy `busiest_stops` gives nothing, and a failing query is caught in `_second_hearing`. A copy of an earlier day is used.
4. `src/homespeaker/voice/speech_to_text.py:207` the second text is returned only when it holds a tram word, otherwise the first, an empty second included.
5. `src/homespeaker/voice/speech_to_text.py:201` the second hearing has its own 4 s limit; a failure or timeout replaces the process and returns the first text. A first hearing over 4 s returns at line 168. Tests with a hang and a process exit are at `tests/test_second_hearing.py:387`.
6. `src/homespeaker/gateway/turn.py:599` the gateway (wake and follow-up turns) and `voice-check` (`voice/check.py:86`) both go through `stages.transcribe`, whose times surround the whole of `transcribe`, both hearings included.
7. `src/homespeaker/voice/whisper_program.py:139` what was read is cleared whenever the audio differs from the last one heard, and `encode` reuses it for the same input; tests are in `tests/test_whisper_program.py`.
8. `src/homespeaker/voice/speech_to_text.py:210` the replaced first text is logged at DEBUG only; warnings name only the error's type. In a follow-up turn the lines, the program's own included, are held (`gateway/turn.py:598`) and dropped when the turn was not meant.
9. `src/homespeaker/place_names.txt:4` the list holds `Wawel` and `Rondo Mogilskie` and no `Bronowice`; `tests/test_place_names.py` asserts it.
10. `src/homespeaker/trams/stops.py:144` a part of a name matches only where no letter or digit stands before it; otherwise names are compared by likeness, and only word-start matches are offered when several hold the text.
11. `src/homespeaker/trams/tool.py:124` the one result that holds `departures` also holds `stop`, from `board.stop_name`; the tool's docstring is unchanged and `cli.py` does not print the new field.
12. `src/homespeaker/instructions.md:17` the line holds the sentences as `text-agent-instructions.spec.md` states them (AGT-B68, B72, B69 to B71), and `tests/test_agent.py` expects the whole prompt. `criteria.md` does not itself quote "the line above", so it was checked against the spec.
13. `src/homespeaker/fixed_trams.py:96` the fixed board sets `stop_name` to the selected stop and changes no departure or direction; `tests/test_golden_cases.py:270` checks `stop` for every stop.
