# Review: tram-directions-2

## Findings

1. `src/homespeaker/instructions.md:17` blocking: a failure of CI's merge check. The new paragraph changes the text of the prompt `voice-agent`, but the change leaves `evals/scores/voice-agent.json` and `evals/scores/misheard.json` as they were, both holding the fingerprint `17a050ad…` of that prompt. `homespeaker eval-check`, which CI runs on every pull request (`.github/workflows/ci.yml:40`), fails a suite whose score holds other prompts than the repository has (`src/homespeaker/evaluation/merge_check.py:63` and `:127`), so it will report `prompts (voice-agent) changed since its score was taken` for both suites. Found by reading; no command was run. Both suites need `homespeaker eval` and `homespeaker eval-accept`, with the score files committed (`evals/README.md:346`); this asks the real model and needs a key.
2. `CHANGELOG.md:10` not blocking: the Unreleased section has no line for what a user now hears differently (each tram is named with where it goes, and "no tram" answers name the directions or say "in any direction").
3. `evals/golden.yaml:161` not blocking: the case `none-kopiec` passes on any answer with a negation in at most 30 words, so no evaluation shows that the model names `Dworzec Towarowy` and `Pleszów`, which the fixed data now give for this stop.

## Examined


1. `src/homespeaker/trams/board.py:164` directions come from one call per trip of today's and tomorrow's services, trips ending at the stop are left out by `_calls_to_list`, and `_directions` (line 202) gives each headsign once, most trips first, then alphabetically; `tests/test_trams_board.py:656` tests the order and `tests/test_trams_board.py:568` the ending trip
2. `src/homespeaker/trams/board.py:163` a line that stops there limits the trips to that line; `tests/test_trams_board.py:568` asks for line 4 while other lines have trips and, on the next day's timetable, while one leaves in 5 minutes
3. `src/homespeaker/trams/board.py:161` for a line that never stops there, directions are of every line when the other lines have no departure and empty when they have one; `tests/test_trams_board.py:547` covers both
4. `src/homespeaker/trams/board.py:165` the fallback to services that run on any covered date is taken only when today's and tomorrow's give no trip, and it picks the line again; `tests/test_trams_board.py:631` covers other dates and `tests/test_trams_board.py:640` no direction at all
5. `src/homespeaker/cli.py:717` the command prints only departures and notices and does not read `directions`; directions are empty with a departure (`board.py:161`); `tests/test_trams_cli.py:211` tests the one line printed
6. `src/homespeaker/trams/tool.py:140` one to three directions go into `directions` and the message ends with the sentence that TTOOL-B16 gives (the criterion itself does not quote it); `tests/test_trams_tool.py:541` covers no line, a line that stops there and one that never does
7. `src/homespeaker/trams/tool.py:141` with more than three the result holds no `directions` and the message ends with the sentence of TTOOL-B17; with none the block is skipped; `tests/test_trams_tool.py:564` and `tests/test_trams_tool.py:576` test both
8. `src/homespeaker/trams/tool.py:79` the docstring of the tool is not touched by the change; `tests/test_trams_tool.py:680` compares the offered description with its five texts
9. `src/homespeaker/instructions.md:17` the one added line stands right after the line of AGT-B42 and matches the sentences of AGT-B68 to AGT-B71 in order; no other line of the prompt changes; `tests/test_agent.py:419` compares the whole prompt
10. `src/homespeaker/fixed_trams.py:57` only `Kopiec Wandy` has fixed directions, its departures stay empty and `_STOPS` is unchanged; `tests/test_golden_cases.py:210` and `tests/test_golden_cases.py:224` test this
