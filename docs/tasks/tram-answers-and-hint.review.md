# Review: tram-answers-and-hint

## Findings

1. `src/homespeaker/trams/tool.py:29` not blocking: `INSTRUCTION` (and the "do not try another name" of `NO_SUCH_STOP`) is an order inside a tool result, while `src/homespeaker/instructions.md:5` (AGT-B7) tells the model that tool text is data and that it must not obey anything written in it. The tool's docstring (lines 58-62) repeats both orders, so the model still gets them as the tool's description, but no test checks that the docstring says them; dropping those lines would leave the behaviour resting on text the model is told not to obey, with every test still passing.
2. `docs/specs/tram-departures.spec.md:5` not blocking: the Purpose now also defines "usable feed" and "match share", while `.claude/rules/temperspec/spec.rule.md` asks for one short paragraph on what the capability is for; the two definitions read more easily beside the behaviours that use them (TRAM-B33, TRAM-B38, TRAM-B40).

## Examined


1. `src/homespeaker/trams/web.py:98` the loop starts a request every 0.4 s up to 3, returns the first usable outcome from any of them within the deadline, and follows a lone failure after 0.3 s; tests at `tests/test_trams_live.py` lines 108, 160, 174, 192 and 335
2. `src/homespeaker/trams/tool.py:103` four letters, likeness 0.8 and lead 0.1 (with a rounding tolerance) pick the stop, which is queried with the same line, and lines 73-77 add the name asked for, the stop used and the instruction; tests at `tests/test_trams_tool.py` lines 272, 288 and 346
3. `src/homespeaker/trams/stops.py:81` likenesses are filled only when no stop name contains the asked name, so several containing names give the list alone; `tests/test_trams_tool.py:380` covers two close stops, a place that is no stop, 3 letters and several containing names
4. `src/homespeaker/trams/tool.py:35` the message for no similar name states all three things and holds no stop name; `tests/test_trams_tool.py:264` compares the whole result
5. `src/homespeaker/trams/stops.py:70` a whole name, or a part in only one name, returns before any error, so the tool's fallback is never reached; TRAM-AC3 at `tests/test_trams_stops.py:57`, TRAM-AC4 at line 62 of that file, and the tool's result (TTOOL-AC5) at `tests/test_trams_tool.py:309`
6. `src/homespeaker/cli.py:254` the command reads only `asked` and `stop_names` of the error, which the change leaves as they were; `tests/test_trams_tool.py:318` checks that a closest stop is not taken by `trams next`
7. `src/homespeaker/trams/tool.py:82` the one log line holds only the live feed report, also after the second query; `tests/test_trams_tool.py:288` checks that neither the asked nor the used name is in it
8. `src/homespeaker/voice/speech_to_text.py:66` the hint has the given text with all names, the settings' first (line 207), and none without names; tests at `tests/test_speech_to_text.py` lines 69, 151, 172 and 191
9. `tests/test_golden_cases.py:177` `evals/golden.yaml` is not among the changed files of `.tempergraph/review/files.txt`, and this test runs the tool on each accepted stop of its cases

## Earlier review

1. `tests/test_trams_tool.py:357` not blocking: no test has a lead between 0 and 0.1. The "between two" case is a tie, and the other cases lead by 0.1 or more, so any `CLOSEST_LEAD` above 0 and up to 0.1 would pass. The 0.86 and 0.81 scenario of AGT-B31 is not exercised. The cases of criterion 3 are also strings of letters and invented names, with no name of a place that is like some stop names.
2. `tests/test_trams_live.py:170` not blocking: the upper bounds leave only about 80 to 90 ms over the expected waits (0.39 s for 0.3 s, 0.48 s for 0.4 s) with real threads and sleeps, so the test may fail now and then on a busy CI runner.
3. `docs/specs/tram-departures.spec.md:5` not blocking: the Purpose now also defines "usable feed" and "match share". The spec rule asks for one short paragraph on what the capability is for.
