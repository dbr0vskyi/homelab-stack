# Review: tram-directions-2

## Findings

1. `evals/scores/voice-agent.json:4` blocking: a failure in CI. The change adds a paragraph to the prompt `voice-agent` (`src/homespeaker/instructions.md:17`) but updates neither score file that records this prompt's fingerprint: this one and `evals/scores/misheard.json:4`, both still holding `17a050ad…`. The merge check fails on a stale fingerprint (SCORE-B11 in `docs/specs/evaluation-scores.spec.md:99`), and `.github/workflows/ci.yml:40` runs `homespeaker eval-check` on every pull request, so that step fails for both suites until each is evaluated again and its score accepted. This comes from reading the files; the check was not run.
2. `tests/test_trams_tool.py:576` not blocking: the test of TTOOL-AC18 covers a line whose trips end at the stop and a line that never stops there, but not a stop asked for with no line and with no direction, whose message should be `No tram leaves in the next 60 minutes.` alone.

## Examined


1. `src/homespeaker/trams/board.py:164` directions come from one call per trip of today's and tomorrow's services, trips ending at the stop already left out, and are ordered by count and then folded name at line 206; `tests/test_trams_board.py:656` tests the order and `tests/test_trams_board.py:568` the trips that end at the stop
2. `src/homespeaker/trams/board.py:163` a line that stops there limits the trips to its own, also while other lines leave; `tests/test_trams_board.py:568` asks for line `4` while line `10` leaves in 5 minutes
3. `src/homespeaker/trams/board.py:161` a line that never stops there gets directions of every line only when the other lines have no departure; `tests/test_trams_board.py:547` tests both sides
4. `src/homespeaker/trams/board.py:166` with no trip today or tomorrow the services that run on any covered date are used, and none gives no directions; `tests/test_trams_board.py:631` and `tests/test_trams_board.py:640` test this
5. `src/homespeaker/trams/board.py:161` directions are computed only with no departure, and the command's printing is not part of the change; `tests/test_trams_cli.py:211` expects the single no-departure line
6. `src/homespeaker/trams/tool.py:140` one to three directions go into `directions` and the first sentence ends the message; `tests/test_trams_tool.py:541` tests no line, a line that stops there and one that never does
7. `src/homespeaker/trams/tool.py:141` more than three directions add only the second sentence, and none leaves the result as built before; `tests/test_trams_tool.py:564` and `tests/test_trams_tool.py:576` test this
8. `src/homespeaker/trams/tool.py:79` the tool's docstring is not touched by the change; `tests/test_trams_tool.py:680` compares the offered description with its five texts
9. `src/homespeaker/instructions.md:17` the new paragraph stands after the line on calling the tram tool again and before the line on stop names; `tests/test_agent.py:419` compares the whole prompt
10. `src/homespeaker/fixed_trams.py:58` only `Kopiec Wandy` has fixed directions and its departures stay empty; `tests/test_golden_cases.py:210` and `tests/test_golden_cases.py:224` test the directions and every stop's departures

## Earlier review

1. `src/homespeaker/instructions.md:17` blocking: a failure of CI's merge check. The new paragraph changes the text of the prompt `voice-agent`, but the change leaves `evals/scores/voice-agent.json` and `evals/scores/misheard.json` as they were, both holding the fingerprint `17a050ad…` of that prompt. `homespeaker eval-check`, which CI runs on every pull request (`.github/workflows/ci.yml:40`), fails a suite whose score holds other prompts than the repository has (`src/homespeaker/evaluation/merge_check.py:63` and `:127`), so it will report `prompts (voice-agent) changed since its score was taken` for both suites. Found by reading; no command was run. Both suites need `homespeaker eval` and `homespeaker eval-accept`, with the score files committed (`evals/README.md:346`); this asks the real model and needs a key. Visit: built
2. `CHANGELOG.md:10` not blocking: the Unreleased section has no line for what a user now hears differently (each tram is named with where it goes, and "no tram" answers name the directions or say "in any direction").
3. `evals/golden.yaml:161` not blocking: the case `none-kopiec` passes on any answer with a negation in at most 30 words, so no evaluation shows that the model names `Dworzec Towarowy` and `Pleszów`, which the fixed data now give for this stop.
